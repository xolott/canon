from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d
from .viewport.geometry import iterate_guides, saved_endpoints


def pick_guide(context, mouse, radius=10):
    mouse = Vector(mouse)
    nearest_id = None
    nearest_distance = radius

    for guide, point_a, point_b in iterate_guides(context):
        screen_a = location_3d_to_region_2d(context.region, context.region_data, point_a)
        screen_b = location_3d_to_region_2d(context.region, context.region_data, point_b)

        if screen_a is None or screen_b is None:
            continue
        direction = screen_b - screen_a

        if direction.length_squared < 0.001:
            continue

        t = (mouse - screen_a).dot(direction)
        t /= direction.length_squared
        t = max(0, min(1, t))

        closest = screen_a + direction * t
        distance = (mouse - closest).length
        if distance < nearest_distance:
            nearest_distance = distance
            nearest_id = guide.id
    return nearest_id


def pick_endpoint(context, mouse, radius=10):
    mouse = Vector(mouse)
    nearest_id = None
    nearest_distance = radius
    nearest_position = None

    for point_id, position in saved_endpoints(context):
        screen_point = location_3d_to_region_2d(
            context.region, context.region_data, Vector(position)
        )

        if screen_point is None:
            continue

        distance = (mouse - screen_point).length
        if distance <= nearest_distance:
            nearest_distance = distance
            nearest_id = point_id
            nearest_position = position

    return nearest_id, nearest_position


def endpoint_guide(context, point_id):
    data = context.scene.canon
    measurements = {
        m.id for m in data.measurements if point_id in (m.start_id, m.end_id)
    }
    return next((g.id for g in data.guides if g.measurement_id in measurements), None)
