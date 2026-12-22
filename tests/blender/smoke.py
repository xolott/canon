"""Run in a disposable factory-startup Blender process via make test-blender."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_location_3d
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import src as canon
from src import operators, storage
from src.viewport.geometry import iterate_segments, iterate_guides
from src.picking import pick_endpoint, pick_guide


class Gesture:
    """Supply Blender's operator binding and reporting for headless events."""

    def __init__(self, operator):
        self.operator = operator
        self.messages = []

    def __getattr__(self, name):
        method = getattr(self.operator, name)
        if getattr(method, '__self__', None) is not None:
            return method
        return method.__get__(self)

    def report(self, level, message):
        self.messages.append((level, message))


class RulerTests(unittest.TestCase):
    def setUp(self):
        self.scene = bpy.context.scene
        self.data = self.scene.canon

        for collection in (self.data.guides, self.data.measurements, self.data.points):
            collection.clear()

        area = next(a for a in bpy.context.screen.areas if a.type == 'VIEW_3D')
        region = next(r for r in area.regions if r.type == 'WINDOW')

        self.tool = SimpleNamespace(idname='canon.proportion_guides')
        tools = SimpleNamespace(from_space_view3d_mode=lambda mode, create: self.tool)

        self.ctx = SimpleNamespace(
            scene=self.scene, area=area, region=region, mode='OBJECT',
            region_data=area.spaces.active.region_3d,
            workspace=SimpleNamespace(tools=tools),
            window_manager=SimpleNamespace(
                modal_handler_add=lambda op: None, windows=[],
                invoke_props_dialog=lambda op: {'RUNNING_MODAL'},
            ),
        )

    def event(self, x, kind='LEFTMOUSE', value='PRESS'):
        region = self.ctx.region
        return SimpleNamespace(
            type=kind, value=value, mouse_x=region.x + x, mouse_y=region.y + 400,
            mouse_region_x=x, mouse_region_y=400,
            mouse_prev_press_x=region.x + 300, mouse_prev_press_y=region.y + 400,
        )

    def position(self, x, depth=Vector((0, 0, 0))):
        return region_2d_to_location_3d(
            self.ctx.region, self.ctx.region_data, (x, 400), depth
        )

    def ruler(self, a=300, b=500):
        storage.create_measurement(self.scene, self.position(a), self.position(b))
        return self.data.guides[-1].id

    def drag(self):
        op = Gesture(operators.CANON_OT_move_endpoint)
        self.assertEqual(op.invoke(self.ctx, self.event(320)), {'RUNNING_MODAL'})
        return op

    def test_tool_eligibility(self):
        create = operators.CANON_OT_new_measurement
        move = operators.CANON_OT_move_endpoint
        delete = operators.CANON_OT_delete_guide

        for op in (create, move, delete):
            self.assertTrue(op.poll(self.ctx))

            for field, invalid in [('mode', 'SCULPT'), ('area', None)]:
                original = getattr(self.ctx, field)
                setattr(self.ctx, field, invalid)
                self.assertFalse(op.poll(self.ctx))
                setattr(self.ctx, field, original)

            self.tool.idname = 'builtin.select'
            self.assertFalse(op.poll(self.ctx))
            self.tool.idname = 'canon.proportion_guides'

        self.ctx.region_data = None
        self.assertTrue(create.poll(self.ctx))
        self.assertFalse(move.poll(self.ctx))
        self.assertFalse(delete.poll(self.ctx))

    def test_create_retries_then_commits_click(self):
        operation = Gesture(operators.CANON_OT_new_measurement)
        self.assertEqual(operation.invoke(self.ctx, self.event(300)), {'RUNNING_MODAL'})

        # Use a depth that round-trips through the perspective projection.
        depth = self.scene.cursor.location.copy()
        for _ in range(10):
            depth = self.position(300, depth)

        self.scene.cursor.location = depth
        self.addCleanup(setattr, self.scene.cursor, 'location', (0, 0, 0))

        for event in (self.event(300), self.event(300), self.event(400, 'MOUSEMOVE')):
            self.assertEqual(operation.modal(self.ctx, event), {'RUNNING_MODAL'})

        self.assertEqual(operation.messages[-1][0], {'WARNING'})
        self.assertEqual(len(self.data.points), 0)
        self.assertEqual(len(list(iterate_segments(self.ctx))), 1)
        self.assertIsNone(pick_guide(self.ctx, (350, 400)))
        self.assertEqual(operation.modal(self.ctx, self.event(500)), {'FINISHED'})
        self.assertEqual(len(self.data.measurements), 1)
        self.assertEqual(len(list(iterate_segments(self.ctx))), 1)
        self.assertEqual(pick_endpoint(self.ctx, (500, 400))[0], self.data.points[1].id)

    def test_cancel_creation(self):
        for kind in ('ESC', 'RIGHTMOUSE'):
            operation = Gesture(operators.CANON_OT_new_measurement)
            operation.invoke(self.ctx, self.event(300))
            operation.modal(self.ctx, self.event(300))
            operation.modal(self.ctx, self.event(400, 'MOUSEMOVE'))

            self.assertEqual(operation.modal(self.ctx, self.event(400, kind)), {'CANCELLED'})
            self.assertEqual(len(self.data.points), 0)
            self.assertEqual(list(iterate_segments(self.ctx)), [])

    def test_drag_preview_cancel_and_release(self):
        guide = self.ruler()
        point = self.data.points[0].id

        operation = self.drag()
        operation.modal(self.ctx, self.event(420, 'MOUSEMOVE'))
        self.assertIsNone(pick_guide(self.ctx, (320, 400)))
        self.assertEqual(pick_endpoint(self.ctx, (300, 400))[0], point)
        self.assertEqual(operation.modal(self.ctx, self.event(420, 'ESC')), {'CANCELLED'})
        self.assertEqual(pick_guide(self.ctx, (320, 400)), guide)

        operation = self.drag()
        self.assertEqual(operation.modal(self.ctx, self.event(390, value='RELEASE')), {'FINISHED'})
        self.assertEqual(pick_endpoint(self.ctx, (390, 400))[0], point)
        self.assertIsNone(pick_endpoint(self.ctx, (300, 400))[0])

    def test_move_with_missing_neighbor(self):
        self.ruler()
        self.data.measurements[0].end_id = 'missing'
        self.assertIsNone(pick_guide(self.ctx, (400, 400)))

        before = tuple(self.data.points[0].position)

        self.assertEqual(self.drag().modal(self.ctx, self.event(390, value='RELEASE')), {'CANCELLED'})
        self.assertEqual(tuple(self.data.points[0].position), before)

    def selected(self):
        dialog = Gesture(operators.CANON_OT_divide_guide)
        dialog.invoke(self.ctx, self.event(300))
        return dialog.guide_id

    def test_shared_move_rejected_and_selection_restored(self):
        self.ruler()
        second = self.ruler(600, 700)

        self.data.measurements[1].start_id = self.data.points[0].id

        before = Vector(self.data.points[0].position)
        screen = location_3d_to_region_2d(self.ctx.region, self.ctx.region_data, before)

        self.data.points[3].position = region_2d_to_location_3d(
            self.ctx.region, self.ctx.region_data, screen + Vector((350, 0)), before
        )

        Gesture(operators.CANON_OT_select_guide).invoke(self.ctx, self.event(590))
        self.assertEqual(self.selected(), second)

        operation = self.drag()
        self.assertEqual(operation.modal(self.ctx, self.event(650, value='RELEASE')), {'CANCELLED'})
        self.assertEqual(Vector(self.data.points[0].position), before)
        self.assertEqual(self.selected(), second)

    def test_tool_loss_and_delete(self):
        guide = self.ruler()
        operation = self.drag()
        self.tool.idname = 'builtin.select'

        self.assertEqual(operation.modal(self.ctx, self.event(400, 'MOUSEMOVE')), {'CANCELLED'})
        self.assertEqual(pick_guide(self.ctx, (305, 400)), guide)

        self.tool.idname = 'canon.proportion_guides'
        Gesture(operators.CANON_OT_select_guide).invoke(self.ctx, self.event(400))
        delete = Gesture(operators.CANON_OT_delete_guide)

        self.assertEqual(delete.invoke(self.ctx, self.event(400)), {'FINISHED'})
        self.assertEqual(self.selected(), '')
        self.assertEqual(len(self.data.points), 0)

    def test_divide_by_id(self):
        first = self.ruler()
        self.ruler(600, 700)
        divide = bpy.ops.canon.divide_guide

        self.assertEqual(divide(guide_id=first, count=3), {'FINISHED'})
        self.assertEqual(divide(guide_id='missing', count=5), {'CANCELLED'})
        self.assertEqual([g.division for g in self.data.guides], [3, 1])

    def test_shared_references_and_pick_ties(self):
        first = self.ruler()
        second = self.ruler(300, 500)

        self.assertEqual(pick_guide(self.ctx, (400, 400)), first)
        self.assertEqual(pick_endpoint(self.ctx, (300, 400))[0], self.data.points[2].id)

        shared = self.data.points[0].id
        self.data.measurements[1].start_id = shared
        self.data.points.remove(2)

        extra = self.data.guides.add()
        extra.id = 'extra'
        extra.measurement_id = self.data.measurements[0].id

        self.assertEqual(len(list(iterate_segments(self.ctx))), 2)
        self.assertEqual(len(list(iterate_guides(self.ctx))), 3)
        self.assertFalse(storage.delete_guide(self.scene, 'missing'))
        self.assertTrue(storage.delete_guide(self.scene, first))
        self.assertEqual(len(self.data.measurements), 2)
        self.assertTrue(storage.delete_guide(self.scene, 'extra'))
        self.assertEqual(len(self.data.points), 2)
        self.assertEqual(self.data.measurements[0].start_id, shared)
        self.assertTrue(storage.delete_guide(self.scene, second))
        self.assertEqual(len(self.data.points), 0)

    def test_selection_across_regions_and_scenes(self):
        guide = self.ruler()
        select = Gesture(operators.CANON_OT_select_guide)
        select.invoke(self.ctx, self.event(400))
        region = self.ctx.region

        other = next(region for area in bpy.context.screen.areas if area != self.ctx.area
                     for region in area.regions if region.type == 'WINDOW')
        self.ctx.region = other

        self.assertEqual(self.selected(), '')

        # Select using a second region's own projection.
        midpoint = (Vector(self.data.points[0].position) + Vector(self.data.points[1].position)) / 2
        x, y = location_3d_to_region_2d(other, self.ctx.region_data, midpoint)
        select.invoke(self.ctx, SimpleNamespace(mouse_region_x=x, mouse_region_y=y))

        self.assertEqual(self.selected(), guide)

        self.ctx.region = region
        other_scene = self.scene.copy()
        self.addCleanup(bpy.data.scenes.remove, other_scene)
        self.ctx.scene = other_scene

        self.assertEqual(self.selected(), '')

        select.invoke(self.ctx, self.event(400))

        self.assertEqual(self.selected(), guide)

        self.ctx.scene = self.scene
        delete = Gesture(operators.CANON_OT_delete_guide)

        self.assertEqual(delete.invoke(self.ctx, self.event(400)), {'FINISHED'})
        self.assertEqual(self.selected(), '')
        self.ctx.region = other
        self.assertEqual(self.selected(), '')
        self.ctx.region = region
        self.ctx.scene = other_scene
        self.assertEqual(self.selected(), guide)

    def test_unprojectable_points_are_skipped(self):
        view = self.ctx.region_data.view_matrix.inverted()

        storage.create_measurement(
            self.scene, view @ Vector((0, 0, 2)), view @ Vector((1, 0, 2))
        )

        self.assertIsNone(pick_guide(self.ctx, (300, 400), radius=10000))
        self.assertEqual(pick_endpoint(self.ctx, (300, 400), radius=10000), (None, None))

    def test_stale_point_during_drag(self):
        guide = self.ruler()
        operation = self.drag()
        storage.delete_guide(self.scene, guide)

        self.assertEqual(operation.modal(self.ctx, self.event(420, value='RELEASE')), {'CANCELLED'})
        self.assertEqual(len(self.data.points), 0)

    def test_disable_and_reenable(self):
        self.ruler()
        self.drag()

        self.assertTrue(self.selected())

        canon.unregister()

        self.assertFalse(hasattr(bpy.types.Scene, 'canon'))

        canon.register()

        self.assertEqual(self.selected(), '')
        self.assertIsNotNone(pick_guide(self.ctx, (301, 400)))

    def test_round_trip(self):
        def snapshot():
            data = bpy.context.scene.canon
            return (
                [(point.id, tuple(point.position)) for point in data.points],
                [(measurement.id, measurement.start_id, measurement.end_id) for measurement in data.measurements],
                [(guide.id, guide.measurement_id, guide.division) for guide in data.guides],
                sorted(bpy.data.objects.keys()), sorted(bpy.data.collections.keys()),
            )

        objects = snapshot()[-2:]
        storage.create_measurement(self.scene, (0, 0, 0), (6, 0, 0))

        self.data.guides[0].division = 3

        before = snapshot()

        self.assertEqual(before[-2:], objects)

        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / 'canon.blend')
            bpy.ops.wm.save_as_mainfile(filepath=path)
            bpy.ops.wm.open_mainfile(filepath=path)

            self.assertEqual(snapshot(), before)


if not bpy.app.background or bpy.data.filepath:
    raise RuntimeError('Use make test-blender in a fresh background process')

canon.register()

try:
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(RulerTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)

    if not result.wasSuccessful():
        raise RuntimeError('Canon tests failed')
finally:
    canon.unregister()

assert not hasattr(bpy.types.Scene, 'canon')
