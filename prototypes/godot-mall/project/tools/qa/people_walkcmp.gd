## QA film: people walking side by side over a 1 m checker floor, camera moving with them.
##   --row=label|scn|hips|clip;label|scn|hips|clip;...   --speed=1.2 --secs=4
extends SceneTree
var rows := []
var speed := 1.2
var secs := 4.0
var bodies := []
var cam: Camera3D
var t := 0.0
func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--row="): rows = Array(a.substr(6).split(";"))
		elif a.begins_with("--speed="): speed = float(a.substr(8))
		elif a.begins_with("--secs="): secs = float(a.substr(7))
	var we := WorldEnvironment.new(); var e := Environment.new()
	e.background_mode = Environment.BG_COLOR; e.background_color = Color(0.62, 0.66, 0.72)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color(0.6, 0.6, 0.62); e.ambient_light_energy = 0.7
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	we.environment = e; root.add_child(we)
	var key := DirectionalLight3D.new(); key.light_energy = 1.1; key.shadow_enabled = true
	root.add_child(key); key.rotation_degrees = Vector3(-50, -35, 0)
	var img := Image.create(64, 64, false, Image.FORMAT_RGB8)
	for y in range(64):
		for x in range(64):
			img.set_pixel(x, y, Color(0.52, 0.50, 0.46) if ((x / 32) + (y / 32)) % 2 == 0 else Color(0.36, 0.34, 0.31))
	var fm := StandardMaterial3D.new(); fm.albedo_texture = ImageTexture.create_from_image(img)
	fm.uv1_triplanar = true; fm.uv1_world_triplanar = true; fm.uv1_scale = Vector3(0.5, 0.5, 0.5); fm.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	var fl := MeshInstance3D.new(); var pm := PlaneMesh.new(); pm.size = Vector2(40, 400); fl.mesh = pm; fl.material_override = fm
	root.add_child(fl); fl.position = Vector3(0, 0, 150)
	var n := rows.size()
	for i in range(n):
		var p: PackedStringArray = rows[i].split("|")
		var b := NpcBody.new(); root.add_child(b)
		b.set_skin({"id": p[0], "scn": p[1], "hips": float(p[2])})
		b.walk_clip = p[3]
		for mi in b.skin.find_children("*", "MeshInstance3D", true, false):
			if mi.skeleton.is_empty() and mi.get_parent() is Skeleton3D: mi.skeleton = NodePath("..")
		b.position = Vector3((i - (n - 1) * 0.5) * -1.25, 0, 0)
		b.set_speed(speed)
		b.ap.seek(0.0, true)
		var l := Label3D.new(); l.text = p[0]; l.font_size = 64; l.pixel_size = 0.004; l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		l.modulate = Color(1, 1, 1); l.outline_size = 10; l.position = Vector3(0, 2.05, 0); b.add_child(l)
		bodies.append(b)
	cam = Camera3D.new(); root.add_child(cam); cam.current = true; cam.fov = 38
func _process(d: float) -> bool:
	t += d
	var z := t * speed
	for b in bodies: b.position.z = z
	if Engine.get_process_frames() == 8:
		for b in bodies:
			var sk: Skeleton3D = b.skin.find_child("Skeleton3D", true, false)
			var i := sk.find_bone("mixamorig_LeftArm")
			print("DBG ", b.id, " clip ", b.clip, " cur ", b.ap.current_animation, " playing ", b.ap.is_playing(), " pose ", sk.get_bone_pose_rotation(i), " rest ", sk.get_bone_rest(i).basis.get_rotation_quaternion(), " mi.skel ", (sk.get_child(0) as MeshInstance3D).skeleton if sk.get_child(0) is MeshInstance3D else "-", " skin ", (sk.get_child(0) as MeshInstance3D).skin if sk.get_child(0) is MeshInstance3D else null)
	var ph := int(t / secs)
	var w := 1.25 * bodies.size()
	var c := Vector3(0, 0.95, z)
	if ph == 0: cam.position = c + Vector3(0, 0.35, 3.0 + w * 0.75)        # from the front
	elif ph == 1: cam.position = c + Vector3(0, 0.35, -(3.0 + w * 0.75))   # from behind
	elif ph == 2: cam.position = c + Vector3(-(2.2 + w * 0.7), 0.3, 2.2 + w * 0.5)  # three-quarter
	else: quit(); return true
	cam.look_at(c)
	return false
