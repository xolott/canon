import bpy
from mathutils import Vector
from bpy_extras.view3d_utils import (
    location_3d_to_region_2d, region_2d_to_location_3d, region_2d_to_origin_3d, region_2d_to_vector_3d,
)

from ..domain.constraints import displacement
from ..storage import InvalidMeasurementLength, move_points
from ..unit import input_distance
from ..tool import is_tool_active
from ..picking import endpoint_guide, pick_endpoint
from ..viewport import state
from ..viewport.pick import pick, snap_settings

DIGITS = dict(zip("ZERO ONE TWO THREE FOUR FIVE SIX SEVEN EIGHT NINE".split(), "0123456789"))
DIGITS.update({f"NUMPAD_{i}": str(i) for i in range(10)})


def selected_positions(data, selection):
    guides = {g.id: g.measurement_id for g in data.guides}
    measurements = {m.id: (m.start_id, m.end_id) for m in data.measurements}
    points = {p.id: Vector(p.position) for p in data.points}
    result = {}
    for guide_id, point_id in selection:
        ends = measurements.get(guides.get(guide_id))
        if not ends or (point_id and point_id not in ends):
            return {}
        for key in (point_id,) if point_id else ends:
            if key not in points:
                return {}
            result[key] = points[key]
    return result


class CANON_OT_move_endpoint(bpy.types.Operator):
    bl_idname = "canon.move_endpoint"
    bl_label = "Move Selection"
    bl_options = {'UNDO'}

    from_menu: bpy.props.BoolProperty(options={'SKIP_SAVE', 'HIDDEN'})

    @classmethod
    def poll(cls, context):
        return context.region_data is not None and is_tool_active(context)

    def invoke(self, context, event):
        region = context.region
        self.key = state.view_key(context)
        self.previous_selection = state.selection(self.key)
        self.drag = event.type == 'LEFTMOUSE' and not getattr(self, 'from_menu', False)
        if self.drag:
            self.mouse = Vector((event.mouse_prev_press_x - region.x,
                                 event.mouse_prev_press_y - region.y))
            point_id, position = pick_endpoint(context, self.mouse)
            if not point_id:
                return {'CANCELLED'}
            self.originals = {point_id: Vector(position)}
            self.grab_offset = location_3d_to_region_2d(
                region, context.region_data, Vector(position)
            ) - self.mouse
            guide = endpoint_guide(context, point_id)
            if guide:
                state.set_selection(self.key, [(guide, point_id)])
        else:
            self.mouse = Vector((event.mouse_region_x, event.mouse_region_y))
            self.originals = selected_positions(context.scene.canon, self.previous_selection)
            if not self.originals:
                self.report({'INFO'}, "Select a point or ruler first")
                return {'CANCELLED'}

        self.anchor = next(iter(self.originals.values()))
        self.area_key = context.area.as_pointer()
        self.axis = None
        self.exclude = False
        self.number = ""
        self.timer = None
        if hasattr(context.window_manager, 'event_timer_add'):
            self.timer = context.window_manager.event_timer_add(0.1, window=context.window)
        self.update_preview(context, event)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def delta(self, context, mouse):
        region, view = context.region, context.region_data
        normal = view.view_matrix[2].xyz
        if self.axis:
            index = "XYZ".index(self.axis)
            if self.exclude:
                def on_plane(screen):
                    origin = region_2d_to_origin_3d(region, view, screen)
                    ray = region_2d_to_vector_3d(region, view, screen)
                    if abs(ray[index]) < 1e-5:
                        raise ValueError("Plane is edge-on. Choose another constraint")
                    return origin + ray * ((self.anchor[index] - origin[index]) / ray[index])

                return on_plane(mouse) - on_plane(self.mouse)
            if self.number:
                return Vector()
            if abs(normal[index]) > 0.9999:
                raise ValueError("Axis is end-on. Type a distance")

        def at_depth(screen):
            return region_2d_to_location_3d(region, view, screen, self.anchor)

        return at_depth(mouse) - at_depth(self.mouse)

    def snap_base(self, context):
        settings = context.scene.tool_settings
        points = self.originals.values()
        if settings.snap_target == 'ACTIVE':
            return next(reversed(self.originals.values()))
        if settings.snap_target == 'CENTER':
            pivot = settings.transform_pivot_point
            if pivot == 'CURSOR':
                return context.scene.cursor.location.copy()
            if pivot == 'BOUNDING_BOX_CENTER':
                return Vector([(min(axis) + max(axis)) / 2 for axis in zip(*points)])
        return sum(points, Vector()) / len(points)

    def update_preview(self, context, event):
        mouse = Vector((event.mouse_region_x, event.mouse_region_y))
        invert = getattr(event, 'ctrl', False)
        settings = context.scene.tool_settings
        self.snap = snap_settings(settings, invert)
        self.projection = context.region_data.perspective_matrix.copy()
        state.set_snap_warning(self.key.region, self.snap.warning)
        state.set_target(self.key.region, None)
        if self.drag:
            free = region_2d_to_location_3d(
                context.region, context.region_data, mouse + self.grab_offset, self.anchor
            )
            target = pick(context.region, context.region_data, mouse, self.anchor,
                          free=free, elements=self.snap.elements)
            if target.kind != 'FREE':
                state.set_target(self.key.region, target)
            positions = {next(iter(self.originals)): target.position}
        else:
            constraint = ("Shift-" if self.exclude else "") + (self.axis or "View")
            status = f"Move  {constraint}  {self.number}   |   XYZ axis   Shift XYZ plane   Enter confirm   Esc cancel"
            try:
                positions = self.grab_positions(context, mouse)
            except ValueError as error:
                status = f"Move  {constraint}  {self.number}   |   {error}"
                positions = {}
            context.area.header_text_set(status)
        state.preview_move(self.key, positions)
        context.area.tag_redraw()
        return positions

    def grab_positions(self, context, mouse):
        distance = input_distance(self.number, context.scene.unit_settings)
        settings = context.scene.tool_settings
        # A geometry hit supplies depth even when the axis is end-on.
        if distance is None and self.snap.elements:
            base = self.snap_base(context)
            target = pick(context.region, context.region_data, mouse, base, elements=self.snap.elements)
            if target.kind != 'FREE':
                return self.snapped_positions(settings, base, target)

        delta = self.delta(context, mouse)
        offset = Vector(displacement(delta, self.axis, self.exclude, distance))
        return {key: point + offset for key, point in self.originals.items()}

    def snapped_positions(self, settings, base, target):
        if settings.snap_target == 'CLOSEST':
            base = min(self.originals.values(), key=lambda p: (p - target.position).length)
        delta = Vector(displacement(target.position - base, self.axis, self.exclude))
        # Keep the exact sampled coordinates for the snapped endpoint.
        tip = target.position if self.axis is None else base + delta
        state.set_target(self.key.region, target._replace(preview=tip))
        return {key: tip if point == base else point + delta for key, point in self.originals.items()}

    def modal(self, context, event):
        if (not self.poll(context) or context.area.as_pointer() != self.area_key
                or state.view_key(context) != self.key or event.type in {'ESC', 'RIGHTMOUSE'}):
            self.cancel(context)
            return {'CANCELLED'}

        if event.type == 'TIMER':
            if (self.projection != context.region_data.perspective_matrix
                    or self.snap != snap_settings(context.scene.tool_settings, event.ctrl)):
                self.update_preview(context, event)
            return {'PASS_THROUGH'}

        if event.type in {'MOUSEMOVE', 'LEFT_CTRL', 'RIGHT_CTRL'}:
            self.update_preview(context, event)
            return {'RUNNING_MODAL'}

        if self.drag and event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            return self.commit(context, self.update_preview(context, event))

        if not self.drag and event.value == 'PRESS':
            key = event.type
            if key in {'RET', 'NUMPAD_ENTER', 'LEFTMOUSE'}:
                positions = self.update_preview(context, event)
                return self.commit(context, positions) if positions else {'RUNNING_MODAL'}
            if key in {'X', 'Y', 'Z'}:
                self.axis, self.exclude = (None, False) if (
                    self.axis == key and self.exclude == event.shift
                ) else (key, event.shift)
            elif key in DIGITS:
                self.number += DIGITS[key]
            elif key in {'MINUS', 'NUMPAD_MINUS'}:
                self.number = self.number[1:] if self.number.startswith('-') else '-' + self.number
            elif key in {'PERIOD', 'NUMPAD_PERIOD'} and '.' not in self.number:
                self.number += '.'
            elif key == 'BACK_SPACE':
                self.number = self.number[:-1]
            elif key not in {'A', 'G'}:
                return {'PASS_THROUGH'}
            self.update_preview(context, event)
            return {'RUNNING_MODAL'}

        return {'RUNNING_MODAL'} if event.type in {'A', 'G', 'X', 'LEFTMOUSE'} else {'PASS_THROUGH'}

    def commit(self, context, positions):
        try:
            moved = move_points(context.scene, positions)
        except InvalidMeasurementLength:
            self.report({'WARNING'}, "Invalid measurement length")
            moved = False
        if not moved:
            self.cancel(context)
            return {'CANCELLED'}
        self.clear_preview(context)
        return {'FINISHED'}

    def clear_preview(self, context):
        if self.timer is not None:
            context.window_manager.event_timer_remove(self.timer)
            self.timer = None
        state.clear_move(self.key)
        if context.area is not None:
            if not self.drag:
                context.area.header_text_set(None)
            context.area.tag_redraw()

    def cancel(self, context):
        state.set_selection(self.key, self.previous_selection)
        self.clear_preview(context)
