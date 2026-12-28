"""One-off: Scott VanArsdale's "Baseball Cap" (Sketchfab, CC-BY-4.0) -> caps/scan_cap.npz + textures.
Run: python prep.py <src dir with scene.gltf> <out caps dir>"""
import bpy, sys, os, numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
src, out = sys.argv[-2], sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.join(src, "scene.gltf"))
PART = {"baseballCap.003": (0, 0.30), "baseballCap.001": (1, 0.45), "baseballCap.002": (2, 0.15),
        "plastic": (3, 0.12), "plastic.001": (3, 0.12), "baseballCap": (4, 0.6), "blinn1SG": (4, 1.0)}
S = 0.175 / 190.8
V, T, U, PV, off = [], [], [], [], 0
for o in [x for x in bpy.context.scene.objects if x.type == "MESH"]:
    part, ratio = PART[o.name]
    bpy.context.view_layer.objects.active = o
    m = o.modifiers.new("d", "DECIMATE"); m.ratio = ratio; m.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get(); me = o.evaluated_get(dg).to_mesh()
    me.calc_loop_triangles()
    P = np.array([o.matrix_world @ v.co for v in me.vertices])
    P = (P - np.array([0.0, 14.5, -15.8])) * S
    P = np.stack([P[:, 0], P[:, 2], -P[:, 1]], -1)          # Blender -> game (Y up, front +Z)
    uvl = me.uv_layers.active.data if me.uv_layers.active else None
    for lt in me.loop_triangles:
        T.append([i + off for i in lt.vertices])
        U.append([[uvl[l].uv[0], 1 - uvl[l].uv[1]] if uvl else [0, 0] for l in lt.loops])
    V.append(P); PV += [part] * len(P); off += len(P)
    print(o.name, part, len(P), len(me.loop_triangles), P.min(0).round(3), P.max(0).round(3))
V = np.concatenate(V); T = np.array(T); U = np.array(U, np.float32); PV = np.array(PV)
print("total", len(V), len(T), "uv", U.reshape(-1, 2).min(0), U.reshape(-1, 2).max(0))
np.savez_compressed(os.path.join(out, "scan_cap.npz"), V=V.astype(np.float32), T=T.astype(np.int32), UV=U, part=PV.astype(np.int8))
d = Image.open(os.path.join(src, "textures/baseballCap_diffuse.jpeg")).convert("RGB"); print("diffuse", d.size)
d.resize((1024, 1024), Image.LANCZOS).save(os.path.join(out, "scan_cap_diffuse.png"))
n = Image.open(os.path.join(src, "textures/baseballCap_normal.png")).convert("RGB"); print("normal", n.size)
n.resize((1024, 1024), Image.LANCZOS).save(os.path.join(out, "scan_cap_normal.png"))
