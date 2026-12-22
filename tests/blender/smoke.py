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
from src.draw.layout import label_origin
from src.unit import input_distance, unit_to_text
from src.viewport import state
from src.viewport.pick import pick, snap_settings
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

    def test_screen_label_placement(self):
        def origin(a, b):
            return label_origin(a, b, (80, 20), (400, 400), 4)

        self.assertEqual(origin((50, 200), (350, 200)), (160, 176))
        self.assertEqual(origin((200, 100), (200, 300)), (204, 190))
        self.assertEqual(origin((100, 200), (300, 200)), origin((300, 200), (100, 200)))
        # Fall back to the opposite side at the viewport boundary.
        self.assertEqual(origin((390, 100), (390, 300)), (306, 190))
        self.assertEqual(origin((200, 200), (200, 200)), (160, 176))
        for rise in (-150, -30, 30, 150):
            a, b = (100, 200 - rise), (300, 200 + rise)
            x, y = origin(a, b)
            self.assertEqual((x, y), origin(b, a))
            self.assertGreater((x + 40 - 200) * rise, 0)
            # Both upper corners must sit below the projected line.
            for corner in (x, x + 80):
                self.assertLess(y + 20, 200 + (corner - 200) * rise / 100)

    def test_distance_entry(self):
        units = self.scene.unit_settings
        self.addCleanup(setattr, units, 'length_unit', units.length_unit)
        self.addCleanup(setattr, units, 'scale_length', units.scale_length)
        units.scale_length = 0.1
        units.length_unit = 'CENTIMETERS'
        self.assertAlmostEqual(input_distance("-20", units), -2)
        self.assertEqual(unit_to_text(2), "20 cm")
        with self.assertRaises(ValueError):
            input_distance("-", units)

    def test_projection_flip_and_rejected_group_move(self):
        storage.create_measurement(self.scene, (0, 0, 0), (3, 4, 0))
        guide = self.data.guides[0].id
        op = Gesture(operators.CANON_OT_direction)
        state.set_selection(state.view_key(self.ctx), [(guide, None)])

        def length():
            a, b = next(iterate_segments(self.ctx))
            return (b - a).length

        self.assertEqual(length(), 5)
        op.action = 'X'
        self.assertEqual(op.execute(self.ctx), {'FINISHED'})
        self.assertEqual(length(), 3)
        op.action = 'FLIP'
        self.assertEqual(op.execute(self.ctx), {'FINISHED'})
        self.assertTrue(self.data.guides[0].flipped)
        op.action = 'Z'
        self.assertEqual(op.execute(self.ctx), {'CANCELLED'})
        self.assertEqual(length(), 3)
        a, b = self.data.points
        with self.assertRaises(storage.InvalidMeasurementLength):
            storage.move_points(self.scene, {a.id: (1, 2, 0), b.id: (1, 4, 0)})
        self.assertEqual(tuple(a.position), (0, 0, 0))
        self.assertEqual(tuple(b.position), (3, 4, 0))

    def test_ordered_selection_and_grab(self):
        first = self.ruler()
        second = self.ruler(600, 800)
        select = Gesture(operators.CANON_OT_select_guide)
        select.invoke(self.ctx, self.event(400))
        extend = self.event(700)
        extend.shift = True
        select.invoke(self.ctx, extend)
        self.assertEqual(state.selection(state.view_key(self.ctx)), ((first, None), (second, None)))
        self.data.measurements[1].start_id = self.data.points[1].id
        before = [Vector(p.position) for p in self.data.points]
        for key in ('ESC', 'RET'):
            op = Gesture(operators.CANON_OT_move_endpoint)
            self.assertEqual(op.invoke(self.ctx, self.event(400, 'G')), {'RUNNING_MODAL'})
            for kind in ('Y', 'X', 'MINUS', 'TWO'):
                event = self.event(420, kind)
                event.shift = False
                op.modal(self.ctx, event)
            self.assertEqual([Vector(p.position) for p in self.data.points], before)
            result = op.modal(self.ctx, self.event(420, key))
            self.assertEqual(result, {'CANCELLED'} if key == 'ESC' else {'FINISHED'})
        for i, point in enumerate(self.data.points):
            expected = before[i] if i == 2 else before[i] - Vector((2, 0, 0))
            self.assertEqual(Vector(point.position), expected)

    def enable_snap(self, *elements):
        settings = self.scene.tool_settings
        self.addCleanup(setattr, settings, 'snap_elements', settings.snap_elements)
        self.addCleanup(setattr, settings, 'use_snap', settings.use_snap)
        settings.snap_elements = set(elements)
        settings.use_snap = True
        return settings

    def test_snap_controls_and_targets(self):
        settings = self.enable_snap('VERTEX')
        region, view = self.ctx.region, self.ctx.region_data
        cube = bpy.data.objects['Cube']

        def sample(point, invert=False):
            pixel = location_3d_to_region_2d(region, view, Vector(point))
            return pick(region, view, pixel, Vector(), invert=invert)

        origin = Vector()
        front = max((cube.matrix_world @ v.co for v in cube.data.vertices),
                    key=lambda p: (view.view_matrix @ p).z)
        self.assertEqual(sample(origin).kind, 'FREE')
        self.assertEqual(sample(front).kind, 'VERTEX')
        self.assertEqual(sample(front, True).kind, 'FREE')
        settings.use_snap = False
        self.assertEqual(sample(front).kind, 'FREE')
        self.assertEqual(sample(front, True).kind, 'VERTEX')
        settings.use_snap = True
        self.addCleanup(setattr, settings, 'use_snap_translate', settings.use_snap_translate)
        settings.use_snap_translate = False
        self.assertEqual(sample(front).kind, 'FREE')
        settings.use_snap_translate = True

        edge = front.copy()
        edge.x = 0
        settings.snap_elements = {'EDGE'}
        target = sample(edge)
        self.assertEqual(target.kind, 'EDGE')
        self.assertLess((target.position - edge).length, 1e-4)
        self.assertEqual(sample(origin).kind, 'FREE')
        settings.snap_elements = {'FACE'}
        face = sample(origin)
        self.assertEqual(face.kind, 'SURFACE')
        settings.snap_elements = {'VOLUME'}
        volume = sample(origin)
        self.assertEqual(volume.kind, 'VOLUME')
        # The view ray can be slightly off center. Reflect the entry through
        # the sampled midpoint and check that it lands on the opposite side.
        exit_point = 2 * volume.position - face.position
        self.assertLess(exit_point.dot(face.position), 0)
        self.assertAlmostEqual(max(map(abs, exit_point)), 1, places=5)

        for kind in ('ORIGIN', 'GRID', 'INCREMENT', 'EDGE_MIDPOINT', 'EDGE_PERPENDICULAR',
                     'FACE_MIDPOINT', 'FACE_PROJECT', 'FACE_NEAREST'):
            with self.subTest(kind=kind):
                settings.snap_elements = {kind}
                self.assertEqual(sample(edge).kind, 'FREE')
                self.assertIn('Unsupported', snap_settings(settings).warning)

    def test_unsupported_snap_feedback(self):
        settings = self.enable_snap('GRID')
        region = self.ctx.region.as_pointer()
        op = Gesture(operators.CANON_OT_new_measurement)
        op.invoke(self.ctx, self.event(300))
        op.modal(self.ctx, self.event(300, 'MOUSEMOVE'))
        self.assertIn('Grid', state.snap_warning(region))
        self.assertEqual(state.target(region).kind, 'FREE')
        settings.use_snap = False
        op.modal(self.ctx, self.event(300, 'MOUSEMOVE'))
        self.assertFalse(state.snap_warning(region))
        settings.use_snap = True
        settings.snap_elements = {'EDGE_MIDPOINT', 'VERTEX'}
        op.modal(self.ctx, self.event(300, 'MOUSEMOVE'))
        self.assertEqual(op.snap.elements, {'VERTEX'})
        self.assertIn('Edge Center', state.snap_warning(region))
        op.modal(self.ctx, self.event(300, 'ESC'))
        self.assertFalse(state.snap_warning(region))
        self.ruler()
        drag = self.drag()
        self.assertIn('Edge Center', state.snap_warning(region))
        drag.modal(self.ctx, self.event(320, 'ESC'))
        self.assertFalse(state.snap_warning(region))

    def test_live_snap_during_drag_and_grab(self):
        settings = self.enable_snap('VERTEX')
        region, view = self.ctx.region, self.ctx.region_data
        cube = bpy.data.objects['Cube']
        front = max((cube.matrix_world @ v.co for v in cube.data.vertices),
                    key=lambda p: (view.view_matrix @ p).z)
        x, y = location_3d_to_region_2d(region, view, front)
        self.ruler()
        point = self.data.points[0]
        original = Vector(point.position)
        key = state.view_key(self.ctx)

        def event(kind, value='PRESS'):
            e = self.event(round(x) + 3, kind, value)
            e.mouse_y = region.y + round(y)
            e.mouse_region_y = round(y)
            return e

        op = self.drag()
        op.modal(self.ctx, event('MOUSEMOVE'))
        self.assertEqual(state.displayed_position(key, point), front)
        self.assertEqual(Vector(point.position), original)
        settings.use_snap = False
        op.modal(self.ctx, event('MOUSEMOVE'))
        self.assertNotEqual(state.displayed_position(key, point), front)
        self.assertIsNone(state.target(key.region))
        settings.use_snap = True
        self.assertEqual(op.modal(self.ctx, event('LEFTMOUSE', 'RELEASE')), {'FINISHED'})
        self.assertEqual(Vector(point.position), front)
        self.assertIsNone(state.target(key.region))

        point.position = original
        for confirm in ('ESC', 'RET'):
            op = Gesture(operators.CANON_OT_move_endpoint)
            self.assertEqual(op.invoke(self.ctx, self.event(300, 'G')), {'RUNNING_MODAL'})
            op.modal(self.ctx, event('MOUSEMOVE'))
            self.assertLess((state.displayed_position(key, point) - front).length, 1e-5)
            op.modal(self.ctx, event(confirm))
            self.assertIsNone(state.target(key.region))
            expected = original if confirm == 'ESC' else front
            self.assertLess((Vector(point.position) - expected).length, 1e-5)

    def test_model_pick_and_fixed_samples(self):
        self.enable_snap('VERTEX', 'FACE')
        region, view = self.ctx.region, self.ctx.region_data
        cube = bpy.data.objects['Cube']
        self.addCleanup(setattr, cube, 'scale', tuple(cube.scale))
        cube.scale = (1, 1.5, 0.75)
        bpy.context.view_layer.update()

        def sample(world, offset=(0, 0)):
            pixel = location_3d_to_region_2d(region, view, Vector(world))
            return pick(region, view, pixel + Vector(offset), Vector())

        center = sample((0, 0, 0))
        self.assertEqual(center.kind, 'SURFACE')
        corners = [cube.matrix_world @ v.co for v in cube.data.vertices]
        front = max(corners, key=lambda p: (view.view_matrix @ p).z)
        back = min(corners, key=lambda p: (view.view_matrix @ p).z)
        self.assertEqual(sample(front).kind, 'VERTEX')
        self.assertNotEqual(sample(back).position, back)
        edge = max(corners, key=lambda p: location_3d_to_region_2d(region, view, p).x)
        self.assertEqual(sample(edge, (5, 0)).position, edge)
        storage.create_measurement(self.scene, center.position, front)
        cube.scale = (0.1, 0.1, 0.1)
        bpy.context.view_layer.update()
        self.assertEqual(sample(edge).kind, 'FREE')
        self.assertEqual(Vector(self.data.points[1].position), front)

    def test_collection_instance(self):
        self.enable_snap('VERTEX')
        collection = bpy.data.collections.new("Pick sample")
        mesh = bpy.data.meshes.new("Triangle")
        mesh.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
        obj = bpy.data.objects.new("Source", mesh)
        collection.objects.link(obj)
        instance = bpy.data.objects.new("Instance", None)
        instance.instance_type = 'COLLECTION'
        instance.instance_collection = collection
        self.scene.collection.objects.link(instance)
        self.addCleanup(bpy.data.collections.remove, collection)
        self.addCleanup(bpy.data.meshes.remove, mesh)
        self.addCleanup(bpy.data.objects.remove, obj, do_unlink=True)
        self.addCleanup(bpy.data.objects.remove, instance, do_unlink=True)
        instance.location = self.position(250)
        bpy.context.view_layer.update()
        target = pick(self.ctx.region, self.ctx.region_data, (250, 400), Vector())
        self.assertEqual(target.kind, 'VERTEX')
        self.assertEqual(target.position, instance.location)
        storage.create_measurement(self.scene, target.position, Vector())
        mesh.clear_geometry()
        bpy.context.view_layer.update()
        self.assertEqual(pick(self.ctx.region, self.ctx.region_data, (250, 400), Vector()).kind, 'FREE')
        self.assertEqual(Vector(self.data.points[0].position), target.position)

    def test_round_trip(self):
        def snapshot():
            data = bpy.context.scene.canon
            return (
                [(point.id, tuple(point.position)) for point in data.points],
                [(measurement.id, measurement.start_id, measurement.end_id, measurement.projection) for measurement in data.measurements],
                [(guide.id, guide.measurement_id, guide.division, guide.flipped) for guide in data.guides],
                sorted(bpy.data.objects.keys()), sorted(bpy.data.collections.keys()),
            )

        objects = snapshot()[-2:]
        storage.create_measurement(self.scene, (0, 0, 0), (6, 0, 0))

        self.data.guides[0].division = 3

        self.data.measurements[0].projection = 'X'
        self.data.guides[0].flipped = True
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
