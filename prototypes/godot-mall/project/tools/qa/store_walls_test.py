#!/usr/bin/env python3
"""No two 1990s stores may be joined except through the hall (design/godot-wings.md "Store walls").

Reads the walk grids and collide.json of wings 1, 2, 4 and 5 as wing_stream.gd joins them, adds
tools/store_walls.json where the last bake did not have it yet, and walks the floor inside the stores.
Run from the project folder: python3 tools/qa/store_walls_test.py [--as-baked]
--as-baked: only what gen/ holds now. Prints STORE WALLS OK, or the stores that are joined.
"""
import json, os, sys
import numpy as np

PROJ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, os.path.join(PROJ, "tools"))
from open_interiors import OPEN

CELL, RADIUS = 0.1, 0.3          # the test's grid; scripts/player.gd RADIUS
load = lambda p: json.load(open(os.path.join(PROJ, p)))
L = load("layout_mall.json")
S, (OX, OY) = L["scale"], L["origin"]
walls = {} if "--as-baked" in sys.argv else load("tools/store_walls.json")["wings"]

grid, obstacles = None, []
for w in ("w1", "w2", "w4", "w5"):
    g = np.array([[c == "1" for c in r] for r in load("gen/%s/wing.json" % w)["walk"]])
    grid = g if grid is None else grid | g
    obstacles += load("gen/%s/collide.json" % w)["static"] + [["rect"] + r for r in walls.get(w, [])]

H, W = grid.shape
xs = (np.arange(int(W * S / CELL)) + 0.5) * CELL - OX * S
zs = (np.arange(int(H * S / CELL)) + 0.5) * CELL - OY * S


def tiles(dx, dz):
    tx = np.clip(np.floor((xs + dx) / S + OX).astype(int), 0, W - 1)
    tz = np.clip(np.floor((zs + dz) / S + OY).astype(int), 0, H - 1)
    return grid[tz][:, tx]


# the same test as player.gd _free()
free = tiles(-RADIUS, -RADIUS) & tiles(RADIUS, -RADIUS) & tiles(-RADIUS, RADIUS) & tiles(RADIUS, RADIUS)
for o in obstacles:
    if o[0] == "rect":
        free[np.ix_((zs > o[2]) & (zs < o[4]), (xs > o[1]) & (xs < o[3]))] = False
    else:
        r = o[2] + RADIUS * 0.5
        a, b = np.abs(zs - o[1]) < r, np.abs(xs - o[0]) < r
        free[np.ix_(a, b)] &= (xs[b][None] - o[0]) ** 2 + (zs[a][:, None] - o[1]) ** 2 >= r * r
# without the halls
for x0, z0, x1, z1 in [z["rect"] for z in L["zones"]] + L["leftovers"]:
    free[np.ix_((zs > z0 - RADIUS) & (zs < z1 + RADIUS), (xs > x0 - RADIUS) & (xs < x1 + RADIUS))] = False

owner = np.full(free.shape, -1, int)
ids = sorted(OPEN)
for i, sid in enumerate(ids):
    for x0, x1, y0, y1 in OPEN[sid]:
        owner[np.ix_((zs > (y0 - OY) * S + 0.6) & (zs < (y1 + 1 - OY) * S - 0.6),
                     (xs > (x0 - OX) * S + 0.6) & (xs < (x1 + 1 - OX) * S - 0.6))] = i

joined, left = set(), set(zip(*(a.tolist() for a in np.nonzero(free))))
while left:
    todo, count = [left.pop()], {}
    while todo:
        z, x = todo.pop()
        count[owner[z, x]] = count.get(owner[z, x], 0) + 1
        for c in ((z + 1, x), (z - 1, x), (z, x + 1), (z, x - 1)):
            if c in left:
                left.remove(c)
                todo.append(c)
    here = [L["stores"][ids[i]]["name"] for i, n in count.items() if i >= 0 and n * CELL * CELL > 0.5]
    if len(here) > 1:
        joined.add(tuple(sorted(here)))
for j in sorted(joined):
    print("JOINED without the hall:", ", ".join(j))
print("STORE WALLS OK" if not joined else "STORE WALLS FAILED: %d groups" % len(joined))
sys.exit(bool(joined))
