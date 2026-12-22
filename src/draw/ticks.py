from mathutils import Vector
import gpu
from gpu_extras.batch import batch_for_shader
from bpy_extras.view3d_utils import location_3d_to_region_2d
from ..viewport.geometry import iterate_guides
from ..domain.rules import divide


def ticks(context):
    vertices = []

    def project(point):
        return location_3d_to_region_2d(
            context.region,
            context.region_data,
            Vector(point),
        )

    for guide, point_a, point_b in iterate_guides(context):
        screen_a = project(point_a)
        screen_b = project(point_b)

        if screen_a is None or screen_b is None:
            continue
        direction = screen_b - screen_a

        if direction.length < 0.001:
            continue

        perpendicular = Vector(
            (-direction.y, direction.x)
        ).normalized() * 6

        for mark in divide(point_a, point_b, guide.division):
            position = project(mark)
            if position is not None:
                vertices.extend([
                    position - perpendicular,
                    position + perpendicular
                ])

    if not vertices:
        return

    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    batch = batch_for_shader(shader, 'LINES', {"pos": vertices})
    shader.bind()
    shader.uniform_float('color', (0.2, 0.8, 1.0, 1.0))

    batch.draw(shader)
