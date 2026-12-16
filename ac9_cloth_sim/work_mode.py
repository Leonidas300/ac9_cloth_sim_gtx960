"""The add-on's work mode, asked in one place per way in (Fable 2026-12-11 B-1).

Edit Guides is a mode over the tools, not a tool of its own (the user did not want one more toolbar icon for a step done
once while setting up). Before, each tool checked it by itself and some did not (X did not remove a guide, the cursor
note said Whole Pieces works on the pattern). Now:

- current(context) says the mode, from what the file holds (the guide collection of this scene), so a saved file
  opened again is still in it, and undo cannot lose it.
- IN_3D says, for every operator a tool's key calls, what it does in the 3D view while editing guides. undo_guard,
  which wraps every operator's invoke, asks take() before the operator runs: one place, not one per operator.
  tests/test_work_mode.py fails when an operator in a tool's keymap has no line here.
- quiet_notes(context): the cursor notes (toolbar.hint) say nothing there while editing.
- The red header line and the notice at the top (toolbar.guide_edit_header, _guide_edit_problem) read current().
"""
import bpy

NORMAL, GUIDE_EDIT = 'NORMAL', 'GUIDE_EDIT'

# what a tool's key does in the 3D view (not the pattern view) while editing guides:
PICK = 'PICK'            # a guide near the click is picked; else Blender's own select (the other objects cannot be
#                          picked, guide_edit._lock_others)
PICK_RUN = 'PICK_RUN'    # a guide near the click is picked; else the tool as usual (Measure, 3D Placement)
PASS = 'PASS'            # Blender's own key: G / R / S move the picked cylinder, A selects the guides, menus
REMOVE = 'REMOVE'        # X / Del: the picked guide and its partner (Remove Guide)
DUPLICATE = 'DUPLICATE'  # Shift+D: Duplicate Guide (Blender's copy of the object is never made: Fable A-6)
RUN = 'RUN'              # as usual

IN_3D = {
    # Whole Pieces (the tool Edit Guides sets)
    'pattern_drag': PICK, 'pick_piece_under': PICK, 'pattern_transform': PASS, 'pattern_edit': PASS,
    'pattern_hover': RUN, 'delete_selected': REMOVE, 'duplicate_pieces': DUPLICATE, 'piece_label': PASS,
    'select_all_pieces': PASS, 'context_menu': PASS, 'context_do': PASS, 'set_gap': PASS,
    # the tools of the toolbar module (Measure, tapes, Edit Measure, 3D Placement): a guide first, then the tool
    'tool_click': PICK_RUN, 'tool_hover': RUN, 'place': RUN, 'place_escape': RUN, 'tape_tilt': RUN, 'tape_plane': RUN,
    'measure_tilt_ring': RUN, 'measure_tape': RUN, 'measure_pattern': RUN, 'measure_move_level': RUN,
    # pattern tools: they work in the pattern view; in the 3D view they have nothing to do with guides
    'draw_shape': RUN, 'seam_click': RUN, 'seam_notch': RUN, 'seam_hover': RUN, 'seam_move_side': RUN,
    'add_seam': RUN, 'add_seam_mn': RUN, 'fold_match_mirror': RUN,
    'button_fasten': RUN, 'button_delete_key': RUN, 'button_set_style': RUN, 'button_remove': RUN,
    'button_place': RUN, 'button_no_hole': RUN, 'button_edit_press': RUN, 'button_context': RUN,
    # switching tools, Done
    'use_tool': RUN, 'edit_guides': RUN,
}


# what may run while editing guides; any other AC9 operation that changes the file ends the edit first (Done), in its
# own undo step (user 2026-12-11 b-1: started by mistake, the cylinders and the pattern went apart)
KEEPS_EDIT = frozenset((
    'edit_guides', 'guide_remove_picked', 'guide_make_pair', 'guide_set_shape', 'guide_duplicate',
    'add_guide_cursor', 'add_guide_points', 'add_guide_bones', 'remove_guide', 'detect_guides', 'use_tool',
))


def ends_edit(cls):
    """True for an operator that ends Edit Guides first: an AC9 one with UNDO (it changes the file) not in
    KEEPS_EDIT nor only selecting (undo_guard's inspection list)."""
    from . import undo_guard
    name = getattr(cls, 'bl_idname', '').removeprefix('ac9_cloth_sim.')
    return ('UNDO' in getattr(cls, 'bl_options', ()) and name not in KEEPS_EDIT
            and name not in undo_guard.INSPECTION)


def done_first(op, context, cls):
    """undo_guard's call before an operator runs: while editing guides in this scene, Done for one that ends the
    edit (ends_edit). Said in one line."""
    if not ends_edit(cls) or current(context) != GUIDE_EDIT:
        return
    try:
        bpy.ops.ac9_cloth_sim.edit_guides('EXEC_DEFAULT')
    except RuntimeError:
        return                                  # refused: said by Done; the operation goes on as before
    from . import messages as MSG
    try:
        op.report({'INFO'}, MSG.message("Edit Guides was done first"))
    except Exception:                           # noqa: BLE001 -- an operator that cannot report
        pass


def current(context):
    """GUIDE_EDIT while Edit Guides is on in this scene, else NORMAL."""
    from . import guide_edit as GE
    if not GE.editing():
        return NORMAL
    coll = bpy.data.collections.get(GE.GUIDE_COLL)
    scene = getattr(context, 'scene', None)
    owner = coll.get('ac9_guide_scene') if coll is not None else None
    if owner is not None and scene is not None and owner != scene:
        return NORMAL                       # editing in another scene (Fable A-8)
    return GUIDE_EDIT


def _in_3d(context):
    if context.area is None or context.area.type != 'VIEW_3D':
        return False
    from . import silhouette as SI
    return not SI.pattern_view(context)


def quiet_notes(context):
    """The cursor notes say nothing in the 3D view while editing guides (user 2026-12-11: Whole Pieces said it works
    on the pattern, not on the body)."""
    return current(context) == GUIDE_EDIT and _in_3d(context)


def what(cls):
    """IN_3D's line for an operator class (RUN for one not there)."""
    return IN_3D.get(getattr(cls, 'bl_idname', '').removeprefix('ac9_cloth_sim.'), RUN)


def take(op, context, event, cls):
    """undo_guard's question before an operator's invoke: its result when the mode takes the key, else None (the
    operator runs)."""
    kind = what(cls)
    if kind == RUN or current(context) != GUIDE_EDIT or not _in_3d(context):
        return None
    from . import guide_edit as GE
    if kind in (PICK, PICK_RUN):
        if getattr(op, 'move_only', 'BOTH') not in ('BOTH', None):
            return None                     # a drag of the gizmo's own (Whole Pieces' move-only drag)
        name = GE.pick(context, event.mouse_region_x, event.mouse_region_y)
        if name is not None:
            GE.select(context, name, extend=event.shift)
            return {'CANCELLED'}            # a pick leaves no undo step (a click is not work to undo)
        return None if kind == PICK_RUN else {'PASS_THROUGH'}
    if kind == PASS:
        return {'PASS_THROUGH'}
    if len(GE.picked()) != 1:
        # several picked: Blender deletes their cylinders (their guides go at Done, with partners); no copy of them
        return {'PASS_THROUGH'} if kind == REMOVE else {'CANCELLED'}
    idname = 'guide_remove_picked' if kind == REMOVE else 'guide_duplicate'
    getattr(bpy.ops.ac9_cloth_sim, idname)('EXEC_DEFAULT')
    return {'FINISHED'}
