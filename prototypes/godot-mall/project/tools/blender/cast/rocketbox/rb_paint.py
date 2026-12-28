"""Repainting a converted Rocketbox person (numpy + PIL; called from rb_cast.py).

Order (Steven, Nov 8): the body as Rocketbox made it -> clothes repainted to the uniform (no logos) ->
build edits (rb_cast.py) -> only then tone tweaks on the skin. Every recolour keeps the texture's own light
and detail: target colour x (luminance / the region's reference luminance).
"""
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
    k = (np.asarray(m, np.float32) / 255.0 * float(spec.get("alpha", 0.95)))[..., None]
    L = lum(a); ref = max(float(np.percentile(L, 70)), 1e-3)
    shade = np.clip(0.75 + 0.25 * L / ref, 0.6, 1.1)[..., None]
    return a * (1 - k) + hexrgb(spec.get("color", "#ffffff"))[None, None] * shade * k
