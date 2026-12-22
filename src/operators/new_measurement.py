import bpy

from ..domain.measurement import valid_edit_length
from ..tool import is_tool_active
from ..unit import unit_to_text
from ..viewport import state
from ..viewport.pick import pick, snap_settings
from ..storage import create_measurement


class CANON_OT_new_measurement(bpy.types.Operator):
    bl_idname = "canon.new_measurement"
    bl_label = "New measurement"
    bl_options = {'UNDO'}

    @classmethod
    def poll(cls, context):
        return is_tool_active(context)

    def invoke(self, context, event):
        self.first_point = None
        self.area_key = context.area.as_pointer()
        self.scene_key = context.scene.as_pointer()
        self.region = context.region
        if self.region is None or self.region.type != 'WINDOW':
            self.region = next(
                (region for region in context.area.regions if region.type == 'WINDOW'),
                None,
            )
        if self.region is None:
            return {'CANCELLED'}

        self.region_key = self.region.as_pointer()
        self.view = context.region_data or context.space_data.region_3d

        self.projection = self.view.perspective_matrix.copy()
        self.snap = None
        if hasattr(context.window_manager, 'event_timer_add'):
            self.timer = context.window_manager.event_timer_add(0.1, window=context.window)
        else:
            self.timer = None
        context.window_manager.modal_handler_add(self)

        self.report({'INFO'}, "Place first point")

        return {'RUNNING_MODAL'}

    def sample(self, context, event):
        mouse = (event.mouse_x - self.region.x, event.mouse_y - self.region.y)
        depth = self.first_point if self.first_point is not None else context.scene.cursor.location
        self.projection = self.view.perspective_matrix.copy()
        invert = getattr(event, 'ctrl', False)
        self.snap = snap_settings(context.scene.tool_settings, invert)
        state.set_snap_warning(self.region_key, self.snap.warning)
        target = pick(self.region, self.view, mouse, depth, elements=self.snap.elements)
        state.set_target(self.region_key, target)
        if self.first_point is not None:
            state.set_preview(self.region_key, self.first_point, target.preview)
        context.area.tag_redraw()
        return target.position

    def modal(self, context, event):
        if (
                not self.poll(context)
                or context.area.as_pointer() != self.area_key
                or context.scene.as_pointer() != self.scene_key
                or not any(region.as_pointer() == self.region_key for region in context.area.regions)
        ):
            return self.handle_cancel(context)

        if event.type in {'ESC', 'RIGHTMOUSE'}:
            return self.handle_cancel(context)

        if event.type in {'A', 'X', 'G'}:
            return {'RUNNING_MODAL'}

        if not (
                self.region.x <= event.mouse_x < self.region.x + self.region.width
                and self.region.y <= event.mouse_y < self.region.y + self.region.height
        ):
            return {'PASS_THROUGH'}

        if event.type == 'TIMER':
            if (self.projection != self.view.perspective_matrix
                    or self.snap != snap_settings(context.scene.tool_settings, event.ctrl)):
                self.sample(context, event)
            return {'PASS_THROUGH'}

        if event.type in {'MOUSEMOVE', 'LEFT_CTRL', 'RIGHT_CTRL'}:
            self.sample(context, event)
            return {'RUNNING_MODAL'}

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            return self.handle_left_mouse_click(context, event)

        return {'PASS_THROUGH'}

    def handle_cancel(self, context):
        self.report({'INFO'}, "Measurement cancelled")
        self.clear_preview(context)
        return {'CANCELLED'}

    def handle_left_mouse_click(self, context, event):
        second_point = self.sample(context, event)
        if self.first_point is None:
            self.first_point = second_point
            self.report({'INFO'}, "Place second point")
            return {'RUNNING_MODAL'}

        distance = (second_point - self.first_point).length

        if not valid_edit_length(distance):
            self.report({'WARNING'}, "Points must be different")
            return {'RUNNING_MODAL'}

        self.report({'INFO'}, f"Distance: {unit_to_text(distance)}")
        create_measurement(context.scene, self.first_point, second_point)
        self.clear_preview(context)
        if getattr(context.window_manager, 'canon_continuous', False):
            # Let Blender finish this undo step before starting the next gesture.
            schedule_next(context.window, self.area_key, self.region_key, self.scene_key)
        return {'FINISHED'}

    def clear_preview(self, context):
        if self.timer is not None:
            context.window_manager.event_timer_remove(self.timer)
            self.timer = None
        state.clear_preview(self.region_key)
        if context.area is not None:
            context.area.tag_redraw()

    def cancel(self, context):
        self.clear_preview(context)


def schedule_next(window, area_key, region_key, scene_key):
    def restart():
        context = bpy.context
        if not hasattr(context.window_manager, 'canon_continuous'):
            return
        if window not in context.window_manager.windows[:] or window.scene.as_pointer() != scene_key:
            return
        for area in window.screen.areas:
            if area.as_pointer() != area_key:
                continue
            for region in area.regions:
                if region.as_pointer() == region_key:
                    with context.temp_override(window=window, area=area, region=region):
                        if context.window_manager.canon_continuous and is_tool_active(context):
                            bpy.ops.canon.new_measurement('INVOKE_DEFAULT')
                    return

    bpy.app.timers.register(restart)
