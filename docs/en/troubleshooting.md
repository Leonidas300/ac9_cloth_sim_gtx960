---
title: Troubleshooting
sidebar_position: 7
---

# Troubleshooting

## Look here first (common stumbling points)

| Problem | What to check first |
|---|---|
| I can't find the run buttons (such as **Simulate**) | They are in the **Tool** tab of the Properties editor at the lower right, not in the sidebar. Check that Properties isn't on another tab such as Render. |
| Keyboard shortcuts don't work | Is a Japanese or other input method (IME) on? Is the cursor over the area you want to operate in? |
| The AC9 tools vanished from the tool column | Did you enter Edit Mode (return to Object Mode with **Tab**)? Is **Pattern Tools** in **Setup** turned off? |
| Pattern pieces don't move with **G** / **R** / **S** | The pieces are locked. Move them with the **Whole Pieces** tool. |
| A button is gray and can't be pressed | Put the cursor on the button and the reason it can't be pressed appears. |
| The pattern view in the middle doesn't rotate | The pattern view only looks from directly above and doesn't rotate. Rotate in the 3D Viewport on the left. |
| I can't rotate the view (no middle button) | Turn on "Emulate 3 Button Mouse" under "Edit" > "Preferences" > "Input", and you can rotate with **Alt** + left drag. |
| Pieces are invisible or faint | Gray translucent means a piece that is **Off**. A red outline and a warning mean a piece whose object alone was deleted with Blender's **X** (you can restore it from the **Pieces** tab of the list). If you hid it with **H**, use **Alt+H**. In the Work Screen, check AC9 Overlays at the left end of the header of each view. |
| I can't grab the cloth in **Simulate** | The cloth doesn't move for a little while after you press it (it depends on the computer). Grab it after it starts moving. You can't grab pieces that are **Freeze** or Off. |
| The Result field shows `folder gone` | You moved or renamed the .blend after saving. The final shape remains, but the frames can't be played back. |
| After installing a new version, "cannot import name …" appears, or the screen differs from the description | Close Blender once and start it again. |

## Operations that can't be undone, and cautions

- **Back to Adjusted Shape** (with nothing selected, under **AC9 Garment > Actions** in the Properties editor): Removes the result of the whole garment. A confirmation appears. You can undo with Ctrl+Z.
- **Simulate**: It does not stop until you press **Stop** or **Esc**. Which frames are kept depends on the [Keep Simulate Frames setting](features/run.md#recording-progress).
- **Delete Frames**: The frames you deleted can't be restored.
- **Simulate** (from the second time), **To AC9 Cloth Retopo**, and **Measure Garment**: While frames are being played back, all of them use the frame shown on screen. Check the Timeline position before pressing.
- **Fix This Frame**: Playback of the frames stops. To go back, use Ctrl+Z.
- Use **Diagnose** for the current shape and diagnose again after editing. A pre-run Watch switch is not required.
- Save a test .blend under another name before using it, and don't overwrite it.
- In current-shape diagnosis, red marks confirmed issues such as crossings; yellow marks crossing candidates whose seams could not be verified. Read the target, counts and unchecked items too. Color alone does not determine quality. Past run records are separate.


Below is the same view before and after deliberately stretching the front panel for diagnosis. Match the red squares and maximum-stretch diamond to the pattern in the [diagnosis display examples](features/diagnosis.md).

![Same view before and after stretching the front panel for diagnosis](img/d_diagnosis_before_after.png)

## When it doesn't work

| Symptom | What to check first | Next step |
|---|---|---|
| Runtime is missing or asks for Newton Python | For a distributed installation, normally leave the Python field empty and restart Blender | Follow [Runtime installation and repair](install.md#runtime), rather than selecting a development Python |
| **Simulate** is gray | Is a body selected in the **Body** panel? Does it show the number of guides? | Select the body; if there are no guides, press **Rebuild Auto Guides**. |
| "○ unplaced pieces are excluded from the calculation" appears | There are pieces not yet placed in 3D. | It can calculate with only the placed pieces. To include the unplaced pieces in the calculation, place them with **3D Placement**. |
| **Rebuild Auto Guides** shows "upright, facing -Y?" | The orientation and pose of the avatar | Use a body that stands upright and faces -Y. |
| The **From Mesh** button can't be pressed | Is a body selected in **Body**? Is the garment mesh in the **Mesh** field (or, with it empty, active)? | Select the body, and put the garment mesh in the **Mesh** field with the eyedropper. |
| **Fix This Frame** doesn't appear | Are frames being played back? | When there are no frames, you can select the garment and sculpt directly without pressing it. If there is no result, dress it with **Simulate**. |
| BOM seams are attached to the piece itself or to pieces of another garment | Several pieces share the BOM's numbers (a project gathering several garments, or parts brought in from other files). The garment group lines in **Setup** (orange means an uncertain split). | Export the garment as FBX with the BOM, put it in the BOM's folder as the only FBX and import again, or read it with **Add FBX** in the BOM box. Without an FBX, delete or switch off the wrong seams in **Edit Seams** and sew with **Add Seam**. |
| BOM seams join the diagonal partner (left and right crossed) instead of the one opposite | Before export, was the piece flipped front-to-back in the 3D garment software? | Flip it back and export the BOM again. If you can't, delete the crossed seams in **Edit Seams** and sew them again with **Add Seam**. |
| **Part to Seam** and **Settle** are gray | Are pieces selected? Are they placed? Are they part of a dressed garment? | Place them and then press. For pieces of a dressed garment, press **Back to Adjusted Shape** first and then press. |
| Cloth stays passed through other cloth and doesn't come back | Are you in **Simulate**? | In **Simulate**, press **Alt** during a Ctrl+drag to let it pass through, and bring it back to the correct side. |
| No red marks | Check the target, counts, unchecked items and problem display after **Diagnose**. | Diagnose again if needed. No red alone is not a pass; see [Diagnosis](features/diagnosis.md). |
| After fixing the pattern, an error such as "changed outside the drafting tools" appears | If you change the pattern data directly as JSON, it can't be carried to the garment. | Fix it with the pattern tools, or do **Back to Adjusted Shape** and dress again. |
| After swapping a seam, the cloth was pulled in | A swapped spot is treated as newly sewn. | This is normal. Run **Simulate** next. |
| The collar flips over, or the joints twist | The placement, and the fields of **AC9 Piece** (such as **Ends**) | Check the placement and those fields. To fix it yourself, press **Fix This Frame** (if frames are playing) and then sculpt. |
| The garment collapses from the start (falls to the waist) | Stop with **Esc** and check which piece collapses first | Check the direction of the seams (**Reverse Direction**) and the placement. |
| The result differs from run to run | Results can vary. | For obvious collapse or twists, check seams and placement first. |
| The shape of the result isn't saved | The `Shape:` line of **Result** in **AC9 Garment** | Save the .blend (Ctrl+S). |
| Pulling the inside of a piece with **Edit Pieces** doesn't move the piece | Moving a whole piece is a different tool. | Switch to **Whole Pieces**. |
| I fixed the pattern but the dressed garment or adjusted shape didn't change. **Update 3D** is red | **3D Follows Edits** in **AC9 Run** is off. | Press **Update 3D**, or press **3D Follows Edits** again. |
| I can't make a shape into a hole (**Convert to Hole** refuses) | Is the shape closed? Does it touch the outline? Does it overlap another hole? Does it have a fold or elastic? | Move the shape away from the outline, and remove any fold or elastic. |
| The wording on screen differs from this guide | Check the guide version and whether the add-on was updated without restarting. | Confirm the version and restart after an update; if it persists, note the screen and error. |

## "doesn't meet the minimum supported version" and it does not install {#blender-version}

"This Blender version (X) doesn't meet the minimum supported version (5.2.0)" comes from Blender: X is the version of the Blender that received the button or ZIP. If X is earlier than 5.2, that version does not accept it. Open Blender 5.2 (any 5.2.x) and drop it on that window again. With several Blender versions installed, check in Help → About Blender that the one your shortcut or taskbar opens is 5.2.

## Reporting a problem {#report}

If a problem occurs, note what you did, what you expected, what actually happened, and any error shown on screen.

For missing frame playback, check the [Keep Simulate Frames setting and range](features/run.md#recording-progress). Running Simulate alone does not determine whether frames were kept.

## Additional checks

| Symptom | Next check |
|---|---|
| A click in 3D Placement does not place a piece | Select the piece in the pattern view first (placing deselects it). Click a placed piece in 3D to select it again |
| Initial preparation seems long | Watch the status under AC9 Run in the Properties editor; do not repeatedly press Start while preparation is progressing |
| Unsupported GPU, driver or GPU memory message | Check [requirements](install.md), follow the displayed driver advice, close unnecessary GPU applications and consider disabling [Fast Simulation Start](preferences.md#fast-start-setting) for low memory |
| Seams stay open or the garment falls through the body | Stop and check seam partners/enabled states, placement and the Body assignment. See Run for gravity switching if sleeves or ribs fall before sewing |
| Distributed calculation environment is missing | Leave Newton Python empty, restart Blender, then install or repair Runtime as described in [installation](install.md#runtime) |

For help, use [the AI guide](before-start.md#ask-ai) or report a problem through [GitHub Issues](https://github.com/openfashion-labs/ac9_cloth_sim/issues). Include add-on/Blender versions, GPU model, reproduction steps and the displayed error. Open the log in the Properties editor under AC9 Run > Settings > Log and Saved Runs; check private paths and project contents before sending.
