"""A cast member from a Rocketbox person (Steven, Nov 8 2026: Rocketbox, MIT): tools/blender/cast/<id>.json
with a "rocketbox" source -> cast/<id>.glb + cast/<id>.json, the same contract as the MakeHuman path
(design/godot-cast.md): one skeleton (Mixamo names, Ch01 rests; eye.L / eye.R / jaw under the head), LOD0 +
LOD1, the cast's named morphs, 3 materials (body, head, hair/lashes alpha), Cast.body(id) loads it.

    /home/claude/bvenv/bin/python tools/blender/cast/rocketbox/rb_cast.py <id>

Steps: rb2glb.py converts (rename, T-pose, Ch01 rests, ARKit + visemes, HEAVY build push) -> clothes
repainted to the uniform (rb_paint.py) -> generated pieces (tie, badge) on the shirt -> resting-face edits
(more open lids, a fuller face for heavier builds) -> the cast's named morphs from the ARKit shapes ->
tone tweaks on the skin -> the head + hair surfaces split into a morph mesh (blend shapes cost memory per
vertex: the body carries none) -> LOD1 decimated -> export.
"""
import json
import math
import os
import subprocess
import sys

import bpy
import bmesh
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CAST_TOOLS = os.path.dirname(HERE)
PROJ = os.path.abspath(os.path.join(CAST_TOOLS, "..", "..", ".."))
sys.path.insert(0, HERE); sys.path.insert(0, CAST_TOOLS)
import rb_paint  # noqa: E402
import raster  # noqa: E402

RB = os.path.join(PROJ, ".scratch", "rocketbox", "Assets", "Avatars")
SCR = os.path.join(PROJ, ".scratch", "cast", "rb")
OUT = os.path.join(PROJ, "cast")
PY = sys.executable

# the cast's morph names (same names as the MakeHuman path, person.MORPHS) from ARKit shapes
NAMED = [
    ("blink_L", {"EyeBlinkLeft": 1.0, "EyeSquintLeft": 0.55}),
    ("blink_R", {"EyeBlinkRight": 1.0, "EyeSquintRight": 0.55}),
    ("squint_L", {"EyeSquintLeft": 1.0}), ("squint_R", {"EyeSquintRight": 1.0}),
    ("eyes_wide", {"EyeWideLeft": 1.0, "EyeWideRight": 1.0}),
    ("smile", {"MouthSmileLeft": 1.0, "MouthSmileRight": 1.0}),
    ("jaw_open", {"JawOpen": 1.0}),
    ("brow_up", {"BrowInnerUp": 1.0, "BrowOuterUpLeft": 1.0, "BrowOuterUpRight": 1.0}),
    ("brow_down", {"BrowDownLeft": 1.0, "BrowDownRight": 1.0}),
    ("brow_inner_up", {"BrowInnerUp": 1.0}),
    ("brow_up_L", {"BrowOuterUpLeft": 1.0, "BrowInnerUp": 0.5}),
    ("brow_up_R", {"BrowOuterUpRight": 1.0, "BrowInnerUp": 0.5}),
    ("mouth_pucker", {"MouthPucker": 1.0}),
    ("mouth_press", {"MouthPressLeft": 1.0, "MouthPressRight": 1.0}),
    ("mouth_wide", {"MouthStretchLeft": 1.0, "MouthStretchRight": 1.0}),
    ("mouth_funnel", {"MouthFunnel": 1.0}),
    ("frown", {"MouthFrownLeft": 1.0, "MouthFrownRight": 1.0}),
    ("lip_upper_up", {"MouthUpperUpLeft": 1.0, "MouthUpperUpRight": 1.0}),
    ("lips_part", {"MouthLowerDownLeft": 0.6, "MouthLowerDownRight": 0.6, "MouthUpperUpLeft": 0.3, "MouthUpperUpRight": 0.3}),
    ("sneer", {"NoseSneerLeft": 1.0, "NoseSneerRight": 1.0}),
]
KEEP_PREFIX = ("viseme_",)          # kept as they are, for lip sync later (15)
BONE_RENAME = {"mixamorig:LeftEye": "eye.L", "mixamorig:RightEye": "eye.R", "mixamorig:Jaw": "jaw"}

TOP = ("Spine", "Shoulder", "Arm", "Neck")       # dominant bone -> region (body texture)
LEGS = ("Hips", "UpLeg", "Leg")
FEET = ("Foot", "Toe")
HANDS = ("Hand",)


def b2g(v):
    """Blender (Z up, front -Y) -> glTF / Godot (Y up, front +Z)."""
    v = np.asarray(v, float)
    return np.stack([v[..., 0], v[..., 2], -v[..., 1]], -1)


def g2b(v):
    v = np.asarray(v, float)
    return np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1)


def mesh_arrays(me):
    m = me.data
    m.calc_loop_triangles()
    n = len(m.vertices)
    co = np.empty(n * 3); m.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    tri = np.array([t.vertices[:] for t in m.loop_triangles])
    loops = np.array([t.loops[:] for t in m.loop_triangles])
    uvd = np.empty(len(m.loops) * 2); m.uv_layers.active.data.foreach_get("uv", uvd); uvd = uvd.reshape(-1, 2)
    cuv = uvd[loops].copy(); cuv[..., 1] = 1 - cuv[..., 1]       # image coordinates
    mat = np.array([t.material_index for t in m.loop_triangles])
    names = [g.name for g in me.vertex_groups]
    W = np.zeros((n, len(names)))
    for v in m.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    return co, tri, cuv, mat, names, W


def region_codes(names, W):
    dom = [names[i] for i in W.argmax(1)]
    code = np.zeros(len(dom))
    for i, d in enumerate(dom):
        d = d.replace("mixamorig:", "")
        if any(k in d for k in HANDS): code[i] = 4
        elif any(k in d for k in FEET): code[i] = 3
        elif any(d.startswith(k) or d.endswith(k) for k in LEGS) and "Spine" not in d: code[i] = 2
        elif any(k in d for k in TOP): code[i] = 1
    return code


def free_rect(cov, w, h):
    """Top-left (x, y) of an empty w x h block in a coverage image, or None."""
    H, W = cov.shape
    ii = np.cumsum(np.cumsum(cov.astype(np.int32), 0), 1)
    ii = np.pad(ii, ((1, 0), (1, 0)))
    for y in range(0, H - h, 8):
        for x in range(0, W - w, 8):
            s = ii[y + h, x + w] - ii[y, x + w] - ii[y + h, x] + ii[y, x]
            if s == 0:
                return x, y
    return None


def main(pid):
    data = json.load(open(os.path.join(CAST_TOOLS, pid + ".json")))
    rb = data["rocketbox"]
    src = os.path.join(RB, rb["person"])
    name = os.path.basename(rb["person"])
    work = os.path.join(SCR, pid)
    os.makedirs(work, exist_ok=True)
    conv = os.path.join(work, "conv.glb")
    env = dict(os.environ, HEAVY=str(rb.get("heavy", 0)))
    r = subprocess.run([PY, os.path.join(HERE, "rb2glb.py"), src, conv], env=env, capture_output=True, text=True)
    stats = [l for l in r.stdout.splitlines() if l.startswith("STATS")]
    if r.returncode or not stats:
        print(r.stdout[-3000:], r.stderr[-3000:]); raise SystemExit("rb_cast: conversion failed")
    hips = float(stats[0].split("hips_z=")[1].split()[0])
    print(stats[0])
    bpy.ops.wm.open_mainfile(filepath=conv.replace(".glb", ".blend"))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    me = next(o for o in bpy.data.objects if o.type == "MESH")
    mats = {m.name.split("_")[-1]: i for i, m in enumerate(me.data.materials)}     # body / head / opacity
    texdir = os.path.join(work, name + "_tex")

    def tex_of(key):
        m = me.data.materials[mats[key]]
        for nd in m.node_tree.nodes:
            if nd.type == "TEX_IMAGE" and nd.image and "normal" not in nd.image.name:
                return nd
        return None

    # ---- bones: the cast's names for the eyes and jaw
    for old, new in BONE_RENAME.items():
        b = arm.data.bones.get(old)
        if b:
            vg = me.vertex_groups.get(old)
            b.name = new
            if vg and vg.name != new:
                vg.name = new
    bpy.context.view_layer.update()
    J = {b.name: b2g(np.array(arm.matrix_world @ b.head_local)) for b in arm.data.bones}

    # ---- resting-face edits (lids a little more open, a fuller face for heavier builds)
    kb = me.data.shape_keys.key_blocks
    n = len(me.data.vertices)
    def kco(k):
        a = np.empty(n * 3); k.data.foreach_get("co", a); return a.reshape(-1, 3)
    basis = kco(kb[0])
    deltas = {k.name: kco(k) - basis for k in list(kb)[1:]}
    rest_edit = np.zeros_like(basis)
    for k, w in data.get("resting_face", {}).items():
        if k in deltas:
            rest_edit += float(w) * deltas[k]
    # face fill (heavier people): jaw, cheeks and neck pushed out along normals, fading toward the eyes
    ff = float(data.get("face_fill_m", 0.0))
    if ff > 0:
        me.data.update()
        nr = np.empty(n * 3); me.data.vertices.foreach_get("normal", nr); nr = nr.reshape(-1, 3)
        hb = arm.data.bones["mixamorig:Head"].head_local; nkb = arm.data.bones["mixamorig:Neck"].head_local
        eyez = (arm.data.bones["mixamorig:LeftEye"].head_local.z if "mixamorig:LeftEye" in arm.data.bones else hb.z + 0.08)
        z = basis[:, 2]
        hm_ = np.zeros(n, bool)
        for p in me.data.polygons:
            if p.material_index == mats["head"]:
                hm_[list(p.vertices)] = True
        w = np.clip((eyez - 0.015 - z) / 0.06, 0, 1) * np.clip((z - (nkb.z - 0.06)) / 0.05, 0, 1)
        front = np.clip(-nr[:, 1] * 0.5 + 0.6, 0.3, 1.0)
        rest_edit = rest_edit + nr * (ff * w * front * hm_)[:, None]
    basis2 = basis + rest_edit

    # ---- clothes repaint + tone (body texture), eyes + tone (head texture)
    co, tri, cuv, mat, names, W = mesh_arrays(me)
    co = basis2.copy()
    code = region_codes(names, W)
    P = b2g(co)
    has_op = "opacity" in mats
    nb = tex_of("body"); nh = tex_of("head"); no = tex_of("opacity") if has_op else None
    body_png = bpy.path.abspath(nb.image.filepath); head_png = bpy.path.abspath(nh.image.filepath)
    op_png = bpy.path.abspath(no.image.filepath) if has_op else None
    body = rb_paint.load(body_png)
    if data.get("body_px") and body.shape[0] < int(data["body_px"]):     # a lettered uniform: room for the letters
        from PIL import Image as _I
        n_ = int(data["body_px"])
        body = np.asarray(_I.fromarray((body * 255 + 0.5).astype(np.uint8)).resize((n_, n_), _I.LANCZOS), np.float32) / 255.0
    BH = body.shape[0]
    bm_ = mat == mats["body"]
    A = np.concatenate([P[tri[bm_]], code[tri[bm_]][..., None]], 2)
    img, cov = raster.raster(cuv[bm_], A, BH)
    region = np.where(cov, np.rint(img[..., 3]).astype(int), 0)
    # texels the raster missed (slivers, UV padding) take their nearest covered neighbour's region
    for _ in range(24):
        z = region == 0
        if not z.any():
            break
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            nbr = np.roll(np.roll(region, dy, 0), dx, 1)
            region = np.where((region == 0) & (nbr > 0), nbr, region)
    # "texture_fix": blocks of the body texture painted over (UV 0..1, image coordinates), e.g. the brown
    # inside-collar texels that show as a patch on Male_Adult_01's placket
    for tf in data.get("texture_fix", []):
        x0, y0, x1, y1 = [int(round(v * BH)) for v in tf["rect"]]
        body[y0:y1, x0:x1] = rb_paint.hexrgb(tf["to"])
    # "flatten": a printed graphic on the stock garment blurred away before the repaint (rect in UV 0..1, image coords)
    for fl in data.get("flatten", []):
        x0, y0, x1, y1 = [int(round(v * BH)) for v in fl["rect"]]
        body[y0:y1, x0:x1] = rb_paint.blur_block(body[y0:y1, x0:x1], float(fl.get("radius", 0.02)) * BH)
    body2, skin_b = rb_paint.repaint_body(body, region, data.get("repaint", {}))
    # "lettering": the store's name in our own plain lettering on the repainted garment (never a real logo)
    for lt in data.get("lettering", []):
        x0, y0, x1, y1 = [int(round(v * BH)) for v in lt["rect"]]
        body2[y0:y1, x0:x1] = rb_paint.letter_block(body2[y0:y1, x0:x1], lt)
    # bare skin painted over as clothing (leggings / trousers on bare legs): "skin_paint"
    rcode = {"top": 1, "legs": 2, "feet": 3, "hands": 4}
    for sp in data.get("skin_paint", []):
        m_ = skin_b & np.isin(region, [rcode[r] for r in sp["regions"]])
        body2 = rb_paint.recolour(body2, m_, rb_paint.hexrgb(sp["to"]), float(sp.get("detail", 0.4)))
        skin_b = skin_b & ~m_
    head = rb_paint.load(head_png); HH = head.shape[0]
    hm = mat == mats["head"]
    eyeg = np.zeros(n)
    for bn in ("eye.L", "eye.R"):
        if bn in names: eyeg += W[:, names.index(bn)]
    A = np.concatenate([P[tri[hm]], eyeg[tri[hm]][..., None]], 2)
    himg, hcov = raster.raster(cuv[hm], A, HH)
    eye_mask = hcov & (himg[..., 3] > 0.5)
    head2, iris = rb_paint.eyes(head, eye_mask, data.get("eyes", {}))
    skin_h = hcov & ~eye_mask & rb_paint.classify(head, None) & (himg[..., 1] < J["mixamorig:Head"][1] + 0.12)
    ts = data.get("tone", {})
    eyes_pos = (J["eye.L"], J["eye.R"])
    hs = data.get("hair", {})
    if hs.get("color") or hs.get("brows"):
        # painted hair / brows on the head texture recoloured (Auntie Anne's red), from their own light
        ey = 0.5 * (eyes_pos[0][1] + eyes_pos[1][1])
        cheek = hcov & ~eye_mask & (np.abs(himg[..., 1] - (ey - 0.04)) < 0.015) & (np.abs(np.abs(himg[..., 0]) - 0.04) < 0.012)
        ref = np.median(head[cheek], 0) if cheek.any() else np.array([0.8, 0.6, 0.5])
        hm2, bm2 = rb_paint.hair_masks(head2, hcov & ~eye_mask, himg[..., :3], eyes_pos, ref)
        if hs.get("color"):
            head2 = rb_paint.recolour_soft(head2, hm2, rb_paint.hexrgb(hs["color"]))
        if hs.get("brows"):
            head2 = rb_paint.recolour_soft(head2, bm2, rb_paint.hexrgb(hs["brows"]))
        skin_h = skin_h & (hm2 < 0.3) & (bm2 < 0.3)
    head2 = rb_paint.tone(head2, skin_h, ts, himg[..., :3], eyes_pos)
    if float(ts.get("freckles", 0)) > 0:
        head2 = rb_paint.freckles(head2, skin_h, himg[..., :3], eyes_pos, float(ts["freckles"]))
    body2 = rb_paint.tone(body2, skin_b & (region == 4) | (skin_b & (region == 1)), ts)

    # ---- generated pieces (tie, badge) on the shirt, textured in a free block of the hair/lash atlas
    extra = []
    kill_hair = []
    scan_cap = None
    # the pieces' atlas: the hair/lash texture, or (no hair material) the body texture
    akey = "opacity" if has_op else "body"
    if has_op:
        op = rb_paint.load(op_png, "RGBA")
    else:
        op = np.concatenate([body2, np.ones(body2.shape[:2] + (1,))], -1)
    OH = op.shape[0]
    om = mat == mats[akey]
    _, ocov = raster.raster(cuv[om], np.zeros((om.sum(), 3, 1)), OH, pad_px=3)
    gens = [g for g in data.get("garments", []) if g["type"] in ("tie", "nametag", "cap", "visor")]
    if gens:
        import clothes
        top_t = tri[bm_][(code[tri[bm_]] <= 2).all(1)]     # shirt + trousers: the front surface the pieces lie on
        top = {"pos": P, "tri": top_t, "W": W}
        class Ctx:
            pass
        ctx = Ctx(); ctx.J = {k.replace(":", "_"): v for k, v in J.items()}
        for g in gens:
            if g["type"] in ("cap", "visor"):
                # over the head AND its hair cards (big hair: the visor sits on the hair)
                ey = 0.5 * (J["eye.L"] + J["eye.R"])
                cH = np.array([0.0, ey[1] + 0.02, ey[2] - 0.085])
                # on the head (hair cards only when "over_hair": a visor on big hair sits on the head and
                # the hair puffs over it)
                sel_m = (mat == mats["head"]) | (((mat == mats["opacity"]) if has_op else False) & bool(g.get("over_hair", False)))
                hv = np.unique(tri[sel_m].ravel())
                hp = P[hv]; hp = hp[hp[:, 1] > ey[1] - 0.03]
                if g.get("style") == "scan":
                    # a modelled ball cap (caps/README.md), worn as a real one sits: band level with the forehead,
                    # sized to this head's width and length, hair under the crown gone
                    cd = np.load(os.path.join(HERE, "caps", "scan_cap.npz"))
                    Vc = cd["V"].astype(float); part = cd["part"]
                    gap = float(g.get("gap", 0.004)) + (float(g.get("hair_gap", 0.003)) if has_op else 0.0)
                    Ri = 0.085; tl = np.radians(float(g.get("tilt", 4.0)))
                    rim_y = ey[1] + float(g.get("front", 0.027))
                    sz = 1.0
                    for _ in range(3):
                        y0 = rim_y - Ri * sz * np.sin(tl)
                        sl = hp[(hp[:, 1] > y0) & (hp[:, 1] < y0 + 0.06)]
                        hw = np.abs(sl[:, 0]).max(); zf, zb = sl[:, 2].max(), sl[:, 2].min()
                        # hair modelled into the head must not size the cap: a skull is about 2.5 eye spacings wide,
                        # and its front is the forehead on the centre line
                        ipd = float(np.linalg.norm(J["eye.L"] - J["eye.R"]))
                        hw = min(hw, float(g.get("skull", 1.27)) * ipd)
                        mid = sl[(np.abs(sl[:, 0]) < 0.025) & (sl[:, 2] > ey[2] - 0.04)]
                        zf = min(zf, float(np.percentile(mid[:, 2], 60)) + 0.004) if len(mid) else zf
                        zb = max(zb, zf - 2.0 * hw * 1.25)
                        sx = (hw + gap) / Ri * float(g.get("snug", 0.965))
                        # a skull is 1.05 to 1.18 times as long as wide; a bun or ponytail must not stretch the cap
                        sz = float(np.clip((0.5 * (zf - zb) + gap) / Ri, sx * 1.05, sx * float(g.get("max_long", 1.16))))
                        zc = zf + gap - Ri * sz                     # held at the forehead
                    sy = float(np.clip((min(hp[:, 1].max(), ey[1] + float(g.get("skull_top", 1.95)) * ipd) - y0 + 0.008) / 0.113, 0.85, float(g.get("max_tall", 0.98))))
                    sx *= float(g.get("wide", 1.0)); sz *= float(g.get("long", 1.0)); sy *= float(g.get("tall", 1.0))
                    X = Vc[:, 0] * sx; Y = Vc[:, 1] * sy; Z = Vc[:, 2] * sz
                    bill = part == 1                    # the bill keeps its own length and rides the crown's front
                    Z[bill] = Vc[bill, 2] + (sz - 1.0) * np.sqrt(np.maximum(0.088 ** 2 - Vc[bill, 0] ** 2, 0.0))
                    Vl = np.stack([X, Y, Z], -1)
                    # the bill dips toward the eyes, hinged where it meets the crown
                    bd = np.radians(float(g.get("bill_down", 10.0))); zh = 0.080 * sz
                    by_, bz_ = Vl[bill, 1].copy(), Vl[bill, 2] - zh
                    wgt = np.clip(bz_ / 0.02, 0.0, 1.0)            # eased in over the first 2 cm so the seam stays shut
                    Vl[bill, 1] = by_ - np.sin(bd) * bz_ * wgt
                    Vl[bill, 2] = zh + bz_ * (1 - wgt * (1 - np.cos(bd)))
                    O = np.array([0.0, y0, zc])
                    def to_head(v):
                        return np.stack([v[:, 0], v[:, 1] * np.cos(tl) + v[:, 2] * np.sin(tl),
                                         v[:, 2] * np.cos(tl) - v[:, 1] * np.sin(tl)], -1) + O
                    def to_cap(w):
                        w = w - O
                        return np.stack([w[..., 0], w[..., 1] * np.cos(tl) - w[..., 2] * np.sin(tl),
                                         w[..., 2] * np.cos(tl) + w[..., 1] * np.sin(tl)], -1)
                    vis = bool(g.get("visor", False))       # a visor: the same cap with its crown cut away above the band
                    # a bun or other hair modelled into the head is pressed flat under the cloth, as a cap does
                    hvi = np.unique(tri[mat == mats["head"]].ravel()) if not vis else np.zeros(0, int)
                    pl = to_cap(P[hvi])
                    ea, eb, eh = 0.088 * sx - 0.006, 0.088 * sz - 0.006, 0.113 * sy - 0.004
                    rho = np.sqrt((pl[:, 0] / ea) ** 2 + (pl[:, 2] / eb) ** 2)
                    ell = np.sqrt(rho ** 2 + (np.maximum(pl[:, 1], 0.0) / eh) ** 2)
                    dome = (pl[:, 1] > 0.012) & (ell > 1.0)
                    low = (pl[:, 1] > -0.03) & (pl[:, 1] <= 0.012) & (pl[:, 2] < -0.02) & (rho > 1.0)
                    pn = pl.copy()
                    pn[dome] = pl[dome] / ell[dome, None]
                    pn[low, 0] = pl[low, 0] / rho[low]; pn[low, 2] = pl[low, 2] / rho[low]
                    mv = dome | low
                    dlt = np.zeros_like(pl); dlt[mv] = to_head(pn[mv]) - P[hvi][mv]
                    print("rb_cast: %d head verts pressed under the cap" % int(mv.sum()))
                    P[hvi] += dlt; rest_edit[hvi] += g2b(dlt); basis2[hvi] += g2b(dlt)
                    hp = P[hv]; hp = hp[hp[:, 1] > ey[1] - 0.03]
                    # what still pokes through the cloth is pushed clear (a few mm at most)
                    cr = np.isin(part, (0, 4))            # the lining stays inside the cloth
                    hl_ = to_cap(hp); hl_ = hl_[hl_[:, 1] > -0.01]
                    c0 = np.array([0.0, 0.02, 0.0])
                    hr_ = np.linalg.norm(hl_ - c0, axis=1); hu = (hl_ - c0) / hr_[:, None]
                    cv = Vl[cr] - c0; rc = np.linalg.norm(cv, axis=1); dc = cv / rc[:, None]
                    k_ = np.argsort(-(dc @ hu.T), axis=1)[:, :8]
                    need = np.take_along_axis(np.broadcast_to(hr_, (len(dc), len(hr_))), k_, 1).max(1) + 0.0025
                    near = np.take_along_axis(dc @ hu.T, k_[:, :1], 1)[:, 0] > np.cos(np.radians(10))
                    push = np.where(near, np.maximum(need - rc, 0.0), 0.0)
                    push = np.where(push > 0.006, 0.0, push)      # more than that is a bun, not the skull: it stays out the back
                    print("rb_cast: ipd %.1f cm" % (100 * ipd))
                    print("rb_cast: scan cap sx %.3f sy %.3f sz %.3f, head %.1f x %.1f cm, pushed %d verts (max %.1f mm)" % (
                        sx, sy, sz, 200 * hw, 100 * (zf - zb), int((push > 0).sum()), 1000 * push.max()))
                    pv_ = Vl[cr][push > 0.002]
                    if len(pv_):
                        print("rb_cast: pushed>2mm: n %d, y %.3f..%.3f, z %.3f..%.3f, |x| mean %.3f; head slice top %.3f y0 %.3f eye %.3f" % (len(pv_), pv_[:, 1].min(), pv_[:, 1].max(), pv_[:, 2].min(), pv_[:, 2].max(), np.abs(pv_[:, 0]).mean(), hp[:, 1].max(), y0, ey[1]))
                    Vl[cr] = c0 + dc * (rc + push)[:, None]
                    def beyond(pl):          # outside the crown's oval between the band and the dome (covers the strap opening too)
                        rho = np.sqrt((pl[:, 0] / (0.088 * sx)) ** 2 + (pl[:, 2] / (0.088 * sz)) ** 2)
                        return (pl[:, 1] > np.where(pl[:, 2] < -0.02, -0.03, 0.012)) & (pl[:, 1] < 0.075 * sy) & (rho > 1.0 + float(g.get("bun_gap", 0.03)))
                    if has_op and not g.get("over_hair", False) and not vis:
                        opt = np.nonzero(mat == mats["opacity"])[0]
                        hc = to_cap(P[tri[opt]])                                   # (n,3,3) in the cap's frame
                        ro = Vl[part == 0] - c0; rr = np.linalg.norm(ro, axis=1); rd = ro / rr[:, None]
                        hv_ = hc.reshape(-1, 3) - c0; hrr = np.linalg.norm(hv_, axis=1)
                        cs_ = (hv_ / hrr[:, None]) @ rd.T
                        inside = ((hc.reshape(-1, 3)[:, 1] > float(g.get("hair_cut", 0.0))) & (hrr < rr[cs_.argmax(1)] + 0.006)).reshape(-1, 3)
                        outs = ((hc.reshape(-1, 3)[:, 1] > 0.012) & (hrr > rr[cs_.argmax(1)] + 0.001) & (cs_.max(1) > np.cos(np.radians(8)))).reshape(-1, 3)
                        inside = inside | ((hc.reshape(-1, 3)[:, 1] > 0.005) & (cs_.max(1) > np.cos(np.radians(8)))).reshape(-1, 3)
                        outs = outs | beyond(hc.reshape(-1, 3)).reshape(-1, 3)
                        inside = inside | outs                                      # loose strands of a bun above the cloth go too
                        kh2 = {int(me.data.loop_triangles[int(i)].polygon_index) for i in opt[(inside.sum(1) >= int(g.get("hair_corners", 2))) | outs.any(1)]}
                        print("rb_cast: %d hair polygons under the cap removed" % len(kh2))
                        kill_hair = sorted(set(kill_hair) | kh2)
                    Tc = cd["T"]; UVc = cd["UV"].copy()
                    if vis:
                        bh_ = float(g.get("band", 0.036))
                        keepv = (part == 1) | (part == 3) | (np.isin(part, (0, 2)) & (cd["V"][:, 1] < bh_))
                        kt = keepv[Tc].all(1)
                        Tc = Tc[kt]; UVc = UVc[kt]
                    scan_cap = {"pos": to_head(Vl), "tri": Tc, "cuv": UVc, "part": part, "spec": g,
                                "local": Vl}
                    continue
                ball = g.get("style") == "ball"          # a real ball cap (panels, button, curved bill)
                rbcap = g.get("style") == "rocketbox"    # Rocketbox's own artist-made ball cap, fitted to this head
                if rbcap:
                    cd = np.load(os.path.join(HERE, "caps", "ball_cap.npz"))
                    hp0 = hp - cH; r0 = np.linalg.norm(hp0, axis=1); u0 = hp0 / r0[:, None]
                    def head_r(dirs, n=6):
                        k = np.argsort(-(dirs @ u0.T), axis=1)[:, :n]
                        return np.take_along_axis(np.broadcast_to(r0, (len(dirs), len(r0))), k, 1).mean(1)
                    fit = []
                    for a_ in np.radians(np.arange(-90, 91, 15)):
                        for e_ in (0.15, 0.35, 0.55):
                            fit.append([np.sin(a_) * np.cos(e_), np.sin(e_), np.cos(a_) * np.cos(e_)])
                    Rt = float(head_r(np.array(fit)).mean())
                    sc = float(g.get("scale", np.clip(Rt / float(cd["R"]), 0.90, 1.12)))
                    Vc = cd["V"] * sc + np.array([0.0, float(g.get("dy", 0.0)), float(g.get("dz", 0.0))])
                    rc = np.linalg.norm(Vc, axis=1); dc = Vc / rc[:, None]
                    k_ = np.argsort(-(dc @ u0.T), axis=1)[:, :10]
                    need = np.take_along_axis(np.broadcast_to(r0, (len(dc), len(r0))), k_, 1).max(1) + float(g.get("gap", 0.006))
                    crown_v = rc < 1.3 * Rt
                    Vc = dc * np.where(crown_v, np.maximum(rc, need), rc)[:, None]      # nothing of the head pokes through
                    rc = np.linalg.norm(Vc, axis=1)
                    if has_op and not g.get("over_hair", False):
                        # hair cards under the cap go (two or more corners inside the crown)
                        opt = np.nonzero(mat == mats["opacity"])[0]
                        hvv = P[tri[opt]] - cH                                           # (n,3,3)
                        hr = np.linalg.norm(hvv, axis=2); hd = hvv / hr[..., None]
                        cs_ = hd.reshape(-1, 3) @ dc[crown_v].T
                        j_ = cs_.argmax(1); best = cs_.max(1)
                        inside = ((best > np.cos(np.radians(12))) & (hr.reshape(-1) < rc[crown_v][j_] + 0.004)).reshape(-1, 3)
                        front_ = hd[..., 2].mean(1) > 0.25                       # over the forehead one corner is enough
                        kill_hair = sorted({int(me.data.loop_triangles[int(i)].polygon_index) for i in opt[(inside.sum(1) >= 2) | (front_ & (inside.sum(1) >= 1))]})
                        print("rb_cast: %d hair polygons under the cap removed" % len(kill_hair))
                    V_ = Vc + cH; T_ = cd["T"]
                    cuv3 = cd["UV"]                                         # per triangle corner, in the cap's texture
                    lo = cuv3.reshape(-1, 2).min(0) - 0.004; hi = cuv3.reshape(-1, 2).max(0) + 0.004
                    U_ = None
                    print("rb_cast: rocketbox cap scale %.3f (head %.4f / %.4f)" % (sc, Rt, float(cd["R"])))
                elif ball:
                    V_, T_, U_ = clothes.ball_cap_core(cH, hp, gap=float(g.get("gap", 0.010)),
                                                       front_el=float(g.get("front_el", 0.30)),
                                                       back_el=float(g.get("back_el", -0.06)), lift=float(g.get("lift", 0.013)))
                else:
                    V_, T_, U_ = clothes.headwear_core(cH, hp, g["type"], gap=float(g.get("gap", 0.008)),
                                                       front_el=g.get("front_el"))
                if g.get("text") and not ball and not rbcap:          # the front panel takes most of the block, so the name is readable
                    cr = U_[:, 1] < 0.5
                    U_ = U_.copy()
                    U_[cr, 0] = np.interp(U_[cr, 0], [0.0, 0.3625, 0.6375, 1.0], [0.0, 0.10, 0.90, 1.0])
                    U_[cr, 1] = np.interp(U_[cr, 1], [0.05, 0.25, 0.48], [0.05, 0.40, 0.48])
                Wt = np.zeros((len(V_), len(names))); Wt[:, names.index("mixamorig:Head")] = 1
                pr = {"pos": V_, "tri": T_, "cuv": ((cuv3 - lo) / (hi - lo)) if rbcap else U_[T_], "W": Wt}
                for bw in [b for b in (512, 384, 256, 192, 128, 64, 32, 16) if b <= int(g.get("block", 128))]:   # a flat-colour cap needs only a small block
                    bh = bw // 2 if rbcap else bw                # the cap's own texture is twice as wide as high
                    xy = free_rect(ocov, bw + 8, bh + 8)
                    if xy is not None:
                        break
                if xy is None:
                    raise SystemExit("rb_cast: no free block in the %s atlas for %s" % (akey, g["type"]))
                x0, y0 = xy[0] + 4, xy[1] + 4
                print("rb_cast: %s block %dx%d in the %s atlas (%d px)" % (g["type"], bw, bh, akey, OH))
                ocov[y0 - 4:y0 + bh + 4, x0 - 4:x0 + bw + 4] = True
                luv = pr["cuv"]
                pr["cuv"] = np.stack([(x0 + luv[..., 0] * bw) / OH, (y0 + luv[..., 1] * bh) / OH], -1)
                c = rb_paint.hexrgb(g.get("color", "#202020"))
                yy, xx = np.mgrid[0:bh, 0:bw]
                block = np.ones((bh, bw, 3)) * c * (0.92 + 0.08 * np.sin(xx / bw * np.pi * 8) ** 2)[..., None]
                block[yy > bh * 0.52] *= 0.85            # the brim a little darker
                if rbcap:
                    ct = rb_paint.load(os.path.join(HERE, "caps", "ball_cap_color.png"), "RGB")
                    ct = rb_paint.cap_recolour(ct, c, g)
                    CH_, CW_ = ct.shape[:2]
                    crop = ct[int(lo[1] * CH_):int(np.ceil(hi[1] * CH_)), int(lo[0] * CW_):int(np.ceil(hi[0] * CW_))]
                    from PIL import Image as _I
                    block = np.asarray(_I.fromarray((np.clip(crop, 0, 1) * 255).astype(np.uint8)).resize((bw, bh), _I.LANCZOS), np.float32) / 255.0
                elif ball:
                    block = rb_paint.cap_block(bw, bh, g)
                elif g.get("text"):                      # the store's name on the front panel (u 0.5 = front)
                    r = g.get("text_rect", [0.14, 0.10, 0.86, 0.37])
                    tx0, ty0, tx1, ty1 = int(r[0] * bw), int(r[1] * bh), int(r[2] * bw), int(r[3] * bh)
                    block[ty0:ty1, tx0:tx1] = rb_paint.letter_block(block[ty0:ty1, tx0:tx1], {
                        "text": g["text"], "color": g.get("text_color", "#ffffff"),
                        "flip_x": g.get("flip_x", False), "flip_y": g.get("flip_y", False)})
                op[y0:y0 + bh, x0:x0 + bw, :3] = block; op[y0:y0 + bh, x0:x0 + bw, 3] = 1.0
                extra.append(pr)
                continue
            if g["type"] == "tie":
                pr = clothes.tie(ctx, top, ctx.J["mixamorig_Neck"][1] + float(g.get("top_y", -0.005)),
                                 ctx.J["mixamorig_Hips"][1] + float(g.get("end_y", 0.06)))
                bw, bh = 96, 192
            else:
                pr = clothes.name_tag(ctx, top, side=int(g.get("side", 1)))
                bw, bh = 96, 32
            xy = free_rect(ocov, bw + 8, bh + 8)
            if xy is None:
                raise SystemExit("rb_cast: no free block in the hair atlas for " + g["type"])
            x0, y0 = xy[0] + 4, xy[1] + 4
            ocov[y0 - 4:y0 + bh + 4, x0 - 4:x0 + bw + 4] = True
            # the piece's own cell UV (clothes.cell_uv put it in the clothes atlas): back to 0..1 in its cell
            cx, cy, cw, ch = clothes.CELLS["tie" if g["type"] == "tie" else "tag"]
            luv = np.stack([(pr["cuv"][..., 0] - cx) / cw, (pr["cuv"][..., 1] - cy) / ch], -1)
            pr["cuv"] = np.stack([(x0 + luv[..., 0] * bw) / OH, (y0 + luv[..., 1] * bh) / OH], -1)
            c = rb_paint.hexrgb(g.get("color", "#202020"))
            block = np.ones((bh, bw, 3)) * c
            if g["type"] == "nametag":
                yy, xx = np.mgrid[0:bh, 0:bw]
                border = (xx < bw * 0.08) | (xx > bw * 0.92) | (yy < bh * 0.16) | (yy > bh * 0.84)
                block[border] = rb_paint.hexrgb(g.get("border", "#a0a0a0"))
            else:
                yy, xx = np.mgrid[0:bh, 0:bw]
                block *= (0.9 + 0.1 * np.sin(xx / bw * np.pi))[..., None]       # a soft crown
                if g.get("pattern") == "stripe":
                    s = np.sin((xx + yy) / 7.0) > 0.8
                    block[s] = rb_paint.hexrgb(g.get("stripe", "#7a2830"))
            op[y0:y0 + bh, x0:x0 + bw, :3] = block; op[y0:y0 + bh, x0:x0 + bw, 3] = 1.0
            extra.append(pr)

    # tone and repaint written; textures swapped into the materials
    outp = os.path.join(work, "paint"); os.makedirs(outp, exist_ok=True)
    if not has_op:
        body2 = op[..., :3]
    writes = [(body2, "body", "RGB", nb), (head2, "head", "RGB", nh)]
    if has_op:
        writes.append((op, "opacity", "RGBA", no))
    crowd = bool(data.get("crowd", False))
    if crowd:
        # a shopper: seen in numbers, so half-size textures (head 1024, body 1024 kept, hair 512) and no normal maps
        def half(a):
            h, w = a.shape[0] // 2 * 2, a.shape[1] // 2 * 2
            return a[:h, :w].reshape(h // 2, 2, w // 2, 2, -1).mean((1, 3))
        keep_op = any(g_.get("style") == "rocketbox" for g_ in data.get("garments", []))     # the cap's cloth lives in the hair atlas
        writes = [((half(a) if k in ("head", "opacity") and a.shape[0] > 512 and not (k == "opacity" and keep_op) else a), k, m_, n_) for a, k, m_, n_ in writes]
        for m_ in me.data.materials:
            nt = m_.node_tree
            for nd in [x for x in nt.nodes if x.type == "NORMAL_MAP"]:
                for l in list(nd.outputs[0].links):
                    nt.links.remove(l)
    for arr, key, mode, img_node in writes:
        p = os.path.join(outp, "%s_%s.png" % (pid, key))
        rb_paint.save(arr, p, mode)
        img_node.image = bpy.data.images.load(p, check_existing=False)
        img_node.image.name = "%s_%s" % (pid, key)

    # ---- shape keys: the resting edit into every key, the named morphs, drop the raw ARKit keys
    for k in kb:
        k.data.foreach_set("co", (kco(k) + rest_edit).reshape(-1))
    rf = data.get("resting_face", {})
    for nm, mix in NAMED:
        k = me.shape_key_add(name=nm, from_mix=False)
        mix = dict(mix)
        if nm in ("blink_L", "blink_R"):
            # a blink closes all the way even with the resting lids opened a little (resting_face EyeWide*)
            side = "Left" if nm.endswith("L") else "Right"
            mix["EyeWide" + side] = mix.get("EyeWide" + side, 0.0) - float(rf.get("EyeWide" + side, 0.0))
        d = sum(float(w) * deltas[s] for s, w in mix.items() if s in deltas)
        k.data.foreach_set("co", (basis2 + d).reshape(-1))
    keep = {"blink_L", "blink_R"} if crowd else {nm for nm, _ in NAMED}
    for k in list(me.data.shape_keys.key_blocks)[1:]:
        if k.name not in keep and not (k.name.startswith(KEEP_PREFIX) and not crowd):
            me.shape_key_remove(k)
    me.data.vertices.foreach_set("co", basis2.reshape(-1))
    me.data.update()

    # ---- generated pieces into the body: one mesh, opacity material, skinned like the shirt under them
    if kill_hair:
        bmk = bmesh.new(); bmk.from_mesh(me.data); bmk.faces.ensure_lookup_table()
        bmesh.ops.delete(bmk, geom=[bmk.faces[i] for i in kill_hair], context="FACES")
        bmk.to_mesh(me.data); bmk.free(); me.data.update()
    if extra:
        ob = add_pieces(extra, me, arm, names, mats[akey])
    # ---- split: face (head + hair/lash surfaces, with morphs) and body (no morphs)
    bpy.ops.object.select_all(action="DESELECT")
    me.select_set(True); bpy.context.view_layer.objects.active = me
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    for p in me.data.polygons:
        p.select = p.material_index in (mats["head"], mats.get("opacity", -1))
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.separate(type="SELECTED")
    bpy.ops.object.mode_set(mode="OBJECT")
    face = next(o for o in bpy.context.selected_objects if o != me)
    bodyo = me
    if bodyo.data.shape_keys:
        bodyo.shape_key_clear()
    if extra:
        # into the mesh that already draws their material, so they add no draw call
        dest = face if has_op else bodyo
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True); dest.select_set(True); bpy.context.view_layer.objects.active = dest
        bpy.ops.object.join()
    if scan_cap:
        capo = add_scan_cap(scan_cap, face, arm, names, pid, os.path.join(work, "paint"))
        bpy.ops.object.select_all(action="DESELECT")
        capo.select_set(True); face.select_set(True); bpy.context.view_layer.objects.active = face
        bpy.ops.object.join()
    bodyo.name = pid + "_lod0"; bodyo.data.name = pid + "_lod0"
    face.name = pid + "_lod0_face"; face.data.name = pid + "_lod0_face"
    # ---- LOD1: both joined, no morphs, decimated
    lod1 = None if crowd else make_lod1(pid, bodyo, face, int(data.get("lod1_tris", 5600)) + (2600 if scan_cap else 0))
    # ---- export
    os.makedirs(OUT, exist_ok=True)
    glb = os.path.join(OUT, pid + ".glb")
    # Godot extracts a .glb's embedded textures beside it once and never refreshes them: drop the old ones
    import glob as _g
    for f in _g.glob(os.path.join(OUT, pid + "_*.png")) + _g.glob(os.path.join(OUT, pid + "_*.png.import")):
        os.remove(f)
    bpy.ops.object.select_all(action="DESELECT")
    for o in (arm, bodyo, face) + (() if crowd else (lod1,)):
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", use_selection=True, export_animations=False,
                              export_morph=True, export_morph_normal=False, export_skins=True, export_apply=False,
                              export_yup=True, export_image_format="AUTO")
    if has_op:
        patch_alpha(glb, "opacity", float(data.get("alpha_cut", 0.35)))
    tris = {}
    lods = (bodyo, face) if crowd else (bodyo, face, lod1)
    for o in lods:
        o.data.calc_loop_triangles(); tris[o.name] = len(o.data.loop_triangles)
    surf = {o.name: len({t.material_index for t in o.data.loop_triangles}) for o in lods}
    zs = [(o.matrix_world @ v.co).z for o in (bodyo, face) for v in o.data.vertices]
    morphs = [k.name for k in face.data.shape_keys.key_blocks[1:]]
    meta = {"id": pid, "source": "rocketbox", "rocketbox": rb["person"], "hips": hips,
            "height_m": float(max(zs) - min(zs)), "morphs": morphs, "jaw_open_deg": 0.0,
            "eyes": {"L": [float(x) for x in J["eye.L"]], "R": [float(x) for x in J["eye.R"]]},
            "lod_switch_m": float(data.get("lod_switch_m", 9.0)),
            "lod0": {"tris": tris[bodyo.name] + tris[face.name], "surfaces": surf[bodyo.name] + surf[face.name],
                     "parts": {bodyo.name: tris[bodyo.name], face.name: tris[face.name]}},
            "lod1": None if crowd else {"tris": tris[lod1.name], "surfaces": surf[lod1.name]}, "crowd": crowd,
            "glb_bytes": os.path.getsize(glb), "iris": iris,
            "store": data.get("store"), "period": data.get("period"), "status": data.get("status", "proposal"),
            "built": __import__("time").strftime("%Y-%m-%d"), "source_file": "tools/blender/cast/%s.json" % pid}
    json.dump(meta, open(os.path.join(OUT, pid + ".json"), "w"), indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(work, pid + ".blend"))
    print("CAST %s lod0: %d tris (%s), %d surfaces; lod1: %d tris; %d morphs; %.1f MB glb" % (
        pid, meta["lod0"]["tris"], meta["lod0"]["parts"], meta["lod0"]["surfaces"], 0 if crowd else meta["lod1"]["tris"],
        len(morphs), meta["glb_bytes"] / 1e6))


def patch_alpha(glb, key, cut):
    """Blender 5's exporter writes the hair/lash material as alpha BLEND (Godot: blended with a depth
    pre-pass, cards sorted badly and the hair reads dark); make it alpha MASK at `cut` (Godot: scissor)."""
    import struct
    b = open(glb, "rb").read()
    jl = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + jl])
    rest = b[20 + jl:]
    for m in j.get("materials", []):
        if m.get("name", "").endswith(key):
            m["alphaMode"] = "MASK"; m["alphaCutoff"] = cut; m["doubleSided"] = True
    js = json.dumps(j, separators=(",", ":")).encode()
    js += b" " * ((4 - len(js) % 4) % 4)
    out = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + len(rest)) + struct.pack("<II", len(js), 0x4E4F534A) + js + rest
    open(glb, "wb").write(out)


def add_pieces(extra, me, arm, names, mat_index):
    V, T, U, Wl = [], [], [], []
    off = 0
    for pr in extra:
        V.append(g2b(pr["pos"])); T.append(pr["tri"] + off)
        U.append(pr["cuv"]); Wl.append(pr["W"]); off += len(pr["pos"])
    V = np.concatenate(V); T = np.concatenate(T); U = np.concatenate(U); Wm = np.concatenate(Wl)
    m = bpy.data.meshes.new("pieces")
    m.from_pydata(V.tolist(), [], T.tolist())
    uv = m.uv_layers.new(name=me.data.uv_layers.active.name)
    u = U.reshape(-1, 2).copy(); u[:, 1] = 1 - u[:, 1]
    uv.data.foreach_set("uv", u.reshape(-1))
    for p in m.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new("pieces", m)
    bpy.context.scene.collection.objects.link(ob)
    for mt in me.data.materials:
        m.materials.append(mt)
    for p in m.polygons:
        p.material_index = mat_index
    ob.parent = arm
    mod = ob.modifiers.new("Armature", "ARMATURE"); mod.object = arm
    for j, nme in enumerate(names):
        col = Wm[:, j]
        idx = np.nonzero(col > 1e-3)[0]
        if len(idx) == 0:
            continue
        vg = ob.vertex_groups.new(name=nme)
        for i in idx:
            vg.add([int(i)], float(col[i]), "REPLACE")
    return ob


def add_scan_cap(sc, face, arm, names, pid, outp):
    """The modelled cap as its own surface (cloth texture + normal map), riding the head bone."""
    import rb_paint
    tex, cuv = rb_paint.scan_cap_texture(sc, os.path.join(HERE, "caps"))
    os.makedirs(outp, exist_ok=True)
    pth = os.path.join(outp, pid + "_cap.png"); rb_paint.save(tex, pth, "RGB")
    m = bpy.data.meshes.new("cap")
    m.from_pydata(g2b(sc["pos"]).tolist(), [], sc["tri"].tolist())
    uv = m.uv_layers.new(name=face.data.uv_layers.active.name)
    u = cuv.reshape(-1, 2).copy(); u[:, 1] = 1 - u[:, 1]
    uv.data.foreach_set("uv", u.reshape(-1))
    for p in m.polygons:
        p.use_smooth = True
    mt = bpy.data.materials.new(pid + "_cap"); mt.use_nodes = True
    nt = mt.node_tree; bs = nt.nodes["Principled BSDF"]
    ti = nt.nodes.new("ShaderNodeTexImage"); ti.image = bpy.data.images.load(pth, check_existing=False); ti.image.name = pid + "_cap"
    nt.links.new(ti.outputs["Color"], bs.inputs["Base Color"])
    ni = nt.nodes.new("ShaderNodeTexImage"); ni.image = bpy.data.images.load(os.path.join(HERE, "caps", "scan_cap_normal.png"), check_existing=False)
    ni.image.colorspace_settings.name = "Non-Color"; ni.image.name = pid + "_cap_normal"
    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = float(sc["spec"].get("normal", 1.0))
    nt.links.new(ni.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
    bs.inputs["Roughness"].default_value = 0.92; bs.inputs["Metallic"].default_value = 0.0
    for m0 in face.data.materials:
        m.materials.append(m0)
    m.materials.append(mt)
    for p in m.polygons:
        p.material_index = len(m.materials) - 1
    ob = bpy.data.objects.new("cap", m)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = arm
    mod = ob.modifiers.new("Armature", "ARMATURE"); mod.object = arm
    vg = ob.vertex_groups.new(name="mixamorig:Head")
    vg.add(list(range(len(m.vertices))), 1.0, "REPLACE")
    return ob


def make_lod1(pid, bodyo, face, target):
    bpy.ops.object.select_all(action="DESELECT")
    objs = []
    for o in (bodyo, face):
        c = o.copy(); c.data = o.data.copy()
        bpy.context.scene.collection.objects.link(c)
        if c.data.shape_keys:
            c.shape_key_clear()
        objs.append(c)
    for c in objs:
        c.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    l1 = bpy.context.view_layer.objects.active
    l1.data.calc_loop_triangles()
    n = len(l1.data.loop_triangles)
    mod = l1.modifiers.new("dec", "DECIMATE")
    mod.decimate_type = "COLLAPSE"; mod.use_collapse_triangulate = True
    mod.ratio = min(1.0, target / max(n, 1))
    # the armature modifier must stay last for export; move decimate first and apply it
    while l1.modifiers[0].name != "dec":
        bpy.ops.object.modifier_move_up(modifier="dec")
    bpy.ops.object.modifier_apply(modifier="dec")
    l1.name = pid + "_lod1"; l1.data.name = pid + "_lod1"
    return l1


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    for pid in argv:
        main(pid)
