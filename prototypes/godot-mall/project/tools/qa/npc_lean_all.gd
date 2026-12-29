## Every body x the clips shoppers use: lean of hips->head (deg) and how far the hips face off straight ahead.
extends SceneTree
const CLIPS := ["walk_m","walk_m2","rb_walk_m3","rb_walk_m4","rb_walk_m5","walk_f","walk_f2","rb_walk_f3","rb_walk_f4","rb_walk_f5","rb_walk_f6","walk_bag","idle_m","rb_idle_m2","rb_idle_m3","rb_idle_m4","idle","idle_f","rb_idle_f2","rb_idle_f3","rb_idle_f4"]
const N := 6
var bodies := []
var body: NpcBody
var b := -1
var i := 0
var k := 0
var acc := []
var t := 0.0
var d := {}
func _initialize() -> void:
	bodies = JSON.parse_string(FileAccess.get_file_as_string("res://tools/qa/lean_bodies.json"))
	var lo := 0; var hi := bodies.size()
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--lo="): lo = int(a.substr(5))
		elif a.begins_with("--hi="): hi = int(a.substr(5))
	bodies = bodies.slice(lo, hi)
	d = JSON.parse_string(FileAccess.get_file_as_string("res://npc/anims.json")).clips
func _next_body() -> bool:
	b += 1
	if b >= bodies.size(): return false
	if body: body.queue_free()
	body = NpcBody.new(); root.add_child(body)
	body.set_skin(bodies[b])
	i = 0; k = 0; acc = []; t = 0.0
	return true
func _process(dt: float) -> bool:
	if b < 0:
		if not _next_body(): quit(); return true
		return false
	t += dt
	if t < 0.2: return false
	var sk: Skeleton3D = body.skin.find_child("Skeleton3D", true, false)
	if k > 0:
		var g := sk.global_transform
		var hp := (g * sk.get_bone_global_pose(sk.find_bone("mixamorig_Hips"))).origin
		var hd := (g * sk.get_bone_global_pose(sk.find_bone("mixamorig_Head"))).origin
		var l := (g * sk.get_bone_global_pose(sk.find_bone("mixamorig_LeftUpLeg"))).origin
		var r := (g * sk.get_bone_global_pose(sk.find_bone("mixamorig_RightUpLeg"))).origin
		var v := hd - hp; var h := l - r
		acc.append([rad_to_deg(atan2(Vector2(v.x, v.z).length(), v.y)), rad_to_deg(atan2(v.x, v.y)), rad_to_deg(atan2(v.z, v.y)), rad_to_deg(atan2(h.z, h.x)), rad_to_deg(atan2(h.y, Vector2(h.x, h.z).length())), hp.y])
	if k >= N:
		var mx := 0.0; var m := [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
		for a in acc:
			mx = max(mx, a[0])
			for j in range(6): m[j] += a[j] / acc.size()
		print("LEAN %-20s %-12s max %5.1f mean %5.1f side %6.1f fwd %6.1f yaw %6.1f roll %6.1f hipy %.3f" % [bodies[b].id, CLIPS[i], mx, m[0], m[1], m[2], m[3], m[4], m[5]])
		i += 1; k = 0; acc = []
		if i >= CLIPS.size():
			if not _next_body(): quit(); return true
			return false
	body.freeze(CLIPS[i], float(d[CLIPS[i]].len) * (k + 0.5) / N)
	k += 1
	return false
