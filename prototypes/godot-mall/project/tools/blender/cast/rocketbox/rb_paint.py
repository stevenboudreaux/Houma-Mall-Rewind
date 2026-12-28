"""Repainting a converted Rocketbox person (numpy + PIL; called from rb_cast.py).

Order (Steven, Nov 8): the body as Rocketbox made it -> clothes repainted to the uniform (no logos) ->
build edits (rb_cast.py) -> only then tone tweaks on the skin. Every recolour keeps the texture's own light
and detail: target colour x (luminance / the region's reference luminance).
"""
import os
import numpy as np
from PIL import Image


def hexrgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])


def lum(c):
    return c[..., 0] * 0.3 + c[..., 1] * 0.59 + c[..., 2] * 0.11


def sat(c):
    return c.max(-1) - c.min(-1)


def load(path, mode="RGB"):
    return np.asarray(Image.open(path).convert(mode), np.float32) / 255.0


def save(a, path, mode="RGB"):
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), mode).save(path, optimize=True)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


# ---- clothes ---------------------------------------------------------------------------------------
def classify(c, region):
    """Per-texel class of a Rocketbox body texture: 'skin', 'light' (shirts), 'dark' (trousers, shoes),
    from colour, refined by the body region each texel belongs to (region: 'top', 'legs', 'feet', 'hands', '')."""
    L = lum(c); S = sat(c)
    skin = (c[..., 0] > c[..., 2] + 0.07) & (c[..., 0] > c[..., 1]) & (L > 0.22) & (S > 0.08) & (S < 0.45)
    return skin


def recolour(c, mask, target, detail=1.0, ref=None):
    L = lum(c)
    if not mask.any():
        return c
    m = float(np.percentile(L[mask], 70)) if ref is None else ref
    Lf = m + (L - m) * detail
    out = c.copy()
    out[mask] = np.clip(target[None] * (Lf[mask] / max(m, 1e-3))[:, None], 0, 1)
    return out


def repaint_map(tex, region, spec):
    """Garments by colour: every non-skin texel of the trunk, legs and feet goes to the nearest of the
    data file's source colours ("map": [{"from": hex, "to": hex or absent = keep, "detail": k}]) and is
    recoloured from its own light. Skin = the hands region only ("skin_by": "region"), or by colour too."""
    skin = (region == 4)
    if spec.get("skin_by", "colour") != "region":
        skin = skin | classify(tex, region)
    out = tex.copy()
    cloth = ~skin & (region >= 1) & (region <= 3)
    if spec.get("by_uv"):                    # the entries' rectangles decide; regions only exclude hands
        cloth = ~skin & (region != 4)
    def feat(c):
        L = lum(c)[..., None]
        return np.concatenate([c / np.maximum(L, 0.05) * float(spec.get("chroma_w", 1.0)), L], -1)
    F = feat(tex)
    ents = spec["map"]
    seeds = np.stack([feat(hexrgb(e["from"])[None, None])[0, 0] for e in ents])
    d = np.linalg.norm(F[..., None, :] - seeds[None, None], axis=-1)
    # an entry only competes in its regions ("regions": ["top", "legs", "feet"], default all)
    code = {"top": 1, "legs": 2, "feet": 3}
    for i, e in enumerate(ents):
        if e.get("regions"):
            ok = np.isin(region, [code[r] for r in e["regions"]])
            d[..., i] = np.where(ok, d[..., i], 1e9)
        if e.get("uv"):                      # and only inside its texture rectangle(s) (image coords)
            H, W = region.shape
            rects = e["uv"] if isinstance(e["uv"][0], list) else [e["uv"]]
            ok = np.zeros(region.shape, bool)
            for x0, y0, x1, y1 in rects:
                ok[int(y0 * H):int(y1 * H), int(x0 * W):int(x1 * W)] = True
            d[..., i] = np.where(ok, d[..., i], 1e9)
    near = np.where(d.min(-1) < 1e8, d.argmin(-1), -1)      # -1: no entry may touch this texel
    for i, e in enumerate(ents):
        if not e.get("to"):
            continue
        m = cloth & (near == i)
        out = recolour(out, m, hexrgb(e["to"]), float(e.get("detail", 1.0)))
    return out, skin


def repaint_body(tex, region, spec):
    if "map" in spec:
        return repaint_map(tex, region, spec)
    """tex (H,W,3) float; region (H,W) str-coded int: 0 none, 1 top, 2 legs, 3 feet, 4 hands/skin areas.
    spec: the data file's "repaint" {top: hex, legs: hex, feet: hex, legs_detail, top_detail, prints: [...]}"""
    skin = classify(tex, region) | (region == 4)
    out = tex.copy()
    # garments by colour, seeded by region: a shirt tail weighted to the hips is still the shirt.
    # Each non-skin texel of the trunk / legs goes to the nearer of the two garments' median colours.
    cloth = ~skin & ((region == 1) | (region == 2))
    def feat(c):
        L = lum(c)[..., None]
        return np.concatenate([c / np.maximum(L, 0.05) * 0.25, L], -1)
    F = feat(tex)
    seeds = {}
    for code in (1, 2):
        m = cloth & (region == code)
        if m.any():
            seeds[code] = np.median(F[m], 0)
    cls = region.copy()
    if len(seeds) == 2:
        d1 = np.linalg.norm(F - seeds[1], axis=-1); d2 = np.linalg.norm(F - seeds[2], axis=-1)
        cls = np.where(cloth, np.where(d1 <= d2, 1, 2), region)
    for code, key in ((1, "top"), (2, "legs"), (3, "feet")):
        if key not in spec:
            continue
        m = (cls == code) & ~skin
        out = recolour(out, m, hexrgb(spec[key]), float(spec.get(key + "_detail", 1.0)))
    return out, skin


# ---- skin tone (last) --------------------------------------------------------------------------------
def tone(tex, skin_mask, spec, pos=None, eyes=None):
    """Warm the skin a touch and add subtle variation (cheeks, nose, ears) where pos (H,W,3, Y up metres)
    is known: spec {"warm": 0..1, "gain": [r,g,b], "cheeks": 0..1, "nose": 0..1}."""
    out = tex.copy()
    g = np.array(spec.get("gain", [1.0, 1.0, 1.0]), np.float32)
    w = float(spec.get("warm", 0.0))
    warm = np.array([1 + 0.06 * w, 1 + 0.015 * w, 1 - 0.05 * w], np.float32)
    k = g * warm
    out[skin_mask] = np.clip(out[skin_mask] * k, 0, 1)
    if pos is not None and eyes is not None:
        eL, eR = eyes
        red = np.array([1.06, 0.95, 0.93], np.float32)
        x, y, z = pos[..., 0], pos[..., 1], pos[..., 2]
        f = np.zeros(x.shape, np.float32)
        for e in (eL, eR):
            f += np.exp(-(((x - e[0] * 1.15) / 0.026) ** 2 + ((y - (e[1] - 0.035)) / 0.022) ** 2)) * float(spec.get("cheeks", 0.5))
        f += np.exp(-((x / 0.012) ** 2 + ((y - (eL[1] - 0.04)) / 0.022) ** 2)) * (z > eL[2]) * float(spec.get("nose", 0.4))
        f = np.clip(f, 0, 1)[..., None] * skin_mask[..., None]
        out = out * (1 - f) + np.clip(out * red, 0, 1) * f
    return out


# ---- eyes --------------------------------------------------------------------------------------------
def eyes(tex, eye_mask, spec):
    """Make the iris read at talk distance: find the pupil in the eye island, scale the iris up
    (iris_scale), brighten / re-tone it, and paint a catchlight (upper left of the pupil)."""
    out = tex.copy()
    L = lum(tex)
    ys, xs = np.nonzero(eye_mask & (L < 0.12))
    if len(xs) < 4:
        return out, None
    cy, cx = ys.mean(), xs.mean()
    # iris radius: where the eye turns bright (sclera) going out from the pupil
    H, W = L.shape
    rad = None
    for r in range(4, 200):
        ring = [(int(cy + r * np.sin(a)), int(cx + r * np.cos(a))) for a in np.linspace(0, 2 * np.pi, 24, endpoint=False)]
        v = np.mean([L[min(max(p[0], 0), H - 1), min(max(p[1], 0), W - 1)] for p in ring])
        if v > 0.55:
            rad = r; break
    rad = rad or 30
    s = float(spec.get("iris_scale", 1.3))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.hypot(yy - cy, xx - cx)
    R2 = rad * s
    inside = (d < R2 * 1.04) & eye_mask
    # sample the original iris at d / s inside the new radius (a radial zoom)
    src_y = cy + (yy - cy) / s; src_x = cx + (xx - cx) / s
    sy = np.clip(src_y.round().astype(int), 0, H - 1); sx = np.clip(src_x.round().astype(int), 0, W - 1)
    zoom = tex[sy, sx]
    edge = smoothstep(R2 * 1.04, R2 * 0.9, d)[..., None]
    out = np.where(inside[..., None], zoom * edge + out * (1 - edge), out)
    ir = (d > rad * s * 0.38) & (d < R2) & eye_mask
    if spec.get("iris"):
        tgt = hexrgb(spec["iris"])
        Lo = lum(out)
        ref = float(np.percentile(Lo[ir], 60)) if ir.any() else 0.4
        out[ir] = np.clip(tgt[None] * (Lo[ir] / max(ref, 1e-3))[:, None], 0, 1)
    out[ir] = np.clip(out[ir] * float(spec.get("iris_gain", 1.25)), 0, 1)
    # catchlight: a soft white dot up and to the side of the pupil
    cl = float(spec.get("catchlight", 0.9))
    hx, hy = cx - rad * s * 0.35, cy - rad * s * 0.38
    spot = np.exp(-(((xx - hx) ** 2 + (yy - hy) ** 2) / (rad * s * 0.13) ** 2)) * eye_mask
    out = out * (1 - spot[..., None] * cl) + np.array([1.0, 1.0, 0.98]) * spot[..., None] * cl
    return out, (cx / W, cy / H, R2 / W)


def hash3(p):
    h = np.sin(p[..., 0] * 127.1 + p[..., 1] * 311.7 + p[..., 2] * 74.7) * 43758.5453
    return h - np.floor(h)


def freckles(tex, skin_mask, pos, eyes, k):
    """Sparse light-brown dots on the face skin (nose, cheeks) where pos (H,W,3) is known."""
    eL, eR = eyes
    q = np.floor(pos * 900.0)
    dots = (hash3(q) > 0.86).astype(np.float32) * (0.5 + 0.5 * hash3(q + 7.0))
    zone = np.exp(-((pos[..., 1] - (eL[1] - 0.03)) / 0.03) ** 2) * (np.abs(pos[..., 0]) < 0.07) * (pos[..., 2] > eL[2] - 0.03)
    f = np.clip(dots * zone * k, 0, 1)[..., None] * skin_mask[..., None]
    return tex * (1 - f) + tex * np.array([0.78, 0.6, 0.46]) * f


def hair_masks(tex, hcov, pos, eyes, skin_ref):
    """Painted hair and brows on a Rocketbox head texture: texels far in colour from the skin, on the
    scalp (above / behind the face) or in the brow band. Returns (hair, brows) float masks."""
    eL, eR = eyes
    x, y, z = pos[..., 0], pos[..., 1], pos[..., 2]
    ey = 0.5 * (eL[1] + eR[1]); ez = 0.5 * (eL[2] + eR[2])
    L = lum(tex); ch = tex / np.maximum(L, 0.03)[..., None]
    rl = lum(skin_ref[None, None])[0, 0]; rc = skin_ref / max(rl, 0.03)
    diff = np.linalg.norm(ch - rc, axis=-1) * 0.6 + np.abs(L - rl) * 1.4
    face = (np.abs(x) < 0.068) & (z > ez - 0.035) & (y < ey + 0.062) & (y > ey - 0.16)
    scalp = hcov & ~face & (y > ey - 0.03)
    hair = scalp * smoothstep(0.10, 0.25, diff)
    brow = hcov & (np.abs(x) > 0.006) & (np.abs(x) < 0.066) & (y > ey + 0.006) & (y < ey + 0.042) & (z > ez - 0.02)
    brows = brow * smoothstep(0.12, 0.3, diff) * (L < rl)
    return hair, brows


def recolour_soft(tex, w, target):
    """Blend toward the target colour (keeping light) by weight w (H,W)."""
    L = lum(tex)
    m = w > 0.3
    ref = float(np.percentile(L[m], 60)) if m.any() else 0.5
    rec = np.clip(target[None, None] * (L / max(ref, 1e-3))[..., None], 0, 1)
    return tex * (1 - w[..., None]) + rec * w[..., None]


# ---- store lettering -----------------------------------------------------------------------------------
FONT = "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"


def blur_block(a, radius):
    """A printed graphic removed: the block refilled from its own four edges (bilinear), softly blurred."""
    from PIL import ImageFilter
    h, w = a.shape[:2]
    k = max(2, int(radius / 4))
    L_ = a[:, :k].mean(1, keepdims=True); R_ = a[:, -k:].mean(1, keepdims=True)
    T_ = a[:k].mean(0, keepdims=True); B_ = a[-k:].mean(0, keepdims=True)
    x = np.linspace(0, 1, w, dtype=np.float32)[None, :, None]; y = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    f = 0.5 * (L_ * (1 - x) + R_ * x) + 0.5 * (T_ * (1 - y) + B_ * y)
    im = Image.fromarray((np.clip(f, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").filter(ImageFilter.GaussianBlur(radius / 3))
    return np.asarray(im, np.float32) / 255.0


def letter_block(a, spec):
    """Text fitted into the block a (h,w,3): spec {"text" (\n = lines), "color", "font", "flip_x", "flip_y", "alpha"}.
    The cloth's own light stays: the ink is multiplied by the block's relative luminance."""
    from PIL import ImageDraw, ImageFont
    h, w = a.shape[:2]
    S = 4
    m = Image.new("L", (w * S, h * S), 0)
    d = ImageDraw.Draw(m)
    lines = spec["text"].split("\n")
    size = h * S
    while size > 4:
        f = ImageFont.truetype(spec.get("font", FONT), size)
        bb = [d.textbbox((0, 0), ln, font=f) for ln in lines]
        tw = max(b[2] - b[0] for b in bb); lh = int(size * 1.08)
        if tw <= w * S * 0.98 and lh * len(lines) <= h * S:
            break
        size = int(size * 0.94)
    y = (h * S - lh * len(lines)) // 2
    for ln, b in zip(lines, bb):
        d.text(((w * S - (b[2] - b[0])) // 2 - b[0], y - b[1] + (lh - (b[3] - b[1])) // 2), ln, fill=255, font=f)
        y += lh
    m = m.resize((w, h), Image.LANCZOS)
    if spec.get("flip_x"):
        m = m.transpose(Image.FLIP_LEFT_RIGHT)
    if spec.get("flip_y"):
        m = m.transpose(Image.FLIP_TOP_BOTTOM)
    k = np.asarray(m, np.float32) / 255.0 * float(spec.get("alpha", 0.95))
    if spec.get("print", True):
        # screen-printed ink: the weave shows through a little and the ink has worn thin in specks
        rs = np.random.RandomState(11)
        yy, xx = np.mgrid[0:h, 0:w]
        k = k * (0.90 + 0.06 * np.sin(xx * 2.4) * np.sin(yy * 2.4)) * np.where(rs.rand(h, w) < 0.035, 0.55, 1.0)
    k = k[..., None]
    L = lum(a); ref = max(float(np.percentile(L, 70)), 1e-3)
    shade = np.clip(0.75 + 0.25 * L / ref, 0.6, 1.1)[..., None]
    return a * (1 - k) + hexrgb(spec.get("color", "#ffffff"))[None, None] * shade * k


# ---- a ball cap's texture (clothes.ball_cap_core's UV layout) -------------------------------------------------------
def cap_block(bw, bh, spec):
    """(bh, bw, 3) texture for clothes.ball_cap_core: twill cloth, six panel seams with stitching, eyelets, a
    sweatband, a stitched bill with a darker underside, and the store's name embroidered on the front panels.
    spec: color, text (\\n = lines), text_color, bill_color, under_color, flip_x, flip_y."""
    import math
    from PIL import ImageDraw, ImageFont, ImageFilter
    import clothes
    col = hexrgb(spec.get("color", "#202020"))
    rs = np.random.RandomState(7)
    yy, xx = np.mgrid[0:bh, 0:bw].astype(np.float32)
    u = (xx + 0.5) / bw; v = (yy + 0.5) / bh
    tw = 0.955 + 0.045 * np.sin((xx + yy) * 2.2) + rs.normal(0, 0.012, (bh, bw))          # twill + grain
    img = np.ones((bh, bw, 3), np.float32) * col * tw[..., None]
    crown = v < clothes.CAP_RIM_V + 0.05
    t = clothes.cap_t(v)
    shade = np.where(crown, 0.86 + 0.20 * t ** 0.7, 1.0)
    # panel seams (front centre, +-60, +-120, back) with a stitch row either side
    sk = np.ones((bh, bw), np.float32)
    for deg in (-180, -120, -60, 0, 60, 120, 180):
        xs = float(clothes.cap_u(math.radians(deg))) * bw
        dx = np.abs(xx + 0.5 - xs)
        sk = np.where(crown & (dx < 0.9), 0.74, sk)
        st = crown & (np.abs(dx - 2.6) < 0.6) & ((yy % 5) < 3)
        sk = np.where(st, 1.16, sk)
        sk = np.where(crown & (dx >= 0.9) & (dx < 4.5) & ~st, sk * 0.96, sk)               # the seam's shallow ridge
    # eyelets in each panel
    for deg in (-150, -90, -30, 30, 90, 150):
        xs = float(clothes.cap_u(math.radians(deg))) * bw
        ys = float(clothes.cap_v(0.70)) * bh
        rr = np.hypot(xx + 0.5 - xs, yy + 0.5 - ys)
        sk = np.where(rr < 1.6, 0.35, np.where(rr < 3.0, 1.18, sk))
    # the sweatband edge
    band = (v > clothes.CAP_RIM_V - 0.02) & (v < clothes.CAP_RIM_V + 0.05)
    sk = np.where(band, sk * 0.88, sk)
    sk = np.where((np.abs(v - (clothes.CAP_RIM_V - 0.03)) * bh < 0.6) & ((xx % 5) < 3), 1.14, sk)
    # the bill: rows of stitching that follow its edge; the underside darker
    bill = v > 0.645
    s = np.clip((v - 0.66) / 0.31, 0, 1)
    for s0 in (0.30, 0.48, 0.66, 0.84):
        sk = np.where(bill & (np.abs(s - s0) * 0.31 * bh < 0.6) & ((xx % 5) < 3), 1.15, sk)
    sk = np.where(bill & (s > 0.955), 0.80, sk)
    bcol = hexrgb(spec["bill_color"]) if spec.get("bill_color") else col
    ucol = hexrgb(spec["under_color"]) if spec.get("under_color") else bcol * 0.62
    img = np.where((bill & (u < 0.5))[..., None], bcol * tw[..., None], img)
    img = np.where((bill & (u >= 0.5))[..., None], ucol * tw[..., None], img)
    img = img * (sk * shade)[..., None]
    if spec.get("text"):
        # embroidered: a raised look (a soft shadow below-right, a light edge above-left) and thread hatching
        x0, x1 = int(float(clothes.cap_u(math.radians(-40))) * bw), int(float(clothes.cap_u(math.radians(40))) * bw)
        vt = lambda tt: float(clothes.cap_v(tt)) * bh
        y0, y1 = int(vt(float(spec.get('text_t1', 0.40)))), int(vt(float(spec.get('text_t0', 0.07))))
        w, h = x1 - x0, y1 - y0
        Sx = 4
        m = Image.new("L", (w * Sx, h * Sx), 0); d = ImageDraw.Draw(m)
        lines = spec["text"].split("\n"); size = h * Sx
        while size > 4:
            f = ImageFont.truetype(spec.get("font", FONT), size)
            bb = [d.textbbox((0, 0), ln, font=f) for ln in lines]
            twd = max(b[2] - b[0] for b in bb); lh = int(size * 1.05)
            if twd <= w * Sx * 0.96 and lh * len(lines) <= h * Sx:
                break
            size = int(size * 0.94)
        y = (h * Sx - lh * len(lines)) // 2
        for ln, b in zip(lines, bb):
            d.text(((w * Sx - (b[2] - b[0])) // 2 - b[0], y - b[1] + (lh - (b[3] - b[1])) // 2), ln, fill=255, font=f)
            y += lh
        m = m.resize((w, h), Image.LANCZOS)
        if spec.get("flip_x"): m = m.transpose(Image.FLIP_LEFT_RIGHT)
        if spec.get("flip_y"): m = m.transpose(Image.FLIP_TOP_BOTTOM)
        k = np.asarray(m, np.float32) / 255.0
        sh = np.asarray(m.filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255.0
        sgn = -1 if spec.get("flip_y") else 1
        sh = np.roll(np.roll(sh, sgn, 0), 1, 1)
        sub = img[y0:y1, x0:x1]
        sub = sub * (1 - 0.45 * np.clip(sh - k, 0, 1))[..., None]
        hatch = 0.93 + 0.07 * np.sin((xx[y0:y1, x0:x1] - yy[y0:y1, x0:x1]) * 2.6)
        edge = np.clip(k - np.roll(np.roll(k, sgn, 0), 1, 1), 0, 1)
        tc = hexrgb(spec.get("text_color", "#ffffff"))[None, None] * (hatch * (0.90 + 0.25 * edge))[..., None]
        img[y0:y1, x0:x1] = sub * (1 - k[..., None]) + tc * k[..., None]
    return np.clip(img, 0, 1)


def embroider(sub, spec):
    """The name stitched onto the cloth block sub (h,w,3): raised (a soft shadow below-right, a light edge
    above-left) with thread hatching. spec: text (\\n = lines), text_color, font."""
    from PIL import ImageDraw, ImageFont, ImageFilter
    h, w = sub.shape[:2]
    Sx = 4
    m = Image.new("L", (w * Sx, h * Sx), 0); d = ImageDraw.Draw(m)
    lines = spec["text"].split("\n"); size = h * Sx
    while size > 4:
        f = ImageFont.truetype(spec.get("font", FONT), size)
        bb = [d.textbbox((0, 0), ln, font=f) for ln in lines]
        twd = max(b[2] - b[0] for b in bb); lh = int(size * 1.05)
        if twd <= w * Sx * 0.96 and lh * len(lines) <= h * Sx:
            break
        size = int(size * 0.94)
    y = (h * Sx - lh * len(lines)) // 2
    for ln, b in zip(lines, bb):
        d.text(((w * Sx - (b[2] - b[0])) // 2 - b[0], y - b[1] + (lh - (b[3] - b[1])) // 2), ln, fill=255, font=f)
        y += lh
    m = m.resize((w, h), Image.LANCZOS)
    k = np.asarray(m, np.float32) / 255.0
    sh = np.asarray(m.filter(ImageFilter.GaussianBlur(max(1.0, h / 60.0))), np.float32) / 255.0
    o = max(1, h // 50)
    sh = np.roll(np.roll(sh, o, 0), o, 1)
    yy, xx = np.mgrid[0:h, 0:w]
    out = sub * (1 - 0.5 * np.clip(sh - k, 0, 1))[..., None]
    hatch = 0.93 + 0.07 * np.sin((xx - yy) * (2.6 * 96.0 / max(h, 24)) + 0.0)
    edge = np.clip(k - np.roll(np.roll(k, o, 0), o, 1), 0, 1)
    tc = hexrgb(spec.get("text_color", "#ffffff"))[None, None] * (hatch * (0.90 + 0.22 * edge))[..., None]
    return out * (1 - k[..., None]) + tc * k[..., None]


def cap_recolour(tex, colour, spec):
    """Rocketbox's ball cap texture (black cloth, a SECURITY label) -> the store's cap: the cloth's own light and
    weave kept, tinted to colour; the label gone; the name embroidered across the two front panels.
    tex (H,W,3) 0..1; returns the same size."""
    H, W = tex.shape[:2]
    L = tex.mean(-1)
    cov = L > 0.004
    ref = float(np.median(L[cov]))
    # the label away: its box takes the cloth around it
    x0, y0, x1, y1 = int(0.525 * W), int(0.748 * H), int(0.682 * W), int(0.836 * H)
    Lr = L.copy()
    rs = np.random.RandomState(5)
    patch = L[y0:y1, x0 - (x1 - x0):x0]                      # the cloth just left of the label
    Lr[y0:y1, x0:x1] = patch[:, ::-1][:, :x1 - x0] if patch.shape[1] >= x1 - x0 else ref
    g = np.clip(Lr / ref, 0.62, 1.22) ** 0.7
    out = colour[None, None] * g[..., None]
    out = np.where(cov[..., None], out, colour[None, None] * 0.9)      # no black bleeding in from the padding
    if spec.get("under_color"):
        pass
    if spec.get("text"):
        r = spec.get("text_rect", [0.487, 0.705, 0.72, 0.845])
        tx0, ty0, tx1, ty1 = int(r[0] * W), int(r[1] * H), int(r[2] * W), int(r[3] * H)
        out[ty0:ty1, tx0:tx1] = embroider(out[ty0:ty1, tx0:tx1], spec)
    return np.clip(out, 0, 1)


def scan_cap_texture(sc, capdir):
    """The modelled cap's cloth (grey, with its seams, eyelets and stitching) tinted to the store's colour, the
    name stitched across the front panels by projecting it straight onto them. sc: rb_cast's scan_cap.
    Returns (texture (1024,1024,3), per-corner uv with the untextured parts sent to a plain swatch)."""
    import raster
    spec = sc["spec"]; part = sc["part"]; T = sc["tri"]; cuv = sc["cuv"].copy(); V = sc["local"]
    tex = load(os.path.join(capdir, "scan_cap_diffuse.png"), "RGB")
    H, W = tex.shape[:2]
    colour = hexrgb(spec.get("color", "#202020"))
    L = tex.mean(-1)
    tp = part[T[:, 0]]
    textured = (tp != 3) & (np.abs(cuv.reshape(len(T), -1)).sum(1) > 1e-6) & ~((cuv[..., 0] == 0) & (cuv[..., 1] == 1)).all(1)
    _, cov = raster.raster(cuv[textured], np.zeros((int(textured.sum()), 3, 1)), W, pad_px=2)
    ref = float(np.median(L[cov]))
    g = np.clip(L / ref, 0.45, 1.45) ** float(spec.get("contrast", 1.0))
    out = colour[None, None] * g[..., None]
    out = np.where(cov[..., None], out, colour[None, None])
    # the strap and the button's underside: a plain swatch in a free corner
    free = None
    for by in range(0, H - 16, 16):
        for bx in range(0, W - 16, 16):
            if not cov[by:by + 16, bx:bx + 16].any():
                free = (bx, by); break
        if free:
            break
    out[free[1]:free[1] + 16, free[0]:free[0] + 16] = hexrgb(spec.get("strap_color", "#16181a")) if spec.get("strap_color") else colour * 0.8
    cuv[~textured] = np.array([(free[0] + 8) / W, (free[1] + 8) / H])
    if spec.get("text"):
        # front of the crown: x across, y up from the rim
        P3 = V[T]                                                   # (n,3,3)
        nrm = np.cross(P3[:, 1] - P3[:, 0], P3[:, 2] - P3[:, 0]); nrm /= np.linalg.norm(nrm, axis=1)[:, None] + 1e-12
        cen = P3.mean(1)
        out_n = np.sign((nrm * (cen - np.array([0.0, 0.03, 0.0]))).sum(1))
        fr = textured & (tp == 0) & ((nrm * out_n[:, None])[:, 2] > 0.25) & (cen[:, 2] > 0.02)
        r = spec.get("text_box", [-0.048, 0.046, 0.048, 0.086])     # metres: x0, y0, x1, y1 on the front
        att, c2 = raster.raster(cuv[fr], P3[fr][..., :2], W, pad_px=1)
        dw, dh = 900, int(900 * (r[3] - r[1]) / (r[2] - r[0]))
        a1 = embroider(np.ones((dh, dw, 3)), spec); a0 = embroider(np.zeros((dh, dw, 3)), spec)
        px = (att[..., 0] - r[0]) / (r[2] - r[0]) * dw; py = (r[3] - att[..., 1]) / (r[3] - r[1]) * dh
        if spec.get("flip_x"):
            px = dw - px
        ok = c2 & (px >= 0) & (px < dw - 1) & (py >= 0) & (py < dh - 1)
        xi = np.clip(px, 0, dw - 1).astype(int); yi = np.clip(py, 0, dh - 1).astype(int)
        A1 = a1[yi, xi]; A0 = a0[yi, xi]
        out = np.where(ok[..., None], out * (A1 - A0) + A0, out)
    return np.clip(out, 0, 1), cuv
