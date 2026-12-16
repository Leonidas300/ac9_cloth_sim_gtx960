---
title: Set Folds
sidebar_position: 8
---

# Set Folds

Fold within one piece along an internal line, or between two pieces across a seam. **Folding the placed cloth in advance** and **holding a crease during simulation** are separate settings.

## Set an internal-line fold {#internal-fold}

1. [Draw an internal line](pattern.md#draw-pieces-and-lines) and select it with Edit Pieces.
2. In **AC9 Internal Line** on the Properties editor, enter **Fold Angle**. The range is 0–180°; 0° means no fold.
3. Choose **Mountain** or **Valley** under Direction, seen from the front of the cloth. Flipping the piece in 3D also flips the fold.
4. To fold the Adjusted Shape in advance, choose **Side A** or **Side B** under **Turns**. Check the A/B labels beside the line.

### Choose the turning side

| Turns | Adjusted Shape | When to use it |
|---|---|---|
| No Side | Does not turn a whole side | Set the simulated crease's direction and angle without folding the whole side now |
| Side A | Turns the side labeled A | Choose which side moves and place the cloth already folded |
| Side B | Turns the side labeled B | Move the opposite side |

A newly angled line starts as No Side. **A flat placed shape can still have a simulated crease when its angle is set.** With Side A or Side B, changing the fields folds the adjusted shape immediately; an angle of 0° flattens it again.

A is left and B is right when viewed in the line's drawing direction. A mirrored line inherits mirrored A/B sides, so screen-left is not always A. Check the letters, not just colors.

A line ending inside a piece may not allow a whole side to turn in the adjusted shape, but can still form a simulated crease. Read the reason shown when A/B cannot be assigned.

## Fold across a seam

1. Select a seam with **Edit Seams**.
2. Set its angle, Mountain/Valley direction, and Turns in **AC9 Seam** on the Properties editor.
3. Check which piece rotates and in which direction in the adjusted shape. Direction is relative to the front of the rotating piece.

Internal lines fold within one piece; seams fold between two. Seams continuing in a straight line use the same angle. Unavailable folds show a reason. See [Seams](seams.md) for selection.

Internal lines that a seam runs along can also fold.

## When settings apply {#when-settings-apply}

| Setting | Adjusted shape | Simulation | Changes during a run |
|---|---|---|---|
| Internal-line angle/direction | Folds immediately with Side A/B | Sets the crease angle | Only for lines whose angle was nonzero at the start |
| Internal-line Turns | Chooses the turning side; No Side does not turn a whole side | Does not choose the solver's folding side | Unavailable |
| Internal-line Taper | No change | Softens an end stopping inside the piece | Needs an interior end and nonzero angles at the start and now |
| Seam angle/direction | Rotates the chosen piece | Sets the crease between the pieces | Only for seams whose angle was nonzero at the start |
| Seam Turns | Chooses the rotating piece | Uses its value at the start | Stop, change it, and run again |

To add a fold that was at 0° when the run started, **stop, set the angle, then restart Simulate**. Controls unavailable during a run are gray and show a reason.

Folding a placed shape first applies pending pattern edits needed by that target. If only a simulated result is displayed, the angle is a simulation setting; it does not create a new placed shape just to fold it.

## Soften the end of a crease

**Taper is a length, not an angle.** It sets the distance over which the crease softens from an end inside the piece. It does not affect an end reaching the outline.

- A line with both ends on the outline has no Taper field.
- At a current angle of 0°, the field is disabled.
- A value large relative to the line length weakens the fold along the entire line. Check the displayed unit.


[![Mountain/valley sections and which side rotates](../img/fold_concept.svg)](../img/fold_concept.svg)

## Match folds on paired sides

Matching lines on paired pieces or within a symmetrically edited piece receive the same fold. Adding, moving, curving, or deleting an internal line also updates its partner. Unlinking placement does not unlink the pattern.

Side A/B also works for flat placement. A line on one piece's center axis folds once; the two mirrored lines away from the axis each fold. Selecting either uses the same fold order; No Side returns both.

## When the shape does not change or cannot return

| Situation | Check or action |
|---|---|
| The placed shape stays flat after setting an angle | No Side does not turn a whole side. Check it separately from the simulated crease |
| The angle cannot be set while running | If it was 0° at the start, stop before setting it |
| Cannot switch Side A/B back to No Side | Later hand edits can prevent a safe restore. The settings and shape remain; read the reason first |
| A warning says the mirror's A/B names differ | Use Match Mirror A/B to align names without changing the turning side or retained layer location |

Retyping the angle also aligns the names, but overwrites the partner line's fold settings. Be careful if you want to retain changes made only on that partner.

Later folds, per-vertex edits after folding, or missing pre-fold records can prevent safe reconstruction. The current shape is retained and a reason is shown. An angle that could not be reflected stays pending and is checked before starting. A failed turning-side change restores both settings and shape. Missing partner lines are not automatically added merely by preparing placement or simulation.

## Merge Fold

Shown under **Turns** for a line with a fold angle.

| Merge Fold | Cloth that is calculated |
|---|---|
| Don't Merge | Both layers; the default |
| Merge into A / Merge into B | Calculates that side; the other is merged onto it and follows as a second layer |

Use this for cases such as a folded, sewn-closed placket or a vent's facing. It is read at the start and cannot change during a run. Merge Fold can be chosen separately even with No Side. It is not the piece Layer (which piece stays outside).

## Other internal-line settings

**Elastic** is the shrinking ratio along the line; 100% means no shrinking. The internal-line settings also show its seams, distances to surrounding lines, and numeric input. **Cut Along Line**, which splits a piece into two, and Delete are in the right-click menu. See [Draw and edit patterns](pattern.md) for drawing operations.
