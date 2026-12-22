import bpy
from bpy.props import StringProperty


class CanonMeasurement(bpy.types.PropertyGroup):
    id: StringProperty()
    start_id: StringProperty()
    end_id: StringProperty()
    projection: bpy.props.EnumProperty(
        items=[(key, key.title(), "") for key in ('DIRECT', 'X', 'Y', 'Z')],
        default='DIRECT',
    )
