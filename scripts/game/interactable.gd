class_name Interactable
extends StaticBody3D
## Generic "press E" object (computer, trash bin, checkout station, light switch...).

signal used(player: Node)

var prompt_text: String = "Use"
var kind: String = ""


func setup(p_kind: String, p_prompt: String, size: Vector3, offset: Vector3 = Vector3.ZERO) -> Interactable:
	kind = p_kind
	prompt_text = p_prompt
	collision_layer = 1 | 2
	add_to_group("interactables")
	var cs := CollisionShape3D.new()
	var b := BoxShape3D.new()
	b.size = size
	cs.shape = b
	cs.position = offset + Vector3(0, size.y * 0.5, 0)
	add_child(cs)
	return self


func prompt(_player: Node) -> String:
	return prompt_text


func interact(player: Node) -> void:
	used.emit(player)
