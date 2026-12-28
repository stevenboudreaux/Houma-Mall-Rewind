# Sculpts the claw prizes from claw/prizes.json and writes claw/models.bin (Blender 5.x as the bpy module).
#   python build_models.py <prizes.json> <models.bin>
# Each prize: its ellipsoid parts are fused into one skin (voxel remesh), smoothed and reduced, then every
# vertex takes the colour of the part it belongs to, with a sewn-in crease and a little shade where two parts meet.
# Eyes, noses and teeth are separate beads. Frame and units are the prize's own (cm; y up; +z = its front).
import bpy, bmesh, json, struct, sys, math
import numpy as np
src, out = sys.argv[-2], sys.argv[-1]
P = json.load(open(src))
TRIS = 5200

def hexrgb(h): return np.array([int(h[i:i+2], 16) / 255 for i in (1, 3, 5)], dtype=np.float32)
def clear():
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete()
    for m in list(bpy.data.meshes): bpy.data.meshes.remove(m)

def skin(parts, rubber):
    objs = []
    for p in parts:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1, location=(p[1], p[2], p[3]))
        o = bpy.context.object; o.scale = (p[4], p[5], p[6]); objs.append(o)
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join(); o = bpy.context.object
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    o.data.remesh_voxel_size = 0.16; o.data.remesh_voxel_adaptivity = 0
    bpy.ops.object.voxel_remesh()
    m = o.modifiers.new('s', 'SMOOTH'); m.factor = 0.5; m.iterations = 10 if rubber else 6
    bpy.ops.object.modifier_apply(modifier='s')
    return o

def paint_and_crease(o, parts, rubber):
    me = o.data; n = len(me.vertices)
    co = np.empty(n * 3, dtype=np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    no = np.empty(n * 3, dtype=np.float32); me.vertices.foreach_get('normal', no); no = no.reshape(-1, 3)
    c = np.array([p[1:4] for p in parts], dtype=np.float32); r = np.array([p[4:7] for p in parts], dtype=np.float32)
    d = (np.linalg.norm((co[:, None, :] - c[None]) / r[None], axis=2) - 1) * r.min(axis=1)[None]
    order = np.argsort(d, axis=1); best = order[:, 0]
    cols = np.array([hexrgb(p[0]) for p in parts])
    # a seam only where the two nearest parts differ in colour (a sewn join), or always a faint one
    gap = d[np.arange(n), order[:, 1]] - d[np.arange(n), best]
    differ = (np.abs(cols[best] - cols[order[:, 1]]).sum(axis=1) > 0.02)
    w = np.clip(1 - gap / 0.32, 0, 1) ** 2
    depth = (0.045 if rubber else 0.10) * w * np.where(differ, 1.0, 0.55)
    co2 = co - no * depth[:, None]
    me.vertices.foreach_set('co', co2.reshape(-1)); me.update()
    rng = np.random.default_rng(3)
    shade = 1 - 0.30 * w * np.where(differ, 1.0, 0.6)
    col = cols[best] ** 2.2 * shade[:, None] * (1 + (rng.random(n)[:, None] - 0.5) * 0.05)      # linear
    return col.astype(np.float32)

def reduce_and_unwrap(o, tris):
    me = o.data; me.calc_loop_triangles(); t = len(me.loop_triangles)
    if t > tris:
        m = o.modifiers.new('d', 'DECIMATE'); m.ratio = tris / t; bpy.ops.object.modifier_apply(modifier='d')
    bpy.ops.object.shade_smooth()
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.quads_convert_to_tris()
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.002)
    bpy.ops.object.mode_set(mode='OBJECT')

def export(o, colattr, uvscale):
    me = o.data; me.calc_loop_triangles()
    uvl = me.uv_layers.active.data if (uvscale and me.uv_layers.active) else None
    key = {}; pos = []; nrm = []; col = []; uv = []; idx = []
    cdat = me.color_attributes[colattr].data
    for tri in me.loop_triangles:
        for li in tri.loops:
            vi = me.loops[li].vertex_index
            u = (round(uvl[li].uv[0], 4), round(uvl[li].uv[1], 4)) if uvl else (0, 0)
            k = (vi, u)
            if k not in key:
                key[k] = len(pos); v = me.vertices[vi]
                pos.append(tuple(v.co)); nrm.append(tuple(v.normal)); c = cdat[vi].color; col.append((c[0], c[1], c[2])); uv.append((u[0] * uvscale, u[1] * uvscale))
            idx.append(key[k])
    return dict(pos=np.array(pos, np.float32), nrm=np.array(nrm, np.float32), col=np.array(col, np.float32), uv=np.array(uv, np.float32) if uvl else None, idx=np.array(idx, np.uint32))

def set_cols(o, lin):
    me = o.data
    if 'c' in me.color_attributes: me.color_attributes.remove(me.color_attributes['c'])
    a = me.color_attributes.new('c', 'FLOAT_COLOR', 'POINT')
    rgba = np.concatenate([lin, np.ones((len(lin), 1), np.float32)], axis=1)
    a.data.foreach_set('color', rgba.reshape(-1))

def beads(items, gloss):
    out = None
    for h in items:
        if bool(h[5]) != gloss: continue
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=h[4], location=(h[1], h[2], h[3]))
        o = bpy.context.object; bpy.ops.object.transform_apply(location=True, rotation=True, scale=True); bpy.ops.object.shade_smooth()
        set_cols(o, np.tile(hexrgb(h[0]) ** 2.2, (len(o.data.vertices), 1)))
        d = export(o, 'c', 0)
        if out is None: out = d
        else:
            base = len(out['pos'])
            for k in ('pos', 'nrm', 'col'): out[k] = np.concatenate([out[k], d[k]])
            out['idx'] = np.concatenate([out['idx'], d['idx'] + base])
        bpy.data.objects.remove(o)
    return out

def whiskers(ws):
    out = None
    for w in ws:
        a = np.array(w[0:3]); b = np.array(w[3:6]); mid = (a + b) / 2; L = float(np.linalg.norm(b - a))
        bpy.ops.mesh.primitive_cylinder_add(vertices=5, radius=0.07, depth=L, location=tuple(mid))
        o = bpy.context.object
        dz = (b - a) / L; o.rotation_mode = 'QUATERNION'
        from mathutils import Vector
        o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(Vector(tuple(dz)))
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True); bpy.ops.object.shade_smooth()
        set_cols(o, np.tile(np.array([0.03, 0.03, 0.035], np.float32), (len(o.data.vertices), 1)))
        d = export(o, 'c', 0)
        if out is None: out = d
        else:
            base = len(out['pos'])
            for k in ('pos', 'nrm', 'col'): out[k] = np.concatenate([out[k], d[k]])
            out['idx'] = np.concatenate([out['idx'], d['idx'] + base])
        bpy.data.objects.remove(o)
    return out

head = {}; blob = bytearray()
def put(arr):
    global blob
    while len(blob) % 4: blob += b'\0'
    off = len(blob); blob += arr.tobytes(); return off
def pack(d, mat):
    n = len(d['pos'])
    e = dict(mat=mat, pos=[put(d['pos']), n * 3], nrm=[put(np.clip(np.round(d['nrm'] * 127), -127, 127).astype(np.int8)), n * 3],
             col=[put(np.clip(np.round(np.clip(d['col'], 0, 1) ** (1 / 2.2) * 255), 0, 255).astype(np.uint8)), n * 3])
    if d['uv'] is not None: e['uv'] = [put(d['uv']), n * 2]
    if n > 65535: e['idx'] = [put(d['idx'].astype(np.uint32)), len(d['idx']), 4]
    else: e['idx'] = [put(d['idx'].astype(np.uint16)), len(d['idx']), 2]
    return e

for kind, pz in P.items():
    clear(); rubber = pz['mat'] == 'rubber'
    o = skin(pz['parts'], rubber)
    reduce_and_unwrap(o, TRIS)
    lin = paint_and_crease(o, pz['parts'], rubber)
    set_cols(o, lin)
    me = o.data; area = sum(p.area for p in me.polygons)
    d = export(o, 'c', math.sqrt(area) / 3.2)
    ms = [pack(d, 'rubber' if rubber else 'plush')]
    for gloss in (True, False):
        b = beads(pz.get('hard', []), gloss)
        if b: ms.append(pack(b, 'gloss' if gloss else 'felt'))
    if pz.get('whisk'): ms.append(pack(whiskers(pz['whisk']), 'felt'))
    head[kind] = ms
    print(kind, 'verts', len(d['pos']), 'tris', len(d['idx']) // 3)
# the vertex colours are stored as sRGB bytes; three.js converts them (vertexColors + ColorManagement)
j = json.dumps(head, separators=(',', ':')).encode()
with open(out, 'wb') as f:
    f.write(struct.pack('<I', len(j))); f.write(j); f.write(b'\0' * ((4 - len(j) % 4) % 4)); f.write(blob)
print('wrote', out, 4 + len(j) + len(blob))
