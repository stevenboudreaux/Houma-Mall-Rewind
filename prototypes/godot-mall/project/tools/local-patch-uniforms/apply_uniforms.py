"""LOCAL build only: store uniforms for the five clerks who wear a hat (Steven, Dec 28 2026: "that's fine for now but
we'll revisit"). Each is a realistic person in the store's shirt with the store's name, wearing a modelled ball cap
(or, for the 1990s cookie clerk, a visor cut from the same cap). The cap is based on "Baseball Cap" by Scott
VanArsdale (Sketchfab, CC-BY-4.0); the credit goes on the Credits page.
  uniforms.desktop.pck         new files only: res://cast/uni_*.glb (joined here from the .partNN files)
  data/cast.json               in every wing pack: five cast entries "uni_*"
  data/story/attendants.json   in every wing pack: pocket_change, corn_dog_7, great_american_cookie,
                               great_american_cookie_2026, auntie_annes -> "look": "cast", "cast": "uni_*";
                               auntie_annes also moves behind the new stand's register
  index.html                   the pack joins SHARED_PACKS; those wing packs' sizes
Checks come before any write; safe to run twice. Not touched: the dealer, the Radio Shack clerk, Miller's Outpost.
Run from Houma-Mall-Rewind-Local/:
  python3 local-patch/uniforms/apply_uniforms.py                    the browser copy
  python3 local-patch/uniforms/apply_uniforms.py undo               the clerks as they were; the pack leaves the page
  python3 local-patch/uniforms/apply_uniforms.py --packs DIR [undo] another folder of packs that has no page (the Mac
                                                                    app's): the pack is written there, load it yourself"""
import os, re, sys, json, glob
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); import pck
args = sys.argv[1:]; UNDO = "undo" in args
PACKS = args[args.index("--packs") + 1] if "--packs" in args else None
G = PACKS or os.path.join(os.path.dirname(os.path.dirname(HERE)), "game")
HTML = None if PACKS else os.path.join(G, "index.html")
P = lambda w: os.path.join(G, w + ".desktop.pck")
WINGS = [w for w in "w1 w2 w3 w4 w5 w6 w1y26 w2y26 w3y26 w4y26 w5y26 w6y26".split() if os.path.exists(P(w))]
LINE = re.compile(r"^(const SHARED_PACKS = )(\{.*\})(; // SHARED_PACKS.*)$", re.M)
NOTE = "Dec 28 2026: uniformed clerk (Rocketbox person, modelled cap); attendant only, not in the player row"
C = lambda cid, sex, h, hips: {"name": cid, "sex": sex, "height_m": h, "hips": hips, "glb": "res://cast/%s.glb" % cid, "_": NOTE}
CAST = {"uni_pocket_change": C("uni_pocket_change", "f", 1.744, 0.9233), "uni_corn_dog_7": C("uni_corn_dog_7", "m", 1.823, 0.8952),
        "uni_gac_1995": C("uni_gac_1995", "f", 1.791, 0.9233), "uni_gac_2026": C("uni_gac_2026", "m", 1.825, 0.8952),
        "uni_auntie_annes_2026": C("uni_auntie_annes_2026", "m", 1.823, 0.8952)}
# attendant id: (the fields as they must be before, the fields after)
JOBS = {"pocket_change": ({"look": "mixamo", "skin": "Ch22", "sex": "f"}, {"look": "cast", "cast": "uni_pocket_change", "sex": "f"}),
        "corn_dog_7": ({"look": "mixamo", "skin": "Ch06", "sex": "m"}, {"look": "cast", "cast": "uni_corn_dog_7", "sex": "m"}),
        "great_american_cookie": ({"look": "mixamo", "skin": "Ch12", "sex": "f"}, {"look": "cast", "cast": "uni_gac_1995", "sex": "f"}),
        "great_american_cookie_2026": ({"look": "mixamo", "skin": "Ch21", "sex": "m"}, {"look": "cast", "cast": "uni_gac_2026", "sex": "m"}),
        "auntie_annes": ({"look": "cast", "cast": "auntie_annes_2026", "skin": "Ch36", "sex": "m"}, {"look": "cast", "cast": "uni_auntie_annes_2026", "sex": "m"})}
AREA_OLD, AREA_NEW = [-39.0, 61.0, -37.2, 61.4], [-37.75, 61.0, -37.15, 61.4]      # behind the new stand's register

parts = sorted(glob.glob(os.path.join(HERE, "uniforms.desktop.pck.part*")))
if not parts: sys.exit("STOP: the pack's parts are not beside this script, nothing written")
pack = b"".join(open(p, "rb").read() for p in parts)
import hashlib
want = open(os.path.join(HERE, "uniforms.md5")).read().split()[0]
if hashlib.md5(pack).hexdigest() != want: sys.exit("STOP: the pack's parts are incomplete or damaged, nothing written")
if HTML:
    s = open(HTML, encoding="utf-8", newline="").read()
    m = LINE.search(s)
    if not m or len(LINE.findall(s)) != 1: sys.exit("STOP: SHARED_PACKS line not found, nothing written")
    bad = [w for w in WINGS if int(re.search(r'"%s": \{"desktop": (\d+)' % w, s).group(1)) != os.path.getsize(P(w))]
    if bad: sys.exit("STOP: packs do not match index.html, nothing written: %s" % bad)
plan = []
for w in WINGS:
    c = json.loads(pck.read(P(w), "data/cast.json")); a = json.loads(pck.read(P(w), "data/story/attendants.json"))
    todo = []
    for aid, (old, new) in JOBS.items():
        e = [x for x in a["attendants"] if x.get("id") == aid]
        if len(e) != 1: sys.exit("STOP: %s has no %s attendant, nothing written" % (w, aid))
        e = e[0]; now = {k: e.get(k) for k in ("look", "skin", "cast")}
        state = "new" if now["look"] == "cast" and now["cast"] == new["cast"] else \
                "old" if all(e.get(k) == v for k, v in old.items() if k != "sex") else None
        if state is None: sys.exit("STOP: %s: %s is not as expected (%s), nothing written" % (w, aid, now))
        todo.append((e, old, new, state))
    plan.append((w, c, a, todo))
if not UNDO:
    with open(P("uniforms"), "wb") as f: f.write(pack); f.flush(); os.fsync(f.fileno())
    assert os.path.getsize(P("uniforms")) == len(pack)
for w, c, a, todo in plan:
    for e, old, new, state in todo:
        if UNDO:
            e.pop("cast", None); e.pop("skin", None); e.update(old)
            if e["id"] == "auntie_annes" and e.get("area") == AREA_NEW: e["area"] = AREA_OLD
        else:
            e.pop("skin", None); e.update(new)
            if e["id"] == "auntie_annes" and e.get("area") == AREA_OLD: e["area"] = AREA_NEW
    for cid in CAST:
        c["cast"].pop(cid, None)
        if not UNDO: c["cast"][cid] = CAST[cid]
    for name, obj in (("data/cast.json", c), ("data/story/attendants.json", a)):
        data = json.dumps(obj, indent="\t", ensure_ascii=False).encode("utf-8")
        if pck.read(P(w), name) == data: continue
        pck.replace(P(w), name, data); assert pck.read(P(w), name) == data
    print(w, "clerks as before" if UNDO else "uniformed clerks in", os.path.getsize(P(w)))
if HTML:
    s = open(HTML, encoding="utf-8", newline="").read(); m = LINE.search(s); shared = json.loads(m.group(2))     # again, just before writing
    shared.pop("uniforms", None)
    if not UNDO: shared = {"uniforms": {"desktop": len(pack), "mobile": 0, "at": "start", "maps": "all"}, **shared}
    s = s[:m.start(2)] + json.dumps(shared) + s[m.end(2):]
    for w in WINGS:
        s, k = re.subn(r'("%s": \{"desktop": )\d+' % w, lambda mm: mm.group(1) + str(os.path.getsize(P(w))), s, count=1); assert k == 1, w
    data = s.encode("utf-8")
    with open(HTML, "wb") as f: f.write(data); f.flush(); os.fsync(f.fileno())
    assert open(HTML, "rb").read() == data
if UNDO and not PACKS and os.path.exists(P("uniforms")): print("uniforms.desktop.pck is no longer loaded; the file is left in game/ (deleting is not allowed here)")
print("done")
