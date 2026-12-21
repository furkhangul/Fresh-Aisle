class_name Quality
extends RefCounted
## Graphics tiers. Stored values keep their old meaning (0 Low, 1 Medium, 2 High); 3 is the
## new "Performance" tier for older machines. The settings menu lists them as ORDER.

const PERFORMANCE := 3
const ORDER := [3, 0, 1, 2]    # menu order, lowest cost first

static var level := 2


static func apply(q: int, root: Window, env: Environment) -> void:
	level = q
	var perf := q == PERFORMANCE
	if root:
		root.msaa_3d = Viewport.MSAA_4X if q == 2 else (Viewport.MSAA_2X if q == 1 else Viewport.MSAA_DISABLED)
		root.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA if (q == 0 or perf) else Viewport.SCREEN_SPACE_AA_DISABLED
		root.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR if perf else Viewport.SCALING_3D_MODE_BILINEAR
		root.scaling_3d_scale = [0.75, 0.9, 1.0, 0.67][q]
	# SSAO is cheap at low quality; SSIL only at High and at half resolution (it was ~10 ms on M1).
	RenderingServer.environment_set_ssao_quality(RenderingServer.ENV_SSAO_QUALITY_LOW if q == 1 else RenderingServer.ENV_SSAO_QUALITY_MEDIUM, true, 0.5, 2, 50, 300)
	RenderingServer.environment_set_ssil_quality(RenderingServer.ENV_SSIL_QUALITY_VERY_LOW, true, 0.5, 4, 50, 300)
	RenderingServer.directional_soft_shadow_filter_set_quality(RenderingServer.SHADOW_QUALITY_SOFT_LOW if q >= 1 and not perf else RenderingServer.SHADOW_QUALITY_HARD)
	RenderingServer.positional_soft_shadow_filter_set_quality(RenderingServer.SHADOW_QUALITY_SOFT_VERY_LOW if q >= 1 and not perf else RenderingServer.SHADOW_QUALITY_HARD)
	if env:
		env.ssao_enabled = q == 1 or q == 2
		env.ssil_enabled = q == 2
		env.glow_enabled = not perf
		env.sdfgi_enabled = false


## Does the tier have the extras (reflection probe, light shafts, puddle reflections)?
static func fancy() -> bool:
	return level != PERFORMANCE and level != 0
