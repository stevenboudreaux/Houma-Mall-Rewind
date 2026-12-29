#!/usr/bin/env python3
"""Proper fix for the leaning / slanted NPCs (Dec 29 2026). Replaces npc/anims.res, the shared motion library.

Cause: the realistic (Rocketbox) bodies hang the thighs off the first spine bone and the shoulders off the neck;
the older (Mixamo) clips give thigh rotations relative to the hips and shoulder rotations relative to the upper
spine. So whenever a clip bent or turned the torso, the legs swung with it (feet off the floor, whole body
slanted), and the arms followed the neck. Walks and standing idles were Rocketbox's own capture and were fine.

anims.upright.res = the installed library (anims.castpeople.res, md5 a02f37e6...) with the thigh and shoulder
tracks of the 84 Mixamo clips re-expressed for these bodies (made by fix_clip_parents.gd). Same clip names, same
lengths; npc/anims.json and scripts/npcs.json do not change. The 19 Rocketbox clips are untouched.

  python3 apply_upright_lib.py --packs DIR          replace npc/anims.res in the pack in DIR that holds it
  python3 apply_upright_lib.py --packs DIR undo     put back the copy saved as DIR/anims.before-upright.res
Needs pck.py beside this file or on PYTHONPATH. Stops without writing if the installed library is not one it knows.
"""
import sys, os, glob, hashlib
sys.dont_write_bytecode = True
import pck
HERE = os.path.dirname(os.path.abspath(__file__))
a = sys.argv[1:]; d = a[a.index("--packs") + 1]; undo = "undo" in a
KNOWN = {"a02f37e641993c9fa3fbbb48f990f131": "cast-people library", "7cce01c12cef6ce5102a547d9f6e759b": "motion library (before mx_weight, mx_breathing)"}
new = open(os.path.join(HERE, "anims.upright.res"), "rb").read()
md5 = lambda b: hashlib.md5(b).hexdigest()
keep = os.path.join(d, "anims.before-upright.res")
hits = []
for p in sorted(glob.glob(os.path.join(d, "*.pck"))):
    with open(p, "rb") as f:
        if any(e["path"].endswith("npc/anims.res") for e in pck._dir(f)[4]): hits.append(p)
if len(hits) != 1: sys.exit("STOP: expected one pack with npc/anims.res, found %s" % hits)
p = hits[0]; cur = pck.read(p, "npc/anims.res")
if undo:
    if not os.path.exists(keep): sys.exit("STOP: no saved copy at " + keep)
    old = open(keep, "rb").read(); pck.replace(p, "npc/anims.res", old); assert pck.read(p, "npc/anims.res") == old
    print("old library back in", os.path.basename(p)); sys.exit()
if cur == new: print("already installed in", os.path.basename(p)); sys.exit()
if md5(cur) not in KNOWN: sys.exit("STOP: the library in %s is not one this fix was made from (md5 %s), nothing written" % (os.path.basename(p), md5(cur)))
print("replacing the", KNOWN[md5(cur)], "in", os.path.basename(p))
if md5(cur) != "a02f37e641993c9fa3fbbb48f990f131": print("note: the new library also carries mx_weight and mx_breathing")
open(keep, "wb").write(cur)
pck.replace(p, "npc/anims.res", new); assert pck.read(p, "npc/anims.res") == new
print("done:", os.path.basename(p), os.path.getsize(p), "bytes; old library saved as", keep)
