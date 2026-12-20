class_name StaffDirector
extends Node3D
## Keeps one StaffBody per hired role (Staff autoload is the truth). While bodies exist they commit the work,
## so Staff.world_driven is on; fast-forward (sleeping) still uses the autoload's own clock-driven shifts.

const HOMES := {"stocker": Vector3(3.2, 0, -6.2), "cleaner": Vector3(4.6, 0, -7.7), "guard": Vector3(-2.0, 0, 3.4)}
const PATROL := [Vector3(-4.2, 0, 3.0), Vector3(-4.2, 0, -2.6), Vector3(-0.5, 0, -3.0), Vector3(3.5, 0, -2.5), Vector3(4.2, 0, 3.6)]
const PATROL_ANNEX := [Vector3(8.0, 0, 3.8), Vector3(8.8, 0, 0.9), Vector3(10.6, 0, -3.4)]

var store: Dictionary
var bodies := {}     # role -> StaffBody


func setup(p_store: Dictionary) -> StaffDirector:
	store = p_store
	name = "StaffBodies"
	Sim.staff.world_driven = true
	Sim.staff.staff_changed.connect(func(_r: String, _h: bool) -> void: sync())
	return self


func _process(_d: float) -> void:
	# loads/new games change the hired set without a signal for every role
	if Engine.get_process_frames() % 30 == 0:
		sync()


func sync() -> void:
	for role: String in HOMES:
		var hired: bool = Sim.staff.is_hired(role)
		if hired and not bodies.has(role):
			var b := StaffBody.new().setup(role, store, HOMES[role])
			add_child(b)
			bodies[role] = b
			if role == "guard":
				b.waypoints = _patrol()
		elif not hired and bodies.has(role):
			(bodies[role] as StaffBody)._end_job()
			(bodies[role] as StaffBody).queue_free()
			bodies.erase(role)
	var g := bodies.get("guard") as StaffBody
	if g:
		g.waypoints = _patrol()


func _patrol() -> Array[Vector3]:
	var out: Array[Vector3] = []
	out.append_array(PATROL)
	var view := store.get("expansion") as ExpansionView
	if view and view.stage >= 1:
		out.append_array(PATROL_ANNEX)
	return out


func guard() -> StaffBody:
	return bodies.get("guard")
