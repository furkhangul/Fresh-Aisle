extends SceneTree

## Headless asset contract validator for Fresh Aisle (docs/TECH.md §6–7).
## Run: godot --headless --path . -s tools/validate_assets.gd

const TOLERANCE: float = 0.05
const PRODUCT_MAX_TRIS: int = 1200
const PRODUCT_MAX_MATS: int = 1
const PRODUCT_MAX_TEX_PX: int = 512
const PROP_MAX_MATS: int = 4
const PROP_MAX_TEX_PX: int = 2048

const UNIT_SIZES: Dictionary = {
	"box_small": Vector3(0.14, 0.20, 0.05),
	"box_tall": Vector3(0.20, 0.30, 0.07),
	"can": Vector3(0.075, 0.11, 0.075),
	"can_drink": Vector3(0.066, 0.125, 0.066),
	"bottle_s": Vector3(0.07, 0.22, 0.07),
	"bottle_l": Vector3(0.095, 0.32, 0.095),
	"carton": Vector3(0.075, 0.20, 0.075),
	"jar": Vector3(0.08, 0.12, 0.08),
	"bag": Vector3(0.16, 0.24, 0.07),
	"tub": Vector3(0.11, 0.09, 0.11),
	"pack_big": Vector3(0.30, 0.25, 0.20),
	"bar": Vector3(0.16, 0.03, 0.06),
	"produce": Vector3(0.09, 0.09, 0.09),
	"produce_big": Vector3(0.30, 0.25, 0.30),
	"loaf": Vector3(0.25, 0.12, 0.12),
	"tray": Vector3(0.20, 0.06, 0.14),
}

const PROP_SPECS: Dictionary = {
	"shelf_unit.glb": {"size": Vector3(2.0, 1.9, 0.6), "nodes": ["level_0", "level_1", "level_2", "level_3"]},
	"endcap.glb": {"size": Vector3(1.0, 1.5, 0.5), "nodes": ["level_0", "level_1", "level_2"]},
	"fridge_upright.glb": {"size": Vector3(1.4, 2.1, 0.8), "nodes": ["door_0", "door_1", "level_0", "level_1", "level_2", "level_3", "level_4"]},
	"freezer_chest.glb": {"size": Vector3(1.8, 0.9, 0.9), "nodes": ["lid_0", "lid_1", "level_0"]},
	"produce_stand.glb": {"size": Vector3(2.0, 1.0, 1.0), "nodes": ["bin_0", "bin_1", "bin_2", "bin_3", "bin_4", "bin_5"]},
	"bread_rack.glb": {"size": Vector3(1.2, 1.6, 0.5), "nodes": ["level_0", "level_1", "level_2", "level_3"]},
	"checkout_counter.glb": {"size": Vector3(2.6, 1.0, 0.9), "nodes": ["belt", "scanner", "drawer", "card_terminal", "bag_area"]},
	"case_box.glb": {"size": Vector3(0.40, 0.30, 0.30), "nodes": ["flap_0", "flap_1", "flap_2", "flap_3"]},
	"case_box_open.glb": {"size": Vector3(0.40, 0.30, 0.30), "tol": 0.10, "nodes": ["flap_0", "flap_1", "flap_2", "flap_3"]},
	"storage_rack.glb": {"size": Vector3(2.0, 2.2, 0.6), "nodes": ["level_0", "level_1", "level_2", "level_3"]},
	"pallet.glb": {"size": Vector3(1.2, 0.15, 1.0), "nodes": []},
	"basket.glb": {"size": Vector3(0.42, 0.24, 0.30), "nodes": []},
	"cart.glb": {"size": Vector3(0.58, 0.98, 0.90), "nodes": []},
	"computer_desk.glb": {"size": Vector3(1.40, 1.25, 0.75), "nodes": ["screen"]},
	"wall_clock.glb": {"size": Vector3(0.36, 0.36, 0.06), "tol": 0.18, "nodes": []},
	"trash_bin.glb": {"size": Vector3(0.40, 0.70, 0.40), "nodes": []},
	"plant_pot.glb": {"size": Vector3(0.45, 0.95, 0.45), "tol": 0.12, "nodes": []},
	"ceiling_light.glb": {"size": Vector3(1.20, 0.08, 0.30), "nodes": []},
	"door_sliding.glb": {"size": Vector3(2.40, 2.40, 0.18), "nodes": ["panel_l", "panel_r"]},
	"price_tag.glb": {"size": Vector3(0.08, 0.03, 0.005), "tol": 0.25, "nodes": []},
	"wet_floor_sign.glb": {"size": Vector3(0.30, 0.62, 0.32), "tol": 0.08, "nodes": []},
	"mop_bucket.glb": {"size": Vector3(0.42, 0.55, 0.34), "tol": 0.08, "nodes": []},
	"atm.glb": {"size": Vector3(0.70, 1.55, 0.65), "tol": 0.15, "nodes": []},
	"meat_fish_counter.glb": {"size": Vector3(2.0, 1.25, 0.95), "nodes": ["level_0", "level_1"]},
	"deli_case.glb": {"size": Vector3(1.8, 1.35, 0.85), "nodes": ["level_0", "level_1", "level_2"]},
	"wall_shelf.glb": {"size": Vector3(2.0, 2.2, 0.50), "nodes": ["level_0", "level_1", "level_2", "level_3", "level_4"]},
	"checkout_counter_2.glb": {"size": Vector3(2.6, 1.0, 0.9), "nodes": ["belt", "scanner", "drawer", "card_terminal", "bag_area"]},
	"security_camera.glb": {"size": Vector3(0.22, 0.24, 0.32), "tol": 0.08, "nodes": ["lens"]},
	"broom_mop.glb": {"size": Vector3(0.30, 1.38, 0.12), "nodes": ["grip"]},
	"spill_puddle.glb": {"size": Vector3(0.75, 0.02, 0.70), "nodes": []},
	"basket_hand.glb": {"size": Vector3(0.42, 0.36, 0.30), "nodes": ["grip", "contents"]},
	"basket_full.glb": {"size": Vector3(0.42, 0.36, 0.30), "nodes": ["grip"]},
	"trolley_shopper.glb": {"size": Vector3(0.58, 0.98, 0.90), "nodes": ["handle_l", "handle_r", "contents"]},
	"trolley_mini.glb": {"size": Vector3(0.44, 0.72, 0.62), "nodes": ["handle_l", "handle_r", "contents"]},
	"stocking_trolley.glb": {"size": Vector3(0.62, 1.02, 1.10), "nodes": ["handle", "slot_0", "slot_1", "slot_2"]},
	"pallet_jack.glb": {"size": Vector3(0.56, 1.20, 1.48), "nodes": ["handle", "fork_center"]},
	"price_gun.glb": {"size": Vector3(0.065, 0.155, 0.235), "nodes": ["grip", "muzzle"]},
}

const BUILDING_SPECS: Dictionary = {
	"wall.glb": {"size": Vector3(2.0, 3.2, 0.2), "nodes": []},
	"wall_window.glb": {"size": Vector3(2.0, 3.2, 0.2), "nodes": []},
	"wall_door.glb": {"size": Vector3(2.0, 3.2, 0.2), "nodes": []},
	"floor_tile.glb": {"size": Vector3(2.0, 0.05, 2.0), "nodes": []},
	"ceiling.glb": {"size": Vector3(2.0, 0.08, 2.0), "nodes": []},
	"pillar.glb": {"size": Vector3(0.35, 3.2, 0.35), "nodes": []},
	"sidewalk.glb": {"size": Vector3(2.0, 0.15, 2.0), "nodes": []},
	"road.glb": {"size": Vector3(2.0, 0.05, 2.0), "nodes": []},
	"street_lamp.glb": {"size": Vector3(0.40, 4.2, 0.90), "tol": 0.08, "nodes": []},
	"facade_a.glb": {"size": Vector3(8.0, 9.6, 0.6), "tol": 0.08, "nodes": []},
	"facade_b.glb": {"size": Vector3(8.0, 11.0, 0.6), "tol": 0.08, "nodes": []},
	"store_sign.glb": {"size": Vector3(4.2, 0.85, 0.25), "nodes": ["neon"]},
	"wall_opening.glb": {"size": Vector3(2.0, 3.2, 0.2), "nodes": []},
	"wall_extension.glb": {"size": Vector3(4.0, 3.2, 0.2), "nodes": []},
	"floor_extension.glb": {"size": Vector3(4.0, 0.10, 4.0), "nodes": []},
	"ceiling_extension.glb": {"size": Vector3(4.0, 0.10, 4.0), "nodes": []},
	"store_sign_modern.glb": {"size": Vector3(4.2, 0.85, 0.25), "nodes": ["neon"]},
	"store_sign_rustic.glb": {"size": Vector3(4.2, 0.85, 0.25), "nodes": ["neon"]},
	"store_sign_retro.glb": {"size": Vector3(4.2, 0.85, 0.25), "nodes": ["neon"]},
	"store_sign_boutique.glb": {"size": Vector3(4.2, 0.85, 0.25), "nodes": ["neon"]},
}

const REQUIRED_TEXTURES: PackedStringArray = [
	"floor_tiles_store",
	"floor_concrete",
	"wall_paint",
	"wood",
	"metal_brushed",
	"cardboard",
	"asphalt",
	"sidewalk",
	"brick",
]

const V4_DECO_TEXTURES: PackedStringArray = [
	"wall_paint_warm_cream",
	"wall_paint_sage_green",
	"wall_paint_terracotta",
	"wall_paint_slate_blue",
	"wall_paint_butter_yellow",
	"wall_paint_charcoal_accent",
	"floor_tile_terrazzo",
	"floor_tile_checkerboard",
	"floor_tile_wood_plank",
	"floor_tile_slate_grey",
	"floor_tile_warm_stone",
	"floor_tile_herringbone",
]

const REQUIRED_HDRIS: PackedStringArray = [
	"res://assets/hdri/day.hdr",
	"res://assets/hdri/dusk.hdr",
	"res://assets/hdri/night.hdr",
]

var errors: PackedStringArray = []
var warnings: PackedStringArray = []
var checked_glbs: int = 0


func _init() -> void:
	print("=== Fresh Aisle Asset Validator ===")
	_check_products()
	_check_gltf_set("res://assets/props", PROP_SPECS, "prop")
	_check_gltf_set("res://assets/building", BUILDING_SPECS, "building")
	_check_textures()
	_check_hdris()
	_check_characters()
	_check_seasonal()
	_check_decorations()
	_check_ui_icons()
	_check_ui_audio()
	_check_sources_coverage()

	print("")
	print("--- Summary ---")
	print("Checked GLBs: %d" % checked_glbs)
	print("Warnings: %d" % warnings.size())
	for w: String in warnings:
		print("  WARN: %s" % w)
	print("Errors: %d" % errors.size())
	for e: String in errors:
		print("  ERR:  %s" % e)

	if errors.size() > 0:
		print("VALIDATION FAILED")
		quit(1)
	else:
		print("VALIDATION PASSED")
		quit(0)


func _err(msg: String) -> void:
	errors.append(msg)


func _warn(msg: String) -> void:
	warnings.append(msg)


func _load_json(path: String) -> Variant:
	if not FileAccess.file_exists(path):
		_err("Missing JSON file: %s" % path)
		return null
	var txt: String = FileAccess.get_file_as_string(path)
	var parsed: Variant = JSON.parse_string(txt)
	if parsed == null:
		_err("Invalid JSON in %s" % path)
	return parsed


func _load_glb_scene(res_path: String) -> Node3D:
	if not ResourceLoader.exists(res_path):
		_err("Missing GLB resource: %s" % res_path)
		return null
	var packed: Resource = ResourceLoader.load(res_path)
	if packed == null or not (packed is PackedScene):
		_err("Failed to load PackedScene: %s" % res_path)
		return null
	var inst: Node = (packed as PackedScene).instantiate()
	if not (inst is Node3D):
		_err("Root is not Node3D: %s" % res_path)
		if inst != null:
			inst.free()
		return null
	checked_glbs += 1
	return inst as Node3D


func _collect_stats(root: Node3D) -> Dictionary:
	var has_aabb: bool = false
	var min_v: Vector3 = Vector3(INF, INF, INF)
	var max_v: Vector3 = Vector3(-INF, -INF, -INF)
	var tris: int = 0
	var mats: Dictionary = {}
	var max_tex: int = 0
	var node_names: Dictionary = {}
	var anim_players: Array[AnimationPlayer] = []
	var skeletons: Array[Skeleton3D] = []

	var stack: Array[Array] = [[root, Transform3D.IDENTITY]]
	while not stack.is_empty():
		var item: Array = stack.pop_back()
		var n: Node = item[0] as Node
		var parent_xf: Transform3D = item[1] as Transform3D
		node_names[n.name] = true

		var xf: Transform3D = parent_xf
		if n is Node3D and n != root:
			xf = parent_xf * (n as Node3D).transform

		if n is AnimationPlayer:
			anim_players.append(n as AnimationPlayer)
		if n is Skeleton3D:
			skeletons.append(n as Skeleton3D)
		if n is MeshInstance3D:
			var mi: MeshInstance3D = n as MeshInstance3D
			var mesh: Mesh = mi.mesh
			if mesh != null:
				var aabb: AABB = mesh.get_aabb()
				if aabb.size.length_squared() > 0.0:
					for i: int in range(8):
						var corner: Vector3 = xf * aabb.get_endpoint(i)
						min_v = Vector3(minf(min_v.x, corner.x), minf(min_v.y, corner.y), minf(min_v.z, corner.z))
						max_v = Vector3(maxf(max_v.x, corner.x), maxf(max_v.y, corner.y), maxf(max_v.z, corner.z))
						has_aabb = true
				for s: int in range(mesh.get_surface_count()):
					var arrays: Array = mesh.surface_get_arrays(s)
					var indices: Variant = arrays[Mesh.ARRAY_INDEX]
					var verts: Variant = arrays[Mesh.ARRAY_VERTEX]
					if indices is PackedInt32Array and (indices as PackedInt32Array).size() > 0:
						tris += (indices as PackedInt32Array).size() / 3
					elif verts is PackedVector3Array:
						tris += (verts as PackedVector3Array).size() / 3

					var mat: Material = mi.get_active_material(s)
					if mat == null:
						mat = mesh.surface_get_material(s)
					if mat != null:
						mats[mat.get_instance_id()] = mat
						if mat is BaseMaterial3D:
							var bm: BaseMaterial3D = mat as BaseMaterial3D
							for tex: Texture2D in [bm.albedo_texture, bm.roughness_texture, bm.metallic_texture, bm.normal_texture]:
								if tex != null:
									max_tex = maxi(max_tex, maxi(tex.get_width(), tex.get_height()))

		for child: Node in n.get_children():
			stack.append([child, xf])

	var size: Vector3 = (max_v - min_v) if has_aabb else Vector3.ZERO
	return {
		"has_aabb": has_aabb,
		"min": min_v,
		"max": max_v,
		"size": size,
		"tris": tris,
		"mat_count": mats.size(),
		"max_tex": max_tex,
		"nodes": node_names,
		"anim_players": anim_players,
		"skeletons": skeletons,
	}


func _check_dims(label: String, actual: Vector3, expected: Vector3, tol: float) -> void:
	for axis: int in range(3):
		var exp_v: float = expected[axis]
		var act_v: float = actual[axis]
		if exp_v <= 0.0:
			continue
		var diff: float = absf(act_v - exp_v) / exp_v
		if diff > tol:
			_err("%s axis %d out of tolerance (%.1f%%): got %.4f m, expected %.4f m (±%.0f%%)" % [
				label, axis, diff * 100.0, act_v, exp_v, tol * 100.0
			])


func _check_products() -> void:
	var data: Variant = _load_json("res://data/products.json")
	if not (data is Dictionary):
		return
	var products: Array = (data as Dictionary).get("products", [])
	if products.size() < 62:
		_err("Expected >= 62 products in data/products.json, got %d" % products.size())
	print("Checking %d products..." % products.size())

	for item: Variant in products:
		var p: Dictionary = item as Dictionary
		var pid: String = str(p.get("id", ""))
		var vis: Dictionary = p.get("visual", {}) as Dictionary
		var kind: String = str(vis.get("kind", ""))
		if not UNIT_SIZES.has(kind):
			_err("Product %s has unknown visual.kind: %s" % [pid, kind])
			continue
		var expected: Vector3 = UNIT_SIZES[kind] as Vector3
		var path: String = "res://assets/products/%s.glb" % pid
		var root: Node3D = _load_glb_scene(path)
		if root == null:
			continue
		var st: Dictionary = _collect_stats(root)
		root.free()

		if not (st["has_aabb"] as bool):
			_err("Product %s has empty geometry" % pid)
			continue
		_check_dims("product:%s" % pid, st["size"] as Vector3, expected, TOLERANCE)
		var min_y: float = (st["min"] as Vector3).y
		if absf(min_y) > 0.015:
			_err("product:%s origin not at bottom centre (minY=%.4f)" % [pid, min_y])
		var tris: int = int(st["tris"])
		if tris > PRODUCT_MAX_TRIS:
			_err("product:%s triangle count %d > %d" % [pid, tris, PRODUCT_MAX_TRIS])
		var mc: int = int(st["mat_count"])
		if mc > PRODUCT_MAX_MATS:
			_err("product:%s material count %d > %d" % [pid, mc, PRODUCT_MAX_MATS])
		var mt: int = int(st["max_tex"])
		if mt > PRODUCT_MAX_TEX_PX:
			_err("product:%s texture dimension %d > %d px" % [pid, mt, PRODUCT_MAX_TEX_PX])


func _check_gltf_set(base_dir: String, specs: Dictionary, tag: String) -> void:
	print("Checking %d %s GLBs..." % [specs.size(), tag])
	for fname: String in specs.keys():
		var spec: Dictionary = specs[fname] as Dictionary
		var path: String = "%s/%s" % [base_dir, fname]
		var root: Node3D = _load_glb_scene(path)
		if root == null:
			continue
		var st: Dictionary = _collect_stats(root)
		root.free()

		if not (st["has_aabb"] as bool):
			_err("%s:%s has empty geometry" % [tag, fname])
			continue
		var tol: float = float(spec.get("tol", TOLERANCE))
		_check_dims("%s:%s" % [tag, fname], st["size"] as Vector3, spec["size"] as Vector3, tol)
		var min_y: float = (st["min"] as Vector3).y
		if absf(min_y) > 0.02:
			_err("%s:%s origin not at bottom centre (minY=%.4f)" % [tag, fname, min_y])
		var mc: int = int(st["mat_count"])
		if mc > PROP_MAX_MATS:
			_err("%s:%s material count %d > %d" % [tag, fname, mc, PROP_MAX_MATS])
		var mt: int = int(st["max_tex"])
		if mt > PROP_MAX_TEX_PX:
			_err("%s:%s texture dimension %d > %d px" % [tag, fname, mt, PROP_MAX_TEX_PX])

		var nodes: Dictionary = st["nodes"] as Dictionary
		for req_node: String in (spec.get("nodes", []) as Array):
			if not nodes.has(req_node):
				_err("%s:%s missing required child node '%s'" % [tag, fname, req_node])


func _check_textures() -> void:
	print("Checking %d PBR texture sets (%d V4 deco)..." % [REQUIRED_TEXTURES.size() + V4_DECO_TEXTURES.size(), V4_DECO_TEXTURES.size()])
	for name: String in REQUIRED_TEXTURES:
		for ch: String in ["albedo.png", "normal.png", "roughness.png"]:
			var p: String = "res://assets/textures/%s/%s" % [name, ch]
			if not FileAccess.file_exists(p):
				_err("Missing required texture: %s" % p)
	for name: String in V4_DECO_TEXTURES:
		for ch: String in ["albedo.png", "normal.png", "roughness.png", "ao.png"]:
			var p: String = "res://assets/textures/%s/%s" % [name, ch]
			if not FileAccess.file_exists(p):
				_err("Missing V4 decoration texture: %s" % p)


func _check_hdris() -> void:
	print("Checking %d HDRIs..." % REQUIRED_HDRIS.size())
	for p: String in REQUIRED_HDRIS:
		if not FileAccess.file_exists(p):
			_err("Missing required HDRI: %s" % p)
		else:
			var f: FileAccess = FileAccess.open(p, FileAccess.READ)
			if f == null or f.get_length() < 10000:
				_err("HDRI file looks empty/corrupt: %s" % p)


func _check_characters() -> void:
	print("Checking characters and manifest...")
	var m: Variant = _load_json("res://assets/characters/manifest.json")
	if not (m is Dictionary):
		return
	var manifest: Dictionary = m as Dictionary
	var models: Array = manifest.get("models", []) as Array
	var anims: Dictionary = manifest.get("anims", {}) as Dictionary
	var heights: Dictionary = manifest.get("heights", {}) as Dictionary
	var expected_h: float = float(manifest.get("height_m", 1.75))

	if models.size() < 6:
		_err("characters/manifest.json must list >= 6 models, got %d" % models.size())
	for req_key: String in ["idle", "walk", "pick", "talk"]:
		if not anims.has(req_key) or str(anims[req_key]).is_empty():
			_err("characters/manifest.json missing anim mapping '%s'" % req_key)

	var check_paths: Array[String] = []
	for mp: Variant in models:
		check_paths.append(str(mp))
	var cashier_path: String = str(manifest.get("cashier", ""))
	if not cashier_path.is_empty() and not check_paths.has(cashier_path):
		check_paths.append(cashier_path)
	var staff_dict: Dictionary = manifest.get("staff", {}) as Dictionary
	for role: String in staff_dict.keys():
		var sp: String = str(staff_dict[role])
		if not sp.is_empty() and not check_paths.has(sp):
			check_paths.append(sp)

	for path: String in check_paths:
		var root: Node3D = _load_glb_scene(path)
		if root == null:
			continue
		var st: Dictionary = _collect_stats(root)
		var aps: Array = st["anim_players"] as Array
		var skels: Array = st["skeletons"] as Array
		if skels.is_empty():
			_err("character %s missing Skeleton3D" % path)
		if aps.is_empty():
			_err("character %s missing AnimationPlayer" % path)
		else:
			var ap: AnimationPlayer = aps[0] as AnimationPlayer
			var anim_list: PackedStringArray = ap.get_animation_list()
			for req_key: String in ["idle", "walk", "pick", "talk"]:
				var aname: String = str(anims.get(req_key, ""))
				if not aname.is_empty() and not anim_list.has(aname):
					_err("character %s AnimationPlayer missing '%s' (has: %s)" % [path, aname, str(anim_list)])
		var act_h: float = (st["size"] as Vector3).y
		var char_exp_h: float = float(heights.get(path, expected_h))
		if absf(act_h - char_exp_h) / char_exp_h > TOLERANCE:
			_err("character %s height %.3f m differs from %.3f m by > 5%%" % [path, act_h, char_exp_h])
		root.free()


func _check_seasonal() -> void:
	print("Checking seasonal dressing manifest, GLBs, and posters...")
	var m: Variant = _load_json("res://assets/seasonal/manifest.json")
	if not (m is Dictionary):
		return
	var manifest: Dictionary = m as Dictionary
	var checked_frames: Dictionary = {}
	for season_key: String in manifest.keys():
		var entry: Dictionary = manifest[season_key] as Dictionary
		var poster_path: String = str(entry.get("poster", ""))
		if poster_path.is_empty() or not FileAccess.file_exists(poster_path):
			_err("seasonal:%s missing poster: %s" % [season_key, poster_path])
		var frame_path: String = str(entry.get("poster_frame", ""))
		if not frame_path.is_empty() and not checked_frames.has(frame_path):
			checked_frames[frame_path] = true
			var froot: Node3D = _load_glb_scene(frame_path)
			if froot != null:
				var fst: Dictionary = _collect_stats(froot)
				froot.free()
				_check_dims("seasonal:poster_frame", fst["size"] as Vector3, Vector3(0.76, 1.12, 0.05), TOLERANCE)
				if absf((fst["min"] as Vector3).y) > 0.02:
					_err("seasonal:poster_frame origin not at bottom centre (minY=%.4f)" % (fst["min"] as Vector3).y)
				if not (fst["nodes"] as Dictionary).has("canvas"):
					_err("seasonal:poster_frame missing child node 'canvas'")
		for prop_v: Variant in (entry.get("props", []) as Array):
			var prop: Dictionary = prop_v as Dictionary
			var ppath: String = str(prop.get("path", ""))
			var sz_arr: Array = prop.get("size", []) as Array
			var root: Node3D = _load_glb_scene(ppath)
			if root == null:
				continue
			var st: Dictionary = _collect_stats(root)
			root.free()
			if not (st["has_aabb"] as bool):
				_err("seasonal:%s has empty geometry" % ppath)
				continue
			if sz_arr.size() == 3:
				_check_dims("seasonal:%s" % ppath, st["size"] as Vector3, Vector3(float(sz_arr[0]), float(sz_arr[1]), float(sz_arr[2])), TOLERANCE)
			if absf((st["min"] as Vector3).y) > 0.02:
				_err("seasonal:%s origin not at bottom centre (minY=%.4f)" % [ppath, (st["min"] as Vector3).y])
			if int(st["mat_count"]) > PROP_MAX_MATS:
				_err("seasonal:%s material count %d > %d" % [ppath, int(st["mat_count"]), PROP_MAX_MATS])
			if int(st["max_tex"]) > PROP_MAX_TEX_PX:
				_err("seasonal:%s texture dimension %d > %d px" % [ppath, int(st["max_tex"]), PROP_MAX_TEX_PX])


func _check_decorations() -> void:
	print("Checking decorations manifest, posters, and deco props...")
	var m: Variant = _load_json("res://assets/decorations/manifest.json")
	if not (m is Dictionary):
		return
	var manifest: Dictionary = m as Dictionary
	for poster_v: Variant in (manifest.get("posters", []) as Array):
		var poster: Dictionary = poster_v as Dictionary
		var ppath: String = str(poster.get("path", ""))
		if ppath.is_empty() or not FileAccess.file_exists(ppath):
			_err("decoration poster missing: %s" % ppath)
	var deco_props: Array = manifest.get("deco_props", []) as Array
	for prop_v: Variant in deco_props:
		var prop: Dictionary = prop_v as Dictionary
		var ppath: String = str(prop.get("path", ""))
		var sz_arr: Array = prop.get("size", []) as Array
		var root: Node3D = _load_glb_scene(ppath)
		if root == null:
			continue
		var st: Dictionary = _collect_stats(root)
		root.free()
		if not (st["has_aabb"] as bool):
			_err("deco_prop:%s has empty geometry" % ppath)
			continue
		if sz_arr.size() == 3:
			_check_dims("deco_prop:%s" % ppath, st["size"] as Vector3, Vector3(float(sz_arr[0]), float(sz_arr[1]), float(sz_arr[2])), TOLERANCE)
		if absf((st["min"] as Vector3).y) > 0.02:
			_err("deco_prop:%s origin not at bottom centre (minY=%.4f)" % [ppath, (st["min"] as Vector3).y])
		if int(st["mat_count"]) > PROP_MAX_MATS:
			_err("deco_prop:%s material count %d > %d" % [ppath, int(st["mat_count"]), PROP_MAX_MATS])
		if int(st["max_tex"]) > PROP_MAX_TEX_PX:
			_err("deco_prop:%s texture dimension %d > %d px" % [ppath, int(st["max_tex"]), PROP_MAX_TEX_PX])
		var imp_path: String = ppath + ".import"
		if not FileAccess.file_exists(imp_path):
			_err("deco_prop:%s missing import file: %s" % [ppath, imp_path])
		else:
			var imp_txt: String = FileAccess.get_file_as_string(imp_path)
			if not imp_txt.contains("gltf/embedded_image_handling=2"):
				_err("deco_prop:%s must use gltf/embedded_image_handling=2" % imp_path)
		var dir_p: String = ppath.get_base_dir()
		var stem: String = ppath.get_file().get_basename()
		var d: DirAccess = DirAccess.open(dir_p)
		if d != null:
			d.list_dir_begin()
			var fn: String = d.get_next()
			while not fn.is_empty():
				if not d.current_is_dir() and fn.begins_with(stem + "_") and (fn.ends_with(".png") or fn.ends_with(".png.import")):
					_err("deco_prop:%s has extracted sidecar file: %s/%s" % [ppath, dir_p, fn])
				fn = d.get_next()
			d.list_dir_end()


func _check_ui_icons() -> void:
	print("Checking V5 UI icon pack and icons.json manifest...")
	var m: Variant = _load_json("res://assets/ui/icons/icons.json")
	if not (m is Dictionary):
		return
	var icons: Dictionary = m as Dictionary
	var req_keys: Array[String] = [
		"app_today", "app_stock", "app_prices", "app_staff", "app_promotions",
		"app_finance", "app_achievements", "app_reviews", "app_news",
		"tip_card", "challenges", "alert", "wish_list", "highlights",
	]
	var ach_raw: Variant = _load_json("res://data/achievements.json")
	if ach_raw is Array:
		for item: Variant in (ach_raw as Array):
			var aid: String = str((item as Dictionary).get("id", ""))
			if not aid.is_empty() and not req_keys.has(aid):
				req_keys.append(aid)
	for rk: String in req_keys:
		if not icons.has(rk):
			_err("assets/ui/icons/icons.json missing required key: %s" % rk)
	for k: String in icons.keys():
		var ipath: String = str(icons[k])
		if not FileAccess.file_exists(ipath):
			_err("ui_icon:%s missing file: %s" % [k, ipath])
			continue
		var abs_path: String = ProjectSettings.globalize_path(ipath)
		var img: Image = Image.load_from_file(abs_path)
		if img == null or img.is_empty():
			_err("ui_icon:%s failed to load image: %s" % [k, ipath])
			continue
		if img.get_width() != 64 or img.get_height() != 64:
			_err("ui_icon:%s wrong size %dx%d (expected 64x64)" % [k, img.get_width(), img.get_height()])


func _check_ui_audio() -> void:
	print("Checking V5 UI audio cues...")
	var m: Variant = _load_json("res://assets/audio/manifest.json")
	if not (m is Dictionary):
		return
	var manifest: Dictionary = m as Dictionary
	for sname: String in ["tip_pop", "challenge_complete", "cash_reward", "alert_ping"]:
		var apath: String = "res://assets/audio/ui/%s.ogg" % sname
		if not FileAccess.file_exists(apath):
			_err("Missing V5 UI audio file: %s" % apath)
		if not manifest.has(sname):
			_err("assets/audio/manifest.json missing V5 UI audio entry: %s" % sname)


func _list_files_recursive(dir_path: String, out: PackedStringArray) -> void:
	var d: DirAccess = DirAccess.open(dir_path)
	if d == null:
		return
	var glb_stems: PackedStringArray = []
	var entries: Array[Array] = []
	d.list_dir_begin()
	var name: String = d.get_next()
	while not name.is_empty():
		if not name.begins_with("."):
			var is_dir: bool = d.current_is_dir()
			entries.append([name, is_dir])
			if not is_dir and name.ends_with(".glb"):
				glb_stems.append(name.get_basename())
		name = d.get_next()
	d.list_dir_end()

	for e: Array in entries:
		var ename: String = str(e[0])
		var is_dir: bool = bool(e[1])
		var full: String = "%s/%s" % [dir_path, ename]
		if is_dir:
			_list_files_recursive(full, out)
		else:
			if ename.ends_with(".import") or ename.ends_with(".uid"):
				continue
			# Godot 4.x extracts embedded GLB PNGs next to the .glb during --import
			if ename.ends_with(".png") and _is_godot_extracted_glb_tex(ename, glb_stems):
				continue
			out.append(full)


func _is_godot_extracted_glb_tex(filename: String, glb_stems: PackedStringArray) -> bool:
	for stem: String in glb_stems:
		if filename.begins_with(stem + "_"):
			return true
	return false


func _check_sources_coverage() -> void:
	print("Checking docs/SOURCES.md coverage for all files in assets/...")
	if not FileAccess.file_exists("res://docs/SOURCES.md"):
		_err("Missing docs/SOURCES.md")
		return
	var sources_txt: String = FileAccess.get_file_as_string("res://docs/SOURCES.md")
	# Extract backtick-quoted path tokens from SOURCES.md
	var patterns: PackedStringArray = []
	var re: RegEx = RegEx.new()
	re.compile("`([^`]+)`")
	for m: RegExMatch in re.search_all(sources_txt):
		var tok: String = m.get_string(1).strip_edges()
		if tok.begins_with("assets/"):
			patterns.append(tok)

	var all_files: PackedStringArray = []
	_list_files_recursive("res://assets", all_files)
	var uncovered: int = 0
	for res_f: String in all_files:
		var rel: String = res_f.trim_prefix("res://")
		var matched: bool = false
		for pat: String in patterns:
			if rel == pat or rel.match(pat):
				matched = true
				break
		if not matched:
			_err("Asset not listed in docs/SOURCES.md: %s" % rel)
			uncovered += 1
	print("Checked %d asset files against %d SOURCES.md path entries (%d uncovered)." % [
		all_files.size(), patterns.size(), uncovered
	])
