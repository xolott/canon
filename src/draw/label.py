import blf
import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from .ticks import ticks
from ._segments import iterate_segments
from ..unit import unit_to_text


def label():
    context = bpy.context

    if context.region is None or context.region_data is None:
        return
    if context.space_data is None or not context.space_data.overlay.show_overlays:
        return

    ticks(context)
    for preview in iterate_segments(context):

        # preview = previews.get(context.region.as_pointer())

        if preview is None:
            continue
            # return

        point_a, point_b = preview
        distance = (point_b - point_a).length
        mid_point = (point_a + point_b) / 2

        position = location_3d_to_region_2d(
            context.region,
            context.region_data,
            mid_point
        )

        if position is None:
            continue
            # return

        blf.size(0, 14)
        blf.color(0, 0.2, 0.8, 1.0, 1.0)
        blf.position(0, position.x + 8, position.y + 8, 0)
        blf.draw(0, unit_to_text(distance))
