extends SceneTree
# stance-foot slip: world speed of the lower foot while it is on the floor, body moving at --speed
var rows := []; var speed := 1.2; var bodies := []; var fr := 0; var prev := {}; var acc := {}
func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--row="): rows = Array(a.substr(6).split(";"))
		elif a.begins_with("--speed="): speed = float(a.substr(8))
	for r in rows:
		var p: PackedStringArray = r.split("|")
		var b := NpcBody.new(); root.add_child(b); b.set_skin({"id": p[0], "scn": p[1], "hips": float(p[2])})
		b.walk_clip = p[3]; b.freeze(p[3], 0.0); bodies.append(b); acc[p[0]] = []
func _process(_d: float) -> bool:
	fr += 1
	if fr < 3: return false
	var k := fr - 3; var dt := 1.0 / 60.0
	for b in bodies:
		var own := float(NpcBody.meta().clips[b.walk_clip].mps); var sc := clampf(speed / own, 0.6, 1.5)
		var L := NpcBody.clip_len(b.walk_clip)
		b.ap.seek(fmod(k * dt * sc, L), true)
		var sk: Skeleton3D = b.skin.find_child("Skeleton3D", true, false)
		var r: float = b.rig.ratio
		var cur := {}
		for s in ["Left", "Right"]:
			var i := sk.find_bone("mixamorig_" + s + "ToeBase"); var h := sk.find_bone("mixamorig_Hips")
			var p := sk.get_bone_global_pose(i).origin
			# the rig scales the hips' position; its children move with it
			var hp := sk.get_bone_global_pose(h).origin
			p += hp * (r - 1.0)
			cur[s] = Vector3(p.x, p.y, p.z + k * dt * speed)
		if prev.has(b.id):
			var low := "Left" if cur.Left.y < cur.Right.y else "Right"
			var v: Vector3 = (cur[low] - prev[b.id][low]) / dt
			acc[b.id].append([cur[low].y, Vector2(v.x, v.z).length()])
		prev[b.id] = cur
	if k > 240:
		for b in bodies:
			var a: Array = acc[b.id]; var s := 0.0; var n := 0; var ymin := 9.0
			for e in a: ymin = minf(ymin, e[0])
			for e in a:
				if e[0] < ymin + 0.015: s += e[1]; n += 1
			print("SLIP %s %s speed %.2f scale %.2f: stance toe moves %.2f m/s on the floor (toe floor y %.3f)" % [b.id, b.walk_clip, speed, clampf(speed / float(NpcBody.meta().clips[b.walk_clip].mps), 0.6, 1.5), s / maxf(n, 1), ymin])
		quit(); return true
	return false
