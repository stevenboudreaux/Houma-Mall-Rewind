#!/usr/bin/env python3
"""Proper fix for the leaning / slanted NPCs (Dec 29 2026). Two files change, nothing else:
  npc/anims.res         (one pack, "common")      the shared motion library
  scripts/npc_rig.gdc   (every pack that has it)  the per-body pose fix-up

Cause: the realistic (Rocketbox) bodies hang the thighs off the first spine bone and the shoulders off the neck.
The older (Mixamo) clips give thigh rotations relative to the hips and shoulder rotations relative to the upper
spine. So whenever such a clip bent or turned the torso, the legs swung with it (feet off the floor, the whole
body slanted) and the arms followed the neck. The Rocketbox walks and idles were right on those bodies, but
wrong the other way round on the one crowd body with the Mixamo layout (the football lady, Ch02).

anims.upright.res: the installed library (anims.castpeople.res, md5 a02f37e6...) with the thigh and shoulder
  tracks of its 84 Mixamo clips re-expressed for the Rocketbox layout (fix_clip_parents.gd). Same clip names and
  lengths; npc/anims.json and scripts/npcs.json do not change. The 19 Rocketbox clips are untouched.
npc_rig.upright.gdc: scripts/npc_rig.gd (beside this file) compiled with the game's Godot. A body with the
  Mixamo layout now gets the lower spine's / neck's clip rotation folded into its thighs / shoulders, so the one
  library is right on both kinds of body. Realistic bodies are not affected by this change.
The two belong together: the new library with the old script makes the football lady's legs wrong.

  python3 apply_upright.py --packs DIR          install (safe to run twice)
  python3 apply_upright.py --packs DIR undo     put back the copies saved in DIR/upright-before/
Needs pck.py beside this file or on PYTHONPATH. Checks come first: it stops without writing anything if a file
it would replace is not one it knows.
"""
import sys, os, glob, hashlib
sys.dont_write_bytecode = True
import pck
HERE = os.path.dirname(os.path.abspath(__file__))
a = sys.argv[1:]; d = a[a.index("--packs") + 1]; undo = "undo" in a
md5 = lambda b: hashlib.md5(b).hexdigest()
JOBS = [("npc/anims.res", "anims.upright.res", {"a02f37e641993c9fa3fbbb48f990f131": "cast-people library", "7cce01c12cef6ce5102a547d9f6e759b": "motion library"}),
        ("scripts/npc_rig.gdc", "npc_rig.upright.gdc", {"71b07358a82be947002e62eaab2d9338": "rig with the elbow fix"})]
keep = os.path.join(d, "upright-before")
todo = []
for p in sorted(glob.glob(os.path.join(d, "*.pck"))):
    with open(p, "rb") as f: names = [e["path"] for e in pck._dir(f)[4]]
    for name, new, known in JOBS:
        n = [x for x in names if x.endswith(name)]
        if len(n) > 1: sys.exit("STOP: %s has %s more than once" % (os.path.basename(p), name))
        if n: todo.append((p, name, open(os.path.join(HERE, new), "rb").read(), known))
if sum(1 for t in todo if t[1] == "npc/anims.res") != 1: sys.exit("STOP: expected exactly one pack with npc/anims.res")
if not any(t[1] == "scripts/npc_rig.gdc" for t in todo): sys.exit("STOP: no pack with scripts/npc_rig.gdc")
saved = lambda p, name: os.path.join(keep, os.path.basename(p) + "." + name.replace("/", "_"))
if undo:
    miss = [saved(p, n) for p, n, _, _ in todo if not os.path.exists(saved(p, n))]
    if miss: sys.exit("STOP: no saved copy: %s" % miss[:3])
    for p, name, _, _ in todo:
        old = open(saved(p, name), "rb").read()
        if pck.read(p, name) != old: pck.replace(p, name, old); assert pck.read(p, name) == old
    print("old library and rig back in", len(todo), "places"); sys.exit()
bad = [(os.path.basename(p), name, md5(pck.read(p, name))) for p, name, new, known in todo if pck.read(p, name) != new and md5(pck.read(p, name)) not in known]
if bad: sys.exit("STOP: not the files this fix was made from, nothing written: %s" % bad)
os.makedirs(keep, exist_ok=True)
for p, name, new, known in todo:
    cur = pck.read(p, name)
    if cur == new: continue
    if not os.path.exists(saved(p, name)): open(saved(p, name), "wb").write(cur)
    pck.replace(p, name, new); assert pck.read(p, name) == new
    print(os.path.basename(p), name, "<-", known[md5(cur)], "| pack now", os.path.getsize(p), "bytes")
print("done; before-copies in", keep)
