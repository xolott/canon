"""Transient editing state. Keep Blender records out of these snapshots."""
from typing import NamedTuple


class ViewKey(NamedTuple):
    scene: int
    region: int


_selection = {}
_moves = {}
_previews = {}
_targets = {}
_snap_warnings = {}


def view_key(context):
    return ViewKey(context.scene.as_pointer(), context.region.as_pointer())


def selection(key):
    """Ordered (guide ID, optional endpoint ID) pairs, active last."""
    return _selection.get(key, ())


def selected(key):
    items = selection(key)
    return items[-1][0] if items else None


def set_selection(key, items):
    if items:
        _selection[key] = tuple(items)
    else:
        _selection.pop(key, None)


def forget_guide(scene, guide_id):
    for key, items in list(_selection.items()):
        if key.scene == scene.as_pointer():
            set_selection(key, [item for item in items if item[0] != guide_id])


def preview_move(key, positions):
    _moves[key] = positions


def displayed_position(key, point):
    return _moves.get(key, {}).get(point.id, point.position)


def clear_move(key):
    _moves.pop(key, None)
    _targets.pop(key.region, None)
    _snap_warnings.pop(key.region, None)


# Creation can start in the toolbar. Use the resolved window region.
def set_preview(region_id, start, end):
    _previews[region_id] = (start, end)


def preview(region_id):
    return _previews.get(region_id)


def set_snap_warning(region_id, message):
    if message:
        _snap_warnings[region_id] = message
    else:
        _snap_warnings.pop(region_id, None)


def snap_warning(region_id):
    return _snap_warnings.get(region_id, "")


def set_target(region_id, target):
    if target is None:
        _targets.pop(region_id, None)
    else:
        _targets[region_id] = target


def target(region_id):
    return _targets.get(region_id)


def clear_preview(region_id):
    _snap_warnings.pop(region_id, None)
    _targets.pop(region_id, None)
    _previews.pop(region_id, None)


def clear():
    _selection.clear()
    _moves.clear()
    _previews.clear()
    _targets.clear()
    _snap_warnings.clear()
