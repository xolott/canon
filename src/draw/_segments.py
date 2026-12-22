from mathutils import Vector
from ._state import previews, point_overrides, view_key


def resolve_points(context):
    overrides = point_overrides.get(view_key(context), {})
    return {
        point.id: Vector(overrides.get(point.id, point.position))
        for point in context.scene.canon.points
    }


def iterate_segments(context):
    data = context.scene.canon

    points = resolve_points(context)

    for measurement in data.measurements:
        point_a = points.get(measurement.start_id)
        point_b = points.get(measurement.end_id)
        if point_a is not None and point_b is not None:
            yield point_a, point_b

    preview = previews.get(context.region.as_pointer())

    if preview is not None:
        yield preview


def iterate_guides(context):
    data = context.scene.canon

    points = resolve_points(context)

    measurements = {
        measurement.id: measurement
        for measurement in data.measurements
    }
    for guide in data.guides:
        measurement = measurements.get(guide.measurement_id)

        if measurement is None:
            continue

        point_a = points.get(measurement.start_id)
        point_b = points.get(measurement.end_id)

        if point_a is not None and point_b is not None:
            yield guide, point_a, point_b
