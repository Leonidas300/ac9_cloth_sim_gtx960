---
title: Set Up and Run Simulation
sidebar_position: 13
---

# Set Up and Run Simulation

Open **AC9 Run** in the Properties editor on the right. Use **Simulate** to dress the garment or continue calculating from an edited shape.

If you need intermediate frames, enable **Keep Simulate Frames before starting**, using the [recording settings](#recording-progress). It is off by default; after a normal stop, only the stopped shape is retained.

A later run continues from the **currently displayed shape**. If an intermediate frame is displayed, that shape is used. Move the timeline to the last frame first (Shift+Right Arrow) when you want the final shape.

1. Press Simulate and wait while preparation is displayed.
2. Watch the cloth move and its seams close.
3. Press Stop or Esc when it settles. **It does not stop automatically.**
4. Save the .blend with Ctrl+S to retain its shape.

The following sections cover prerequisites, gravity, and hand corrections; storage and deletion are below. See [Placement](placement.md#restore-shapes) for Back to Adjusted Shape.


## Choose mesh resolution {#particle-distance}

Particle Distance (mm) is the spacing between points used to triangulate cloth. It ranges from 2 to 30 mm and defaults to 6 mm. Smaller values can show finer wrinkles but take longer; runtime also depends on the garment and computer.

| Scope | Location |
|---|---|
| Garment default | With nothing selected, AC9 Garment > Simulation in the Properties editor |
| Selected pieces | AC9 Piece > Simulation; the left arrow restores the garment value |

Use individual values for small parts if needed. With multiple selection, check the displayed target and differing-value indicators before editing. Decide particle distance before starting. For stiffness use [Fabric and Interlining](fabric.md); for appearance use [Color and Thickness](appearance.md).


## Simulate

- Purpose: sew the pieces together, continue after editing the pattern or garment shape, or pinch the cloth to adjust it.
- For placement around a body, select the body in the **Body** panel and check that guides are available (otherwise the button is grayed out). Only pieces already placed in 3D are calculated. Unplaced pieces and the seams connected to them are left out of that run. The pattern on/off settings do not change. Pieces laid flat run even without a body.
- Steps: press **Simulate**. The first time you dress, it pulls the seams together from the adjusted shape and lets the cloth hang. Once dressed, it continues from the shape on screen (pieces set to **Freeze** stay as they are). If you have edited the pattern, the edits are first carried onto the garment before it runs.
- How to stop: it does not stop by itself. When the garment has settled, press the button again (it has changed to **Stop**) or press **Esc**. The shape where it stopped is the result. There is no frame limit on running time. Retained frames have a separate setting and a recording limit; see Keeping frames below.
- **Gravity**: on by default. You can switch it while it runs. When you want to close the seams first (to sew a collar or sleeves on before they fall), turn gravity off and run, then turn gravity on once the seams have closed.
- **Floor (Z = 0)**: when on, the cloth rests on a floor at height 0 (nothing is added to the scene). Decide this before you run. It is inside **Settings**.
- **Freeze Garment While Sewing**: on by default, inside **Settings**. When you place one piece again (a collar, a band) on a garment already sewn and run, the garment stays still until that piece is sewn on, so the stitches bring the piece to the garment instead of lifting the garment. Meanwhile the garment is tinted like **Freeze** and cannot be grabbed, and a line under the run buttons says so; once the piece is sewn on, the garment moves and can be grabbed again. When pieces placed again are sewn to each other (two plackets, for example), the garment is not held. If the piece cannot reach its seams, the garment is let go after a while and comes to meet it. Off: the garment and the piece pull on each other, and the garment rises toward the piece. Decide this before you run.
- The line below the run button lists what takes effect now: gravity, seam on/off, active/freeze, piece elastic, Strengthen on/off and multiplier, and eligible fold angles, directions and Taper. See [fold timing](fold-roles.md#when-settings-apply) and [Strengthen](fabric.md). Material properties and particle distance take effect on the next run.
- To move a pinned part of the garment, see [Move a pin while Simulate runs](pins.md#move-in-simulate).
- Expected result: while it runs, the garment moves on screen and the status appears below the button. When you stop it, "done: …" appears (one line; the whole of it is inside **Settings**).
- Limits: after you press it, wait a little before the cloth starts to move (it depends on the computer). Pinch the cloth after it starts moving. If it does not start, `… did not start: <reason>` stays in the status display.

![the AC9 Run panel with Settings open](../img/d_run_settings.png)

The image shows an earlier Japanese interface. For the current **AC9 Run** settings for recording and deleting frames, see [Keeping frames](#recording-progress).

## Grab and smooth cloth

### Grab and move

While it runs, you can pinch and pull the cloth with **Ctrl + left drag** (radius 2 cm). If cloth has pushed through other cloth, press **Alt** during the drag and the cloth you hold passes through other cloth (only while you hold it). If you start grabbing while holding Alt, you grab only the single piece under the mouse.

### Smooth

**Ctrl + Shift + left drag** is the **Smooth** brush. It holds down the floating cloth inside the brush circle and carries it in the direction you drag. Wrinkles are carried along and leave through the hem or loose areas (the cloth length stays the same; this differs from Sculpt's Smooth, which erases wrinkles in place).

Where a piece inside the circle has pushed through itself and flipped over, it is returned to its original orientation as you stroke (areas near fold lines, such as overlapping box pleats, are overlapped on purpose, so they are left alone. Fix crossings with a different piece using Ctrl + Alt pass-through).

You can change the radius and strength with **Smooth** and **Strength** in **Settings**. Pieces set to **Freeze** and pieces set to **Off** cannot be grabbed (if you try, it tells you so).


## Back to Adjusted Shape

- Returns to the adjusted shape (the amount you moved by hand is kept). It does not run a simulation. With pieces selected, it is in their right-click menu and **AC9 Piece > Actions (3D Placement)**; with nothing selected, under **AC9 Garment > Actions** in the Properties editor. To dress again, press **Simulate** after **Back to Adjusted Shape**.
- If you select pieces and then press it, at that moment only those pieces in the dressed garment (both sides of a left/right pair) return to the adjusted shape. The panel shows "Next: 2 piece(s) from placed". The next **Simulate** sews those pieces in from their current shape and continues the others from the result. You may also move the returned pieces with the gizmo before pressing **Simulate**.
- If you press it with nothing selected, it discards the result for the whole garment and returns to the adjusted shape (a confirmation appears). The next **Simulate** dresses from the start.
- How to undo: Ctrl+Z undoes it (the job folder remains).

## Fix This Frame

- **While frames are playing, press this before fixing in Sculpt or Edit Mode.** It makes the frame shown on screen the garment's actual shape, stops playback, and goes straight into Sculpt Mode (the small button on the right goes to Edit Mode). After you fix it, press **Simulate** and it continues from the shape you fixed.
- When to use it: when a collar flipped over in the simulation, cloth sank into the body, or cloth got tangled, and fixing it yourself is faster. Choose the frame you want to fix on the timeline.
- Pressing it stops the playback of the frames (Ctrl+Z returns to playback).
- It appears only while frames are playing (after a run with **Keep Simulate Frames** on, or after a failed run). When there are no frames, the garment's shape is the mesh itself, so you can select the garment and sculpt without pressing it.
- If you forget to press it and sculpt while frames are playing, a red warning appears in the viewport ("Playing frames: hand edits are not visible / Press "Fix This Frame" first (Ctrl+Z returns to playback) / If you do not need the frames, press "Delete Frames""). While frames are playing, edits do not show in the shape.
- As simulation continues, the seams, body and fabric affect the shape you edited. Stop soon after restarting to retain as much of the edit as possible.

## Keeping frames {#recording-progress}

- **Keep Simulate Frames**, at the top of **AC9 Run > Settings** or in the add-on preferences. It is a setting of this PC, not of the file. Off by default.
  - Off: after a normal finish or a stop by you, only the shape where it stopped is kept (no frames).
  - On: up to 1,500 frames are recorded from the start of the simulation for playback on the timeline. Longer recordings use more disk space. Calculation continues after the limit and the last shape is kept.
  - A failed run keeps its frames either way (even when off), so you can see where it broke. The status line then says "The run failed, so the frames were kept (press "Delete Frames" if not needed)".
- **Delete Frames**, inside **Settings** right below the switch: deletes the frames now there and their files. The garment stays in the shape you see now. It cannot be undone. It is grayed out when there are no frames, and asks for confirmation when pressed.
- **Delete Old Runs**, in **Settings > Logs and Saved Data**: **Saved Runs: n MB** is the size of the old simulation result folders beside the .blend. Pressing the button cleans them up. The latest run of each garment stays, and the garment's shape and frames do not change. **Keep Old Runs** in the add-on preferences keeps them from being cleaned up.
- Press Ctrl+S to save the garment shape in the .blend. Saving under another name does not duplicate frame files. To keep them, [back up the result folder](../saving.md#backup) before deletion.

## Result and status display

When you stop the simulation, **Result** in **AC9 Garment** on the Properties editor shows what the result is (if you stopped it, `(stopped)`), the date and time, the frame count, and the time taken.

![the dressed garment and the Result of AC9 Garment](../img/fg_dressed.png)

- `Shape: Ctrl+S to keep it` is a sign that the result shape has not yet been saved in the .blend (after saving it becomes `Shape: saved in the blend`). For a file that has never been saved, `Shape: file never saved`.
- `Frames: on the timeline` is a sign that the frames can be played back. After **Fix This Frame**, it is `Frames: off (shape kept)`; after the frames were deleted (after a run that did not keep frames, or after **Delete Frames**), it is `Frames: dropped (shape kept)`.
- The last line is the job folder name; open it with **Open**. If it cannot be found (for example, you passed along only the .blend), `Result: folder gone` and `Shape stays in garment` appear. The shape remains in the garment and you can continue from it.
- Opening **Logs and Saved Data** in **Settings** below the status display shows the whole status of the last run and **Log** (the whole previous log). If something looks wrong, please include the contents of **Log**.

## Experimental Features

When you turn on **Experimental Features** in the add-on preferences (Edit -> Preferences -> Add-ons -> AC9 Cloth Sim), features that are still being tried appear. It is off by default, and this manual is written for the screen with it off.

- **Phase Sim**: sews step by step and stops by itself once all the set steps are done. To keep frames after successful completion, turn **Keep Simulate Frames** on. When off, only the last shape remains.
- How the seams pull together, and a piece's **Layer**.

[Piece Roles (Experimental)](roles.md) explains roles and Phase Sim. Roles are not required for normal Simulate.

## Record runtime anomaly candidates (experimental) {#anomaly-recording}

Enable Experimental Features to show Record Run Anomalies under Settings. It is off by default; enable it before starting Simulate.

It records candidate movement, opposing seam pulls, and turning, and normally continues running. Read stage, frame, and target under Settings > Log. Recording off, recording with no candidates, and recorded candidates are different states. A good garment can also produce candidates.

These are historical run records, separate from current-shape diagnosis; they do not repaint past locations red. The normal crossing guard remains independent. Recording may use a one-shot start rather than a prepared fast session.

Disabling Experimental Features ignores a saved checkbox in normal UI runs while retaining the saved value.
