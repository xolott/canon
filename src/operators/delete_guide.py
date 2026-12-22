import bpy

from ..tool import is_tool_active
from ..viewport import state
from ..storage import delete_guide


class CANON_OT_delete_guide(bpy.types.Operator):
    bl_idname = "canon.delete_guide"
    bl_label = "Delete Guide"
    bl_options = {'UNDO'}

    guide_id: bpy.props.StringProperty(options={'HIDDEN'})

    @classmethod
    def poll(cls, context):
        return context.region_data is not None and is_tool_active(context)

    def invoke(self, context, event):
        self.guide_id = state.selected(state.view_key(context)) or ""
        if not self.guide_id:
            self.report({'INFO'}, "Select a ruler first")
            return {'CANCELLED'}
        return self.execute(context)

    def execute(self, context):
        if not delete_guide(context.scene, self.guide_id):
            return {'CANCELLED'}

        state.forget_guide(context.scene, self.guide_id)

        for window in context.window_manager.windows:
            if window.scene == context.scene:
                for area in window.screen.areas:
                    if area.type == 'VIEW_3D':
                        area.tag_redraw()

        return {'FINISHED'}
