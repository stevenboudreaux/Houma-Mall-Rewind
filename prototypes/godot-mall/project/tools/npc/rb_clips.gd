## Adds Rocketbox mocap clips (JSON from tools/npc/rb_clips.py) to the clip library.
##   godot --headless --path . --script res://tools/qa/rb_clips.gd -- --in=res://npc/anims.orig --out=res://npc/anims name=/abs/clip.json ...
extends SceneTree
func _initialize() -> void:
	var inp := "res://npc/anims.orig"; var outp := "res://npc/anims"; var jobs := []
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--in="): inp = a.substr(5)
		elif a.begins_with("--out="): outp = a.substr(6)
		else: jobs.append(a)
	var lib: AnimationLibrary = load(inp + ".res")
	var meta: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(inp + ".json"))
	for j in jobs:
		var name: String = j.get_slice("=", 0)
		var d: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(j.get_slice("=", 1)))
		var fps: float = d.fps; var n: int = int(d.frames)
		var kind: String = d.kind
		var a := Animation.new()
		a.length = float(n - 1) / fps; a.step = 1.0 / fps
		a.loop_mode = Animation.LOOP_LINEAR if kind in ["loop", "walk"] else Animation.LOOP_NONE
		var hp: Array = d.hips
		var p0 := Vector3(hp[0][0], hp[0][1], hp[0][2]); var p1 := Vector3(hp[n - 1][0], hp[n - 1][1], hp[n - 1][2])
		var drift := Vector3(p1.x - p0.x, 0, p1.z - p0.z)
		var t := a.add_track(Animation.TYPE_POSITION_3D)
		a.track_set_path(t, NodePath("Skeleton3D:mixamorig_Hips"))
		for i in range(n):
			var p := Vector3(hp[i][0], hp[i][1], hp[i][2])
			if kind in ["walk", "loop"]: p -= drift * (float(i) / float(n - 1))
			p.x -= p0.x; p.z -= p0.z
			a.position_track_insert_key(t, float(i) / fps, p)
		for b in d.rot:
			var r := a.add_track(Animation.TYPE_ROTATION_3D)
			a.track_set_path(r, NodePath("Skeleton3D:" + b))
			var prev := Quaternion()
			for i in range(n):
				var q := Quaternion(d.rot[b][i][0], d.rot[b][i][1], d.rot[b][i][2], d.rot[b][i][3]).normalized()
				if i > 0 and prev.dot(q) < 0.0: q = -q
				prev = q
				a.rotation_track_insert_key(r, float(i) / fps, q)
		var info := {"len": snappedf(a.length, 0.001), "loop": kind in ["loop", "walk"], "kind": kind, "src": "rocketbox:" + str(d.src),
			"drift_m": 0.0, "hips0": [0.0, 0.0], "hips_y": [snappedf(p0.y, 0.01), snappedf(p1.y, 0.01)]}
		if kind == "walk":
			var tr := Vector2(d.travel_m[0], d.travel_m[1]).length()
			info["mps"] = snappedf(tr / a.length, 0.001); info["in_place"] = true; info["dir"] = [0.0, 1.0]
		a.compress()
		if lib.has_animation(name): lib.remove_animation(name)
		lib.add_animation(name, a)
		meta.clips[name] = info
		print("CLIP ", name, " ", info)
	ResourceSaver.save(lib, outp + ".res", ResourceSaver.FLAG_COMPRESS)
	var f := FileAccess.open(outp + ".json", FileAccess.WRITE); f.store_string(JSON.stringify(meta, "\t")); f.close()
	quit()
