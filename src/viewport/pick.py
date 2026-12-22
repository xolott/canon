"""Sample evaluated geometry without keeping references to evaluated records."""
from math import ceil, floor
from typing import NamedTuple

import bpy
from bpy_extras.view3d_utils import (
    location_3d_to_region_2d, region_2d_to_location_3d,
    region_2d_to_origin_3d, region_2d_to_vector_3d,
)
from mathutils import Vector
from mathutils.geometry import intersect_point_line

RADIUS = 10


class Target(NamedTuple):
    kind: str
    position: Vector
    preview: Vector
    error: float
    depth: float
    source_id: int | None = None


# One projection per instance for the current view. Cache values only.
_grids = {}


@bpy.app.handlers.persistent
def invalidate(*args):
    _grids.clear()


def register():
    for events in _events():
        events.append(invalidate)


def unregister():
    for events in _events():
        events.remove(invalidate)
    invalidate()


def _events():
    handlers = bpy.app.handlers
    return handlers.depsgraph_update_post, handlers.undo_post, handlers.redo_post, handlers.load_pre


SUPPORTED = {'VERTEX', 'EDGE', 'FACE', 'VOLUME'}


class SnapSettings(NamedTuple):
    elements: set[str]
    warning: str


def snap_settings(settings, invert=False):
    if not settings.use_snap_translate or settings.use_snap == invert:
        return SnapSettings(set(), "")
    selected = settings.snap_elements
    unsupported = selected - SUPPORTED
    warning = ""
    if unsupported:
        items = settings.bl_rna.properties['snap_elements'].enum_items
        names = ", ".join(items[key].name for key in sorted(unsupported))
        warning = f"Unsupported snap target{'s' if len(unsupported) > 1 else ''} — {names}"
    return SnapSettings(selected & SUPPORTED, warning)


def _instances(graph, space, exclusions, settings):
    for instance in graph.object_instances:
        obj = instance.object
        if obj.type != 'MESH' or not instance.show_self or obj.original.session_uid in exclusions:
            continue
        owner = instance.parent if instance.is_instance else obj
        if settings.use_snap_selectable and owner.original.hide_select:
            continue
        if space and not owner.original.visible_get(viewport=space):
            continue
        matrix = instance.matrix_world.copy()
        try:
            inverse = matrix.inverted()
        except ValueError:
            continue
        yield obj, matrix, inverse


def _cell(pixel):
    return tuple(floor(v / RADIUS) for v in pixel)


def _nearby(region, view, mouse, obj, matrix, elements):
    """Index projected features once per view. Resolve edge positions at query time."""
    modes = elements & {'VERTEX', 'EDGE'}
    if not modes:
        return
    key = (obj.data.as_pointer(), matrix.freeze())
    projection = (region.width, region.height, view.perspective_matrix.copy().freeze(), modes)

    def project(point):
        return location_3d_to_region_2d(region, view, point)

    if key not in _grids or _grids[key][0] != projection:
        grid = {}

        mesh = obj.data
        if 'VERTEX' in modes:
            for vertex in mesh.vertices:
                point = matrix @ vertex.co
                pixel = project(point)
                if pixel is not None and (-RADIUS <= pixel.x <= region.width + RADIUS
                                          and -RADIUS <= pixel.y <= region.height + RADIUS):
                    grid.setdefault(_cell(pixel), []).append((point, None))
        if 'EDGE' in modes:
            for edge in mesh.edges:
                a, b = (matrix @ mesh.vertices[i].co for i in edge.vertices)
                start, end = project(a), project(b)
                if start is None or end is None:
                    continue
                # Clip the screen segment before walking cells, even near the eye.
                lower, upper = 0, 1
                for x, d, size in zip(start, end - start, (region.width, region.height)):
                    if d:
                        lo, hi = sorted(((-RADIUS - x) / d, (size + RADIUS - x) / d))
                        lower, upper = max(lower, lo), min(upper, hi)
                if upper < lower:
                    continue
                steps = max(1, ceil((end - start).length * (upper - lower) / RADIUS))
                cells = {_cell(start.lerp(end, lower + (upper - lower) * i / steps))
                         for i in range(steps + 1)}
                for cell in cells:
                    grid.setdefault(cell, []).append((a, b))
        _grids[key] = projection, grid

    grid = _grids[key][1]
    x, y = _cell(mouse)
    seen = set()
    for i in range(x - 2, x + 3):
        for j in range(y - 2, y + 3):
            for a, b in grid.get((i, j), ()):
                if b is None:
                    yield 'VERTEX', a
                    continue
                if id(a) in seen:
                    continue
                seen.add(id(a))
                start, end = project(a), project(b)
                if start == end:
                    continue
                _, t = intersect_point_line(mouse, start, end)
                t = max(0, min(1, t))
                if view.is_perspective:
                    za, zb = (-(view.view_matrix @ p).z for p in (a, b))
                    t = t * za / ((1 - t) * zb + t * za)
                yield 'EDGE', a.lerp(b, t)


def pick(region, view, mouse, depth_anchor, exclusions=(), *, free=None, invert=False, elements=None):
    context = bpy.context
    settings = context.scene.tool_settings
    if elements is None:
        elements = snap_settings(settings, invert).elements
    space = context.space_data
    if not space or space.type != 'VIEW_3D':
        space = None
    mouse = Vector(mouse)

    def depth(point):
        return -(view.view_matrix @ point).z

    def visible_depth(z):
        return not space or (space.clip_start <= z <= space.clip_end if view.is_perspective
                             else abs(z) <= space.clip_end)

    if free is None:
        free = region_2d_to_location_3d(region, view, mouse, depth_anchor)
    fallback = Target('FREE', free, free, 0, depth(free))
    if not elements:
        return fallback

    meshes = list(_instances(context.evaluated_depsgraph_get(), space, exclusions, settings))

    def surface(pixel, volume=False):
        origin = region_2d_to_origin_3d(region, view, pixel)
        ray = region_2d_to_vector_3d(region, view, pixel)
        best = None
        for obj, matrix, inverse in meshes:
            direction = inverse.to_3x3() @ ray
            hit, location, normal, _ = obj.ray_cast(inverse @ origin, direction)
            if not hit or (settings.use_snap_backface_culling and normal.dot(direction) >= 0):
                continue
            world = matrix @ location
            z = depth(world)
            if not visible_depth(z) or (best and z >= best.depth):
                continue
            if volume:
                if settings.use_snap_peel_object:
                    far = max((matrix @ Vector(corner) - world).dot(ray) for corner in obj.bound_box)
                    start = inverse @ (world + ray * (far + 1))
                    direction = -direction
                else:
                    start = inverse @ (world + ray * 1e-5)
                found, exit_point, _, _ = obj.ray_cast(start, direction)
                if not found:
                    continue
                exit_world = matrix @ exit_point
                if (exit_world - world).dot(ray) <= 0:
                    continue
                world = (world + exit_world) / 2
            best = Target('VOLUME' if volume else 'SURFACE', world, world, 0, z, obj.original.session_uid)
        return best

    candidates = []

    def candidate(kind, world, obj):
        pixel = location_3d_to_region_2d(region, view, world)
        if pixel is None:
            return
        error = (pixel - mouse).length
        z = depth(world)
        if error <= RADIUS and visible_depth(z):
            candidates.append((kind == 'EDGE', error, z, pixel, world, obj.original.session_uid, kind))

    for obj, matrix, _ in meshes:
        for kind, world in _nearby(region, view, mouse, obj, matrix, elements):
            candidate(kind, world, obj)
    for _, error, z, pixel, world, source, kind in sorted(candidates, key=lambda c: c[:3]):
        front = None if space and space.shading.show_xray else surface(pixel)
        if front is None or front.depth >= z - max(1, abs(z)) * 1e-5:
            return Target(kind, world, world, error, z, source)

    if elements & {'FACE', 'VOLUME'}:
        hit = surface(mouse, volume='FACE' not in elements)
        if hit:
            return hit
    return fallback
