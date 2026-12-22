import bpy
from bpy.props import PointerProperty
from uuid import uuid4
from mathutils import Vector
from ..domain.measurement import valid_edit_length
from .guide import CanonGuide
from .measurement import CanonMeasurement
from .point import CanonPoint
from .scene import CanonSceneData

classes = (
    CanonPoint,
    CanonMeasurement,
    CanonGuide,
    CanonSceneData
)


def create_measurement(scene, point_a, point_b):
    data = scene.canon

    start = data.points.add()
    start.id = uuid4().hex
    start.position = point_a
    start_id = start.id

    end = data.points.add()
    end.id = uuid4().hex
    end.position = point_b

    measurement = data.measurements.add()
    measurement.id = uuid4().hex
    measurement.start_id = start_id
    measurement.end_id = end.id

    guide = data.guides.add()
    guide.id = uuid4().hex
    guide.measurement_id = measurement.id


def set_division(scene, guide_id, count):
    for guide in scene.canon.guides:
        if guide.id == guide_id:
            guide.division = count
            return True
    return False


class InvalidMeasurementLength(ValueError):
    """A move would leave a measurement without a valid span."""


def move_endpoint(scene, point_id, position):
    """Return False for a stale point. Validate all connections before writing."""
    data = scene.canon
    points = {point.id: point for point in data.points}
    point = points.get(point_id)
    if point is None:
        return False

    position = Vector(position)
    for measurement in data.measurements:
        if measurement.start_id == point_id:
            other_id = measurement.end_id
        elif measurement.end_id == point_id:
            other_id = measurement.start_id
        else:
            continue

        other = points.get(other_id)
        if other is None or not valid_edit_length((position - Vector(other.position)).length):
            raise InvalidMeasurementLength

    point.position = position
    return True


def delete_guide(scene, guide_id):
    data = scene.canon
    guide_index = next(
        (index for index, guide in enumerate(data.guides) if guide.id == guide_id),
        None,
    )
    if guide_index is None:
        return False

    measurement_id = data.guides[guide_index].measurement_id
    data.guides.remove(guide_index)

    # A measurement may be used by more than one guide.
    if any(guide.measurement_id == measurement_id for guide in data.guides):
        return True

    measurement_index = next(
        (index for index, measurement in enumerate(data.measurements)
         if measurement.id == measurement_id),
        None,
    )
    if measurement_index is None:
        return True

    measurement = data.measurements[measurement_index]
    endpoint_ids = {measurement.start_id, measurement.end_id}
    data.measurements.remove(measurement_index)

    referenced_ids = {
        point_id
        for measurement in data.measurements
        for point_id in (measurement.start_id, measurement.end_id)
    }
    orphan_ids = endpoint_ids - referenced_ids

    # Remove in reverse index order so collection indices remain valid.
    for index in reversed(range(len(data.points))):
        if data.points[index].id in orphan_ids:
            data.points.remove(index)

    return True


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.canon = PointerProperty(type=CanonSceneData)


def unregister():
    del bpy.types.Scene.canon
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
