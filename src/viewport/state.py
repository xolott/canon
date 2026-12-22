"""Transient editing state. Keep Blender records out of these snapshots."""
from typing import NamedTuple


class ViewKey(NamedTuple):
    scene: int
    region: int


_selection = {}
_moves = {}
_previews = {}


def view_key(context):
    return ViewKey(context.scene.as_pointer(), context.region.as_pointer())


def selected(key):
    return _selection.get(key)


def select(key, guide_id):
    if guide_id is None:
        _selection.pop(key, None)
    else:
        _selection[key] = guide_id


def forget_guide(scene, guide_id):
    scene_id = scene.as_pointer()
    for key, selected_id in list(_selection.items()):
        if key.scene == scene_id and selected_id == guide_id:
            del _selection[key]


def preview_move(key, point_id, position):
    _moves[key] = (point_id, position)


def displayed_position(key, point):
    move = _moves.get(key)
    return move[1] if move and move[0] == point.id else point.position


def clear_move(key):
    _moves.pop(key, None)


# Creation can start in the toolbar. Use the resolved window region.
def set_preview(region_id, start, end):
    _previews[region_id] = (start, end)


def preview(region_id):
    return _previews.get(region_id)


def clear_preview(region_id):
    _previews.pop(region_id, None)


def clear():
    _selection.clear()
    _moves.clear()
    _previews.clear()
