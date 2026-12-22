"""World-space geometry for overlays and hit testing."""
from mathutils import Vector

from . import state


def saved_endpoints(context):
    # Drag handles target persisted positions, even during a preview.
    for point in context.scene.canon.points:
        yield point.id, point.position


def _measurements(context):
    key = state.view_key(context)
    data = context.scene.canon
    points = {
        point.id: Vector(state.displayed_position(key, point))
        for point in data.points
    }
    for measurement in data.measurements:
        start = points.get(measurement.start_id)
        end = points.get(measurement.end_id)
        if start is not None and end is not None:
            yield measurement.id, (start, end)


def iterate_segments(context):
    """One line and distance label per measurement, plus unfinished creation."""
    for _, segment in _measurements(context):
        yield segment
    preview = state.preview(context.region.as_pointer())
    if preview is not None:
        yield preview


def iterate_guides(context):
    """One tick set and hit target per guide, in scene order."""
    segments = dict(_measurements(context))
    for guide in context.scene.canon.guides:
        segment = segments.get(guide.measurement_id)
        if segment is not None:
            yield guide, *segment
