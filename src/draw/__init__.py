import bpy
from .line import line
from .label import label
from ..viewport import state

handlers = []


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
    state.clear()
