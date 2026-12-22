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
        ("canon.select_guide", {"type": 'LEFTMOUSE', "value": 'CLICK', "shift": True}, None),
        ("canon.move_endpoint", {"type": 'G', "value": 'PRESS'}, None),
        ("wm.call_menu", {"type": 'RIGHTMOUSE', "value": 'PRESS'},
         {"properties": [("name", "CANON_MT_context")]}),
        ("canon.move_endpoint",
         {"type": 'LEFTMOUSE', "value": 'CLICK_DRAG'},
         None),
        ("canon.delete_guide",
         {"type": 'X', "value": 'PRESS'},
         None),
    )

    def draw_settings(context, layout, tool):
        layout.operator("canon.new_measurement")
        layout.prop(context.window_manager, "canon_continuous")


class CANON_MT_context(bpy.types.Menu):
    bl_label = "Proportion Guides"

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'
        layout.operator("canon.divide_guide")
        layout.operator("canon.move_endpoint").from_menu = True
        layout.operator("canon.delete_guide")
        layout.separator()
        for action in ('DIRECT', 'X', 'Y', 'Z', 'FLIP'):
            label = {'DIRECT': 'Direct Distance', 'FLIP': 'Flip Direction'}.get(action, f"Project on {action}")
            layout.operator("canon.direction", text=label).action = action
        layout.separator()
        layout.operator("canon.new_measurement")
        layout.prop(context.window_manager, "canon_continuous")


def is_tool_active(context):
    if not context.area or context.area.type != CanonTool.bl_space_type:
        return False
    if context.mode != CanonTool.bl_context_mode:
        return False
    tool = context.workspace.tools.from_space_view3d_mode(context.mode, create=False)
    return tool is not None and tool.idname == CanonTool.bl_idname
