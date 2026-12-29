## Rocketbox bodies hang the thighs off the first spine bone; the Mixamo clips give thigh rotations
## relative to the hips. Re-express those tracks so the legs stop following the spine.
##   --in=res://npc/anims.res --out=res://npc/anims.legfix.res --mode=A|B
extends SceneTree
var FPS := 60.0
var tol := 4.0
func _initialize() -> void:
	var src := "res://npc/anims.res"; var out := "res://npc/anims.legfix.res"; var mode := "A"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--in="): src = a.substr(5)
		elif a.begins_with("--out="): out = a.substr(6)
		elif a.begins_with("--mode="): mode = a.substr(7)
		elif a.begins_with("--fps="): FPS = float(a.substr(6))
		elif a.begins_with("--tol="): tol = float(a.substr(6))
	var meta: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(src.replace(".res", ".json")))
	var src0: Dictionary = {}
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--srcrest="): src0 = JSON.parse_string(FileAccess.get_file_as_string(a.substr(10))).rest
	# bone suffix -> [the body's parent, the clip skeleton's parent]
	var MAP := {"LeftUpLeg": ["Spine", "Hips"], "RightUpLeg": ["Spine", "Hips"], "LeftShoulder": ["Neck", "Spine2"], "RightShoulder": ["Neck", "Spine2"]}
	var R0 := {}
	for k in MAP:
		var r: Array = meta.rest["mixamorig_" + MAP[k][0]]; var rh: Array = meta.rest["mixamorig_" + MAP[k][1]]
		R0[k] = (Quaternion(rh[0], rh[1], rh[2], rh[3]).inverse() * Quaternion(r[0], r[1], r[2], r[3])).normalized()
		if not src0.is_empty():     # K = Gt(H)^-1 Gs(H) Gs(S)^-1 Gt(S): s = the skeleton the Mixamo clips were made on
			var a: Array = src0["mixamorig_" + MAP[k][0]]; var ah: Array = src0["mixamorig_" + MAP[k][1]]
			R0[k] = (Quaternion(rh[0], rh[1], rh[2], rh[3]).inverse() * Quaternion(ah[0], ah[1], ah[2], ah[3]) * Quaternion(a[0], a[1], a[2], a[3]).inverse() * Quaternion(r[0], r[1], r[2], r[3])).normalized()
	var lib: AnimationLibrary = load(src)
	var n := 0; var types := {}
	for name in lib.get_animation_list():
		if str(meta.clips.get(str(name), {}).get("src", "")).begins_with("rocketbox:"): continue
		var a := lib.get_animation(name)
		var b := Animation.new()
		b.length = a.length; b.loop_mode = a.loop_mode; b.step = a.step
		var steps := int(ceil(a.length * FPS))
		for ti in range(a.get_track_count()):
			var ty := a.track_get_type(ti); types[ty] = 1
			var path := str(a.track_get_path(ti))
			var key := path.get_slice("mixamorig_", 1)
			var leg := MAP.has(key)
			var sp := a.find_track(NodePath("Skeleton3D:mixamorig_" + MAP[key][0]), Animation.TYPE_ROTATION_3D) if leg else -1
			var s0: Quaternion = R0[key] if leg else Quaternion()
			var tj := b.add_track(ty); b.track_set_path(tj, a.track_get_path(ti))
			b.track_set_interpolation_type(tj, a.track_get_interpolation_type(ti))
			for k in range(steps + 1):
				var t := minf(a.length, k / FPS)
				if ty == Animation.TYPE_ROTATION_3D:
					var l := a.rotation_track_interpolate(ti, t)
					if leg:
						var ls := a.rotation_track_interpolate(sp, t) if sp >= 0 else s0
						l = (ls.inverse() * s0 * l).normalized()
					b.rotation_track_insert_key(tj, t, l)
				elif ty == Animation.TYPE_POSITION_3D:
					b.position_track_insert_key(tj, t, a.position_track_interpolate(ti, t))
				else:
					push_error("track type " + str(ty) + " in " + str(name))
		if mode != "raw": b.compress(8192, int(FPS), tol)
		lib.remove_animation(name); lib.add_animation(name, b)
		n += 1
	print("fixed clips ", n, " types ", types.keys())
	print("save ", ResourceSaver.save(lib, out))
	quit()
