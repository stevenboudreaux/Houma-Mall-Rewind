## QA film: people at an arcade panel (hands on the controls), before and after bodies side by side.
##   --row=label|scn|hips;...  --clip=play --style=0
extends SceneTree
var rows := []; var clip := "play"; var style := "0"; var t := 0.0; var cam: Camera3D; var n := 0
func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--row="): rows = Array(a.substr(6).split(";"))
		elif a.begins_with("--clip="): clip = a.substr(7)
		elif a.begins_with("--style="): style = a.substr(8)
	var we := WorldEnvironment.new(); var e := Environment.new()
	e.background_mode = Environment.BG_COLOR; e.background_color = Color(0.62, 0.66, 0.72)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color(0.6, 0.6, 0.62); e.ambient_light_energy = 0.7
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	we.environment = e; root.add_child(we)
	var key := DirectionalLight3D.new(); key.light_energy = 1.1; root.add_child(key); key.rotation_degrees = Vector3(-50, 145, 0)
	var fl := MeshInstance3D.new(); var pm := PlaneMesh.new(); pm.size = Vector2(40, 40); fl.mesh = pm
	var fm := StandardMaterial3D.new(); fm.albedo_color = Color(0.4, 0.38, 0.35); fl.material_override = fm; root.add_child(fl)
	var st: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://scripts/arcade_panels.json")).styles[style]
	n = rows.size()
	for i in range(n):
		var p: PackedStringArray = rows[i].split("|")
		var pos := Vector3((i - (n - 1) * 0.5) * 1.3, 0, 0)
		var f := Vector3(0, 0, 1); var X := f.cross(Vector3.UP)
		var w := func(a: Array) -> Vector3: return pos + X * float(a[0]) + Vector3.UP * float(a[1]) + f * float(a[2])
		var L: Vector3 = w.call(st.L); var R: Vector3 = w.call(st.R)
		var bx := MeshInstance3D.new(); var bm := BoxMesh.new(); bm.size = Vector3(0.7, 0.95, 0.5); bx.mesh = bm
		var m2 := StandardMaterial3D.new(); m2.albedo_color = Color(0.15, 0.17, 0.3); bx.material_override = m2
		root.add_child(bx); bx.position = pos + Vector3(0, 0.475, 0.25)
		for q in [L, R]:
			var s := MeshInstance3D.new(); var sm := SphereMesh.new(); sm.radius = 0.025; sm.height = 0.05; s.mesh = sm
			var m3 := StandardMaterial3D.new(); m3.albedo_color = Color(1, 0.2, 0.1); s.material_override = m3
			root.add_child(s); s.position = q + Vector3(0, -0.05, 0.07)
		var b := NpcBody.new(); root.add_child(b)
		b.set_skin({"id": p[0], "scn": p[1], "hips": float(p[2])})
		for mi in b.skin.find_children("*", "MeshInstance3D", true, false):
			if mi.skeleton.is_empty() and mi.get_parent() is Skeleton3D: mi.skeleton = NodePath("..")
		var xc := (float(st.L[0]) + float(st.R[0])) * 0.5
		b.position = pos + X * xc - f * 0.12
		b.face(f); b.play(clip); b.hands_to(L, R); b.look_at_point(w.call(st.screen))
		var l := Label3D.new(); l.text = p[0]; l.font_size = 64; l.pixel_size = 0.004; l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		l.outline_size = 10; l.position = Vector3(0, 2.05, 0); b.add_child(l)
	cam = Camera3D.new(); root.add_child(cam); cam.current = true; cam.fov = 38
func _process(d: float) -> bool:
	t += d
	var ph := int(t / 3.0); var c := Vector3(0, 1.0, 0); var w := 1.3 * n
	if ph == 0: cam.position = c + Vector3(-(1.5 + w * 0.5), 0.5, -(2.0 + w * 0.5))
	elif ph == 1: cam.position = c + Vector3(1.5 + w * 0.5, 0.5, -(2.0 + w * 0.5))
	elif ph == 2: cam.position = c + Vector3(0, 1.6, 2.6 + w * 0.4)
	else: quit(); return true
	cam.look_at(c)
	return false
