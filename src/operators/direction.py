import bpy

from ..storage import change_direction
from ..tool import is_tool_active
from ..viewport import state


class CANON_OT_direction(bpy.types.Operator):
    bl_idname = "canon.direction"
    bl_label = "Measurement Direction"
    bl_options = {'UNDO'}

    action: bpy.props.EnumProperty(
        items=[(a, a.title(), "") for a in ('DIRECT', 'X', 'Y', 'Z', 'FLIP')]
    )

    @classmethod
    def poll(cls, context):
        return is_tool_active(context) and bool(state.selected(state.view_key(context)))

    def execute(self, context):
        try:
            if not change_direction(context.scene, state.selected(state.view_key(context)), self.action):
                return {'CANCELLED'}
        except ValueError as error:
            self.report({'WARNING'}, str(error))
            return {'CANCELLED'}
        context.area.tag_redraw()
        return {'FINISHED'}
