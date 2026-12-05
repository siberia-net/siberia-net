import numpy as np
from scipy.optimize import linear_sum_assignment
from shapely.geometry import Point, Polygon

def generate_grid(polygon_coords, step=0.01):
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

def _is_ready(drone, health):
    if drone.status != 'active':
        return False
    if health is None:
        return True
    passport = health.get_passport(drone.drone_id)
    if passport is None:
        return True
    return passport.ready_for_mission

def assign_routes(drones, waypoints, health=None):
    active = [d for d in drones if _is_ready(d, health)]
    if not active or not waypoints:
        return
    for d in active:
        d.route = []
    chunks = [c for c in np.array_split(np.array(waypoints), len(active)) if len(c) > 0]
    centroids = np.array([c.mean(axis=0) for c in chunks])
    drone_pos = np.array([[d.x, d.y] for d in active])
    cost_matrix = np.linalg.norm(drone_pos[:, None, :] - centroids[None, :, :], axis=2)
    row_ind, col_ind = linear_sum_assignment(cost_matrix)
    for r, c in zip(row_ind, col_ind):
        active[r].route = [(float(pt[0]), float(pt[1])) for pt in chunks[c]]

def rebalance_routes(drones, pending_waypoints=None, health=None):
    orphaned = list(pending_waypoints or [])
    for d in drones:
        if not _is_ready(d, health) and d.route:
            orphaned.extend(d.route)
            d.route = []
    active = [d for d in drones if _is_ready(d, health)]
    if not active:
        return orphaned
    all_points = orphaned + [pt for d in active for pt in d.route]
    if not all_points:
        return []
    assign_routes(active, all_points, health=health)
    return []