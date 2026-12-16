---
title: Find Your Way Around the Work Screen
sidebar_position: 1
---

# Find Your Way Around the Work Screen

Pressing **Work Screen** hides armatures (bones) in its views. Character deformation continues to work, and other workspaces keep their display settings.

**Work Screen** makes the screen anew on every press: anything changed in it (the views' direction and zoom, panel widths, split areas) is put back. If the screen gets into a bad state, press it again. To just go back to it, click the **AC9 Cloth Sim** tab among the workspaces at the top of the window.

Use the left view for the garment in 3D and the center view for flat patterns. First [open the Work Screen](../blender-basics.md#open-work-screen), then locate the areas below.

<a id="where-to-work"></a>

Click an image to inspect it at full size. Use the overview to locate areas and enlarge it to read fine details.

## Locate the areas in the image

[![Work Screen: 3D view on the left, pattern view in the center, tools at its left, N sidebar at its right, Properties editor at the far right](../img/d_screen_guide.svg)](../img/d_screen_guide.svg)

The overview marks the same five areas (1–5) in both languages. Match each numbered area to the location in this table.

| Location | Area | What to do here |
|---|---|---|
| 1: Left | 3D view | Inspect the body and garment, place pieces and check the simulated shape |
| 2: Center | Pattern view | Draw flat pieces and edit points, edges, internal lines and sewing |
| 3: Left edge of the pattern view | Toolbar | Choose pattern tools here. The 3D view also has a toolbar for placement and other 3D tasks. T toggles the toolbar in that view |
| 4: Right edge of the pattern view | N sidebar | Open Setup, Body, Pattern, Lists and Diagnose. N toggles it |
| 5: Far right | Properties editor | Run simulation and edit the selected piece, seam or internal line |

The long strip at the bottom, with frame numbers and playback buttons, is the timeline. Use it to choose a recorded frame when records are available.

<a id="tool-header-versus-tool-tab"></a>

<a id="find-tool-settings"></a>

## Header: tool settings and operation hints

**The horizontal row along the top of each viewport is its header.** Both the left 3D view and center pattern view have one. Overlays is at the left end; settings and key hints for the active tool appear to its right. The contents change with the tool.

| Active tool | Where to look | Example |
|---|---|---|
| Add Seam | Pattern view header | One Edge or Two Points |
| A 3D-only tool such as 3D Placement | 3D view header | Drag-operation hint |
| Whole Pieces | Pattern settings in the pattern header; 3D gizmo switch in the 3D header | Switch between move arrows and rotation rings |

Tool settings control how the active tool behaves. Blender also uses a separate row called the Tool Header for these settings. AC9's Work Screen combines them into its single header row instead. Do not look for another row below the one in this image.

[![Tool in use: Add Seam. One Edge and Two Points in the pattern view's header](../img/d_header_seam_detail.svg)](../img/d_header_seam_detail.svg)

**Add Seam: the pattern view header.** Switch between One Edge and Two Points here.


[![Tool in use: 3D Placement. Its drag-operation hint in the 3D view's header](../img/d_header_place_detail.svg)](../img/d_header_place_detail.svg)

**3D Placement: the 3D view header.** The hint explains that dragging places the piece at that location.


[![Tool in use: Whole Pieces. Its keys in the pattern view's header, the gizmo switch (move or rotate) in the 3D view's](../img/d_header_whole_detail.svg)](../img/d_header_whole_detail.svg)

**Whole Pieces: G / R / S in the pattern header; move/rotate switches in the 3D header.** The keys move, rotate, or scale the pattern; the arrow and rotation icons switch the 3D gizmo.


<a id="open-the-selected-items-settings"></a>

## Properties editor: selected-item attributes

**The separate editor at the far right is the Properties editor.** Selecting a piece in either viewport shows AC9 Piece; a seam shows AC9 Seam, and an internal line shows AC9 Internal Line. Select the target, then look in the Properties editor. With nothing selected, garment-wide settings appear.

AC9 panels appear in its Tool tab. If a different tab is open, select Tool, the top icon in the vertical tab column. AC9 Run appears above the selected-target panel.

[![Tool, the top tab of the vertical column at the left; AC9 Run and the selected piece's AC9 Piece to its right](../img/d_props_tool_guide.svg)](../img/d_props_tool_guide.svg)

## Choose a tool

See [Patterns](pattern.md) for drawing and editing, [Seams](seams.md) for sewing, [Placement](placement.md) for arranging in 3D, and [Measurement](measure.md) for measuring.

[![The pattern toolbar](../img/d_toolbar.png)](../img/d_toolbar.png)

- Hold a tool button to choose other tools in its group.
- If tools are missing, check Object Mode and Setup > Pattern Tools. AC9 tools do not appear in Edit Mode.
- Blender’s standard selection tools do not select pattern pieces. Use Whole Pieces or Edit Pieces.
- Right-click cancels an in-progress operation; otherwise it opens the menu for the target under the pointer. Check the target before choosing an action.

## Overlays

### Overlays in the 3D and pattern views

Open **Overlays at the left end of each view's header**.

| Open from | Settings shown |
|---|---|
| Left 3D view | 3D auxiliary displays and settings shared by both views |
| Center pattern view | Pattern auxiliary displays and settings shared by both views |


The pattern view is the screen for editing flat patterns; the 3D view shows the three-dimensional garment.
In the Work Screen, the pattern view and the 3D view each have **Overlays** at the left end of their header.
Each list shows only the settings that draw in that view and those that draw in both (grouped by Seams, Pieces, Measure, Placement & Silhouettes, and Diagnosis Display). A setting for both has a chain icon at its right end and is the same setting in either list.

[![Overlays opened from the left end of the pattern view's header](../img/d_overlay_pattern.png)](../img/d_overlay_pattern.png)

**Pattern view overlays.** The list contains items drawn in the pattern view and shared items marked with a chain.


[![Overlays opened from the left end of the 3D view's header](../img/d_overlay_3d.png)](../img/d_overlay_3d.png)

**3D view overlays.** The list contains items drawn in the 3D view and shared items marked with a chain.

Each view also has its own eye button: the pattern view's hides what is drawn on the pattern, the 3D view's what is drawn in 3D.
Outside the Work Screen (the sidebar, a 3D view in another workspace) the list shows every setting, with icons left of each name showing where it draws (left slot: Pattern, right slot: 3D; a setting for both shows two; they are not buttons), and the eye there switches both.
Values are shared by all views of the same scene.

**Body & Garment Measurements** and **Measuring Tapes** are the same settings as in the Measure sidebar.
The former controls body measurement lines/labels and matching garment lines in 3D; the latter controls manual 3D tapes and pattern measurement lines/values.
The eye buttons preserve individual values when switched off; selection highlighting may remain visible.

**Back Hatching** under Pieces (on by default) lays black and white stripes over the back of the pieces where it is seen in 3D, so you can tell which side faces out whatever the fabric's color. It is not drawn while Diagnosis shows Face Side.

### Show in 3D

The 3D view's header has four buttons and a v on its right: Garment, Body, Other Objects and Garment Wireframe. Each press shows or hides; pressed in means shown. They are not Overlays, so the Overlays eye does not hide them.

[![The four buttons and the v on the right of the 3D view's header](../img/d_view_show.png)](../img/d_view_show.png)
- **Garment**: hides the dressed garments and placed pieces in this 3D view. Simulation, collisions and seams do not change. It is separate from hiding single pieces (H) and does not change it.
- **Body**: hides the body and the rest of its avatar. It still collides and is still measured. Picking a tool that clicks the body (Measure, the tapes, Edit Measure, 3D Placement) shows it again.
- **Other Objects**: hides everything that is not a garment, a piece or the body (Collision objects, reference objects, an avatar not set as the Body). A hidden Collision object still collides. Use it for items with no body (a bag) to hide an added avatar without deleting it. It hides the objects themselves, so they stay hidden in other workspaces. Cameras and lights are left alone.
- **Garment Wireframe**: draws the cloth the simulation moves, before its display thickness. Not the Wireframe shading mode (where everything becomes lines).
- The v holds the same four, **Show Fabric Thickness** and its Direction (Inside, Center, Outside).

[![The Show in 3D list opened from the v](../img/d_view_show_open.png)](../img/d_view_show_open.png)
Move Silhouettes is an operation performed on the pattern view.

**Seams** controls only 3D visibility. **Show Seams with Other Tools** controls pattern reference seams independently of the 3D switch. Edit Seams, Add Seam and Add M:N always show working pattern seams and A/B, even when Overlays is off.
Rows are aligned without child indentation. **Color by Fabric** is disabled while **Piece Colors** is off.
