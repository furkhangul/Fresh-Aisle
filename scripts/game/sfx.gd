class_name Sfx
extends Node
## Audio manager: pooled one-shots (2D/3D), ambience loops and the in-store radio.
## Reads assets/audio/manifest.json (agy, TECH §7); silently skips sounds that do not exist yet.

static var inst: Sfx

var _manifest: Dictionary = {}
var _streams: Dictionary = {}
var _pool3d: Array[AudioStreamPlayer3D] = []
var _pool2d: Array[AudioStreamPlayer] = []
var _amb: Dictionary = {}          # name -> AudioStreamPlayer (or 3D)
var _amb_target: Dictionary = {}   # name -> last requested volume_db
var _amb_tween: Dictionary = {}    # name -> running fade
var radio: AudioStreamPlayer3D
var _radio_tracks: PackedStringArray = []
var _radio_i := 0
var _since_jingle := 0


func _ready() -> void:
	inst = self
	process_mode = Node.PROCESS_MODE_ALWAYS
	for bus in ["SFX", "Ambience", "Music", "UI"]:
		if AudioServer.get_bus_index(bus) == -1:
			AudioServer.add_bus()
			var i := AudioServer.bus_count - 1
			AudioServer.set_bus_name(i, bus)
			AudioServer.set_bus_send(i, "Master")
	var mf := FileAccess.open("res://assets/audio/manifest.json", FileAccess.READ)
	if mf:
		var d: Variant = JSON.parse_string(mf.get_as_text())
		if d is Dictionary:
			_manifest = d
	for i in 20:
		var p := AudioStreamPlayer3D.new()
		p.bus = "SFX"
		p.unit_size = 4.0
		p.max_distance = 30.0
		add_child(p)
		_pool3d.append(p)
	for i in 8:
		var q := AudioStreamPlayer.new()
		q.bus = "UI"
		add_child(q)
		_pool2d.append(q)
	for k: String in _manifest:
		if k.begins_with("radio_") and k != "radio_jingle":
			_radio_tracks.append(k)
	if _radio_tracks.is_empty():
		var dir := DirAccess.open("res://assets/audio/music")
		if dir:
			for f in dir.get_files():
				if f.begins_with("radio_") and f.ends_with(".ogg") and not f.begins_with("radio_jingle"):
					_radio_tracks.append(f.get_basename())
	_radio_tracks.sort()


func _stream(sname: String) -> AudioStream:
	if _streams.has(sname):
		return _streams[sname]
	var path := ""
	if _manifest.has(sname):
		path = _manifest[sname].get("path", "")
	else:
		for sub in ["sfx", "amb", "music"]:
			var p := "res://assets/audio/%s/%s.ogg" % [sub, sname]
			if ResourceLoader.exists(p):
				path = p
				break
	var s: AudioStream = null
	if path != "" and ResourceLoader.exists(path):
		s = load(path) as AudioStream
	_streams[sname] = s
	return s


func _vol(sname: String) -> float:
	return float(_manifest.get(sname, {}).get("volume_db", 0.0))


## True when a sound of that name exists (so callers can fall back to another).
static func has(sname: String) -> bool:
	return inst != null and inst._stream(sname) != null


static func play(sname: String, pos: Vector3 = Vector3.INF, db: float = 0.0, pitch_jitter: float = 0.06) -> void:
	if inst == null:
		return
	var s := inst._stream(sname)
	if s == null:
		return
	var pitch := 1.0 + randf_range(-pitch_jitter, pitch_jitter)
	if pos == Vector3.INF:
		for p in inst._pool2d:
			if not p.playing:
				p.stream = s
				p.volume_db = db + inst._vol(sname)
				p.pitch_scale = pitch
				p.play()
				return
		return
	for p in inst._pool3d:
		if not p.playing:
			p.stream = s
			p.global_position = pos
			p.volume_db = db + inst._vol(sname)
			p.pitch_scale = pitch
			p.play()
			return


static func play_random(prefix: String, count: int, pos: Vector3 = Vector3.INF, db: float = 0.0) -> void:
	play("%s_%d" % [prefix, randi_range(1, count)], pos, db)


## Start/adjust a looping ambience. db <= -60 stops it.
static func ambience(sname: String, db: float, pos: Vector3 = Vector3.INF) -> void:
	if inst == null:
		return
	var p: Node = inst._amb.get(sname)
	if db <= -60.0:
		if p:
			p.set("playing", false)
		inst._amb_target.erase(sname)
		return
	# Callers may ask every frame: only start a fade when the target really changes.
	if p and p.get("playing") and absf(float(inst._amb_target.get(sname, 999.0)) - db) < 0.5:
		return
	inst._amb_target[sname] = db
	if p == null:
		var s := inst._stream(sname)
		if s == null:
			return
		if s is AudioStreamOggVorbis:
			(s as AudioStreamOggVorbis).loop = true
		if pos == Vector3.INF:
			var a := AudioStreamPlayer.new()
			a.stream = s
			a.bus = "Ambience"
			inst.add_child(a)
			p = a
		else:
			var b := AudioStreamPlayer3D.new()
			b.stream = s
			b.bus = "Ambience"
			b.unit_size = 3.0
			b.max_distance = 12.0
			inst.add_child(b)
			b.global_position = pos
			p = b
		inst._amb[sname] = p
	var target := db + inst._vol(sname)
	var cur: float = p.get("volume_db")
	if not p.get("playing"):
		p.set("volume_db", -40.0)
		p.call("play")
		cur = -40.0
	var old: Tween = inst._amb_tween.get(sname)
	if old and old.is_valid():
		old.kill()
	var tw := inst.create_tween()
	tw.tween_property(p, "volume_db", target, 1.5).from(cur)
	inst._amb_tween[sname] = tw


## Silence every ambience loop (main menu, loading).
static func stop_all_ambience() -> void:
	if inst == null:
		return
	for k: String in inst._amb.keys():
		ambience(k, -80.0)


func start_radio(at: Vector3) -> void:
	if radio == null:
		radio = AudioStreamPlayer3D.new()
		radio.bus = "Music"
		radio.unit_size = 9.0
		radio.max_distance = 40.0
		radio.volume_db = -9.0
		add_child(radio)
		radio.finished.connect(_next_track)
	radio.global_position = at
	if not radio.playing:
		_next_track()


func stop_radio() -> void:
	if radio:
		radio.stop()


func _next_track() -> void:
	if _radio_tracks.is_empty():
		return
	var name_: String
	_since_jingle += 1
	if _since_jingle > 2 and _stream("radio_jingle") != null:
		_since_jingle = 0
		name_ = "radio_jingle"
	else:
		name_ = _radio_tracks[_radio_i % _radio_tracks.size()]
		_radio_i += 1
	var s := _stream(name_)
	if s is AudioStreamOggVorbis:
		(s as AudioStreamOggVorbis).loop = false
	radio.stream = s
	radio.play()
