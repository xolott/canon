"""World-space geometry for overlays and hit testing."""
from mathutils import Vector

from . import state
from ..domain.projection import projected_end


def saved_endpoints(context):
    # Drag handles target persisted positions, even during a preview.
    for point in context.scene.canon.points:
        yield point.id, point.position


def measurements(context):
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
            try:
                tip = Vector(projected_end(start, end, measurement.projection))
            except ValueError:
                continue
            yield measurement.id, start, tip, end


def iterate_segments(context):
    """One line and distance label per measurement, plus unfinished creation."""
    for _, start, tip, _ in measurements(context):
        yield start, tip
    preview = state.preview(context.region.as_pointer())
    if preview is not None:
        yield preview


def iterate_guides(context):
    """One tick set and hit target per guide, in scene order."""
    segments = {key: (a, tip) for key, a, tip, _ in measurements(context)}
    for guide in context.scene.canon.guides:
        segment = segments.get(guide.measurement_id)
        if segment is not None:
            yield guide, *segment
