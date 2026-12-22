import bpy
from bpy.props import PointerProperty
from uuid import uuid4
from mathutils import Vector
from ..domain.measurement import valid_edit_length
from ..domain.projection import projected_end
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

    collections = (data.points, data.measurements, data.guides)
    sizes = [len(c) for c in collections]
    try:
        ids = []
        for position in (point_a, point_b):
            point = data.points.add()
            point.id = uuid4().hex
            point.position = position
            ids.append(point.id)

        measurement = data.measurements.add()
        measurement.id = uuid4().hex
        measurement.start_id, measurement.end_id = ids

        guide = data.guides.add()
        guide.id = uuid4().hex
        guide.measurement_id = measurement.id
    except Exception:
        for collection, size in zip(collections, sizes):
            while len(collection) > size:
                collection.remove(len(collection) - 1)
        raise


def change_direction(scene, guide_id, action):
    data = scene.canon
    guide = next((g for g in data.guides if g.id == guide_id), None)
    if guide is None:
        return False
    if action == 'FLIP':
        guide.flipped = not guide.flipped
        return True
    for measurement in data.measurements:
        if measurement.id == guide.measurement_id:
            points = {p.id: p.position for p in data.points}
            if measurement.start_id not in points or measurement.end_id not in points:
                return False
            projected_end(points[measurement.start_id], points[measurement.end_id], action)
            measurement.projection = action
            return True
    return False


def set_division(scene, guide_id, count):
    for guide in scene.canon.guides:
        if guide.id == guide_id:
            guide.division = count
            return True
    return False


class InvalidMeasurementLength(ValueError):
    """A move would leave a measurement without a valid span."""


def move_points(scene, positions):
    """Validate all incident spans against the same proposed positions."""
    data = scene.canon
    points = {point.id: point for point in data.points}
    if not positions or not points.keys() >= positions.keys():
        return False

    proposed = {key: Vector(value) for key, value in positions.items()}
    for measurement in data.measurements:
        a, b = measurement.start_id, measurement.end_id
        if a not in proposed and b not in proposed:
            continue
        if a not in points or b not in points:
            raise InvalidMeasurementLength
        start = proposed.get(a, Vector(points[a].position))
        end = proposed.get(b, Vector(points[b].position))
        if not valid_edit_length((end - start).length):
            raise InvalidMeasurementLength
        try:
            projected_end(start, end, measurement.projection)
        except ValueError as error:
            raise InvalidMeasurementLength from error

    originals = {key: tuple(points[key].position) for key in proposed}
    try:
        for key, position in proposed.items():
            points[key].position = position
    except Exception:
        for key, position in originals.items():
            points[key].position = position
        raise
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
