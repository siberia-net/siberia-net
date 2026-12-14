"""Console demo of the offline agro planner: python -m app.agro."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from .contracts import MissionPlan, approve, request_review
from .demo import DemoField, average_comparison, make_demo_field
from .export import write_exports
from .pheromone import entropy
from .planner import compare_strategies, plan_field

STRATEGY_NAMES = {
    'input': 'исходный порядок',
    'cv': 'по уверенности CV',
    'ml': 'по риску ML',
    'aco': 'феромонный план',
}


def _line(char: str = '-', width: int = 68) -> str:
    return char * width


def _print_field(field: DemoField) -> None:
    print('KARDON · АПК — офлайн-план (синтетика, симуляция)')
    print(_line('='))
    print(f'Секторов: {len(field.sectors)}   Площадь: {field.area_ha} га')
    print(f'Кадров с находками: {field.candidates}')
    print(f'Проблемных по скрытой разметке: {len(field.truth)}')


def _print_fleet(field: DemoField) -> None:
    print()
    print('Техпаспорта бортов')
    print(_line())
    print(f'{"Борт":<6}{"Роль":<11}{"Статус":<10}{"Бак":>10}{"Заряд":>8}  Допуск')
    for drone in field.fleet:
        tank = f'{drone.tank_l:.0f}/{drone.tank_capacity_l:.0f}'
        if drone.status == 'CRITICAL':
            verdict = 'исключён: CRITICAL'
        elif drone.is_anomaly:
            verdict = 'исключён: аномалия'
        elif drone.battery_pct < 20:
            verdict = 'исключён: заряд'
        elif drone.tank_l <= 0:
            verdict = 'исключён: пустой бак'
        else:
            verdict = 'допущен'
        print(
            f'{drone.drone_id:<6}{drone.role:<11}{drone.status:<10}'
            f'{tank:>10}{drone.battery_pct:>7.0f}%  {verdict}'
        )


def _print_plan(plan: MissionPlan, field: DemoField) -> None:
    sectors = {sector.sector_id: sector for sector in field.sectors}
    print()
    print(f'План {plan.plan_id} · {plan.state}')
    print(_line())

    print(f'Разведка: {len(plan.scout_tasks)} задач (где модель не уверена)')
    for task in plan.scout_tasks:
        sector = sectors[task.sector_id]
        print(
            f'  {task.task_id}  {task.sector_id}  {task.drone_id}  '
            f'риск {task.risk:.2f}  H={entropy(task.risk):.2f}  '
            f'{sector.crop}'
        )

    print(f'Обработка: {len(plan.treat_tasks)} задач')
    for task in plan.treat_tasks[:12]:
        sector = sectors[task.sector_id]
        print(
            f'  {task.task_id}  {task.sector_id}  {task.drone_id}  '
            f'риск {task.risk:.2f}  {task.volume_l:.1f} л  {sector.crop}'
        )
    if len(plan.treat_tasks) > 12:
        print(f'  ... ещё {len(plan.treat_tasks) - 12}')

    if plan.skipped:
        counts = Counter(
            reason for key, reason in plan.skipped.items() if not key.startswith('_')
        )
        text = ', '.join(f'{reason}: {count}' for reason, count in sorted(counts.items()))
        print(f'Пропуски: {text}')


def _print_comparison(field: DemoField, seed: int) -> None:
    rows = compare_strategies(
        field.sectors, field.findings, field.rules, field.fleet, field.truth, seed=seed
    )
    print()
    print('Сравнение очередей на одном поле (одинаковый бак)')
    print(_line())
    print(
        f'{"Стратегия":<20}{"Выбрано":>9}{"Проблемных":>12}'
        f'{"Ожидаемо":>10}{"Жидкость, л":>14}'
    )
    for row in rows:
        print(
            f'{STRATEGY_NAMES[row.name]:<20}{row.selected:>9}'
            f'{row.positive:>12}{row.expected:>10.1f}{row.liters:>14.1f}'
        )
    baseline = next(row for row in rows if row.name == 'input')
    best = max(rows, key=lambda row: row.positive)
    if baseline.positive:
        lift = best.positive / baseline.positive
        print()
        print(
            f'Подъём покрытия: {best.positive} / {baseline.positive} = {lift:.2f}x '
            f'({STRATEGY_NAMES[best.name]})'
        )


def _print_average(seed: int, fields: int) -> None:
    rows = average_comparison(seed=seed, fields=fields)
    print()
    print(f'Среднее по {fields} независимым полям')
    print(_line())
    print(
        f'{"Стратегия":<20}{"Выбрано":>9}{"Проблемных":>12}'
        f'{"Ожидаемо":>10}{"Жидкость, л":>14}'
    )
    for row in rows:
        print(
            f'{STRATEGY_NAMES[row.name]:<20}{row.selected:>9.1f}'
            f'{row.positive:>12.1f}{row.expected:>10.1f}{row.liters:>14.1f}'
        )
    baseline = next(row for row in rows if row.name == 'input')
    best = max(rows, key=lambda row: row.positive)
    if baseline.positive:
        lift = best.positive / baseline.positive
        print()
        print(
            f'Подъём покрытия в среднем: {best.positive:.1f} / '
            f'{baseline.positive:.1f} = {lift:.2f}x '
            f'({STRATEGY_NAMES[best.name]})'
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='KARDON agro offline planner demo')
    parser.add_argument('--seed', type=int, default=7)
    parser.add_argument('--sectors', type=int, default=100)
    parser.add_argument(
        '--fields',
        type=int,
        default=20,
        help='number of synthetic fields for the average comparison',
    )
    parser.add_argument(
        '--out',
        type=Path,
        default=None,
        help='write approved plan exports to this directory',
    )
    args = parser.parse_args(argv)

    field = make_demo_field(seed=args.seed, n_sectors=args.sectors)
    _print_field(field)
    _print_fleet(field)

    draft = plan_field(
        field.sectors,
        field.findings,
        field.rules,
        field.fleet,
        seed=args.seed,
    )
    _print_plan(draft, field)
    _print_comparison(field, args.seed)
    _print_average(args.seed, args.fields)

    reviewed = request_review(draft)
    approved = approve(reviewed, 'агроном-оператор')
    print()
    print(f'Статус плана: {draft.state} -> {reviewed.state} -> {approved.state}')
    print(f'Утвердил: {approved.approved_by}')

    if args.out is not None:
        files = write_exports(
            approved,
            args.out,
            {sector.sector_id: sector for sector in field.sectors},
        )
        print('Экспорт:')
        for kind, path in files.items():
            print(f'  {kind}: {path}')

    print()
    print('Ограничение: синтетика. Полётное управление и реальные данные не подключены.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
