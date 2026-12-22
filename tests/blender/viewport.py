"""Drive a fresh Blender window through its keymap. Run via make test-viewport."""
import sys
import tempfile
import traceback
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import src as canon
from src.viewport import state
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d


def exercise():
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == 'VIEW_3D')
    region = next(region for region in area.regions if region.type == 'WINDOW')

    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.wm.tool_set_by_id(name='canon.proportion_guides')
        assert bpy.ops.canon.new_measurement.poll(), 'Tool activation failed'
    yield

    def event(kind, value, offset):
        window.event_simulate(
            type=kind, value=value, x=region.x + region.width // 2 + offset,
            y=region.y + region.height // 2,
        )

    def click(kind, offset):
        event('MOUSEMOVE', 'NOTHING', offset)
        yield

        event(kind, 'PRESS', offset)
        yield

        event(kind, 'RELEASE', offset)
        yield

    def positions():
        return [tuple(p.position) for p in window.scene.canon.points]

    yield from click('A', -100)
    yield from click('LEFTMOUSE', -100)
    yield from click('ESC', 100)

    assert not positions(), 'Cancelled creation left points'

    yield from click('A', -100)
    yield from click('LEFTMOUSE', -100)
    yield from click('LEFTMOUSE', 100)

    before = positions()

    assert len(before) == 2, 'Two clicks should create a measurement'

    for cancel in (True, False):
        event('MOUSEMOVE', 'NOTHING', -100)
        yield

        event('LEFTMOUSE', 'PRESS', -100)
        yield

        event('MOUSEMOVE', 'NOTHING', -60)
        yield

        event('MOUSEMOVE', 'NOTHING', -30)
        yield

        assert positions() == before, 'Preview wrote to scene'

        if cancel:
            yield from click('ESC', -30)

        event('LEFTMOUSE', 'RELEASE', -30)
        yield

        if cancel:
            assert positions() == before, 'Esc should cancel the drag'

    after = positions()
    assert after[0] != before[0] and after[1] == before[1], 'Endpoint drag failed'

    for redo, expected in [(False, before), (True, after)]:
        print("Checking redo" if redo else "Checking undo", flush=True)
        for value in ('PRESS', 'RELEASE'):
            window.event_simulate(
                type='Z', value=value, ctrl=True, shift=redo,
                x=region.x + region.width // 2, y=region.y + region.height // 2,
            )
            yield

        assert positions() == expected, 'Native redo failed' if redo else 'Native undo failed'

    yield from click('LEFTMOUSE', 40)
    yield from click('RIGHTMOUSE', 40)
    event('D', 'PRESS', 40)
    yield
    event('D', 'RELEASE', 40)
    yield
    yield from click('RET', 40)

    assert window.scene.canon.guides[0].division == 3, 'Divide dialog did not apply'

    for key in ('G', 'X', 'MINUS', 'TWO', 'RET'):
        yield from click(key, 40)
    for original, moved in zip(after, positions()):
        assert abs(moved[0] - original[0] + 2) < 1e-5, 'Numeric X move failed'
        assert moved[1:] == original[1:]

    yield from click('X', 40)

    assert not positions(), 'X should delete the selected measurement'

    bpy.context.window_manager.canon_continuous = True
    yield from click('A', -100)
    for offset in (-100, 100, -160, 160):
        yield from click('LEFTMOUSE', offset)
    yield from click('ESC', 160)
    assert len(positions()) == 4, 'Continuous creation or cancellation failed'
    for count in (2, 0):
        for value in ('PRESS', 'RELEASE'):
            window.event_simulate(type='Z', value=value, ctrl=True,
                                  x=region.x + region.width // 2, y=region.y + region.height // 2)
            yield
        assert len(positions()) == count, 'Continuous creation must undo one ruler at a time'

    bpy.context.window_manager.canon_continuous = False
    settings = window.scene.tool_settings
    settings.snap_elements = {'FACE'}
    settings.use_snap = True
    yield from click('A', 0)
    yield from click('NUMPAD_6', 0)
    for _ in range(6):
        yield
    target = state.target(region.as_pointer())
    assert target and target.kind == 'SURFACE', 'Expected a cube face after orbit'
    yield from click('LEFTMOUSE', 0)
    offset = region.width // 3
    yield from click('LEFTMOUSE', offset)
    a, b = map(Vector, positions())
    assert (a - target.position).length < 1e-4, 'Hover and click disagree after orbit'
    view = area.spaces.active.region_3d
    assert abs((view.view_matrix @ a).z - (view.view_matrix @ b).z) < 1e-4, 'Free depth changed'
    yield from click('LEFTMOUSE', 0)
    for value in ('PRESS', 'RELEASE'):
        window.event_simulate(type='LEFTMOUSE', value=value, shift=True,
                              x=region.x + region.width // 2 + offset, y=region.y + region.height // 2)
        yield
    key = state.ViewKey(window.scene.as_pointer(), region.as_pointer())
    assert len(state.selection(key)) == 2, 'Shift-click failed'
    yield from click('NUMPAD_7', 0)
    for _ in range(5):
        yield
    for kind in ('G', 'Z'):
        yield from click(kind, 0)
    event('MOUSEMOVE', 'NOTHING', offset)
    yield
    assert tuple(state.displayed_position(key, window.scene.canon.points[0])) == tuple(a)
    for kind in ('ONE', 'RET'):
        yield from click(kind, offset)
    for point, original in zip(positions(), (a, b)):
        assert abs(point[2] - original.z - 1) < 1e-5, 'Both endpoints should move'

    with bpy.context.temp_override(window=window, area=area, region=region):
        assert bpy.ops.canon.direction(action='X') == {'FINISHED'}
        assert bpy.ops.canon.direction(action='FLIP') == {'FINISHED'}
    yield
    with bpy.context.temp_override(window=window, area=area, region=region):
        check_renders(window.scene)

    # Drag the first handle to a visible top corner, then grab it onto an edge.
    def at(point, kind, value):
        pixel = location_3d_to_region_2d(region, view, Vector(point))
        window.event_simulate(type=kind, value=value, x=region.x + round(pixel.x),
                              y=region.y + round(pixel.y))

    settings.snap_elements = {'VERTEX'}
    start = positions()[0]
    corner = (1, 1, 1)
    at(start, 'MOUSEMOVE', 'NOTHING')
    yield
    at(start, 'LEFTMOUSE', 'PRESS')
    yield
    at(corner, 'MOUSEMOVE', 'NOTHING')
    yield
    at(corner, 'LEFTMOUSE', 'RELEASE')
    yield
    assert positions()[0] == corner, 'Drag should snap to a vertex'
    at(corner, 'G', 'PRESS')
    yield
    at(corner, 'G', 'RELEASE')
    yield
    edge = (0, 1, 1)
    at(edge, 'MOUSEMOVE', 'NOTHING')
    yield
    assert state.target(region.as_pointer()) is None, 'Vertex snapping caught an edge'
    settings.snap_elements = {'EDGE_MIDPOINT'}
    for _ in range(3):
        yield
    assert state.target(region.as_pointer()) is None
    assert 'Edge Center' in state.snap_warning(region.as_pointer())
    settings.snap_elements = {'EDGE'}
    for _ in range(3):
        yield
    assert not state.snap_warning(region.as_pointer())
    assert state.target(region.as_pointer()).kind == 'EDGE'
    at(edge, 'RET', 'PRESS')
    yield
    at(edge, 'RET', 'RELEASE')
    yield
    assert positions()[0][1:] == edge[1:], 'G should follow live snap settings'
    assert abs(positions()[0][0]) < 0.05
    edge = positions()[0]

    # A face supplies depth even when the constrained axis is end-on.
    settings.snap_elements = {'FACE'}
    for kind in ('G', 'Z', 'TWO', 'RET'):
        yield from click(kind, 0)
    assert positions()[0] == (edge[0], 1, 3)
    for kind in ('G', 'Z', 'RET'):
        yield from click(kind, 0)
    assert (Vector(positions()[0]) - Vector(edge)).length < 1e-4


def check_renders(scene):
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.render.resolution_x = 320
    scene.render.resolution_y = 200
    scene.render.resolution_percentage = 100
    scene.render.filepath = str(Path(assets.name) / "render.png")

    def pixels(render):
        assert render(write_still=True) == {'FINISHED'}
        image = bpy.data.images.load(scene.render.filepath, check_existing=False)
        try:
            return tuple(image.pixels)
        finally:
            bpy.data.images.remove(image)

    renders = (bpy.ops.render.render, bpy.ops.render.opengl)
    enabled = [pixels(render) for render in renders]
    canon.draw.unregister()
    try:
        for render, expected in zip(renders, enabled):
            assert pixels(render) == expected, f"Guide pixels in {render}"
    finally:
        canon.draw.register()


def step():
    try:
        next(events)
        return 0.1
    except StopIteration:
        print('Canon viewport checks passed', flush=True)
    except Exception:
        traceback.print_exc()
    bpy.ops.wm.quit_blender()


if '--factory-startup' not in sys.argv or '--enable-event-simulate' not in sys.argv:
    raise RuntimeError('Use make test-viewport in a disposable Blender window')

bpy.context.preferences.use_preferences_save = False
bpy.context.preferences.view.show_splash = False
bpy.context.preferences.view.use_save_prompt = False

# Keep background asset scans inside this disposable session.
assets = tempfile.TemporaryDirectory()

for library in bpy.context.preferences.filepaths.asset_libraries:
    library.path = assets.name

canon.register()
events = exercise()
bpy.app.timers.register(step, first_interval=1.0, persistent=True)
