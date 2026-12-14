"""The Green Computer launch film: every 3D shot, built and rendered in Blender (EEVEE).

Run:  blender -b --factory-startup -P blender/film.py -- [--start N] [--end N] [--preview]
Frames go to blender/frames/f_####.png (existing frames are skipped, so runs can resume).
Timeline (30 fps, 1080x1080):
  S1   1-120  macro across the die                "Every AI model runs on silicon."
  S2 121-225  the cores heat up                   "Silicon gets hot."
  S3 226-315  power runs in along the traces      "It draws power."
  S4 316-390  top-down, a few cores busy          "And most of it sits idle."
  S5 391-495  the model lattice lands, all green  "What if software and silicon were designed as one?"
  S6 496-585  hero: the real logo in 3D           "The Green Computer"
  S7 586-765  real app screens as glass panels    "Describe it. Predict the heat. Fix it before you build."
  S8 766-900  end card background                 tagline, beta, URL (HTML overlay)
"""
import bpy, bmesh, math, sys, os
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def arg(name, default=None):
    return ARGS[ARGS.index(name) + 1] if name in ARGS else default
PREVIEW = "--preview" in ARGS

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 30
sc.frame_start, sc.frame_end = 1, 900
sc.render.resolution_x = sc.render.resolution_y = 1080
sc.render.resolution_percentage = 50 if PREVIEW else 100
sc.render.engine = "BLENDER_EEVEE_NEXT"
ee = sc.eevee
ee.taa_render_samples = 16 if PREVIEW else 32
for k, v in (("use_raytracing", True), ("use_shadows", True), ("shadow_ray_count", 2), ("use_fast_gi", True)):
    try: setattr(ee, k, v)
    except Exception: pass
sc.render.use_motion_blur = True
try: sc.render.motion_blur_shutter = 0.4
except Exception: pass
sc.view_settings.view_transform = "AgX"
for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
    try: sc.view_settings.look = look; break
    except Exception: pass
sc.render.image_settings.file_format = "PNG"
OUT = os.path.join(ROOT, "blender", "preview" if PREVIEW else "frames", "f_")
sc.render.filepath = OUT
sc.render.use_overwrite = False
sc.render.use_placeholder = True

world = bpy.data.worlds.new("World"); sc.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.004, 0.005, 0.005, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 1.0

# ---------- helpers ----------
def hexrgb(h):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c) + (1.0,)

def pinput(bsdf, *names):
    for n in names:
        if n in bsdf.inputs: return bsdf.inputs[n]
    return None

def material(name, color, metallic=0.0, rough=0.5, coat=0.0, film=0.0, emit=None, strength=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hexrgb(color) if isinstance(color, str) else color
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if coat and pinput(b, "Coat Weight"): b.inputs["Coat Weight"].default_value = coat
    if film and pinput(b, "Thin Film Thickness"):
        b.inputs["Thin Film Thickness"].default_value = film
        if pinput(b, "Thin Film IOR"): b.inputs["Thin Film IOR"].default_value = 1.6
    if emit:
        pinput(b, "Emission Color", "Emission").default_value = hexrgb(emit) if isinstance(emit, str) else emit
        b.inputs["Emission Strength"].default_value = strength
    return m

def key(sock_owner, path, value, frame, interp=None):
    setattr(sock_owner, path, value) if not hasattr(sock_owner, "default_value") or path != "default_value" else None
    if path == "default_value": sock_owner.default_value = value
    sock_owner.keyframe_insert(path, frame=frame)

def emit_keys(mat, frames_values):
    b = mat.node_tree.nodes["Principled BSDF"]; s = b.inputs["Emission Strength"]
    for f, v in frames_values: s.default_value = v; s.keyframe_insert("default_value", frame=f)

def color_keys(mat, frames_colors):
    b = mat.node_tree.nodes["Principled BSDF"]; s = pinput(b, "Emission Color", "Emission")
    for f, c in frames_colors: s.default_value = hexrgb(c); s.keyframe_insert("default_value", frame=f)

def cube(name, size, loc, mat, bevel=0.0, segs=3):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object; o.name = name; o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        md = o.modifiers.new("bevel", "BEVEL"); md.width = bevel; md.segments = segs; md.limit_method = "ANGLE"
    o.data.materials.append(mat)
    return o

def visible(objs, ranges):
    """hide_render keyed so the objects only render inside the given frame ranges."""
    for o in objs:
        o.hide_render = True; o.keyframe_insert("hide_render", frame=1)
        for a, b in ranges:
            o.hide_render = False; o.keyframe_insert("hide_render", frame=a)
            o.hide_render = True; o.keyframe_insert("hide_render", frame=b + 1)
        for fc in (o.animation_data.action.fcurves if o.animation_data and o.animation_data.action else []):
            for kp in fc.keyframe_points: kp.interpolation = "CONSTANT"

def area_light(name, loc, size, energy, color="#ffffff", size_y=None, rot=None, target=None):
    d = bpy.data.lights.new(name, "AREA"); d.energy = energy; d.color = hexrgb(color)[:3]
    d.shape = "RECTANGLE" if size_y else "SQUARE"; d.size = size
    if size_y: d.size_y = size_y
    o = bpy.data.objects.new(name, d); sc.collection.objects.link(o); o.location = loc
    if target is not None:
        t = o.constraints.new("TRACK_TO"); t.target = target; t.track_axis = "TRACK_NEGATIVE_Z"; t.up_axis = "UP_Y"
    elif rot: o.rotation_euler = rot
    return o

def empty(name, loc):
    e = bpy.data.objects.new(name, None); sc.collection.objects.link(e); e.location = loc; return e

def camera(name, lens, fstop, focus_obj):
    d = bpy.data.cameras.new(name); d.lens = lens; d.sensor_fit = "HORIZONTAL"; d.sensor_width = 36
    d.dof.use_dof = True; d.dof.aperture_fstop = fstop; d.dof.focus_object = focus_obj
    o = bpy.data.objects.new(name, d); sc.collection.objects.link(o)
    t = o.constraints.new("TRACK_TO"); t.target = focus_obj; t.track_axis = "TRACK_NEGATIVE_Z"; t.up_axis = "UP_Y"
    return o

def move(obj, frames_locs):
    for f, loc in frames_locs: obj.location = loc; obj.keyframe_insert("location", frame=f)

def shot(cam, frame):
    m = sc.timeline_markers.new(cam.name, frame=frame); m.camera = cam

# ======================================================================
# THE CHIP (S1-S5), at the origin
# ======================================================================
chip_objs = []
pcb = material("pcb", "#0d1712", 0.0, 0.42, coat=0.3)
substrate = cube("substrate", (4.0, 4.0, 0.12), (0, 0, 0.06), pcb, bevel=0.02); chip_objs.append(substrate)

die_mat = material("die", "#20242c", 0.85, 0.24, film=320)
# micro detail on the die: a fine brick bump
nt = die_mat.node_tree; b = nt.nodes["Principled BSDF"]
brick = nt.nodes.new("ShaderNodeTexBrick"); brick.inputs["Scale"].default_value = 60; brick.inputs["Mortar Size"].default_value = 0.04
bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.12
nt.links.new(brick.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
die = cube("die", (2.4, 2.4, 0.08), (0, 0, 0.16), die_mat, bevel=0.012); chip_objs.append(die)

CORE_XY = [-0.825, -0.275, 0.275, 0.825]
cores, core_mats = [], []
for r in range(4):
    for c in range(4):
        m = material("core%d" % (r * 4 + c), "#2a2f38", 0.7, 0.22, film=260, emit="#ff5a14", strength=0.0)
        o = cube("core%d" % (r * 4 + c), (0.42, 0.42, 0.024), (CORE_XY[c], -CORE_XY[r], 0.212), m, bevel=0.006)
        cores.append(o); core_mats.append(m); chip_objs.append(o)

# copper traces with travelling pulses (S3)
trace_mat = material("trace", "#b87333", 1.0, 0.28, emit="#ffb55a", strength=0.0)
tn = trace_mat.node_tree; tb = tn.nodes["Principled BSDF"]
tc = tn.nodes.new("ShaderNodeTexCoord"); mp = tn.nodes.new("ShaderNodeMapping")
wave = tn.nodes.new("ShaderNodeTexWave"); wave.wave_type = "BANDS"; wave.bands_direction = "X"; wave.wave_profile = "SAW"
wave.inputs["Scale"].default_value = 2.2
ramp = tn.nodes.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].position = 0.82; ramp.color_ramp.elements[1].position = 0.97
gain = tn.nodes.new("ShaderNodeMath"); gain.operation = "MULTIPLY"; gain.inputs[1].default_value = 0.0
tn.links.new(tc.outputs["Generated"], mp.inputs["Vector"]); tn.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
tn.links.new(wave.outputs["Fac"], ramp.inputs["Fac"]); tn.links.new(ramp.outputs["Color"], gain.inputs[0])
tn.links.new(gain.outputs[0], tb.inputs["Emission Strength"])
for f, v in ((1, 0), (226, 0), (236, 16), (300, 16), (318, 0)):
    gain.inputs[1].default_value = v; gain.inputs[1].keyframe_insert("default_value", frame=f)
for f, v in ((226, 0.0), (315, -2.4)):
    mp.inputs["Location"].default_value[0] = v; mp.inputs["Location"].keyframe_insert("default_value", index=0, frame=f)
for fc in tn.animation_data.action.fcurves:
    if "Location" in fc.data_path or "inputs[1]" in fc.data_path:
        for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
for side in range(4):
    for k in range(9):
        off = -0.96 + k * 0.24
        bpy.ops.mesh.primitive_cube_add(size=1)
        t = bpy.context.active_object; t.name = "trace%d_%d" % (side, k)
        t.scale = (0.78, 0.026, 0.006); bpy.ops.object.transform_apply(scale=True)
        ang = side * math.pi / 2
        # strip runs from the die edge (1.2) outwards to 1.98, length along local X
        d = 1.59
        t.location = (d * math.cos(ang) - off * math.sin(ang), d * math.sin(ang) + off * math.cos(ang), 0.123)
        t.rotation_euler = (0, 0, ang)
        t.data.materials.append(trace_mat); chip_objs.append(t)
# small parts on the substrate corners
cap_mat = material("cap", "#a8814f", 0.0, 0.5); pin_mat = material("pin", "#cfd3d8", 1.0, 0.3)
for sx in (-1, 1):
    for sy in (-1, 1):
        for k in range(3):
            x, y = sx * (1.55 + 0.0), sy * (1.45 - k * 0.16)
            chip_objs.append(cube("cap", (0.1, 0.05, 0.05), (x, y, 0.145), cap_mat, bevel=0.005))
            chip_objs.append(cube("capend", (0.02, 0.052, 0.052), (x - 0.055, y, 0.145), pin_mat))
            chip_objs.append(cube("capend", (0.02, 0.052, 0.052), (x + 0.055, y, 0.145), pin_mat))

# core light per shot
HOT = {5, 6, 9, 10}
for i, m in enumerate(core_mats):
    r, c = divmod(i, 4)
    dist = math.hypot(c - 1.5, r - 1.5)
    hot = 22 if i in HOT else max(3.0, 14 - dist * 5)
    keys = [(1, 0), (128, 0), (195, hot), (226, hot), (244, 1.0), (315, 1.0), (318, 0)]
    keys += [(326, 0)] + ([(336, 12), (390, 12)] if i in (1, 6, 11) else [(390, 0)])
    keys += [(430, 0), (440, 9), (495, 9)]
    emit_keys(m, keys)
    color_keys(m, [(1, "#ff5a14"), (226, "#ff5a14"), (316, "#ff9a2e"), (430, "#ff9a2e"), (431, "#4cbb17")])

# the model lattice (S5): 16 nodes, 48 links, lands on the cores and turns green
net = empty("net", (0.45, -0.35, 1.5)); net.rotation_euler = (0.25, -0.15, math.radians(38))
node_mat = material("node", "#f4efe3", 0.0, 0.3, emit="#f4efe3", strength=2.0)
link_mat = material("link", "#f4efe3", 0.0, 0.3, emit="#f4efe3", strength=1.2)
emit_keys(node_mat, [(391, 2.0), (432, 2.0), (440, 14)]); color_keys(node_mat, [(432, "#f4efe3"), (438, "#4cbb17")])
emit_keys(link_mat, [(391, 1.2), (432, 1.2), (440, 7)]); color_keys(link_mat, [(432, "#f4efe3"), (438, "#4cbb17")])
net_objs = []
pts = {}
for ci, x in enumerate(CORE_XY):
    for ri, y in enumerate(CORE_XY):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.055, location=(x, y, 0), segments=24, ring_count=12)
        s = bpy.context.active_object; s.data.materials.append(node_mat); s.parent = net; net_objs.append(s); pts[(ci, ri)] = Vector((x, y, 0))
for ci in range(3):
    for a in range(4):
        for bb in range(4):
            p1, p2 = pts[(ci, a)], pts[(ci + 1, bb)]
            mid = (p1 + p2) / 2; vec = p2 - p1
            bpy.ops.mesh.primitive_cylinder_add(radius=0.008, depth=vec.length, location=mid, vertices=8)
            cy = bpy.context.active_object
            cy.rotation_mode = "QUATERNION"; cy.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(vec.normalized())
            cy.data.materials.append(link_mat); cy.parent = net; net_objs.append(cy)
for f, loc, rot in ((391, (0.45, -0.35, 1.5), (0.25, -0.15, math.radians(38))), (402, (0.45, -0.35, 1.5), (0.25, -0.15, math.radians(38))),
                    (436, (0, 0, 0.27), (0, 0, 0))):
    net.location = loc; net.rotation_euler = rot
    net.keyframe_insert("location", frame=f); net.keyframe_insert("rotation_euler", frame=f)
visible([net] + net_objs, [(391, 495)])
visible(chip_objs, [(1, 495)])

# chip lights
chip_t = empty("chip_target", (0, 0, 0.2))
key_l = area_light("chip_key", (0.6, -2.2, 4.0), 3.0, 260, "#f2f4ff", target=chip_t)
rim_l = area_light("chip_rim", (-0.5, 3.4, 1.4), 3.0, 220, "#ffe2c0", target=chip_t)
sweep = area_light("chip_sweep", (-4, -1.5, 1.6), 6.0, 700, "#ffffff", size_y=0.25, target=chip_t)
key_l.data.energy = 70; key_l.data.keyframe_insert("energy", frame=120)
key_l.data.energy = 260; key_l.data.keyframe_insert("energy", frame=121)
rim_l.data.energy = 35; rim_l.data.keyframe_insert("energy", frame=120)
rim_l.data.energy = 220; rim_l.data.keyframe_insert("energy", frame=121)
sweep.data.energy = 60; sweep.data.keyframe_insert("energy", frame=120)
sweep.data.energy = 600; sweep.data.keyframe_insert("energy", frame=121)
move(sweep, [(1, (-4, -1.5, 1.6)), (120, (4, -1.5, 1.6)), (391, (-4, -1.8, 2.4)), (495, (4, -1.8, 2.4))])
for L in (key_l, rim_l, sweep): visible([L], [(1, 495)])

# ======================================================================
# THE LOGO (S6, S8), at x = 50: the real mark, rebuilt from its SVG shapes
# ======================================================================
LX = 50.0
K = 0.1  # svg unit -> metres
def svg(x, y, z=0.0): return (LX + (x - 16) * K, 0.0 + (z), (16 - y) * K)  # mark stands upright, facing -Y

logo = empty("logo", (LX, 0, 0))
def rounded_rect_pts(x0, y0, x1, y1, r, seg=10):
    out = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for s in range(seg + 1):
            a = math.radians(a0 + 90 * s / seg); out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return out
# tile: 30x30, rx 7, 0.4 m deep, bevelled
tile_mat = material("tile", "#4cbb17", 0.0, 0.22, coat=0.8)
me = bpy.data.meshes.new("tile"); bm = bmesh.new()
vs = [bm.verts.new(((x - 16) * K, -0.2, (16 - y) * K)) for x, y in rounded_rect_pts(1, 1, 31, 31, 7)]
f = bm.faces.new(vs); ext = bmesh.ops.extrude_face_region(bm, geom=[f])
for v in [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]: v.co.y += 0.4
bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
tile = bpy.data.objects.new("tile", me); sc.collection.objects.link(tile); tile.data.materials.append(tile_mat)
bv = tile.modifiers.new("bevel", "BEVEL"); bv.width = 0.07; bv.segments = 6; bv.limit_method = "ANGLE"
for p in tile.data.polygons: p.use_smooth = True
tile.parent = logo
# icon strokes as round tubes on the front face
ink = material("ink", "#0b2205", 0.0, 0.35, coat=0.4)
def stroke(points, closed=False, name="stroke"):
    cd = bpy.data.curves.new(name, "CURVE"); cd.dimensions = "3D"; cd.bevel_depth = 0.8 * K; cd.bevel_resolution = 4; cd.use_fill_caps = True
    sp = cd.splines.new("POLY"); sp.points.add(len(points) - 1)
    for i, (x, y) in enumerate(points): sp.points[i].co = ((x - 16) * K, -0.2, (16 - y) * K, 1)
    sp.use_cyclic_u = closed
    o = bpy.data.objects.new(name, cd); sc.collection.objects.link(o); o.data.materials.append(ink); o.parent = logo
    return o
for x in (11, 16, 21):
    stroke([(x, 6), (x, 9)]); stroke([(x, 23), (x, 26)])
for y in (11, 16, 21):
    stroke([(6, y), (9, y)]); stroke([(23, y), (26, y)])
stroke(rounded_rect_pts(9, 9, 23, 23, 2.5, 6), closed=True, name="outline")
# leaf: M12 20 c0-5 3-8 8-8  0 5-3 8-8 8z, filled and extruded
cd = bpy.data.curves.new("leaf", "CURVE"); cd.dimensions = "2D"; cd.fill_mode = "BOTH"; cd.extrude = 0.06
sp = cd.splines.new("BEZIER"); sp.bezier_points.add(1); sp.use_cyclic_u = True
p0, p1 = sp.bezier_points
def lp(x, y): return ((x - 16) * K, (16 - y) * K, 0)
p0.co = lp(12, 20); p0.handle_right = lp(12, 15); p0.handle_left = lp(17, 20)
p1.co = lp(20, 12); p1.handle_left = lp(15, 12); p1.handle_right = lp(20, 17)
for p in (p0, p1): p.handle_left_type = p.handle_right_type = "FREE"
leaf = bpy.data.objects.new("leaf", cd); sc.collection.objects.link(leaf); leaf.data.materials.append(ink)
leaf.rotation_euler = (math.radians(90), 0, 0); leaf.location = (0, -0.2, 0); leaf.parent = logo
logo_objs = [logo, tile, leaf] + [o for o in sc.objects if o.parent == logo]
# hero motion: swings in, settles; slow turn for the end card
logo.rotation_euler = (math.radians(14), 0, math.radians(-55)); logo.keyframe_insert("rotation_euler", frame=496)
logo.rotation_euler = (0, 0, math.radians(4)); logo.keyframe_insert("rotation_euler", frame=545)
logo.rotation_euler = (0, 0, 0); logo.keyframe_insert("rotation_euler", frame=585)
logo.rotation_euler = (0, 0, math.radians(-14)); logo.keyframe_insert("rotation_euler", frame=766)
logo.rotation_euler = (0, 0, math.radians(14)); logo.keyframe_insert("rotation_euler", frame=900)
visible(list(set(logo_objs)), [(496, 585), (766, 900)])
logo_t = empty("logo_target", (LX, 0, 0))
lk = area_light("logo_key", (LX - 2.5, -5, 4.0), 4.0, 900, "#ffffff", target=logo_t)
lr1 = area_light("logo_rim_l", (LX - 4.5, 2.0, 1.0), 3.0, 600, "#d8ffd0", target=logo_t)
lr2 = area_light("logo_rim_r", (LX + 4.5, 2.0, -0.5), 3.0, 500, "#ffffff", target=logo_t)
lsw = area_light("logo_sweep", (LX - 6, -4, 0.5), 8.0, 1600, "#ffffff", size_y=0.35, target=logo_t)
move(lsw, [(496, (LX - 7, -4, 0.5)), (585, (LX + 7, -4, 0.5)), (766, (LX - 7, -4, 0.5)), (900, (LX + 7, -4, 0.5))])
for L in (lk, lr1, lr2, lsw): visible([L], [(496, 585), (766, 900)])

# ======================================================================
# THE APP (S7), at x = 100: real screens as glowing glass panels
# ======================================================================
PX = 100.0
def panel(name, img, center, width, yaw):
    im = bpy.data.images.load(os.path.join(ROOT, "assets", "film", img))
    h = width * im.size[1] / im.size[0]
    m = bpy.data.materials.new(name); m.use_nodes = True; n = m.node_tree.nodes
    for x in list(n): n.remove(x)
    out = n.new("ShaderNodeOutputMaterial"); em = n.new("ShaderNodeEmission"); tx = n.new("ShaderNodeTexImage"); tx.image = im
    em.inputs["Strength"].default_value = 1.12
    m.node_tree.links.new(tx.outputs["Color"], em.inputs["Color"]); m.node_tree.links.new(em.outputs[0], out.inputs[0])
    bpy.ops.mesh.primitive_plane_add(size=1, location=center, rotation=(math.radians(90), 0, math.radians(yaw)))
    p = bpy.context.active_object; p.name = name; p.scale = (width, h, 1); p.data.materials.append(m)
    bez = material(name + "_bezel", "#0c0f0e", 0.6, 0.2, coat=1.0)
    off = Vector((math.sin(math.radians(yaw)), math.cos(math.radians(yaw)), 0)) * 0.035
    b2 = cube(name + "_bezel", (width + 0.12, 0.05, h + 0.12), Vector(center) + off, bez, bevel=0.03, segs=4)
    b2.rotation_euler = (0, 0, math.radians(-yaw) if False else math.radians(yaw))
    return [p, b2]
pan = []
pan += panel("p_start", "panel_start.png", (PX - 4.6, 0.6, 0.0), 3.6, -14)
pan += panel("p_sum", "panel_sum.png", (PX, 0, 0.0), 3.4, 0)
pan += panel("p_rec", "panel_rec.png", (PX + 4.6, 0.6, 0.0), 3.4, 14)
floor_mat = material("floor", "#050706", 0.0, 0.12, coat=0.0)
floor = cube("floor", (40, 30, 0.02), (PX, 8, -1.55), floor_mat)
pan.append(floor)
visible(pan, [(586, 765)])
pl = area_light("panel_key", (PX, -5, 4), 8.0, 600, "#ffffff", target=empty("pt", (PX, 0, 0)))
visible([pl], [(586, 765)])

# ======================================================================
# CAMERAS, one per shot, bound with markers
# ======================================================================
def cam_shot(name, frame, lens, fstop, target_path, cam_path):
    tgt = empty(name + "_t", target_path[0][1]); move(tgt, target_path)
    c = camera(name, lens, fstop, tgt); move(c, cam_path); shot(c, frame); return c

cam_shot("S1", 1, 65, 1.6, [(1, (-0.5, 0.2, 0.2)), (120, (0.55, 0.1, 0.2))], [(1, (-1.5, -1.55, 0.5)), (120, (0.7, -1.7, 0.42))])
cam_shot("S2", 121, 45, 2.8, [(121, (0, 0, 0.2)), (225, (0, 0, 0.2))], [(121, (0.4, -2.2, 1.5)), (225, (0.2, -3.4, 2.5))])
cam_shot("S3", 226, 40, 2.2, [(226, (1.3, -0.2, 0.12)), (315, (0.9, 0.1, 0.12))], [(226, (2.9, -1.6, 0.42)), (315, (2.6, -2.3, 0.75))])
cam_shot("S4", 316, 40, 4.0, [(316, (0, 0.001, 0.2)), (390, (0, 0.002, 0.2))], [(316, (0.0, -0.2, 4.6)), (390, (0.0, -0.15, 4.0))])
cam_shot("S5", 391, 42, 3.2, [(391, (0, 0, 0.4)), (495, (0, 0, 0.25))], [(391, (0.6, -2.6, 2.7)), (495, (0.3, -2.4, 2.0))])
cam_shot("S6", 496, 85, 4.0, [(496, (LX, 0, -0.9)), (585, (LX, 0, -0.9))], [(496, (LX + 0.8, -19.5, -0.5)), (585, (LX, -17.0, -0.85))])
cam_shot("S7", 586, 50, 5.6, [(586, (PX - 4.6, 0.6, 0)), (640, (PX - 4.6, 0.6, 0)), (656, (PX, 0, 0)), (706, (PX, 0, 0)), (722, (PX + 4.6, 0.6, 0)), (765, (PX + 4.7, 0.6, 0))],
         [(586, (PX - 4.1, -5.6, 0.25)), (640, (PX - 4.3, -5.2, 0.2)), (656, (PX, -5.3, 0.15)), (706, (PX + 0.1, -4.95, 0.15)), (722, (PX + 4.3, -5.4, 0.2)), (765, (PX + 4.4, -5.0, 0.2))])
cam_shot("S8", 766, 85, 6.0, [(766, (LX, 0, -2.3)), (900, (LX, 0, -2.3))], [(766, (LX, -21, -2.3)), (900, (LX, -20, -2.3))])

# ======================================================================
# COMPOSITOR: soft bloom on the brightest points only
# ======================================================================
sc.use_nodes = True
tree = sc.node_tree
for n in list(tree.nodes): tree.nodes.remove(n)
rl = tree.nodes.new("CompositorNodeRLayers"); comp = tree.nodes.new("CompositorNodeComposite")
gl = tree.nodes.new("CompositorNodeGlare")
for k, v in (("glare_type", "BLOOM"), ("quality", "HIGH"), ("threshold", 1.2), ("size", 7), ("mix", -0.55)):
    try: setattr(gl, k, v)
    except Exception:
        if k == "glare_type": gl.glare_type = "FOG_GLOW"
tree.links.new(rl.outputs["Image"], gl.inputs["Image"]); tree.links.new(gl.outputs["Image"], comp.inputs["Image"])

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "film.blend"))
start = int(arg("--start", 1)); end = int(arg("--end", 900)); step = int(arg("--step", 1))
only = [int(x) for x in arg("--frames", "").split(",") if x]
for fr in (only or range(start, end + 1, step)):
    sc.frame_set(fr)
    path = OUT + "%04d.png" % fr
    if os.path.exists(path) and os.path.getsize(path) > 0 and not PREVIEW: continue
    sc.render.filepath = path; bpy.ops.render.render(write_still=True); sc.render.filepath = OUT
    print("RENDERED", fr, flush=True)
