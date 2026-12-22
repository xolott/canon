import bpy


class CanonTool(bpy.types.WorkSpaceTool):
    bl_space_type = 'VIEW_3D'
    bl_context_mode = 'OBJECT'
    bl_idname = "canon.proportion_guides"
    bl_label = "Proportion Guides"
    bl_description = "Create and edit proportion guides"
    bl_icon = "ops.view3d.ruler"

    bl_keymap = (
        ("canon.new_measurement",
         {"type": 'A', "value": 'PRESS'},
         None),
        ("canon.select_guide",
         {"type": 'LEFTMOUSE', "value": 'CLICK'},
         None),
        ("canon.divide_guide",
         {"type": 'RIGHTMOUSE', "value": 'PRESS'},
         None),
        ("canon.move_endpoint",
         {"type": 'LEFTMOUSE', "value": 'CLICK_DRAG'},
         None),
        ("canon.delete_guide",
         {"type": 'X', "value": 'PRESS'},
         None),
    )

    def draw_settings(context, layout, tool):
        layout.operator("canon.new_measurement")


def is_tool_active(context):
    if not context.area or context.area.type != CanonTool.bl_space_type:
        return False
    if context.mode != CanonTool.bl_context_mode:
        return False
    tool = context.workspace.tools.from_space_view3d_mode(context.mode, create=False)
    return tool is not None and tool.idname == CanonTool.bl_idname
