"""Tiny binary token vectors for fictional, in-memory documents."""

from math import sqrt

from .contracts import Sector, TreatmentRule

# Crop and issue must match exactly, even when other terms overlap.
DOCUMENTS = (
    ("wheat", "any", TreatmentRule("spots", "DEMO-BASE", 2, 3, "mock://wheat/0")),
    ("wheat", "wet", TreatmentRule("spots", "DEMO-A", 2, 4, "mock://wheat/1")),
    ("wheat", "dry", TreatmentRule("spots", "DEMO-B", 2, 3, "mock://wheat/2")),
    ("wheat", "any", TreatmentRule("weeds", "DEMO-C", 3, 5, "mock://wheat/3")),
)


def lookup(issue_type: str, sector: Sector) -> TreatmentRule | None:
    condition = "wet" if sector.moisture >= 0.5 else "dry"
    query = {issue_type, sector.crop, condition}
    best = None
    best_score = 0.0
    for crop, tag, rule in DOCUMENTS:
        if (
            crop != sector.crop
            or rule.issue_type != issue_type
            or tag not in (condition, "any")
        ):
            continue
        vector = {crop, rule.issue_type, tag}
        similarity = len(query & vector) / sqrt(len(query) * len(vector))
        if similarity > best_score:
            best, best_score = rule, similarity
    return best
