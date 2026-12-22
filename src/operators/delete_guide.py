import bpy

from ..draw._state import selection, view_key
from ..storage import delete_guide


class CANON_OT_delete_guide(bpy.types.Operator):
    bl_idname = "canon.delete_guide"
    bl_label = "Delete Guide"
    bl_options = {'UNDO'}

    guide_id: bpy.props.StringProperty(options={'HIDDEN'})

    @classmethod
    def poll(cls, context):
        if not context.area or context.area.type != 'VIEW_3D':
            return False
        if context.mode != 'OBJECT' or context.region_data is None:
            return False
        tool = context.workspace.tools.from_space_view3d_mode('OBJECT', create=False)
        return tool is not None and tool.idname == 'canon.proportion_guides'

    def invoke(self, context, event):
        self.guide_id = selection.get(view_key(context)) or ""
        if not self.guide_id:
            self.report({'INFO'}, "Select a ruler first")
            return {'CANCELLED'}
        return self.execute(context)

    def execute(self, context):
        if not delete_guide(context.scene, self.guide_id):
            return {'CANCELLED'}

        scene_key = context.scene.as_pointer()
        for key, guide_id in list(selection.items()):
            if key[0] == scene_key and guide_id == self.guide_id:
                selection.pop(key)

        for window in context.window_manager.windows:
            if window.scene == context.scene:
                for area in window.screen.areas:
                    if area.type == 'VIEW_3D':
                        area.tag_redraw()

        return {'FINISHED'}
