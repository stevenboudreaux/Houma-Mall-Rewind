## Dump skeleton-space rotations of the limb bones for every clip at 5 phases. --cast= --hips= --out=
extends SceneTree
const BONES := ["Hips", "Spine", "Spine2", "Neck", "Head", "LeftUpLeg", "RightUpLeg", "LeftLeg", "LeftFoot", "RightFoot", "LeftShoulder", "LeftArm", "RightArm", "LeftHand", "RightHand"]
var body: NpcBody; var names := []; var i := 0; var k := -1; var t := 0.0; var d := {}; var res := {}
var cast := "res://npc/skins/Ch01.scn"; var hips := 0.9931; var out := "/home/user/work/dump.json"
func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--cast="): cast = a.substr(7)
		elif a.begins_with("--hips="): hips = float(a.substr(7))
		elif a.begins_with("--out="): out = a.substr(6)
	body = NpcBody.new(); root.add_child(body); body.set_skin({"id": "x", "scn": cast, "hips": hips})
	d = NpcBody.meta().clips; names = d.keys(); names.sort()
var last := []
## The pose as the skin gets it: after the modifiers (NpcRig), which the skeleton undoes again afterwards.
func _snap(sk: Skeleton3D) -> void:
	last = []
	for b in BONES:
		var g := sk.get_bone_global_pose(sk.find_bone("mixamorig_" + b))
		var q := (g.basis.orthonormalized() * sk.get_bone_global_rest(sk.find_bone("mixamorig_" + b)).basis.orthonormalized().inverse()).get_rotation_quaternion()
		last.append([q.x, q.y, q.z, q.w, g.origin.x, g.origin.y, g.origin.z])
func _process(dt: float) -> bool:
	t += dt
	if t < 0.3: return false
	var sk: Skeleton3D = body.skin.find_child("Skeleton3D", true, false)
	if not sk.skeleton_updated.is_connected(_snap): sk.skeleton_updated.connect(_snap.bind(sk))
	if k >= 0:
		var row: Array = last.duplicate(true)
		if not res.has(names[i]): res[names[i]] = []
		res[names[i]].append(row)
	k += 1
	if k >= 5:
		k = 0; i += 1
		if i >= names.size():
			FileAccess.open(out, FileAccess.WRITE).store_string(JSON.stringify(res)); quit(); return true
	body.freeze(names[i], float(d[names[i]].len) * (k + 0.5) / 5.0)
	return false
