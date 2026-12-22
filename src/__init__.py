# Runs when the add-on is installed
import bpy.utils

from . import draw, storage
from .operators import (
    CANON_OT_new_measurement,
    CANON_OT_select_guide,
    CANON_OT_divide_guide,
    CANON_OT_move_endpoint,
    CANON_OT_delete_guide,
)
from .tool import CanonTool


def register():
    storage.register()
    bpy.utils.register_class(CANON_OT_move_endpoint)
    bpy.utils.register_class(CANON_OT_new_measurement)
    bpy.utils.register_class(CANON_OT_select_guide)
    bpy.utils.register_class(CANON_OT_divide_guide)
    bpy.utils.register_class(CANON_OT_delete_guide)
    bpy.utils.register_tool(CanonTool, separator=True)
    draw.register()


# Runs when the add-on is uninstalled
def unregister():
    draw.unregister()
    bpy.utils.unregister_tool(CanonTool)
    bpy.utils.unregister_class(CANON_OT_delete_guide)
    bpy.utils.unregister_class(CANON_OT_divide_guide)
    bpy.utils.unregister_class(CANON_OT_select_guide)
    bpy.utils.unregister_class(CANON_OT_new_measurement)
    bpy.utils.unregister_class(CANON_OT_move_endpoint)
    storage.unregister()


if __name__ == "__main__":
    register()
