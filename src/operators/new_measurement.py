import bpy
from bpy_extras.view3d_utils import region_2d_to_location_3d

from ..draw import set_preview, pop_preview
from ..storage import create_measurement


class CANON_OT_new_measurement(bpy.types.Operator):
    bl_idname = "canon.new_measurement"
    bl_label = "New measurement"
    bl_options = {'UNDO'}

    @classmethod
    def poll(cls, context):
        if not context.area or context.area.type != 'VIEW_3D':
            return False
        if context.mode != 'OBJECT':
            return False
        tool = context.workspace.tools.from_space_view3d_mode('OBJECT', create=False)
        return tool is not None and tool.idname == 'canon.proportion_guides'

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

        context.window_manager.modal_handler_add(self)

        self.report({'INFO'}, "Place first point")

        return {'RUNNING_MODAL'}

    def mouse_to_world(self, event, depth):
        mouse = (
            event.mouse_x - self.region.x,
            event.mouse_y - self.region.y
        )

        return region_2d_to_location_3d(
            self.region,
            self.view,
            mouse,
            depth
        )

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

        if event.type in {'A', 'X'}:
            return {'RUNNING_MODAL'}

        if not (
                self.region.x <= event.mouse_x < self.region.x + self.region.width
                and self.region.y <= event.mouse_y < self.region.y + self.region.height
        ):
            return {'PASS_THROUGH'}

        if event.type == 'MOUSEMOVE' and self.first_point is not None:
            return self.handle_mouse_move(context, event)

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            return self.handle_left_mouse_click(context, event)

        return {'PASS_THROUGH'}

    def handle_cancel(self, context):
        self.report({'INFO'}, "Measurement cancelled")
        self.clear_preview(context)
        return {'CANCELLED'}

    def handle_mouse_move(self, context, event):
        second_point = self.mouse_to_world(event, self.first_point)
        if second_point is None:
            return {'RUNNING_MODAL'}
        set_preview(self.region_key, self.first_point, second_point)
        context.area.tag_redraw()
        return {'RUNNING_MODAL'}

    def handle_left_mouse_click(self, context, event):
        if self.first_point is None:
            self.first_point = self.mouse_to_world(event, context.scene.cursor.location)
            if self.first_point is None:
                return {'RUNNING_MODAL'}
            self.report({'INFO'}, "Place second point")
            return {'RUNNING_MODAL'}

        second_point = self.mouse_to_world(event, self.first_point)
        if second_point is None:
            return {'RUNNING_MODAL'}

        distance = (second_point - self.first_point).length

        if distance < 1e-6:
            self.report({'WARNING'}, "Points must be different")
            return {'RUNNING_MODAL'}

        self.report({'INFO'}, f"Distance: {distance:.3f}")
        create_measurement(context.scene, self.first_point, second_point)
        self.clear_preview(context)
        return {'FINISHED'}

    def clear_preview(self, context):
        pop_preview(self.region_key)
        if context.area is not None:
            context.area.tag_redraw()

    def cancel(self, context):
        self.clear_preview(context)
