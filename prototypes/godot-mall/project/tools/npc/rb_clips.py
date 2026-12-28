# Rocketbox's own motion capture (MIT, Assets/Animations/*.max.fbx, made for the Rocketbox bodies) -> clip JSON
# for tools/npc/rb_clips.gd, which adds them to npc/anims.res. The people in the mall are Rocketbox bodies
# re-rested to the clip skeleton's rest (tools/blender/cast/rocketbox/rb2glb.py); O (DUMP_O there) is the turn
# from a posed Rocketbox bone to that new rest, so   new bone world rotation = mocap bone world rotation x O
# and the body moves exactly as the mocap moves the original Rocketbox rig. Male clips take a man's O, female
# clips a woman's (their bind poses differ by up to 10 degrees in the arms).
#   python tools/npc/rb_clips.py <anim.fbx> <O.json> <out.json> [walk|loop|once]
import bpy, sys, json, math
from mathutils import Matrix, Quaternion, Vector
src, ojs, out, kind = sys.argv[-4:]
D = json.load(open(ojs))
O = {k: Quaternion(v).to_matrix() for k, v in D['O'].items()}
PAR = D['parent']
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=src, automatic_bone_orientation=False)
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
M = {'Pelvis': 'Hips', 'Spine': 'Spine', 'Spine1': 'Spine1', 'Spine2': 'Spine2', 'Neck': 'Neck', 'Head': 'Head'}
for s, S in (('L', 'Left'), ('R', 'Right')):
    M.update({f'{s} Clavicle': f'{S}Shoulder', f'{s} UpperArm': f'{S}Arm', f'{s} Forearm': f'{S}ForeArm',
              f'{s} Hand': f'{S}Hand', f'{s} Thigh': f'{S}UpLeg', f'{s} Calf': f'{S}Leg', f'{s} Foot': f'{S}Foot',
              f'{s} Toe0': f'{S}ToeBase'})
    for fi, fn in enumerate(['Thumb', 'Index', 'Middle', 'Ring', 'Pinky']):
        M[f'{s} Finger{fi}'] = f'{S}Hand{fn}1'; M[f'{s} Finger{fi}1'] = f'{S}Hand{fn}2'; M[f'{s} Finger{fi}2'] = f'{S}Hand{fn}3'
names = {}
for pb in arm.pose.bones:
    k = pb.name.replace('Bip01 ', '')
    if k in M and ('mixamorig_' + M[k]) in O: names['mixamorig_' + M[k]] = pb.name
act = max((a for a in bpy.data.actions if a.name.startswith(arm.name + '|') or len(bpy.data.actions) == 1), key=lambda a: a.frame_range[1], default=bpy.data.actions[0])
f0, f1 = [int(round(x)) for x in act.frame_range]
sc = bpy.context.scene
fps = sc.render.fps / sc.render.fps_base
Cinv = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))        # Blender (Z up, -Y front) -> Godot (Y up, +Z front)
def leg():
    t = 0.0
    for a, b in (('Bip01 L Thigh', 'Bip01 L Calf'), ('Bip01 L Calf', 'Bip01 L Foot')):
        t += ((arm.matrix_world @ arm.pose.bones[a].head) - (arm.matrix_world @ arm.pose.bones[b].head)).length
    return t
rot = {k: [] for k in names}; hips = []
order = sorted(names, key=lambda k: len(k))             # parents are looked up by name, order is free
for f in range(f0, f1 + 1):
    sc.frame_set(f); bpy.context.view_layer.update()
    G = {}
    for k, bn in names.items():
        W = (arm.matrix_world @ arm.pose.bones[bn].matrix).to_3x3().normalized()
        G[k] = Cinv @ (W @ O[k])
    if f == f0: legm = leg()
    for k in names:
        p = PAR.get(k)
        while p is not None and p not in G: p = PAR.get(p)
        L = (G[p].inverted() @ G[k]) if p else G[k]
        q = L.to_quaternion()
        rot[k].append([q.x, q.y, q.z, q.w])
    p = arm.matrix_world @ arm.pose.bones[names['mixamorig_Hips']].head
    hips.append([p.x, p.z, -p.y])
# hips in the clip skeleton's units: NpcRig multiplies by (skin hips / clip hips); the legs decide the height
k_ = (D['leg_m'] / legm) * (float(sys.argv[-5]) if False else 1.0)
ref = json.load(open('npc/anims.json'))['hips']
sc_ = k_ * ref / D['hips_m']
hips = [[x * sc_, y * sc_, z * sc_] for x, y, z in hips]
json.dump({'src': src.split('/')[-1], 'kind': kind, 'fps': fps, 'frames': f1 - f0 + 1, 'rot': rot, 'hips': hips,
           'travel_m': [(hips[-1][0] - hips[0][0]) / sc_ * k_, (hips[-1][2] - hips[0][2]) / sc_ * k_]}, open(out, 'w'))
print('RBCLIP', src.split('/')[-1], 'frames', f1 - f0 + 1, 'fps', fps, 'bones', len(names), 'leg', round(legm, 3), 'travel', hips[-1][2] - hips[0][2])
