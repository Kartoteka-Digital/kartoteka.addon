import bpy
from .i18n_data import NATIVE as _NATIVE

def update_statistics_visibility(self, context):
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'VIEW_3D':
                for space in area.spaces:
                    if space.type == 'VIEW_3D':
                        space.overlay.show_stats = self.show_statistics

def update_language(self, context):
    from . import translations
    translations.apply(self.language)


class AddonPrefs(bpy.types.AddonPreferences):
    bl_idname = "kartoteka_addon"

    language: bpy.props.EnumProperty(
        name="Language",
        description="Add-on interface language",
        items=[('AUTO', "Blender", "Same as Blender's interface language"),
               ('EN', "English", ""),
               ('RU', "Русский", "")] + [(c.upper(), n, "") for c, n in _NATIVE],
        default='AUTO',
        update=update_language
    )

    show_statistics: bpy.props.BoolProperty(
        name="Statistics",
        description="Show Viewport Statistics Overlay",
        default=False,
        update=update_statistics_visibility
    )

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "language")
        layout.prop(self, "show_statistics")
        row = layout.row()
        row.operator("object.krt_ao_reset", icon='LOOP_BACK')
        row.operator("wm.krt_crash_report", icon='ERROR')

def register():
    bpy.utils.register_class(AddonPrefs)

    prefs = bpy.context.preferences.addons["kartoteka_addon"].preferences
    update_statistics_visibility(prefs, bpy.context)

def unregister():
    bpy.utils.unregister_class(AddonPrefs)
