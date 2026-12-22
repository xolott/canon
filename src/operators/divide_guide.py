import bpy
from ..draw._state import selection, view_key


class CANON_OT_divide_guide(bpy.types.Operator):
    bl_idname = "canon.divide_guide"
    bl_label = "Divide"
    bl_options = {'UNDO'}

    guide_id: bpy.props.StringProperty(options={'HIDDEN'})

    count: bpy.props.IntProperty(
        name='Divisions',
        default=3,
        min=1
    )

    def invoke(self, context, event):
        self.guide_id = selection.get(view_key(context)) or ""
        if not self.guide_id:
            self.report({'WARNING'}, "Select a ruler first")
            return {'CANCELLED'}
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        for guide in context.scene.canon.guides:
            if guide.id == self.guide_id:
                guide.division = self.count
                if context.area is not None:
                    context.area.tag_redraw()
                return {'FINISHED'}
        return {'CANCELLED'}
