import numpy as np
from shapely.geometry import Point, Polygon

try:
    from scipy.optimize import linear_sum_assignment
except ImportError:  # компактный sidecar: остаётся жадное назначение
    linear_sum_assignment = None

def generate_grid(polygon_coords: list[tuple[float, float]], step: float = 0.01) -> list[tuple[float, float]]:
    poly = Polygon(polygon_coords)
    min_x, min_y, max_x, max_y = poly.bounds
    xs = np.arange(min_x, max_x + step, step)
    ys = np.arange(min_y, max_y + step, step)

    points = []
    for i, x in enumerate(xs):
        col_ys = ys if i % 2 == 0 else ys[::-1]
        for y in col_ys:
            if poly.covers(Point(float(x), float(y))):
                points.append((round(float(x), 6), round(float(y), 6)))
    return points

def assign_routes(drones: list, waypoints: list[tuple[float, float]]) -> None:
    active = [d for d in drones if d.status == 'active']
    if not active or not waypoints:
        return

    for d in active:
        d.route = []
    
    chunks = [c for c in np.array_split(np.array(waypoints), len(active)) if len(c) > 0]
    centroids = np.array([c.mean(axis = 0) for c in chunks])
    drone_pos = np.array([[d.x, d.y] for d in active])

    cost_matrix = np.linalg.norm(drone_pos[:, None, :] - centroids[None, :, :], axis = 2)
    if linear_sum_assignment is not None:
        row_ind, col_ind = linear_sum_assignment(cost_matrix)
    else:
        row_ind, col_ind = [], []
        used: set[int] = set()
        for row in range(cost_matrix.shape[0]):
            for candidate in np.argsort(cost_matrix[row]):
                column = int(candidate)
                if column not in used:
                    used.add(column)
                    row_ind.append(row)
                    col_ind.append(column)
                    break

    for r, c in zip(row_ind, col_ind):
        active[r].route = [(float(pt[0]), float(pt[1])) for pt in chunks[c]]

def rebalance_routes(
    drones: list,
    pending_waypoints: list[tuple[float, float]] | None = None,
) -> list[tuple[float, float]]:
    orphaned = list(pending_waypoints or [])
    for d in drones:
        if d.status != 'active' and d.route:
            orphaned.extend(d.route)
            d.route = []

    active = [d for d in drones if d.status == 'active']
    if not active:
        return orphaned

    all_points = orphaned + [pt for d in active for pt in d.route]
    if not all_points:
        return []

    assign_routes(active, all_points)
    return []