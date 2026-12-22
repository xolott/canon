import bpy
from mathutils import Vector
from bpy_extras.view3d_utils import (
    location_3d_to_region_2d,
    region_2d_to_location_3d,
)

from ..storage import InvalidMeasurementLength, move_endpoint
from ..tool import is_tool_active
from ..picking import pick_endpoint
from ..viewport import state


class CANON_OT_move_endpoint(bpy.types.Operator):
    bl_idname = "canon.move_endpoint"
    bl_label = "Move Endpoint"
    bl_options = {'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.region_data is not None and is_tool_active(context)

    def invoke(self, context, event):
        region = context.region
        mouse = Vector((
            event.mouse_prev_press_x - region.x,
            event.mouse_prev_press_y - region.y,
        ))

        point_id, point_position = pick_endpoint(context, mouse)
        if point_id is None:
            return {'CANCELLED'}

        self.point_id = point_id
        self.original_position = Vector(point_position)
        self.region = region
        self.view = context.region_data

        screen_point = location_3d_to_region_2d(
            region, self.view, self.original_position
        )
        if screen_point is None:
            return {'CANCELLED'}

        # Preserve the offset between the click and the endpoint.
        self.grab_offset = screen_point - mouse
        self.area_key = context.area.as_pointer()
        self.key = state.view_key(context)

        self.previous_selection = state.selected(self.key)
        data = context.scene.canon
        measurement_ids = {
            measurement.id for measurement in data.measurements
            if point_id in (measurement.start_id, measurement.end_id)
        }
        for guide in data.guides:
            if guide.measurement_id in measurement_ids:
                state.select(self.key, guide.id)
                break

        self.update_preview(context, event)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def mouse_to_world(self, event):
        mouse = Vector((
            event.mouse_x - self.region.x,
            event.mouse_y - self.region.y,
        )) + self.grab_offset

        return region_2d_to_location_3d(
            self.region,
            self.view,
            mouse,
            self.original_position,
        )

    def update_preview(self, context, event):
        position = self.mouse_to_world(event)
        if position is not None:
            state.preview_move(self.key, self.point_id, position)
        context.area.tag_redraw()
        return position

    def modal(self, context, event):
        if (
            not self.poll(context)
            or context.area.as_pointer() != self.area_key
            or state.view_key(context) != self.key
        ):
            self.cancel(context)
            return {'CANCELLED'}

        if event.type in {'ESC', 'RIGHTMOUSE'}:
            self.cancel(context)
            return {'CANCELLED'}

        if event.type == 'MOUSEMOVE':
            self.update_preview(context, event)
            return {'RUNNING_MODAL'}

        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            # Use the actual release position, even if no final move event occurred.
            position = self.mouse_to_world(event)
            return self.commit(context, position)

        if event.type in {'A', 'X', 'LEFTMOUSE'}:
            return {'RUNNING_MODAL'}

        return {'PASS_THROUGH'}

    def commit(self, context, position):
        try:
            moved = position is not None and move_endpoint(context.scene, self.point_id, position)
        except InvalidMeasurementLength:
            self.report({'WARNING'}, "Invalid measurement length")
            moved = False

        if not moved:
            self.cancel(context)
            return {'CANCELLED'}

        self.clear_preview(context)
        return {'FINISHED'}

    def clear_preview(self, context):
        if hasattr(self, "key"):
            state.clear_move(self.key)
        if context.area is not None:
            context.area.tag_redraw()

    def cancel(self, context):
        if hasattr(self, "key"):
            state.select(self.key, self.previous_selection)
        self.clear_preview(context)
