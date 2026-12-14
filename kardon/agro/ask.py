"""Answer questions over saved farm records without an LLM.

Retrieval is FTS5 for observations and substring matching for fields and
equipment. Every answer is built only from stored rows and carries references;
when nothing matches, the answer says so instead of inventing facts.
"""

from __future__ import annotations

from .store import list_equipment, list_fields, search_observations


def _tokens(query: str) -> list[str]:
    return [token.casefold() for token in query.split() if len(token) >= 2]


def _match(text: str, tokens: list[str]) -> bool:
    value = text.casefold()
    return any(token in value for token in tokens)


def ask(query: str, limit: int = 5) -> dict[str, object]:
    text = query.strip()
    if len(text) < 2:
        raise ValueError('Запрос слишком короткий')
    tokens = _tokens(text)
    observations = search_observations(text, limit)
    fields = [
        item
        for item in list_fields()
        if _match(f"{item['name']} {item['crop']} {item['notes']}", tokens)
    ][:limit]
    equipment = [
        item
        for item in list_equipment()
        if _match(f"{item['name']} {item['kind']} {item['serial']} {item['notes']}", tokens)
    ][:limit]

    parts: list[str] = []
    references: list[dict[str, object]] = []

    if observations:
        latest = observations[0]
        parts.append(
            f"Найдено наблюдений: {len(observations)}. "
            f"Последнее — {latest['crop']} · {latest['disease']} "
            f"({latest['created_at'][:10]}, уверенность {round(float(latest['confidence']) * 100)}%)."
        )
        for item in observations:
            references.append(
                {
                    'type': 'observation',
                    'id': item['id'],
                    'label': f"{item['crop']} · {item['disease']}",
                    'detail': f"сектор {item['sector_id']}, {item['created_at'][:10]}",
                }
            )
    if fields:
        names = ', '.join(str(item['name']) for item in fields)
        parts.append(f"Поля: {names}.")
        for item in fields:
            references.append(
                {
                    'type': 'field',
                    'id': item['field_id'],
                    'label': str(item['name']),
                    'detail': f"{item['crop']}, {item['area_ha']} га",
                }
            )
    if equipment:
        names = ', '.join(f"{item['name']} ({item['status']})" for item in equipment)
        parts.append(f"Оборудование: {names}.")
        for item in equipment:
            references.append(
                {
                    'type': 'equipment',
                    'id': item['equipment_id'],
                    'label': str(item['name']),
                    'detail': f"{item['kind']}, {item['hours']} моточасов",
                }
            )

    answer = ' '.join(parts) if parts else 'В сохранённых данных нет подходящих записей.'
    return {
        'query': text,
        'answer': answer,
        'references': references[: limit * 3],
        'counts': {
            'observations': len(observations),
            'fields': len(fields),
            'equipment': len(equipment),
        },
    }
