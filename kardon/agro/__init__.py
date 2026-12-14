"""Offline agro planning for KARDON.

The package turns image findings into a ranked work plan. A human must approve
the plan before any export. There is no flight control here.
"""

from .contracts import (
    CVFinding,
    DronePassport,
    MissionPlan,
    MissionTask,
    Sector,
    SectorRisk,
    TreatmentRule,
    approve,
    reject,
    request_review,
)
from .planner import StrategyResult, compare_strategies, plan_field

__all__ = [
    'CVFinding',
    'DronePassport',
    'MissionPlan',
    'MissionTask',
    'Sector',
    'SectorRisk',
    'StrategyResult',
    'TreatmentRule',
    'approve',
    'compare_strategies',
    'plan_field',
    'reject',
    'request_review',
]
