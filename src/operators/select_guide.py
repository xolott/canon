import bpy
from ..picking import pick_guide
from ..draw._state import selection, view_key


class CANON_OT_select_guide(bpy.types.Operator):
    bl_idname = "canon.select_guide"
    bl_label = "Select Guide"

    def invoke(self, context, event):
        mouse = (event.mouse_region_x, event.mouse_region_y)

        guide_id = pick_guide(context, mouse)
        selection[view_key(context)] = guide_id

        context.area.tag_redraw()
        return {'FINISHED'}
