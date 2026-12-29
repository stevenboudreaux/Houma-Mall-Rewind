#!/usr/bin/env python3
"""Stopgap for leaning NPCs (Mac build 20). Data only, scripts/npcs.json:
  - pair_gestures: drop "secret" (the whisper lean-in the chatting pairs play)
  - every type's store_clips / window_clips: "look" (leans up to 28 degrees) becomes "looking_2" (upright,
    already in the library and already used by browsers); duplicates are dropped.
The drunk character is not touched.

  python3 upright_npcs.py IN.json OUT.json      edit one npcs.json
  python3 upright_npcs.py --packs DIR           edit scripts/npcs.json in every *.pck in DIR that has it
                                                (needs pck.py beside this file or on PYTHONPATH; keeps a
                                                copy of the old text as DIR/npcs.before-upright.<pack>.json)
"""
import json, sys, os, glob

def fix(c):
    n = 0
    pg = c.get("pair_gestures")
    if isinstance(pg, list) and "secret" in pg:
        pg.remove("secret"); n += 1
    types = list(c.get("types", {}).values()) + [c.get("drunk", {})][:0]
    for t in types:
        for key in ("store_clips", "window_clips"):
            l = t.get(key)
            if isinstance(l, list) and "look" in l:
                out = []
                for x in l:
                    x = "looking_2" if x == "look" else x
                    if x not in out: out.append(x)
                t[key] = out; n += 1
    return n

a = sys.argv[1:]
if "--packs" in a:
    import pck
    d = a[a.index("--packs") + 1]
    for p in sorted(glob.glob(os.path.join(d, "*.pck"))):
        try: raw = pck.read(p, "scripts/npcs.json")
        except Exception: continue
        if raw is None: continue
        c = json.loads(raw)
        n = fix(c)
        if n:
            open(os.path.join(d, "npcs.before-upright.%s.json" % os.path.basename(p)), "wb").write(raw if isinstance(raw, bytes) else raw.encode())
            pck.replace(p, "scripts/npcs.json", json.dumps(c, indent=1).encode())
        print(os.path.basename(p), "changed lists:", n)
else:
    c = json.load(open(a[0])); n = fix(c)
    json.dump(c, open(a[1], "w"), indent=1); print("changed lists:", n)
