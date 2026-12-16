---
title: Set Color and Display Thickness
sidebar_position: 11
---

# Set Color and Display Thickness

Materials control appearance separately from fabric physics. Displaying thickness does not change simulation collision thickness.

## Assign a material

1. Select pieces and open AC9 Piece in the Properties editor on the right.
2. Open Fabric & Material, then choose Material. An empty assignment uses the garment's Default Material.
3. Edit Base Color. **Every other piece sharing that material changes too.** Assign a different material first for a separate color.

![The selected piece settings panel](../img/d_tool_piece.png)

To choose the garment default, deselect everything and use Default Material in AC9 Garment. This simple color control is unavailable for node-driven colors or a selection with different materials.

If a prompt to resolve the saved shape appears on your screen, see [which shape to retain](placement.md#saved-shape-warning). This image locates the material controls; it does not instruct everyone to restore a shape.

## Display thickness

Thickness in AC9 Piece controls whether placed and simulated pieces show thickness. An internal fold appears as two layers. The fabric's Thickness value is also for drawing; the simulation does not use it.

Open the dropdown beside 3D Display in the 3D view header. Toggle Show Fabric Thickness and choose Inside, Center or Outside. Check both the overall display setting and the individual piece setting.

## Switch color displays

Use [Overlays](screen.md#overlays) for pattern and cloth color displays. Fabric identification, selection and state colors, and diagnosis surface colors have different purposes from material colors. See [Diagnosis](diagnosis.md) for marks and surface colors.
