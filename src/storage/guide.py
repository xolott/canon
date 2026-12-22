import bpy
from bpy.props import (
    StringProperty,
    IntProperty
)


class CanonGuide(bpy.types.PropertyGroup):
    id: StringProperty()
    measurement_id: StringProperty()
    division: IntProperty(default=1, min=1)
    flipped: bpy.props.BoolProperty(default=False)
