import blf
import bpy
import gpu
from bpy_extras.view3d_utils import location_3d_to_region_2d
from gpu_extras.batch import batch_for_shader

from .layout import label_origin
from .ticks import ticks
from .snap import snap_marker
from ..viewport import state
from ..viewport.geometry import iterate_segments
from ..unit import unit_to_text


def distances(context, scale):
    region = context.region
    viewport = (region.width, region.height)
    padding = 4 * scale
    blf.size(0, 14 * scale)
    labels = []
    backgrounds = []
    for start, end in iterate_segments(context):
        a = location_3d_to_region_2d(region, context.region_data, start)
        b = location_3d_to_region_2d(region, context.region_data, end)
        if a is None or b is None:
            continue
        text = unit_to_text((end - start).length)
        w, h = blf.dimensions(0, text)
        width, height = w + 2 * padding, h + 2 * padding
        x, y = label_origin(a, b, (width, height), viewport, 3 * scale)
        x, y = round(x), round(y)
        labels.append((text, x + padding, y + padding))
        backgrounds.extend(((x, y), (x + width, y), (x + width, y + height),
                            (x, y), (x + width, y + height), (x, y + height)))

    if not labels:
        return
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    batch = batch_for_shader(shader, 'TRIS', {"pos": backgrounds})
    blend = gpu.state.blend_get()
    try:
        gpu.state.blend_set('ALPHA')
        shader.bind()
        shader.uniform_float('color', (0.02, 0.02, 0.02, 0.6))
        batch.draw(shader)
    finally:
        gpu.state.blend_set(blend)

    blf.color(0, 0.9, 0.95, 1, 1)
    for text, x, y in labels:
        blf.position(0, x, y, 0)
        blf.draw(0, text)


def label():
    context = bpy.context
    if context.region is None or context.region_data is None:
        return
    if context.space_data is None or not context.space_data.overlay.show_overlays:
        return

    scale = context.preferences.system.ui_scale
    ticks(context)
    distances(context, scale)
    snap_marker(context, scale)
    warning = state.snap_warning(context.region.as_pointer())
    if warning:
        blf.size(0, 15)
        blf.color(0, 1, 0.75, 0.2, 1)
        width, _ = blf.dimensions(0, warning)
        blf.position(0, max(8, (context.region.width - width) / 2), context.region.height - 48, 0)
        blf.draw(0, warning)
