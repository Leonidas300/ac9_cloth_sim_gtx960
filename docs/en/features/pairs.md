---
title: Use Pairs and Center-Line Symmetry
sidebar_position: 6
---

# Use Pairs and Center-Line Symmetry

Choose between symmetric editing within one piece and linking two pieces as a pair.

| Goal | Use |
|---|---|
| Edit one front panel about its center line | Symmetric Edit |
| Create and link two mirrored patterns | Mirror Copy |
| Keep separate patterns but linked placement | Pair: 3D Placement |

[![Two separate paired pieces versus symmetry within one piece](../img/pair_concept.svg)](../img/pair_concept.svg)


## Make two pieces with Mirror Copy

1. Select the original pieces and choose Mirror Copy. Multiple pieces can be copied together.
2. The mirrored copies follow the cursor. Click in the pattern view to position them and make each pair.
3. Check pattern and placement relationships under AC9 Piece > Pair in the Properties editor on the right.

Selected pieces' sewing is mirrored too; buttons are not copied. If an original is placed, the copy is also placed at the mirrored 3D position. Use Mirror Plane below to choose left/right or front/back.

## Edit one piece symmetrically

1. Select a piece symmetric about its center line, such as a front panel cut as one piece.
2. Open Symmetric About Center Line in AC9 Piece, then enable Symmetric Edit. The button stays pressed while enabled.
3. Move a corner, edge or curve handle on one side; the opposite side follows as a mirror.

Internal lines, folds, darts, slash and spread, sewing and cutting lines follow too. When the pattern loses symmetry, a red (broken) appears and symmetric editing no longer acts.

### Keep one half and symmetrize

Use Symmetrize beside Symmetric Edit and choose the half to keep. The context menu also offers Keep Left and Keep Right. Check which half contains the edits you want before replacing the opposite half. Applying it enables Symmetric Edit.

## Link pattern shape and placement independently

Under **AC9 Piece > Pair**, the blue **Linked** buttons for **Pattern Shape** and **3D Placement** can each be turned off. Unlinking keeps the current shapes, positions and orientations. Both Mirror Copy and pairs made from two existing pieces use these controls.

- **Relink Pattern Shape:** select the reference piece and press Unlinked. The confirmation names the piece to keep and the partner whose outline will be replaced with its mirror. Piece IDs, seam references, internals and fabric settings are retained; incompatible retained data refuses the change.
- **Relink 3D Placement:** select the reference piece and press Unlinked. It stays in place; its partner moves to the mirrored placement, including manual changes to position and rotation. Subsequent movement follows too. This does not mirror edits to a dressed result.
- **Unpair:** remove the remembered partner as well as both links, keeping the current patterns and positions. Turning both links off keeps the partner available for relinking.

You can edit different pattern shapes while their placements remain linked. Changes support Undo.

### Restore two mismatched patterns

The red "○ left / right pair(s) no longer mirror images" means the two patterns no longer match as mirrors. They can still be simulated, but each side is calculated separately.

1. Select the reference piece and open Pattern Shape under Pair.
2. Check which piece Keep ○○ will retain, then apply. Both directions also appear in the pattern context menu.
3. The existing partner is matched to the reference as a mirror. A placement-only pair can become a linked pattern pair the same way.

The partner retains its piece ID, seam references, internal lines and fabric settings. If retained internals, buttons, buttonholes or tacks would lie outside, or whole zipper edges cannot be matched, restoration refuses before writing and reports why.

## Change pair placement {#pair-placement}

Select a piece and open **AC9 Piece > Pair** in the Properties editor. Pattern Shape, 3D Placement, and Dressed are separate relationships.

| Row or operation | When to use it |
|---|---|
| Pattern Shape | Toggle Linked / Unlinked. Relinking keeps the selected pattern and confirms replacing its partner's outline |
| Mirror Plane | Choose Left / Right or Front / Back, for example for matching bag panels |
| Linked / Unlinked under 3D Placement | Separate placement while keeping the pattern's mirror relationship |
| Mirror Placement | Copy one side's placement and manual position adjustments once while unlinked |
| Swap Sides | Exchange placement sides. Hand movement and folds stay on the location side; the shape is rebuilt |
| Copy to Pair | Copy one side's simulated shape when both sides have simulated results |

If no pair exists, select two pieces and press **Pair**. Pattern Shape starts Unlinked and 3D Placement starts Linked. Mirror Copy starts with both Linked. **Unpair** works for either creation route. Use Mirror Placement to copy placement and manual position adjustments once while placement stays Unlinked.

Switching a Mirror Copy pair to Front / Back also makes its partner an upside-down mirror in the pattern. A manually paired pattern is left unchanged and placement accounts for its orientation. Symmetric Edit within one piece is separate from pairing two pieces.

### The mirror center for flat placement

Pairs on the body mirror about its center. Flat pairs use the garment's mirror center, created from the first flat pair and shared by its other flat pairs.

Choose the center with **Select Center** or its mark in 3D and move it with the gizmo or **G**. Moving it with pieces moves the garment; moving only the center moves each pair's opposite member as a mirror image. The center cannot rotate or scale.

If **Align to Center** is offered, it moves the opposite member to the common mirror center. Check the shape afterward because adjusted positions can move.
