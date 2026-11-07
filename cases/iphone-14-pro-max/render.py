"""Blender (headless) renders of case STLs. Usage:
blender -b -P render.py -- OUT.png VIEW part.stl:#RRGGBB [part2.stl:#RRGGBB ...]
VIEW: back | front | angled | concept (orthographic back view, light from the upper left like the concept images)."""
import bpy, sys, math
from mathutils import Vector
argv = sys.argv[sys.argv.index("--") + 1:]
out, view, parts = argv[0], argv[1], argv[2:]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.samples = 48; sc.cycles.use_denoising = True; sc.cycles.device = "CPU"
sc.render.resolution_x, sc.render.resolution_y = (900, 1350) if view in ("back", "front", "concept") else (1100, 1100)
sc.render.film_transparent = False
world = bpy.data.worlds.new("w"); sc.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.55, 0.56, 1) if view == "concept" else (0.08, 0.06, 0.1, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
objs = []
for spec in parts:
    path, col = spec.rsplit(":", 1)
    bpy.ops.wm.stl_import(filepath=path)
    o = bpy.context.selected_objects[0]
    m = bpy.data.materials.new("m"); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    rgb = tuple(int(col[i:i + 2], 16) / 255 for i in (1, 3, 5))
    b.inputs["Base Color"].default_value = (*[c ** 2.2 for c in rgb], 1); b.inputs["Roughness"].default_value = 0.55
    o.data.materials.append(m)
    bpy.ops.object.shade_auto_smooth(angle=math.radians(35))
    objs.append(o)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
if view in ("back", "concept"):
    # look up at the back from below; rotating about Y keeps +y up and mirrors x, like looking at the back by hand
    cam.data.type = "ORTHO"; cam.data.ortho_scale = 172; cam.location = (0, 0, -300); cam.rotation_euler = (0, math.pi, 0)
elif view == "front":
    cam.data.type = "ORTHO"; cam.data.ortho_scale = 180; cam.location = (0, 0, 300); cam.rotation_euler = (0, 0, 0)
elif view == "top":
    cam.location = (120, -210, 190); d = Vector((0, 0, 1)) - cam.location; cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); cam.data.lens = 62
else:
    cam.location = (160, -190, -150); d = Vector((0, 0, 4)) - cam.location; cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); cam.data.lens = 70
def light(loc, e):
    l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA")); l.data.energy = e; l.data.size = 120
    l.location = loc; d = Vector((0, 0, 0)) - Vector(loc); l.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(l)
def sun(direction, strength, angle=4):
    l = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN")); l.data.energy = strength; l.data.angle = math.radians(angle)
    l.rotation_euler = Vector(direction).normalized().to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(l)
if view in ("back", "concept"):
    # raking key light from the upper left of the back view (model +x, +y), ~35 deg above the surface; soft fill
    sun((-0.62, -0.62, 0.48), 4.2); sun((0.5, 0.3, 0.8), 0.9, 30)
elif view == "top":
    sun((0.55, 0.45, -0.7), 4.0); sun((-0.4, -0.2, -0.9), 0.8, 30)
else:
    light((120, 160, -220), 160000); light((-200, -60, -160), 40000); light((0, 0, 300), 30000)
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
