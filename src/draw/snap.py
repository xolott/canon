"""Snap feedback centered on the actual preview position."""
from math import cos, sin, tau

import gpu
from bpy_extras.view3d_utils import location_3d_to_region_2d
from gpu_extras.batch import batch_for_shader

from ..viewport import state

_OUTLINES = {
    'SURFACE': tuple((cos(i * tau / 32), sin(i * tau / 32)) for i in range(32)),
    'EDGE': ((-1, 1), (1, 1), (-1, -1), (1, -1)),
    'VERTEX': ((-1, 1), (1, 1), (1, -1), (-1, -1)),
    'VOLUME': ((0, 1), (1, 0), (0, -1), (-1, 0)),
}


def snap_marker(context, scale):
    target = state.target(context.region.as_pointer())
    if not target:
        return
    center = location_3d_to_region_2d(context.region, context.region_data, target.preview)
    if center is None:
        return
    radius = 6 * scale
    if target.kind == 'FREE':
        # A small crosshair keeps free placement distinct from vertex snapping.
        vertices = [(center.x + x * radius, center.y + y * radius, 0)
                    for x, y in ((-1, 0), (1, 0), (0, -1), (0, 1))]
    else:
        outline = _OUTLINES[target.kind]
        vertices = [(center.x + x * radius, center.y + y * radius, 0)
                    for i in range(len(outline)) for x, y in (outline[i - 1], outline[i])]

    shader = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    batch = batch_for_shader(shader, 'LINES', {"pos": vertices})
    shader.bind()
    shader.uniform_float('viewportSize', gpu.state.viewport_get()[2:])
    shader.uniform_float('lineWidth', max(1.5, scale))
    shader.uniform_float('color', (1, 0.65, 0.1, 1))
    blend = gpu.state.blend_get()
    try:
        gpu.state.blend_set('ALPHA')
        batch.draw(shader)
    finally:
        gpu.state.blend_set(blend)
