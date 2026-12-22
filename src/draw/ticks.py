import gpu
from mathutils import Vector
from gpu_extras.batch import batch_for_shader
from bpy_extras.view3d_utils import location_3d_to_region_2d
from ..viewport import state
from ..viewport.geometry import iterate_guides, measurements
from ..domain.rules import divide


def draw_lines(vertices, color):
    if vertices:
        shader = gpu.shader.from_builtin('UNIFORM_COLOR')
        batch = batch_for_shader(shader, 'LINES', {"pos": vertices})
        shader.bind()
        shader.uniform_float('color', color)
        batch.draw(shader)


def ticks(context):
    vertices, highlights, gaps = [], [], []
    selection = state.selection(state.view_key(context))
    selected = {item[0] for item in selection}

    def project(point):
        return location_3d_to_region_2d(context.region, context.region_data, Vector(point))

    def handle(pixel, size):
        corners = [pixel + Vector((x, y)) * size for x, y in
                   ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(4):
            highlights.extend((corners[i-1], corners[i]))

    def arrow(a, b, lines):
        direction = b - a
        if direction.length < 1:
            return
        direction.normalize()
        side = Vector((-direction.y, direction.x)) * 4
        base = b - direction * 9
        lines.extend((base - side, b, b, base + side))

    for _, _, tip, end in measurements(context):
        if tip == end:
            continue
        a, b = project(tip), project(end)
        if a is not None and b is not None:
            delta = b - a
            for i in range(0, min(20000, int(delta.length)), 8):
                gaps.extend((a + delta.normalized() * i, a + delta.normalized() * (i + 4)))
            handle(b, 3)

    for guide, point_a, point_b in iterate_guides(context):
        a, b = project(point_a), project(point_b)
        if a is None or b is None or (b - a).length < 0.001:
            continue
        lines = highlights if guide.id in selected else vertices
        if guide.id in selected:
            lines.extend((a, b))
        if guide.flipped:
            a, b = b, a
        arrow(a, b, lines)
        direction = b - a
        perpendicular = Vector((-direction.y, direction.x)).normalized() * 6
        for mark in divide(point_a, point_b, guide.division):
            position = project(mark)
            if position is not None:
                lines.extend((position - perpendicular, position + perpendicular))

    selected_points = {point for _, point in selection if point}
    target = state.target(context.region.as_pointer())
    for point in context.scene.canon.points:
        if point.id in selected_points:
            position = state.displayed_position(state.view_key(context), point)
            if target and target.preview == Vector(position):
                continue
            pixel = project(position)
            if pixel is not None:
                handle(pixel, 5)

    region = context.region.as_pointer()
    preview = state.preview(region)
    if preview:
        a, b = map(project, preview)
        if a is not None and b is not None:
            arrow(a, b, highlights)

    draw_lines(gaps, (0.65, 0.75, 0.8, 1))
    draw_lines(vertices, (0.2, 0.8, 1, 1))
    draw_lines(highlights, (1, 0.65, 0.1, 1))
