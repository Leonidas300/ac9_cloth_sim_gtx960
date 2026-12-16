# SPDX-License-Identifier: GPL-3.0-or-later
"""Work Screen: the add-on's workspace in one click (Fable review 2026-10-13 §6-2, step 5): the 3D view on the left
(no toolbar, no sidebar), the pattern in the middle with the sidebar and a toolbar wide enough for the tools' names,
the Properties editor (its Tool tab, tool_tab.py) on the right, one timeline under both 3D views (user 2026-10-28,
to scrub the drape's frames; 2026-10-21 had none), no Outliner (user 2026-10-27: the pieces are in Lists > Pieces and
AC9 Piece). The left view opens in perspective at START_VIEW (until 2026-12-08 the user's view was carried over).

The pattern view looks straight down on the layout, orthographic, its rotation locked, framed on the pieces (user
2026-10-21: this replaces the Pattern View button). It is not a local view: pieces drawn or rebuilt later are new
objects, which a local view would not show.

The layout is kept in workspace.blend next to this file (made by experiments/work_screen_regions_2026-10-27/
make_ws_gui.py, the timeline added by experiments/work_screen_timeline_2026-11-02/make_ws_timeline.py: the toolbar
and sidebar widths and which panels are open as saved there; the API cannot set a region's width or a panel's open state). It is loaded with libraries.load, not workspace.append_activate: that
resets every region's size and panel to the defaults (BLO_update_defaults_workspace), so the toolbar came out icons
only and the folded panels open (GUI 2026-10-27). The views are set after it is shown, on a timer (the window's
screen changes after the operator returns).

The file's workspace carries a version (VERSION, the custom property ac9_ws_version). Every press replaces the copy
in the .blend with a new one from workspace.blend, whatever its version (user 2026-12-08; until then a copy of the
current version was shown again as the user had left it).
"""
from . import messages as MSG
import os
from .i18n import rpt, tx

import bpy

from . import pattern_view as PV
from . import selection as SEL

NAME = "AC9 Cloth Sim"
FILE = os.path.join(os.path.dirname(__file__), "workspace.blend")
VERSION = 6            # workspace.blend's ac9_ws_version (1: the 2026-10-21 layout with the Outliner, no mark;
                       # 2: no timeline; 3: the timeline back; 4: the pattern view's toolbar one icon column wide,
                       # resized by hand in the GUI and taken by experiments/viewport_split_2026-11-29/make_ws_from_user.py;
                       # 5: the same widths with the Setup panel open: 4 was saved with Setup folded, so the sidebar
                       # opened on Body and the next step, New Garment, had to be unfolded first (user 2026-11-30);
                       # 6: Setup the only panel open, every other panel of the tab folded (a beginner pressing Work
                       # Screen was lost among the open panels, user 2026-11-30). Taken with a garment loaded so the
                       # panels shown only then are folded too (Ctrl+click on Setup's header); a panel that never
                       # showed there, such as the deleted-pieces warning, opens as its default)


# The left 3D view on every press: from above at the front left, as a new Blender file opens (its view's rotation),
# on the world origin at about the height of a standing body's middle, near enough to see the whole body. Not the
# user's view carried over (user 2026-12-08: a press puts everything back; the view of the screen it was pressed
# from was the pattern view once that screen was the Work Screen itself).
START_VIEW = {'view_location': (0.0, 0.0, 0.85), 'view_rotation': (0.7124, 0.4411, 0.2874, 0.4641),
              'view_distance': 4.5, 'view_perspective': 'PERSP'}


def _same_file(path):
    return os.path.normcase(os.path.abspath(bpy.path.abspath(path))) == os.path.normcase(os.path.abspath(FILE))


def _load():
    """The workspace from workspace.blend, sizes and panels as saved; the Library entry the load leaves is removed."""
    with bpy.data.libraries.load(FILE, link=False) as (_src, dst):
        dst.workspaces = [NAME]
    for lib in [lib for lib in bpy.data.libraries if _same_file(lib.filepath)]:
        bpy.data.libraries.remove(lib)
    return dst.workspaces[0]


def _settle(ws, old):
    """The new workspace's tab at the end (where append_activate put it); the older copy deleted."""
    win = next((w for w in bpy.context.window_manager.windows if w.workspace == ws), None)
    if win is None:
        return None
    with bpy.context.temp_override(window=win, workspace=ws):
        bpy.ops.workspace.reorder_to_back()
    # not workspace.delete: it deletes the window's own workspace (later, from the event loop), whatever the
    # context override says, so it took the new one (GUI 2026-10-27)
    if old is not None and old.name in bpy.data.workspaces and \
            not any(w.workspace == old for w in bpy.context.window_manager.windows):
        bpy.data.batch_remove({old})
    return None


def pattern_view(win, area):
    """Make `area` the pattern view: looking down the layout's z, orthographic, rotation locked, framed on the pieces.
    Once locked it is left as the user moved or zoomed it."""
    rv3d = area.spaces.active.region_3d
    scr = win.screen
    if not scr.get(FRAMED_MARK):
        # framed once per screen, on the pieces and the silhouettes (or round the origin when there is nothing yet):
        # the workspace file's pattern view comes locked already, looking 2.3 m beside them (user 2026-11-28)
        from . import view_setup
        if view_setup.frame_pattern(bpy.context, area):
            scr[FRAMED_MARK] = True
    if rv3d.lock_rotation:
        return
    emp = PV.layout_empty(bpy.context)
    rv3d.view_perspective = 'ORTHO'
    if emp is not None:
        rv3d.view_rotation = emp.matrix_world.to_quaternion()
    else:
        rv3d.view_rotation = (1.0, 0.0, 0.0, 0.0)            # top: the layout is made on the floor
    rv3d.lock_rotation = True
    from . import view_setup
    view_setup.frame_pattern(bpy.context, area)      # the rotation just set: framed again under it


LOOK_MARK = 'ac9_view_look'      # set on the screen once its views were given view_look
ROWS_MARK = 'ac9_view_rows'      # set on the screen once its views were given view_rows


def view_rows(area, pattern):
    """The rows above one of the workspace's two views (user 2026-11-29: the two views showed the same two rows, the
    tool settings twice as the tool is the workspace's, and the 3D view's shading switch was cut off at its right end):
    one row each. The 3D view keeps its header, its menus folded into one button so the shading and Overlays fit, and
    lists its own tools (toolbar._view_tools). The pattern view drops the tool settings row and keeps the header, which
    starts with Overlays and the tool's settings and hints (ui._header_tool_settings; Blender hides the tool settings
    row together with the header, GUI 2026-11-29), its menus folded, and no navigation gizmo (its rotation is locked).
    A right-click on the header brings the row back. Set once per screen (ROWS_MARK): rows the user changed stay."""
    sp = area.spaces.active
    try:
        sp.show_region_header = True
        sp.show_region_tool_header = False
        sp.show_region_toolbar = True
        area.show_menus = False
        sp.show_gizmo = True          # Whole Pieces' move / rotate gizmo; its switch is not in the AC9 headers
        if pattern:
            sp.show_gizmo_navigate = False
    except (AttributeError, TypeError):      # a Blender without one of these: that view left as it is
        pass
FRAMED_MARK = 'ac9_view_framed'  # set on the screen once its pattern view was framed (later, left as the user has it)


def view_look(sh, pattern=False):
    """The lighting of one of the workspace's 3D views (a tester new to Blender found the all-gray screen hard to
    start with). Only this view's own shading: the background stays the theme's, as in every other workspace (a light
    one washed out the add-on's white selection and seam lines); no Preferences, no scene, World or view transform
    setting. Set once per screen (LOOK_MARK): a view the user changed afterwards is left as it is. A failure here never
    stops the Work Screen's layout.

    Solid: the built-in studio light 'paint' lights the front evenly; 'Default' left the body's front and legs dark
    gray (a mid-gray body's thigh 125 / shin 73 of 255 against 196 / 174 with 'paint', GUI 2026-11-13; the view
    transform was not involved: Standard gave the same pixels in Solid). No cavity (it made the cloth and the body
    look dirty, user 2026-11-13). No Solid shadows: their direction is the scene's (scene.display), which stays the
    user's.
    Material Preview: the built-in 'city' HDRI, a neutral light (the default 'forest' read brownish).
    studio_light names what the view's current mode uses, so each is set in its mode, the view's own mode put back."""
    old = sh.type
    try:
        for mode, light in (('SOLID', 'paint.sl'), ('MATERIAL', 'city.exr')):
            try:
                sh.type = mode
                if mode != 'SOLID' or sh.light == 'STUDIO':      # a Solid view on MatCap / Flat is left so
                    sh.studio_light = light
            except (TypeError, ValueError):     # a mode or built-in light this Blender lacks: that one left as it was
                pass
    finally:
        try:
            sh.type = old
        except (TypeError, ValueError):
            pass


MOVED_COUNT = 'ac9_view_moved'          # on the screen: how many objects the last Work Screen moved, and where
MOVED_INTO = 'ac9_view_moved_into'


def _configure(view=None, win=None, moved=None):
    """The two 3D views (the left one: the view carried over, no sidebar; the right one: looking at the pattern, its
    rotation locked, the sidebar on the add-on's tab beside it, user 2026-10-21) and the Properties editor's Tool tab,
    in the window showing the workspace."""
    win = win or next((w for w in bpy.context.window_manager.windows if w.workspace.name == NAME), None)
    if win is None:
        return None
    try:
        if win not in bpy.context.window_manager.windows[:] or win.workspace.name != NAME:
            return None
    except ReferenceError:
        return None
    with bpy.context.temp_override(window=win):
        _configure_window(win, view, moved)
    return None


def _configure_window(win, view, moved=None):
    scr = win.screen
    names, into = moved or ([], '')
    scr[MOVED_COUNT] = len(names)       # 0 clears the line from the last press
    scr[MOVED_INTO] = into
    vs = sorted((a for a in scr.areas if a.type == 'VIEW_3D'), key=lambda a: a.x)
    for i, a in enumerate(vs):
        sp = a.spaces.active
        # Work Screen hides rigs in its views only; deformation and other workspaces stay unchanged.
        # Reapply on each press, including workspaces saved by an older add-on (user 2026-12-02).
        sp.show_object_viewport_armature = False
        sp.show_region_ui = i == len(vs) - 1
        # Blender's move or rotate gizmo on what is picked, as Whole Pieces shows it (bl_widget); off in Blender by
        # default. Only these views: other workspaces' views stay the user's (user 2026-11-17). One kind at a time,
        # Whole Pieces' Gizmo (W): together the rotate rings hid the move arrows but their tips (user 2026-11-19)
        if i == 0 and view is not None:
            for k, v in view.items():
                setattr(sp.region_3d, k, v)
        _set_gizmo(sp, bpy.context.scene)
        for r in a.regions:
            if r.type == 'UI':
                try:
                    r.active_panel_category = 'AC9 Cloth Sim'
                except (TypeError, AttributeError):
                    pass
    for a in scr.areas:
        if a.type == 'PROPERTIES':
            a.spaces.active.context = 'TOOL'
    if not scr.get(LOOK_MARK):
        for i, a in enumerate(vs):
            view_look(a.spaces.active.shading, pattern=len(vs) >= 2 and i == len(vs) - 1)
        scr[LOOK_MARK] = True
    if len(vs) >= 2 and not scr.get(ROWS_MARK):
        for i, a in enumerate(vs):
            view_rows(a, pattern=i == len(vs) - 1)
        scr[ROWS_MARK] = True
    if len(vs) >= 2:
        pattern_view(win, vs[-1])
        from . import view_setup
        notes = view_setup.configure(bpy.context, win, vs[0], vs[-1])
        scr['ac9_view_warning'] = '\n'.join(notes)
    for a in scr.areas:
        a.tag_redraw()
    return None


class AC9_OT_SimWorkScreen(bpy.types.Operator):
    """Show the AC9 Cloth Sim workspace: the 3D view on the left, the pattern in the middle with the tools and the sidebar, the Properties editor's Tool tab (the selected piece's or seam's settings) on the right. Made anew on every press: anything changed in it is put back as it was"""
    bl_idname = "ac9_cloth_sim.work_screen"
    bl_label = "Work Screen"
    bl_options = {'UNDO'}

    @classmethod
    def poll(cls, context):
        # A detached editor has a temporary Screen, not a full workspace layout.
        if context.window is None or context.window.parent is not None or context.window.screen.is_temporary:
            cls.poll_message_set(tx("Not in a separate window"))
            return False
        return True

    def execute(self, context):
        # Made anew from workspace.blend on every press, the copy already in the file replaced whatever its version:
        # the button is how a user puts the screen back. A copy that was reused kept what had gone wrong in it (a
        # pattern view turned by a view-syncing add-on while its rotation was locked, which the press could not
        # straighten; its lock taken off by hand, so the tools no longer took it for the pattern view; user 2026-12-08).
        win = context.window
        old = bpy.data.workspaces.get(NAME)
        if not os.path.exists(FILE):
            self.report({'ERROR'}, MSG.message("The workspace file is missing: {0}", FILE))
            return {'CANCELLED'}
        if context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        from . import view_setup
        view_setup.organize_existing(context)
        moved = view_setup.collect_root(context)
        if old is not None:            # renamed so the new one takes the name; deleted once no window shows it
            old.name = NAME + " (old)"
        ws = _load()
        from . import silhouette
        silhouette.initialize_position(context)
        win.workspace = ws
        bpy.app.timers.register(lambda: _settle(ws, old), first_interval=0.1)
        bpy.app.timers.register(lambda: _configure(dict(START_VIEW), win, moved), first_interval=0.2)
        return {'FINISHED'}


AVATAR_FILE = os.path.join(os.path.dirname(__file__), "avatar.blend")
AVATAR_COLLECTION = "AC9 Avatar"        # the collection in avatar.blend: the body mesh, its rig and the eyes
AVATAR_BODY = "AC9 Avatar"              # the body mesh in it
AVATAR_MARK = "ac9_avatar"              # on the collection Add Avatar linked: found again when renamed


def added_avatar(context):
    """The collection of an avatar Add Avatar already put in this scene (marked, or by name in older files), or None."""
    def walk(c):
        for ch in c.children:
            yield ch
            yield from walk(ch)
    layer = context.view_layer.objects
    for c in walk(context.scene.collection):
        # in this scene's collections and with a mesh still in the view layer: an emptied collection or another
        # scene's never blocks adding (there is no remove button to get out of it)
        if (c.get(AVATAR_MARK) or c.name.startswith(AVATAR_COLLECTION)) and any(
                o.type == 'MESH' and layer.get(o.name) == o for o in c.all_objects):
            return c
    return None


def _already_text(have):
    from .core import overlay_policy as OP
    return rpt("An avatar is already in the scene ({0}); to hide it, use {1} in the 3D view's header", have.name,
               tx(OP.BY_KEY['show_others_3d']['label']))


class AC9_OT_SimAddAvatar(bpy.types.Operator):
    """Add the add-on's avatar (CC0) to this scene, to dress. It is set as the Body when none is set"""
    bl_idname = "ac9_cloth_sim.add_avatar"
    bl_label = "Add Avatar"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        # a second one stood in the first (user 2026-11-30): grayed out, the reason in the tooltip (a panel button's
        # report reaches the status bar only)
        have = added_avatar(context)
        if have is not None:
            cls.poll_message_set(_already_text(have))
            return False
        return True

    def execute(self, context):
        have = added_avatar(context)
        if have is not None:                         # refused before anything is loaded or the mode changed
            self.report({'WARNING'}, _already_text(have))
            return {'CANCELLED'}
        if not os.path.exists(AVATAR_FILE):
            self.report({'ERROR'}, MSG.message("The avatar file is missing: {0}", AVATAR_FILE))
            return {'CANCELLED'}
        if context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        # appended, not linked and not opened: the scene stays the user's; the Library entry the load leaves goes
        with bpy.data.libraries.load(AVATAR_FILE, link=False) as (_src, dst):
            dst.collections = [AVATAR_COLLECTION]
        same = os.path.normcase(os.path.abspath(AVATAR_FILE))
        for lib in [lib for lib in bpy.data.libraries
                    if os.path.normcase(os.path.abspath(bpy.path.abspath(lib.filepath))) == same]:
            bpy.data.libraries.remove(lib)
        coll = dst.collections[0]
        if coll is None:
            self.report({'ERROR'}, MSG.message("The avatar file has no collection {0}", AVATAR_COLLECTION))
            return {'CANCELLED'}
        coll[AVATAR_MARK] = True
        context.scene.collection.children.link(coll)
        # added after the Work Screen was set up: kept out of its pattern view, nothing else changes (user 2026-11-28)
        from . import view_setup
        view_setup.keep_out_of_pattern(context, coll)
        body = next((o for o in coll.objects if o.type == 'MESH' and o.name.startswith(AVATAR_BODY)
                     and not o.name.startswith(AVATAR_BODY + " ")), None)
        SEL.deselect_all(context)
        if body is not None:
            # A newly added avatar starts unmeasured. Clear only this appended
            # body's bundled sample measurements; existing scene bodies keep theirs.
            from .measure_tool import PROP, GEO
            for key in (PROP, GEO):
                if key in body:
                    del body[key]
            body.select_set(True)
            context.view_layer.objects.active = body
            props = getattr(context.scene, 'ac9_cloth_sim', None)
            if props is not None and props.body is None:
                props.body = body
        return {'FINISHED'}


CLASSES = (AC9_OT_SimWorkScreen, AC9_OT_SimAddAvatar)


def _set_gizmo(space, scene, tool_id=None):
    """The Work Screen's 3D view shows Whole Pieces' gizmo of one kind, move or rotate (properties whole_gizmo). Not
    the pattern view (user 2026-11-29, Fable docs/reviews/REVIEW_fable_overlay_per_view_gizmo_2026-11-29.md): its flat
    pieces are locked and take no gizmo, so only the other things it shows could carry one, and those move in 3D."""
    props = getattr(scene, 'ac9_cloth_sim', None)
    rotate = props is not None and props.whole_gizmo == 'ROTATE'
    r3d = getattr(space, 'region_3d', None)
    pattern = r3d is not None and r3d.lock_rotation           # the pattern view (toolbar._work_view)
    enabled = not pattern and (tool_id is None or tool_id == 'ac9_cloth_sim.transform_pattern_tool')
    space.show_gizmo_object_translate = enabled and not rotate
    space.show_gizmo_object_rotate = enabled and rotate
    space.show_gizmo_object_scale = False


def apply_gizmo(context):
    """whole_gizmo changed: the Work Screen's 3D views in every window follow."""
    wm = context.window_manager
    for win in wm.windows if wm else []:
        if win.workspace is None or win.workspace.name != NAME:
            continue
        tool = win.workspace.tools.from_space_view3d_mode('OBJECT', create=False)
        tool_id = tool.idname if tool else ''
        for a in win.screen.areas:
            if a.type == 'VIEW_3D':
                _set_gizmo(a.spaces.active, win.scene, tool_id)
                a.tag_redraw()


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
