class_name CustomerProps
extends Node3D
## Visible shopping gear and company for a Customer: a hand basket (few items) or a pushed cart
## (long list), and sometimes a child who trails behind. Purely visual; hidden at the till.

var owner_c: Customer
var _gear: Node3D
var _kid: Node3D
var _kid_anim: AnimationPlayer
var _gear_kind := ""


static func wants_cart(visit: Dictionary) -> bool:
	return (visit.get("list", []) as Array).size() >= 5


static func has_kid(visit: Dictionary) -> bool:
	return abs(hash(str(visit.get("resident_id", 0)) + "kid")) % 100 < 14


func setup(c: Customer) -> CustomerProps:
	owner_c = c
	var rid := hash(str(c.visit.get("resident_id", 0)) + "gear")
	if wants_cart(c.visit):
		_gear_kind = "cart"
	elif abs(rid) % 100 < 70:
		_gear_kind = "basket"
	if _gear_kind != "":
		var path := "res://assets/props/%s.glb" % _gear_kind
		if ResourceLoader.exists(path):
			_gear = (load(path) as PackedScene).instantiate() as Node3D
		else:
			_gear = _fallback(_gear_kind)
		if _gear_kind == "basket":
			_gear.position = Vector3(0.32, 0.72, 0.18)
		else:
			_gear.position = Vector3(0, 0, 0.8)
		c.add_child(_gear)
	if has_kid(c.visit):
		_make_kid()
	return self


func _fallback(kind: String) -> Node3D:
	var n := Node3D.new()
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(0.42, 0.24, 0.3) if kind == "basket" else Vector3(0.58, 0.5, 0.9)
	mi.mesh = bm
	mi.position.y = 0.12 if kind == "basket" else 0.5
	mi.material_override = Mats.get_mat("wire")
	n.add_child(mi)
	return n


func _make_kid() -> void:
	Customer._load_manifest()
	if Customer._models.is_empty():
		return
	var idx: int = (abs(hash(str(owner_c.visit.get("resident_id", 0)))) + 3) % Customer._models.size()
	var ps := Customer._scene(Customer._models[idx])
	if ps == null:
		return
	_kid = ps.instantiate() as Node3D
	_kid.scale = Vector3.ONE * 0.62
	_kid.top_level = true
	owner_c.add_child(_kid)
	_kid.global_position = owner_c.global_position + Vector3(0.5, 0, -0.5)
	_kid_anim = owner_c._find_anim(_kid)


## Show the cart or basket while shopping and queueing, drop it at the till.
func sync_visibility(shopping: bool) -> void:
	if _gear:
		_gear.visible = shopping


func tick(delta: float) -> void:
	if _kid == null or not is_instance_valid(_kid):
		return
	var fwd := owner_c.global_transform.basis.z
	var target := owner_c.global_position - fwd * 0.75 + owner_c.global_transform.basis.x * 0.45
	target.y = owner_c.global_position.y
	var d := _kid.global_position.distance_to(target)
	if d > 0.08:
		var step := (target - _kid.global_position).normalized() * minf(d, owner_c._speed * 1.15 * delta + d * delta * 2.0)
		_kid.global_position += step
		_kid.rotation.y = lerp_angle(_kid.rotation.y, atan2(step.x, step.z), 0.2)
		_play_kid("walk")
	else:
		_play_kid("idle")


func _play_kid(k: String) -> void:
	if _kid_anim == null:
		return
	var a: String = Customer._anims.get(k, "")
	if a != "" and _kid_anim.has_animation(a) and _kid_anim.current_animation != a:
		_kid_anim.play(a, 0.25)
