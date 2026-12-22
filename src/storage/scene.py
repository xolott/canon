import bpy
from bpy.props import (
    StringProperty,
    CollectionProperty,
)

from .guide import CanonGuide
from .measurement import CanonMeasurement
from .point import CanonPoint


class CanonSceneData(bpy.types.PropertyGroup):
    id: StringProperty()
    points: CollectionProperty(type=CanonPoint)
    measurements: CollectionProperty(type=CanonMeasurement)
    guides: CollectionProperty(type=CanonGuide)
