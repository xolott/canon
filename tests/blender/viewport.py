"""Drive a fresh Blender window through its keymap. Run via make test-viewport."""
import sys
import tempfile
import traceback
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import src as canon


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
    yield from click('RET', 40)

    assert window.scene.canon.guides[0].division == 3, 'Divide dialog did not apply'

    yield from click('X', 40)

    assert not positions(), 'X should delete the selected measurement'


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
