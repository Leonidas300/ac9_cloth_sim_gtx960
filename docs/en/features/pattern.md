---
title: Draw and edit patterns
sidebar_position: 5
---

# Draw and edit patterns

Choose a tool according to whether you want to draw a new pattern or edit an existing one. Choose them in the toolbar at the left of the pattern view (they are also under **Tools** in the sidebar's **Pattern** panel).

## Draw a new pattern

If you have not created a garment yet, press **New Garment** in **Setup** first.

| What you want to do | Tool |
|---|---|
| Draw a piece with a free outline | Draw Piece |
| Make a rectangular or elliptical piece | Rectangle Piece / Ellipse Piece |
| Draw a line inside an existing piece | Internal Line |

Continue to [Drawing pieces and internal lines](#draw-pieces-and-lines). For a complete first exercise, follow [Your first garment](../first-garment.md).

## Edit an imported pattern

| What you want to do | Tool |
|---|---|
| Move, rotate, or resize a whole piece | Whole Pieces |
| Change its shape by moving corners, edges, or internal points | Edit Pieces |

Imported and hand-drawn patterns use the same editing tools. Select a tool and move the pointer over the pattern; targets the tool can work on are highlighted.

![The pattern view toolbar, where you choose drawing and editing tools](../img/d_toolbar.png)

### Try moving a corner

1. Choose **Edit Pieces**.
2. Move the pointer over a corner and drag it when it is highlighted.
3. Release to confirm. **Esc** cancels while dragging; **Ctrl+Z** undoes a confirmed change.

First check that the outline has changed in the pattern view. To carry the edit to an already placed or simulated piece, press **Update 3D** in **AC9 Run** on the Properties editor. The next **Simulate** also carries it over. With **3D Follows Edits** on, each edit is carried over automatically.

**Updating 3D changes the shape. Press Simulate to recalculate the garment shape for the edited pattern.** Moving or rotating a whole piece in the pattern view is separate from moving the garment in 3D.

### Units and dimensions

Choose the length unit in **Setup > Units**. To set a piece's width and height, use **Whole Pieces**, right-click the piece, and open **Numeric Input...**. Select a piece and press **F2** to name it.

Grid snapping works only while the grid is visible. Turning Overlays off also hides the grid. If snapping does not work, check both grid visibility and the snapping settings.

## Whole Pieces and Edit Pieces operations

**Whole Pieces** (pieces and internal lines as a whole)

Moving or rotating a whole pattern piece in 2D preserves its current 3D position, shape and orientation. Rotation changes the warp and weft directions relative to the pattern; fabrics with directional properties respond accordingly during simulation.

In 2D, click to select first. A two-tone dashed frame surrounds the selection. Drag inside it to move the selection; drag from an unselected target or outside the frame to box select. G/R/S requires an existing selection. Shift adds and Ctrl subtracts with box selection, including when starting inside a frame.

While the selection stays the same, its frame rotates with the contents about the same pivot, including the next R. Esc cancels; Undo/Redo restores the matching frame. A changed selection or file load starts a new display frame. Its orientation is not written into the grainline or 3D placement.

While a selection frame exists, G/R/S transforms that selection even when the cursor is over another piece or empty space. Hovering alone never changes the target. Click to select a different target first.

| Action | What it does |
|---|---|
| Click | Selects a piece or an internal line. Shift+click adds or removes. |
| Drag | Inside the selection frame, moves the selection. Everywhere else, starts box selection. |
| Drag from empty space | A box appears and selects the pieces it encloses (also internal lines on top of other pieces). |
| G / R / S | Move / rotate around the center / scale the selected items. For G, X/Y sets the axis, a number sets mm, Shift holds 0/45/90°, and whole pieces line up with the other pieces (Ctrl: no snapping). For R, a number sets the angle and Shift snaps to 15° steps. For S, X/Y scales in one direction only and a number sets the factor. |
| Shift+D | Copies the selected pieces (not a mirror image, and not made into a left/right pair). The copies follow the mouse until you click. Before confirmation, right-click or Esc cancels the entire copy. After confirmation, one Undo removes it. |
| F2 | Names the piece (for display). |
| X or Delete | Deletes the selected items. |

**Edit Pieces** (corners, edges, and the points of internal lines)

| Action | What it does |
|---|---|
| Click | Selects a corner, one outline edge, or one internal-line span. Shift+click adds or removes (any number, across pieces). Clicking empty space clears the selection. |
| Click a face / Double-click | References the piece's attributes and corresponding 3D position; does not select the whole piece for movement. |
| Drag from empty space or from inside a piece | A box appears and selects the corners, internal nodes and spans it encloses. Shift adds, Ctrl removes. **Dragging inside a piece does not move the piece** (to move a piece as a whole, use **Whole Pieces**). |
| Drag | Moves corners, edges, curve handles, and internal nodes and individual spans. If you grab one of the selected corners, edges, or internal lines, everything selected moves together. While dragging, X/Y locks the axis, Shift locks to 0/45/90°, a number sets the length, and Ctrl turns snapping off. Right-click or Esc cancels. |
| G / R / S | Moves, rotates, or scales the selected corners, edges, and internal lines, using the center as the reference. |
| K | Adds a point to the edge or internal line under the cursor. |
| C | Turns a section of an edge or internal line into a curve, or back to a straight line. A curve gets two handles, and you can fix its shape by dragging. |
| N | Places a notch. You can slide a placed notch by dragging. |
| Right-click | Everything for what is under the cursor. Besides the keys above: **Add Dart** on an outline edge, **Move Dart** on a dart, **Parallel Line** on an outline edge (a dialog asks the distance and how many first). |
| Shift+D | Copies the selected pieces (or the piece under the cursor); the copies follow the mouse until you click. |
| X or Delete | Deletes the corner, internal line point (an end too) or notch under the cursor, or all the picked ones. A line keeps at least 2 points. To delete a whole internal line, right-click it and choose Delete Whole Line. |

- Snapping (on by default, Ctrl turns it off): when you move something, the distance (mm) to the outline and internal lines of the same piece appears, and it snaps to the center, equal spacing, and equal distance. When you move a whole piece, it aligns with the corners of other pieces.
- Dimensions: lengths appear on the edges and lines under the cursor, and the selected items show their length and the distance to their surroundings. **Numeric Input...** in the Properties editor moves the selected line or edge by a number: X and Y from where it is, or the distance to its surroundings. On a whole piece or a closed internal shape (right-click), it also has **Width** and **Height**: type the size, and it scales about its middle. Seam numbers appear only on the edge or line under the cursor.
- The tool's options row shows only the keys that work on the item under the cursor. All the keys are in **Keys** at the bottom of the **Pattern** panel.
- How to undo: Ctrl+Z.
- Limit: the pattern piece objects are locked, so Blender's G/R/S does not move them. To move a piece, use **Whole Pieces**.


Edit Pieces shows authored outline nodes as filled dots, internal nodes as rings, and coincident nodes as a ring around a dot, before hovering.

Outline corners and their connected internal vertices move together. Right-click **Separate Vertex and Move**, hover to highlight the actual line, then choose one vertex to separate. Choices avoid the toolbar and sidebar. Esc cancels; the wheel switches candidates.

While drawing or editing an internal vertex, snap its position to another internal vertex or edge. This never connects the lines: later deformation of the target does not carry the snapped vertex. Internal-to-internal XY and distance alignment remain disabled. Explicitly select several lines to move, rotate, or scale them together.

Explicit snapping to outline corners or outline-edge interiors still reconnects supported endpoints. Moving an outline corner onto a separated internal vertex also reconnects it. Merely placing a separated endpoint nearby does not reconnect it; following changes made only to an outline curve handle remains outside this behavior.

2D seam decorations appear with Add Seam, Add M:N and Edit Seams. **Show Seams with Other Tools** in Overlays adds a reference display with other tools. It does not grant seam-editing actions or change 3D seam visibility.

## Drawing pieces and internal lines {#draw-pieces-and-lines}

- **Draw Piece**: draws a new piece. Click the corners in order, then click the first corner again (or press Enter) to close it. Numbers set the edge length, Shift snaps to 15° steps, and Backspace goes back one step.
- **Rectangle Piece** and **Ellipse Piece**: draw a rectangular or elliptical piece by dragging or clicking two points. Shift gives a square or circle, and Alt draws from the center. To set the size by numbers, right-click the piece afterwards (with **Whole Pieces**) and use **Numeric Input...**.
- **Internal Line**: draws an internal line inside a piece (dart legs, pocket positions, fold lines, and so on). Click points one after another and press Enter to finish. If you draw 3 or more points and then click the first point, it becomes a closed shape (you cannot make a shape that crosses itself). Shift snaps to 15° steps (it keeps the angle even on the outline).
- **Internal Rectangle** and **Internal Ellipse**: draw a shaped internal line inside an existing piece. An ellipse is made of 4 curve sections, and you can fix its shape by dragging the points.
- Later, with **Edit Pieces**, you can add points (K), move them, delete them (X), and turn them into curves (C) on a drawn internal line.
- For a closed shape: the hole and the two Clone items are in the **Actions** of Properties editor > "AC9 Internal Line" and in the right-click menu; picked with Whole Pieces, **Delete** (the whole line) is there too. A shape made a hole reads "A hole" in the Properties editor.
  - **Convert to Hole**: makes the inside of the shape a hole (the cloth is removed). Press it again to fill it (**Fill Hole**). Shapes that touch or cross the outline, overlap other holes, or have a fold or elastic attached cannot be made into a hole. Shapes in a left/right pair and on the opposite side of the center line change together.
  - **Clone as Pattern**: makes a new piece with the same shape as the figure (for example, making a pocket from the position where you drew it). The fabric is the same as the original piece, and it has no seams. Move the pointer into the pattern view and click to place the copy. The figure remains in the original piece.
  - **Clone as Pattern (+Sew)**: makes it the same way, and also sews an edge of the new piece to a section of the figure.
- **Duplicate** (a piece's right-click menu, or **AC9 Piece > Actions (Pattern)** in the Properties editor): copies the selected pieces. Move the pointer into the pattern view and click to place the copies. Seams between the copied pieces are copied too. You can edit the copies independently.
- Duplicate, Mirror Copy, Clone as Pattern and Clone as Pattern (+Sew) use the same click placement from buttons, context menus and Shift+D. Multiple copies move as one group, with the center of the copy corresponding to the active source piece at the pointer. Before the click, Esc or right click cancels the entire copy. After confirmation, one Undo removes the complete copy operation. Positioning on the pattern is separate from 3D placement.
- **Delete Piece** (a piece's right-click menu, or **AC9 Piece > Actions (Pattern)** in the Properties editor): deletes the selected pieces. Their seams, placement, and fold lines are deleted along with them.

With **Duplicate** and both **Clone as Pattern** options, a copy of a placed piece appears slightly outside the original, following its shape. If the original is unplaced, use **3D Placement**. Copies made during simulation appear in 3D at the next simulation start or when you press **Update 3D**.

See [Folds](fold-roles.md) for internal-line fold settings and the conditions for changes during Simulate.

## Left/right pairs

See [Pairs and Center-Line Symmetry](pairs.md) for Mirror Copy, Symmetric Edit and restoring a mismatched pair.



## Reflecting an edited pattern on the dressed garment

When pattern edits reach 3D depends on **3D Follows Edits**. With the default setting off, moving points or edges leaves the adjusted and dressed shapes unchanged until **Update 3D** or the next **Simulate**. When on, each edit updates the garment in 3D. Press **Simulate** to recalculate the garment shape for the edited pattern. The [simulation](run.md) continues from the current shape. If the shape cannot be carried over (the cloth flips over, the area becomes 0), it stops and shows the reason.

- **3D Follows Edits** is below the run buttons in **AC9 Run** in the Properties editor. With it off, you can keep editing without waiting for 3D updates. With it on, each update takes a moment.
- **Cut Along Line** and outline extensions update 3D immediately even when the setting is off. Any pending edits are applied at the same time.
- If there are edits waiting, **Update 3D** next to it turns red and "3D not updated" appears in the tool's options row. Press **Update 3D**, press **3D Follows Edits** again, or run the next **Simulate**, and they are all carried to 3D together (no physics calculation).


Confirming a fold angle or turning side that acts on a placed shape first applies the pattern changes that target needs. Extension, ordinary edge moves and internal-line edits share this update. Position-only vertex adjustments are retained when their material coordinates and triangles remain valid. An unproven split source or directly changed vertex identity/topology is kept pending with a reason.

A failed update remains pending. If an accepted fold angle could not be shown, the start gate checks that mismatch too. For pieces shown only in the dressed result, the angle remains a simulation setting; folding does not manufacture a placed copy.

<a id="notches-darts-and-slash-and-spread"></a>

## Add notches

With Edit Pieces, point at an outline edge and press N to add a sewing alignment mark. Drag a notch to reposition it. Mark the matching edge as well and inspect Length and Notches for the seam.

## Add a dart

A dart takes up a wedge of fabric to form volume. Use **Move Dart** to reposition it.

- Add a dart in **Edit Pieces**: right-click an outline edge and choose **Add Dart**. The mouth runs along the outline, and the apex goes straight inward. The seam that sews the legs together is created at the same time.
- When you select a dart's seam in **Seams**, the dart's angle and leg length appear below it. **Move** moves the selected dart to the outline point you click (the outline in between rotates around the apex, and the angle does not change). **Fold** shows the outline of the shape with the dart closed as a dotted line. If the outline would have a kink when sewn, **True Mouth** appears, and pressing it makes the mouth a shape that connects smoothly when sewn.

[![Add a dart during symmetric editing, preview its width and length, and apply](../../ja/img/dart.gif)](../../ja/img/dart.gif)

With symmetric editing enabled, right-click the side edge to add a dart. Preview its width and length, then apply to create darts and seams on both sides.

## Cut or spread along an internal line

When you use **Cut Along Line** on a dressed piece, both resulting pieces retain the original drape. A 3D move or rotation undoes and redoes the garment and handle together, including the displayed frame and cache state.

In Edit Pieces, right-click the middle of an internal-line segment to use Cut Along Line, Slash and Spread, or Parallel Line. Each command targets the **entire internal line containing the clicked segment**. Selecting contiguous or separate segments, or multiple lines, does not batch these commands. Separate line IDs are not joined when their endpoints touch.

Cut Along Line splits a piece into two along an open internal line from outline to outline and adds a seam along the cut. For a front opening, delete that new seam with Edit Seams. A cut crossing another ordinary internal line is refused without changing the pattern. Slash and Spread also requires a line from outline to outline. Parallel Line uses the whole source line; To the Outline controls extension or trimming.

New parallel internal lines retain the source's drafting divisions, whether made from internal lines or outline edges. Curved spans have editable handles immediately; no C conversion is needed. Drag the vertices or handles to adjust the result. Additional drafting vertices may be needed to represent the curve accurately, but dense drawing samples do not all become drafting vertices. At outside corners, required extensions are straight segments rather than stretching a curve backward. An offset that reverses direction because its distance is too large is refused. Older parallel lines are not reconstructed automatically: recreate them from their source.

When To the Outline is off and an offset would leave the piece, the preview explains why and blocks Apply. Turning it on extends or trims the ends to the outline. During symmetric editing, a source endpoint connected to the center axis stays connected there instead of extending through the opposite half. Distances that cannot connect the outline and axis within the source half are refused.

Endpoints and intermediate vertices have point menus; open these three commands from a segment's middle. Whole Pieces retains its move, rotate, scale, and delete operations rather than these three commands.

- When you open an internal line with **Slash and Spread**, you can choose flare (opens like a fan around one end of the line) or gathers (opens in parallel, perpendicular to the line). A dialog asks the amount, the way it opens, the hinge end and the side that moves (A / B) first.

## Buttons (Fasteners)

**Buttons are a test feature.** To use them, turn on **Experimental Features** in the add-on's preferences. While it is off, the button tools, the list and **AC9 Button** are hidden. The buttons in the file stay and are still fastened in the simulation (the **Pattern** panel shows one line with their number). For now, the fronts do not overlap where they are fastened, and a button does not come through its buttonhole.

A button is not a seam. It pulls the button and the buttonhole together only during the simulation to fasten them. Remove it and run **Simulate**, and it opens.

- **Add Buttons** (the toolbar on the left, or **Tools** in the **Pattern** panel): click where the button goes, then where its hole goes. On a left/right pair, a click near the mirror point snaps the hole there (Ctrl: no snapping). Enter leaves it without a hole (for show). In the tool settings at the top, choose the style, **Placing** (**One** / **Line**) and **Hole** (**Click** / **None**).
- **Line**: bring the cursor near an internal line or an outline edge and the row's shadow appears. Click to place the row, then click where the first hole goes and the holes are placed in the same row. **Count**, **From Top**, **From Bottom**, **Spacing** (0: spread evenly from top to bottom) and **Inset** (on an edge, the distance from it) are in the tool settings.
- **Edit Buttons**: click buttons (circles) and holes (squares) to select them (Shift adds, a drag on nothing box-selects) and drag to move them. A snapped hole follows its button. X / Delete removes, right-click fastens or unfastens.
- The selected button's settings are in **AC9 Button** on the Properties editor. The list is in the **Fasteners** tab of **Lists**.
- **From BOM** in the **Pattern** panel (places them at the button-attaching seams in the BOM) and the **Your own button** field (a button mesh you made, clicked with the eyedropper at the right of the field or picked by name, is added as a style; model it with its origin at the middle of its back, +Z out of the cloth, in meters).

## Extending an outline

In **Edit Pieces**, select outline edges and right-click an edge to choose **Extend Outline...**. The same button is available under **AC9 Edges → Actions** in the Properties editor. Both open the input window in the pattern view for the selected outline edges. The default is Width from outline; choose X/Y displacement when you need an axis-based offset. Curved and disconnected edges translate by the same vector, and their original paths remain as internal lines.

- **Move seams to new outline** starts off for each operation. Off keeps sewing at the original material positions and leaves the new outline unsewn. On moves sewing to the new outline and may include the added side edges.
- Pink lines preview the sewing paths. Existing internal lines stay in place. If the extension would intersect itself or otherwise be invalid, correct the values before applying it.
- The document stays unchanged until confirmation. Cancel leaves it untouched; one Undo reverses a confirmed extension.


The window starts with **Width from outline**. Enter the width to add fabric outside each selected edge.

- Choose **X/Y displacement** to extend every selected run in the same direction. Positive X is right; positive Y is up.
- The whole operation is rejected if it removes original material, leaves an original path outside the interior, or creates intersecting or overlapping boundary edges.

### Extend by width from the outline

Choose **Width from outline** to extend each selected edge outward by a perpendicular width, without choosing an axis. Adjacent sloped edges meet at the intersection of their parallel offsets. Disconnected selections and the full outline are supported; the latter retains the original as a closed internal line.

Sharp corners keep their pointed shape, so a tip can travel farther than the entered width. New curved boundaries use a finely sampled polyline; the retained internal line preserves the original curve controls. Use the existing C operation to fit an editable Bezier curve to the new boundary if needed.

Under **Corner treatment**, choose **Each edge** to extend separate bands without filling the outer corners. Three selected edges of a rectangle produce three bands attached to the original piece. Smoothly joined edges do not gain a gap. **Connect corners** is the default.

**Each edge** retains one independent internal line per original outline edge: three edges produce three lines, and all four edges produce four open lines. Set fold angles separately for each line. Curve samples do not create extra lines. Previously saved internal lines are not split automatically.

With sewing transfer off, original material positions are retained. With it on, existing edge fractions are retained on the new boundary. A sewn interval crossing a corner in **Each edge** follows the new outline, including the notch sides. Widths that erase or reverse a segment, or produce boundary intersections, are rejected without changing the document.

## Navigate while entering values

**Extend Outline...**, **Numeric Input...**, **Parallel Line**, **Add Dart**, **Slash and Spread** and **Match Length** open a floating input window in the pattern viewport. Panning, orbiting and zooming preserve the values and light-blue preview; the pattern changes only when you apply. Drag the title to move the window.

Use **Apply** to confirm, or **Cancel** or the title's X to discard. Enter and Esc also work over the canvas. Inside a number field, Enter commits only the field and Esc restores its previous value. Copy/paste, text selection, Tab between fields, and horizontal value dragging (Shift for precision) are supported. Length fields accept units, arithmetic and parentheses, such as `1cm + 2mm`; function calls are not supported. Scroll inside the window when its fields do not fit.
