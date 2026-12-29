## Lean of every clip on one body: angle of hips->head from vertical (deg), max and mean, and sideways part.
extends SceneTree
var body: NpcBody
var names := []
var i := -1
var k := 0
var acc := []
var cast := "res://cast/c_female07.glb"
var hips := 0.9233
var t := 0.0
func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--cast="): cast = a.substr(7)
		elif a.begins_with("--hips="): hips = float(a.substr(7))
	body = NpcBody.new(); root.add_child(body)
	body.set_skin({"id": "x", "scn": cast, "hips": hips})
	var d: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://npc/anims.json")).clips
	names = d.keys(); names.sort()
	set_meta("clips", d)
func _process(dt: float) -> bool:
	t += dt
	if t < 0.5: return false
	var d: Dictionary = get_meta("clips")
	var sk: Skeleton3D = body.skin.find_child("Skeleton3D", true, false)
	if i >= 0 and k > 0:
		var hp := (sk.global_transform * sk.get_bone_global_pose(sk.find_bone("mixamorig_Hips"))).origin
		var hd := (sk.global_transform * sk.get_bone_global_pose(sk.find_bone("mixamorig_Head"))).origin
		var v := hd - hp
		acc.append([rad_to_deg(atan2(Vector2(v.x, v.z).length(), v.y)), rad_to_deg(atan2(v.x, v.y)), rad_to_deg(atan2(v.z, v.y))])
	if k >= 12 or i < 0:
		if i >= 0:
			var mx := 0.0; var mn := 0.0; var sx := 0.0; var sz := 0.0
			for a in acc: mx = max(mx, a[0]); mn += a[0] / acc.size(); sx += a[1] / acc.size(); sz += a[2] / acc.size()
			print("LEAN %-22s %-5s max %5.1f mean %5.1f side %6.1f fwd %6.1f" % [names[i], d[names[i]].kind, mx, mn, sx, sz])
		i += 1; k = 0; acc = []
		if i >= names.size(): quit(); return true
	body.freeze(names[i], float(d[names[i]].len) * (k + 0.5) / 12.0)
	k += 1
	return false
