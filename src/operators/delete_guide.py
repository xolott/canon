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
        self.ids = {item[0] for item in state.selection(state.view_key(context))}
        if not self.ids:
            self.report({'INFO'}, "Select a ruler first")
            return {'CANCELLED'}
        return self.execute(context)

    def execute(self, context):
        ids = self.ids if hasattr(self, "ids") else {self.guide_id}
        if not ids or not ids <= {g.id for g in context.scene.canon.guides}:
            return {'CANCELLED'}

        for guide_id in ids:
            delete_guide(context.scene, guide_id)
            state.forget_guide(context.scene, guide_id)

        for window in context.window_manager.windows:
            if window.scene == context.scene:
                for area in window.screen.areas:
                    if area.type == 'VIEW_3D':
                        area.tag_redraw()

        return {'FINISHED'}
