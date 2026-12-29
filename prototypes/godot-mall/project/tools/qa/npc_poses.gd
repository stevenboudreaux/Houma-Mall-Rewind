## Contact sheet: one body per clip in a row, frozen at a phase of the clip, seen from the front.
##   --clips=a,b,c --cast=res://cast/x.glb --hips=0.92 --out=/path/prefix
extends SceneTree
var clips := []
var cast := "res://cast/c_female07.glb"
var hips := 0.9233
var out := "/home/user/work/poses"
var bodies := []
var t := 0.0
var ph := 0
const PH := [0.2, 0.5, 0.8]
var d := {}
func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--clips="): clips = Array(a.substr(8).split(","))
		elif a.begins_with("--cast="): cast = a.substr(7)
		elif a.begins_with("--hips="): hips = float(a.substr(7))
		elif a.begins_with("--out="): out = a.substr(6)
	d = JSON.parse_string(FileAccess.get_file_as_string("res://npc/anims.json")).clips
	var we := WorldEnvironment.new(); var e := Environment.new()
	e.background_mode = Environment.BG_COLOR; e.background_color = Color(0.62, 0.66, 0.72)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color(0.7, 0.7, 0.72); e.ambient_light_energy = 0.9
	we.environment = e; root.add_child(we)
	var key := DirectionalLight3D.new(); root.add_child(key); key.rotation_degrees = Vector3(-40, 160, 0)
	var n := clips.size()
	for i in range(n):
		var b := NpcBody.new(); root.add_child(b)
		b.set_skin({"id": "x", "scn": cast, "hips": hips})
		for mi in b.skin.find_children("*", "MeshInstance3D", true, false):
			if mi.skeleton.is_empty() and mi.get_parent() is Skeleton3D: mi.skeleton = NodePath("..")
		b.position = Vector3((i - (n - 1) * 0.5) * 1.1, 0, 0)
		b.rotation.y = deg_to_rad(float(OS.get_environment("YAW"))) if OS.has_environment("YAW") else 0.0
		bodies.append(b)
		# plumb line behind each body
		var m := MeshInstance3D.new(); var bm := BoxMesh.new(); bm.size = Vector3(0.012, 2.0, 0.012); m.mesh = bm
		var mat := StandardMaterial3D.new(); mat.albedo_color = Color(1, 0.1, 0.1); mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; m.material_override = mat
		root.add_child(m); m.position = b.position + Vector3(0, 1.0, -0.4)
	var cam := Camera3D.new(); root.add_child(cam)
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL; cam.size = 2.3
	cam.position = Vector3(0, 0.98, 6); cam.look_at(Vector3(0, 0.98, 0)); cam.current = true
	_pose()
func _pose() -> void:
	for i in range(bodies.size()):
		bodies[i].freeze(clips[i], float(d[clips[i]].len) * PH[ph])
func _process(dt: float) -> bool:
	t += dt
	if t < 0.6: return false
	root.get_texture().get_image().save_jpg("%s_%d.jpg" % [out, ph], 0.9)
	ph += 1; t = 0.0
	if ph >= PH.size(): quit(); return true
	_pose()
	return false
