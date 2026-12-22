import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from ._segments import iterate_segments


def line():
    context = bpy.context

    if context.region is None:
        return
    if context.space_data is None or not context.space_data.overlay.show_overlays:
        return

    for preview in iterate_segments(context):
        # preview = previews.get(context.region.as_pointer())

        if preview is None:
            # return
            continue

        point_a, point_b = preview

        shader = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')

        batch = batch_for_shader(shader, 'LINES', {
            "pos": [point_a, point_b]
        })
        depth_test = gpu.state.depth_test_get()

        try:
            gpu.state.depth_test_set('NONE')
            shader.bind()
            shader.uniform_float("color", (0.2, 0.8, 1.0, 1.0))
            shader.uniform_float("viewportSize", gpu.state.viewport_get()[2:])
            shader.uniform_float("lineWidth", 2.0)

            batch.draw(shader)
        finally:
            gpu.state.depth_test_set(depth_test)
