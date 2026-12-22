import bpy
from .line import line
from .label import label
from ._state import handlers, previews, point_overrides, selection


def set_preview(key, point_a, point_b):
    previews[key] = (
        point_a,
        point_b
    )


def pop_preview(key):
    previews.pop(key, None)


def register():
    handlers.append(
        bpy.types.SpaceView3D.draw_handler_add(
            line, (), 'WINDOW', 'POST_VIEW'
        )
    )

    handlers.append(
        bpy.types.SpaceView3D.draw_handler_add(
            label, (), 'WINDOW', 'POST_PIXEL'
        ))


def unregister():
    for handler in handlers:
        bpy.types.SpaceView3D.draw_handler_remove(handler, 'WINDOW')

    handlers.clear()
    previews.clear()
    point_overrides.clear()
    selection.clear()
