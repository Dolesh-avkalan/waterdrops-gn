# SPDX-License-Identifier: CC0-1.0
"""WaterDrops GN: one-click procedural water drops, frost, ice spiral and cold mist.

All the work happens in Geometry Nodes groups bundled in assets/waterdrops_gn_nodes.blend.
This add-on only appends them and wires them up with values sized to your object.
"""
import math
import os

import bpy
from mathutils import Vector

LIB = os.path.join(os.path.dirname(__file__), "assets", "waterdrops_gn_nodes.blend")
G_DROPS = "WaterDrops_NodeTree"
G_SPIRAL = "IceSpiral_Flow"
G_MIST = "Cold_Mist_Flow"
G_CUBE = "IceCube_Generator"
MOD_DROPS = "Water Drops"
MOD_SPIRAL = "Ice Spiral"
MOD_MIST = "Cold Mist"
MOD_CUBE = "Ice Cube"
MASTER_PER_HEIGHT = 0.0306 / 1.784  # the showcase can: master scale 0.0306 at 1.784 m tall
TARGET_DROPS = 20000
LOD_PER_HEIGHT = 0.4584 / 1.784
FROST_PER_HEIGHT = 0.01 / 1.784  # Frost Thickness is in metres and not tied to the master scale


# ---------------------------------------------------------------- helpers
REQUIRED = {  # inputs this add-on sets; a group without them is an older or foreign copy
    "WaterDrops_NodeTree": {"Global Master Scale", "Enable Frost", "Frost Thickness"},
    "IceSpiral_Flow": {"Target", "Target Swept Radius", "Path", "Ice"},
    "Cold_Mist_Flow": {"Target", "Target Radius", "Top Z"},
    "IceCube_Generator": {"Size", "Seed"},
}


def _inputs(ng):
    return {i.name for i in ng.interface.items_tree if getattr(i, "in_out", None) == "INPUT"}


def node_group(name):
    """The bundled node group, appended once (materials come with it).
    A same-named group already in the file is reused only if it has the inputs this version needs."""
    need = REQUIRED.get(name, set())
    for ng in bpy.data.node_groups:
        if (ng.name == name or ng.name.startswith(name + ".")) and ng.library is None and need <= _inputs(ng):
            return ng
    before = set(bpy.data.node_groups)
    with bpy.data.libraries.load(LIB, link=False) as (src, dst):
        dst.node_groups = [name]
    new = [g for g in bpy.data.node_groups if g not in before and g.name.startswith(name)]
    return new[0] if new else bpy.data.node_groups.get(name)


def set_input(mod, name, value):
    """Set a Geometry Nodes modifier input by its interface name."""
    for item in mod.node_group.interface.items_tree:
        if getattr(item, "in_out", None) == "INPUT" and item.name == name:
            mod.properties.inputs.path_resolve(item.identifier).value = value
            return True
    print(f"WaterDrops GN: no input named {name!r} on {mod.node_group.name}")
    return False


def input_ref(mod, name):
    """The modifier's input struct for `name` (has a .value the UI can draw), or None."""
    for item in mod.node_group.interface.items_tree:
        if getattr(item, "in_out", None) == "INPUT" and item.name == name:
            return mod.properties.inputs.path_resolve(item.identifier)
    return None


def get_input(mod, name):
    for item in mod.node_group.interface.items_tree:
        if getattr(item, "in_out", None) == "INPUT" and item.name == name:
            return mod.properties.inputs.path_resolve(item.identifier).value
    return None


def find_mod(ob, group_name):
    if ob is None:
        return None
    for m in ob.modifiers:
        if m.type == "NODES" and m.node_group and m.node_group.name.startswith(group_name):
            return m
    return None


def collection(context, name):
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
        context.scene.collection.children.link(coll)
    return coll


def local_bounds(ob):
    """Radius around local Z and top/bottom Z in the object's own space."""
    bb = [Vector(c) for c in ob.bound_box]
    r = max(math.hypot(c.x, c.y) for c in bb)
    return r, min(c.z for c in bb), max(c.z for c in bb)


def world_extent(ob):
    """Horizontal radius, half height and centre Z of the object's box, around its own origin."""
    o = ob.matrix_world.to_translation()
    pts = [ob.matrix_world @ Vector(c) - o for c in ob.bound_box]
    r = max(math.hypot(p.x, p.y) for p in pts)
    zmin, zmax = min(p.z for p in pts), max(p.z for p in pts)
    return r, (zmax - zmin) / 2.0, (zmax + zmin) / 2.0


def loop_frames(scene):
    return float(scene.frame_end - scene.frame_start + 1), float(scene.frame_start)


# ---------------------------------------------------------------- scale-aware materials
# The bundled shaders use object-space noise and bump sizes in metres, tuned on the showcase:
# a 1.784 m can (frost), 0.28 m ice cubes and a mist around a can of 0.41 m radius.
REF_HEIGHT = 1.784
REF_CUBE = 0.28
REF_MIST_RADIUS = 0.41
MIST_NOISE_PER_M = 22.0 / 16.4   # the showcase mist object was scaled 16.4x


def scaled_material(base_name, tag, k):
    """A copy of a bundled material with its texture sizes scaled by k (k > 1: smaller features)."""
    name = f"{base_name}.{tag}"
    base = bpy.data.materials.get(base_name)
    if base is None:
        with bpy.data.libraries.load(LIB, link=False) as (src, dst):
            dst.materials = [base_name]
        base = bpy.data.materials.get(base_name)
    mat = bpy.data.materials.get(name) or base.copy()
    mat.name = name
    src_nodes = {n.name: n for n in base.node_tree.nodes}
    for n in mat.node_tree.nodes:
        b = src_nodes.get(n.name)
        if b is None:
            continue
        if n.bl_idname in ("ShaderNodeTexNoise", "ShaderNodeTexVoronoi"):
            n.inputs["Scale"].default_value = b.inputs["Scale"].default_value * k
        elif n.bl_idname == "ShaderNodeBump":
            n.inputs["Distance"].default_value = b.inputs["Distance"].default_value / k
        elif n.bl_idname in ("ShaderNodeBsdfPrincipled", "ShaderNodeVolumePrincipled"):
            if "Subsurface Scale" in n.inputs:
                n.inputs["Subsurface Scale"].default_value = b.inputs["Subsurface Scale"].default_value / k
    return mat


def mist_material(tag, r_world):
    """Cold mist copy: noise sized to the object, density scaled so it looks as thick as the showcase."""
    k = REF_MIST_RADIUS / max(r_world, 1e-4)
    mat = scaled_material("Cold_Mist", tag, 1.0)
    base = bpy.data.materials["Cold_Mist"]
    for n in mat.node_tree.nodes:
        if n.bl_idname == "ShaderNodeTexNoise":
            n.inputs["Scale"].default_value = MIST_NOISE_PER_M * k
        if n.bl_idname == "ShaderNodeVolumePrincipled":
            d = n.inputs["Density"]
            if d.is_linked:
                m = d.links[0].from_node
                bm = base.node_tree.nodes.get(m.name)
                if m.bl_idname == "ShaderNodeMath" and bm is not None:
                    for i, (a, b) in enumerate(zip(m.inputs, bm.inputs)):
                        if not a.is_linked and hasattr(a, "default_value"):
                            a.default_value = b.default_value * k
            else:
                d.default_value = base.node_tree.nodes[n.name].inputs["Density"].default_value * k
    return mat


# ---------------------------------------------------------------- operators
class WDGN_OT_add_drops(bpy.types.Operator):
    """Add procedural water drops (with optional frost) to the selected mesh objects"""
    bl_idname = "wdgn.add_drops"
    bl_label = "Add Water Drops"
    bl_options = {"REGISTER", "UNDO"}

    frost: bpy.props.BoolProperty(name="Frost", description="Add a frost layer wiped where the drops run", default=False)

    @classmethod
    def poll(cls, context):
        return any(o.type == "MESH" for o in context.selected_objects)

    def execute(self, context):
        ng = node_group(G_DROPS)
        n = 0
        for ob in context.selected_objects:
            if ob.type != "MESH":
                continue
            mod = find_mod(ob, G_DROPS) or ob.modifiers.new(MOD_DROPS, "NODES")
            mod.node_group = ng
            # The tree is tuned in metres for a 1.78 m object at master scale 0.0306:
            # keep the same look on any size by scaling with the object's height.
            _r, half_h, _zc = world_extent(ob)
            height = max(2.0 * half_h, 1e-4)
            set_input(mod, "Global Master Scale", MASTER_PER_HEIGHT * height)
            set_input(mod, "LOD Distance", LOD_PER_HEIGHT * height)
            set_input(mod, "Use Condensation", False)  # millions of points on an unmasked object
            # aim for TARGET_DROPS drops whatever the size: the tree divides Density by master scale^2
            area = sum(p.area for p in ob.data.polygons) * (max(ob.matrix_world.to_scale()) ** 2)
            master = MASTER_PER_HEIGHT * height
            set_input(mod, "Density", TARGET_DROPS * master * master / max(area, 1e-8))
            set_input(mod, "Frost Thickness", FROST_PER_HEIGHT * height)
            set_input(mod, "Frost Wipe Width", 1.6)
            set_input(mod, "Frost Material", scaled_material("Frost", ob.name, REF_HEIGHT / height))
            set_input(mod, "Use Vertex Group", False)
            set_input(mod, "Enable Frost", self.frost)
            if context.scene.camera:
                set_input(mod, "Camera Target", context.scene.camera)
            n += 1
        self.report({"INFO"}, f"Water drops on {n} object(s); tweak them in the modifier panel")
        return {"FINISHED"}


class WDGN_OT_toggle_frost(bpy.types.Operator):
    """Turn the frost layer on or off on the active object's water drops"""
    bl_idname = "wdgn.toggle_frost"
    bl_label = "Toggle Frost"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return find_mod(context.active_object, G_DROPS) is not None

    def execute(self, context):
        mod = find_mod(context.active_object, G_DROPS)
        set_input(mod, "Enable Frost", not get_input(mod, "Enable Frost"))
        context.active_object.update_tag()
        return {"FINISHED"}


def make_ice_cubes(context, edge):
    """Four melted ice cube variants (IceCube_Generator), kept out of the view layer and instanced only."""
    coll = collection(context, "WDGN_Ice_Cubes")
    ng = node_group(G_CUBE)
    for i in range(4):
        name = f"WDGN_IceCube_{'ABCD'[i]}"
        ob = bpy.data.objects.get(name)
        if ob is None:
            ob = bpy.data.objects.new(name, bpy.data.meshes.new(name))
            coll.objects.link(ob)
        mod = find_mod(ob, G_CUBE) or ob.modifiers.new(MOD_CUBE, "NODES")
        mod.node_group = ng
        k = (1.0, 0.92, 1.08, 0.97)[i]
        set_input(mod, "Size", Vector((edge * k, edge * (2 - k), edge)))
        set_input(mod, "Seed", float(i * 7 + 3))
        # the showcase cubes: ~0.28 m with corner 0.04, melt 0.012, melt noise scale 5
        set_input(mod, "Corner Radius", 0.14 * edge)
        set_input(mod, "Melt", 0.043 * edge)
        set_input(mod, "Melt Scale", 1.4 / max(edge, 1e-4))
        set_input(mod, "Material", scaled_material("Ice_Cube", "WDGN", REF_CUBE / max(edge, 1e-4)))
    layer = context.view_layer.layer_collection.children.get(coll.name)
    if layer:
        layer.exclude = True
    return coll


def make_helix(context, target, height, radius):
    """Default path: an expanding helix around the target, 2.3 turns, bottom to top."""
    cu = bpy.data.curves.new("WDGN_Spiral_Path", "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("POLY")
    n = 120
    sp.points.add(n - 1)
    for i in range(n):
        t = i / (n - 1)
        a = math.radians(-45) + t * 2.3 * 2 * math.pi
        r = radius * (1.0 + t * 1.3)
        z = (-1.85 + t * 4.05) * height
        sp.points[i].co = (r * math.cos(a), r * math.sin(a), z, 1.0)
    ob = bpy.data.objects.new("WDGN_Spiral_Path", cu)
    context.scene.collection.objects.link(ob)
    ob.location = target.matrix_world.to_translation()
    ob.hide_render = True
    return ob


class WDGN_OT_add_spiral(bpy.types.Operator):
    """Ice cubes spiralling around the active object, never touching it or each other.
Select a curve too to use it as the path; otherwise a helix is made"""
    bl_idname = "wdgn.add_spiral"
    bl_label = "Add Ice Spiral"
    bl_options = {"REGISTER", "UNDO"}

    count: bpy.props.IntProperty(name="Count", default=40, min=1, max=500)

    @classmethod
    def poll(cls, context):
        return context.active_object is not None and context.active_object.type != "CURVE"

    def execute(self, context):
        target = context.active_object
        paths = [o for o in context.selected_objects if o.type == "CURVE" and o is not target]
        r, half_h, zc = world_extent(target)
        height = 2 * half_h
        path = paths[0] if paths else make_helix(context, target, height, r + 0.45 * height)
        edge = 0.16 * height
        ice = make_ice_cubes(context, edge)
        ob = bpy.data.objects.get("WDGN_Ice_Spiral")
        if ob is None:
            ob = bpy.data.objects.new("WDGN_Ice_Spiral", bpy.data.meshes.new("WDGN_Ice_Spiral"))
            context.scene.collection.objects.link(ob)
        mod = find_mod(ob, G_SPIRAL) or ob.modifiers.new(MOD_SPIRAL, "NODES")
        mod.node_group = node_group(G_SPIRAL)
        loop, start = loop_frames(context.scene)
        for k, v in (("Path", path), ("Target", target), ("Ice", ice), ("Count", self.count),
                     ("Spread", 0.25 * height), ("Cube Radius", edge * 0.9), ("Gap", 1.3), ("Size", 1.0),
                     ("Size Random", 0.25), ("Max Spins Per Loop", 2), ("Loop Frames", loop), ("Start Frame", start),
                     ("Laps Per Loop", 1), ("End Fade", 0.06), ("Target Swept Radius", r + 0.1 * height),
                     ("Target Half Height", half_h + 0.05 * height), ("Target Z Offset", zc), ("Seed", 0)):
            set_input(mod, k, v)
        self.report({"INFO"}, "Ice spiral added; animate the object's spin to taste")
        return {"FINISHED"}


class WDGN_OT_add_mist(bpy.types.Operator):
    """Cold mist rolling off the top of the active object and sinking down its sides"""
    bl_idname = "wdgn.add_mist"
    bl_label = "Add Cold Mist"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.active_object is not None and context.active_object.type == "MESH"

    def execute(self, context):
        target = context.active_object
        r, zmin, zmax = local_bounds(target)
        h = zmax - zmin
        ob = bpy.data.objects.get("WDGN_Cold_Mist")
        if ob is None:
            ob = bpy.data.objects.new("WDGN_Cold_Mist", bpy.data.meshes.new("WDGN_Cold_Mist"))
            context.scene.collection.objects.link(ob)
        ob.matrix_world.identity()
        mod = find_mod(ob, G_MIST) or ob.modifiers.new(MOD_MIST, "NODES")
        mod.node_group = node_group(G_MIST)
        loop, start = loop_frames(context.scene)
        for k, v in (("Target", target), ("Count", 320), ("Target Radius", r), ("Top Z", zmax - 0.03 * h),
                     ("Fall", 0.85 * h), ("Drift Out", 0.29 * r), ("Puff Min", 0.12 * r), ("Puff Max", 0.3 * r),
                     ("Voxel Size", 0.05 * r), ("Loop", loop), ("Laps", 2), ("Start", start)):
            set_input(mod, k, v)
        r_world = r * max(target.matrix_world.to_scale())
        set_input(mod, "Material", mist_material(target.name, r_world))
        self.report({"INFO"}, "Cold mist added (a volume: best seen in Cycles)")
        return {"FINISHED"}


# ---------------------------------------------------------------- UI
class WDGN_PT_panel(bpy.types.Panel):
    bl_label = "WaterDrops GN"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "WaterDrops"

    def draw(self, context):
        lay = self.layout
        ob = context.active_object
        box = lay.box()
        box.label(text="Water Drops", icon="MOD_FLUIDSIM")
        row = box.row(align=True)
        row.operator(WDGN_OT_add_drops.bl_idname, text="Add Drops").frost = False
        row.operator(WDGN_OT_add_drops.bl_idname, text="Drops + Frost").frost = True
        mod = find_mod(ob, G_DROPS)
        if mod:
            on = bool(get_input(mod, "Enable Frost"))
            box.operator(WDGN_OT_toggle_frost.bl_idname, text="Frost: On" if on else "Frost: Off",
                         icon="FREEZE", depress=on)
            col = box.column(align=True)
            for label, name in (("Drop Size", "Global Master Scale"), ("Density", "Density"),
                                ("Frost Thickness", "Frost Thickness")):
                ref = input_ref(mod, name)
                if ref is not None:
                    col.prop(ref, "value", text=label)
            box.label(text="All settings: Modifier panel", icon="INFO")
        box = lay.box()
        box.label(text="Ice Spiral", icon="FORCE_VORTEX")
        box.label(text="Active = spinning object (+ a curve)")
        box.operator(WDGN_OT_add_spiral.bl_idname)
        box = lay.box()
        box.label(text="Cold Mist", icon="OUTLINER_DATA_VOLUME")
        box.operator(WDGN_OT_add_mist.bl_idname)


CLASSES = (WDGN_OT_add_drops, WDGN_OT_toggle_frost, WDGN_OT_add_spiral, WDGN_OT_add_mist, WDGN_PT_panel)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
