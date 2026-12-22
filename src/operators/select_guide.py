import bpy
from ..picking import endpoint_guide, pick_endpoint, pick_guide
from ..viewport import state


class CANON_OT_select_guide(bpy.types.Operator):
    bl_idname = "canon.select_guide"
    bl_label = "Select Guide"

    def invoke(self, context, event):
        mouse = (event.mouse_region_x, event.mouse_region_y)

        point_id, _ = pick_endpoint(context, mouse)
        guide_id = endpoint_guide(context, point_id) if point_id else None
        if not guide_id:
            guide_id, point_id = pick_guide(context, mouse), None
        key = state.view_key(context)
        items = list(state.selection(key)) if getattr(event, 'shift', False) else []
        if guide_id:
            item = (guide_id, point_id)
            if item in items:
                items.remove(item)
            else:
                items.append(item)
        state.set_selection(key, items)

        context.area.tag_redraw()
        return {'FINISHED'}
