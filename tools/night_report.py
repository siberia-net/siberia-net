"""Night queue: build a sample work order PDF and exports."""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kardon.agro.contracts import approve, request_review
from kardon.agro.demo import make_demo_field
from kardon.agro.export import to_csv, to_exchange_xml
from kardon.agro.planner import plan_field
from kardon.agro.report import build_plan_pdf


def main() -> int:
    target = ROOT / 'data' / 'reports' / 'night'
    target.mkdir(parents=True, exist_ok=True)
    field = make_demo_field(seed=7)
    plan = plan_field(field.sectors, field.findings, field.rules, field.fleet, seed=7)
    plan = approve(request_review(plan), 'ночная очередь')
    sectors = {sector.sector_id: sector for sector in field.sectors}

    stamp = date.today().isoformat()
    pdf_path = target / f'plan-{stamp}.pdf'
    pdf_path.write_bytes(build_plan_pdf(plan, sectors))
    (target / f'plan-{stamp}.csv').write_text(to_csv(plan), encoding='utf-8')
    (target / f'plan-{stamp}.xml').write_text(to_exchange_xml(plan), encoding='utf-8')
    summary = {
        'plan_id': plan.plan_id,
        'state': plan.state,
        'approved_by': plan.approved_by,
        'treat_tasks': len(plan.treat_tasks),
        'liters': round(sum(task.volume_l for task in plan.treat_tasks), 2),
        'pdf': str(pdf_path.relative_to(ROOT)),
        'pdf_bytes': pdf_path.stat().st_size,
    }
    (target / f'plan-{stamp}.json').write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8'
    )
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
