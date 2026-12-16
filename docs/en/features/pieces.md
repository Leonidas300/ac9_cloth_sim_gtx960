---
title: Piece Visibility and States
sidebar_position: 12
---

# Piece Visibility and States

Use visibility to make editing easier, and state to choose participation in simulation. See [3D Placement](placement.md) for moving pieces.

## Hide and show

Select pieces and press H to hide; Alt+H shows them again. **Hiding is not the same as Off.** Use the states below to exclude pieces from simulation.

## Active, Freeze and Off

Each piece has three states (in the **Pieces** tab of **Lists**, or in **State** of **AC9 Piece** when you've selected a piece).

![the Pieces tab of Lists](../img/d_lists_pieces.png)

| State | Icon | Moves | Other cloth collides with it | Seams |
|---|---|---|---|---|
| **Active** | Play | Yes | Yes | Yes |
| **Freeze** | Snowflake | No (stays where it is) | Yes | Yes |
| **Off** | Cross (×) | Not part of the mesh | — | No (the seams go away with it) |

- **Freeze** holds the piece still in every step, including the sewing steps.
- The state buttons switch a left and right pair together (a mirrored pair, and a pair you made with **Pair**). To change just one side, Ctrl+click. A piece brought back from **Off** is lined up with the mirrored shape of the side that stayed.
- **Invert Selection** in the **State** row reselects the other pieces of this garment (the steps for "garment groups").
- Pieces set to **Off** show only as a count in the list. To bring them back, select the gray piece with **Edit Pieces** and set it to **Active**.
- The garment row in the **Pieces** tab: the filled circle marks the current garment, `10 on 2 fz 1 off` is the count per state, and the three icons on the right switch them all at once. A piece row is the name (press it to select) and three state buttons. A red row is a piece whose object alone was deleted with Blender's X, and you can bring it back with **Restore N Deleted Object(s)**.



## Example: sew the body first

This complete workflow is still awaiting hands-on verification. It does not replace the first-garment tutorial. Save a separate copy before changing a result you need to retain.

1. Select the body panels.
2. Invert Selection to select the other pieces and set them to Off.
3. Simulate the body and stop.
4. Return the sleeves or collar you want to add to Active, check placement and sewing, and continue.

Check where reactivated pieces return and which partners change. Use Freeze to hold a sewn area while other cloth contacts it; use Off to exclude it from calculation and contact.

Turning top and bottom pieces off and on within one garment is different from switching between separate garments. See [Layer separate garments](#layering) at the end of this page.



## Use an ordinary mesh as Collision

Open Lists > Collision in the N sidebar to register props or mesh garments without patterns.

1. Use the Add eyedropper in the 3D view or choose an object by name. The eyedropper works regardless of the active tool.
2. For several objects, select them and use Add Selected.
3. Registered objects can be selected with Whole Pieces and moved with the gizmo or G/R. Unregistered objects are not selected by that tool.
4. Use Remove to stop using an object as collision.

## Experimental: specify inner and outer layers

With Experimental Features enabled, Layer is under Experimental for selected pieces. Values range from 0 to 9; higher numbers stay outside lower ones. Return to 0 after settling; this is not automatic. The arrow resets every piece. A saved nonzero layer can expose a reset field even with Experimental Features disabled.

Layer does not apply near seams joining different layers, where ordinary contact is used. A narrow piece can have every vertex excluded from Layer. Check the startup warning and log for the number of affected vertices. This coverage record is separate from [current-shape diagnosis](diagnosis.md).

## Layer separate garments {#layering}

The complete layering workflow and resulting garment quality have not been tested. Distinguish using another garment's simulated shape from registering a mesh as collision in the earlier section.

**Running another garment drops the earlier garment's intermediate frames and retains only its last shape.** Check [backups](../saving.md#backup) first if you need those records.

The intended order is to switch Garment from the inner to the outer garment and simulate the outer one. Only the current garment moves. Other garments with results act as stationary collision objects in their last shape; their Off pieces are excluded. The Result field reports `Frames: dropped (shape kept)` when intermediate records are dropped.
