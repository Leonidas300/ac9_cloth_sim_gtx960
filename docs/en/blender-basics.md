---
title: Blender basics 🎦
sidebar_position: 3
---

# Blender basics 🎦

This page gathers only the Blender views and operations you need to use AC9 Cloth Sim. For Blender as a whole, see [the official Blender manual](https://docs.blender.org/manual/en/latest/) and similar resources.

This page uses the English interface.

<iframe class="manual-video" width="640" height="360" src="https://www.youtube.com/embed/_flVtsI3Xeg?cc_load_policy=1&amp;cc_lang_pref=en&amp;hl=en&amp;playsinline=1" title="Blender basics video" loading="lazy" referrerpolicy="strict-origin-when-cross-origin" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" allowfullscreen></iframe>

[Watch on YouTube](https://youtu.be/_flVtsI3Xeg)

If the video plays in Japanese, choose **Settings → Audio track → English** in the player.

## Opening the work screen

### 1. Find the 3D Viewport

In Blender's **Layout** workspace, the large view is the **3D Viewport**. The tabs along the top, such as Layout and Modeling, switch between workspaces.

### 2. Open the AC9 Cloth Sim sidebar

1. Move the pointer over the 3D Viewport and press **N** to show its sidebar.
2. Click the vertical **AC9 Cloth Sim** tab at the right edge.
3. Expand **Setup** with the arrow beside its heading.

If the tab is missing, check that the add-on is enabled ([installation](install.md)) and that the pointer was over the 3D Viewport when you pressed N.

<a id="open-work-screen"></a>

### 3. Switch to Work Screen

Press **Work Screen** in **Setup**. The image below shows the sidebar **before switching**, with the button you need.

![Before switching: the Work Screen button in Setup](img/d_layout_sidebar.png)

### 4. Look around the new work screen

The button switches to the AC9 Cloth Sim workspace. **The rest of this guide uses this workspace.** The image below shows the screen **after switching**.

![After switching: the whole Work Screen](img/d_screen_guide.svg)

| Place | What you do there |
|---|---|
| **1: 3D Viewport** on the left | View the body and garment; place pieces around the body |
| **2: Pattern view** in the middle | Draw and edit the flat pattern. This view cannot rotate |
| **3: Toolbar** at the left of the pattern view | Choose pattern-editing tools here. The left 3D view also has a toolbar for 3D Placement. **T** toggles the toolbar in that view |
| **4: Sidebar** at the right of the pattern view | Open AC9 Cloth Sim panels. **N** shows or hides the sidebar |
| **5: Properties editor**, the separate area on the far right | Its Tool tab shows the simulation controls and selected-item attributes |

**Simulate is in the Properties editor.** If another tab is open, choose its Tool tab, marked with a screwdriver-and-wrench icon.

To return to the original workspace, click **Layout** along the top.

## Moving the view

| Action | Mouse / keys |
|---|---|
| Rotate | Drag while holding the middle button (wheel) |
| Pan | Drag with **Shift** + middle button |
| Zoom in/out | Turn the wheel |
| View from front, side, top | **1** / **3** / **7** on the numpad |
| Zoom to the selected item | **.** (period) on the numpad |
| See everything | **Home** |
| Maximize/restore the current view | **Ctrl+Space** |

- The pattern view in the middle of the work screen does not rotate. Only the 3D Viewport on the left rotates.
- You can also rotate by dragging the colored axis circle at the upper right of the 3D Viewport (the navigation gizmo). Clicking an axis circle shows the view from that direction.

### When you have no middle button or numpad (laptops, etc.)

In "Edit" > "Preferences" > "Input", turn on these two options.

- **Emulate 3 Button Mouse**: **Alt** + left drag acts as a middle-button drag.
- **Emulate Numpad**: The number keys in the top row of the keyboard act as the numpad.

## Selecting

| Action | Mouse / keys |
|---|---|
| Select | Left click |
| Add / remove | **Shift** + left click |
| Select all | **A** |
| Deselect all | **Alt+A** |

- The item you selected last is called the "active" one, and it is drawn in a brighter color than the other selected items. **The Properties editor shows the settings of the active item.** If the setting you expect doesn't appear, check what is active.
- For a button that can't be pressed (gray), put the cursor on it and the reason it can't be pressed appears.

## Moving and undoing

| Action | Keys |
|---|---|
| Move / rotate / scale | **G** / **R** / **S**. Then **X**, **Y**, or **Z** to fix the axis, and type a number for the value |
| Confirm | Left click or **Enter** |
| Cancel (in the middle of an operation) | Right click or **Esc** |
| Undo / redo | **Ctrl+Z** / **Ctrl+Shift+Z** |
| Change the values of the last operation | **F9** (or the small panel at the lower left of the screen) |
| Delete | **X** or **Delete** |
| Search for an operation by name and run it | **F3** |

**Pattern pieces do not move with Blender's G / R / S.** The pieces are locked. To move a whole piece, use the **Whole Pieces** tool, and to fix corners or edges, use the **Edit Pieces** tool.

Right-click has two meanings. In the middle of an operation it cancels, and when you aren't doing anything it shows a menu of what can be used on the item under the cursor (while you hold an AC9 tool).

## Object Mode and Edit Mode

Blender has "modes". You switch them at the upper left of the 3D Viewport, and you can also go back and forth with the **Tab** key.

- **Object Mode**: The mode that handles things (objects) as a whole. **AC9 Cloth Sim is operated in this mode.**
- **Edit Mode**: The mode for directly fixing the vertices, edges, and faces of one object.

Notes:

- **Even if you fix a pattern in Edit Mode, it doesn't go into the pattern data.** The pattern is a display that is rebuilt from the pattern data (the information of one garment). Fix it with AC9's tools.
- AC9's tools are only in the Object Mode tool column. **When you enter Edit Mode, the AC9 tools disappear.** If the tools vanish, return to Object Mode with **Tab**.
- You use Edit Mode only when fixing the shape of the dressed garment yourself (after **Fix This Frame**, if you were playing frames).

## Hiding and showing

- **H** hides the selected item, and **Alt+H** shows everything. A hidden item has not been deleted.
- To exclude a pattern piece from simulation, set its state to **Off**. Hiding it with **H** only changes visibility. See “Active, Freeze and Off” in [Visibility and states](features/pieces.md).
- If you turn off the button of two overlapping circles at the upper right of the 3D Viewport (Overlays), the lines and colors that AC9 Cloth Sim draws on screen also disappear.

## Frames and the Timeline

Turn on **Keep Simulate Frames** to play recorded frames on the timeline. By default, only the shape at the end of a successful run is kept. See [recording limits and failed runs](features/run.md#recording-progress).

- **Space** plays and stops.
- **←** / **→** move one frame at a time, and **Shift+←** / **Shift+→** jump to the first and last frame.
- **Some operations depend on which frame is shown.** The second and later **Simulate** continues from the frame shown on screen. When you send to Cloth Retopo or measure the garment, the frame shown on screen is used too. Before pressing, check that you are on the last frame.
- To show the Timeline (the strip of frames), choose "Timeline" from the editor type menu at the upper left of the area.

## Saving files

Press Ctrl+S to save. See [Saving, frames and backups](saving.md) for storage, moving and backup details.

## Installing the add-on and language

See [Installation and requirements](install.md) for installing, updating and language settings.

## Common stumbling points

- **While a Japanese or other input method (IME) is on, keyboard shortcuts don't work.** If keys don't work, first turn the input method off.
- Keys act on the area the cursor is over. For operations in the 3D Viewport, put the cursor over the 3D Viewport first.
- If you pressed something, the screen changed, and you think you can't undo it, try **Ctrl+Z** first.
