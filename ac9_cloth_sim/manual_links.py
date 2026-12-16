# SPDX-License-Identifier: GPL-3.0-or-later
"""Links from the add-on to its docs (the manual site): a help button on each top panel's header (core/manual_pages.py names the
page), and the docs and the AI notes folder (LLM/) in the add-on's preferences. The manual opens in the language
Blender is set to, if the manual has it."""
from pathlib import Path

import bpy

from .core.manual_pages import PANEL_PAGES, page_url

AI_NOTES = Path(__file__).with_name('LLM')


def _locale():
    # The language set in Preferences > Interface > Translation, whether or not the interface itself is translated
    # (some keep the interface in English and translate only the tooltips).
    return bpy.app.translations.locale


class AC9_OT_OpenDocs(bpy.types.Operator):
    """Open the docs in the web browser (on a panel's header, the page for that panel)"""
    bl_idname = 'ac9_cloth_sim.open_docs'
    bl_label = 'AC9 Cloth Sim Docs'

    page: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})

    def execute(self, context):
        bpy.ops.wm.url_open(url=page_url(self.page, _locale()))
        return {'FINISHED'}


class AC9_OT_OpenAINotes(bpy.types.Operator):
    """Open the folder of notes for AI assistants. Give a local AI the folder's path, or drag README.md into an AI chat in the web browser"""
    bl_idname = 'ac9_cloth_sim.open_ai_notes'
    bl_label = 'Open AI Notes Folder'

    @classmethod
    def poll(cls, context):
        return AI_NOTES.is_dir()

    def execute(self, context):
        bpy.ops.wm.path_open(filepath=str(AI_NOTES))
        return {'FINISHED'}


def _help_button(page):
    def draw_header_preset(self, context):
        op = self.layout.operator(AC9_OT_OpenDocs.bl_idname, text='', icon='HELP', emboss=False)
        op.page = page
    return draw_header_preset


def attach(modules):
    """Give the panels of PANEL_PAGES their help button. Run before the panels are registered: Blender reads the
    header callbacks at registration. Returns the panels it found."""
    found = set()
    for mod in modules:
        for name, page in PANEL_PAGES.items():
            cls = getattr(mod, name, None)
            if isinstance(cls, type) and issubclass(cls, bpy.types.Panel):
                cls.draw_header_preset = _help_button(page)
                found.add(name)
    return found


def draw_preferences(layout):
    row = layout.row(align=True)
    row.operator(AC9_OT_OpenDocs.bl_idname, icon='HELP').page = ''
    row.operator(AC9_OT_OpenAINotes.bl_idname, icon='FILE_FOLDER')


CLASSES = (AC9_OT_OpenDocs, AC9_OT_OpenAINotes)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
