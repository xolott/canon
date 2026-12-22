import bpy
from bpy.props import (
    StringProperty,
    FloatVectorProperty
)


class CanonPoint(bpy.types.PropertyGroup):
    id: StringProperty()
    position: FloatVectorProperty(size=3)
