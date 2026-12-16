---
title: Body and guides
sidebar_position: 3.5
---

# Body and guides

When you choose the body to dress, **guides** are made around it. Guides indicate where to place pieces. Automatically generated guides are cylinders. This page covers preparing your own avatar, making and editing the automatic guides, and adding cylinder and box guides. Placing pieces on the guides is in [Place pieces in 3D](placement.md).

## Prepare your own avatar {#prepare-avatar}

To use the bundled avatar, press **Add Avatar**. If your scene already has a body, skip it. Save the .blend file, then check the following before placing the first piece.

- **Choose one mesh object.** Pick the body, not its rig or a collection. Keep hair, eyes, accessories and existing clothes separate so they don't change the body's height or cross-sections. If the cloth needs to hit another mesh, register that object under [Lists → Collision](pieces.md).
- **Check the size in world space.** Open **Item → Dimensions** in the 3D Viewport sidebar. AC9 treats one Blender unit as one meter. For example, a standing avatar 170 cm tall should span about 1.70 units along Z. Changing **Units** on the Setup panel only changes how lengths are displayed.
- **Stand upright, facing −Y**, with the torso centered over X = 0. Leave space between the arms and torso and between the legs. Start with an A pose or a T pose.
- **Pose a rigged body before dressing.** AC9 reads the evaluated mesh, including active modifiers and the rig's pose, with the object's world transform. You don't have to apply transforms just to find the guides. Animation during simulation isn't supported.
- **Check the outline at each measurement.** Aim for a clean, closed section where a tape goes around the body. Holes and extra surfaces can break or distort the section. There is no fixed polygon count. Guides being found doesn't mean the whole mesh is watertight.

## Choose the body and check it {#set-body}

1. In the **Body** panel, choose the body mesh. Use the eyedropper to pick it in the 3D view, or choose its name.
2. With both a garment and a body set, the guides are made automatically. Check that there are guides around the torso, neck, arms and legs.
3. For dimensions, open **Body → Measure → Measure Body**. Check the height and where each line runs. If the size is wrong, correct the mesh scale and measure again. If a line is too high or low, move it with [Edit Measure](measure.md).

![The Body panel: the body field, Rebuild Auto Guides and Edit Guides](../img/d_body_panel.png)

## Automatic guides {#auto-guides}

Six guides are made from the body's shape: the torso, the neck, both arms and both legs.

<div style="max-width:472px;overflow:hidden;">
<div style="margin-top:-52.9661016949%;">

![The six automatic guides around the body](../img/d_guides_auto.png)

</div>
</div>

- If guides are missing, or after you change the body's pose or shape, press **Rebuild Auto Guides**. It makes these six again and leaves the guides you added as they are.
- If no guides are found, check the pose, scale and center line in [Prepare your own avatar](#prepare-avatar).
- Edited guides are reused for new garments made with that body. Other garments that already exist keep their own guides.
- **Switching bodies?** A garment with placed pieces keeps its previous guides when you choose another body. Press **Rebuild Auto Guides** to fit them to the new body. The placed pieces are rebuilt on the new guides and keep what you moved them by in the view, so check their placement again.

## Edit guides {#edit-guides}

If a guide is off, press **Edit Guides** in the **Body** panel.

![Editing guides: the red Done, the red line in the 3D view's header, the picked arm guide and its gizmo](../img/d_guide_edit.png)

- Click a guide to select it, and move or rotate it with the gizmo. Type its width and length in **AC9 Guide** on the Tool tab at the right.
- With **L/R together** on, the opposite arm or leg guide follows as a mirror image.
- **X**/**Delete** removes the selected guide and **Shift+D** duplicates it. **AC9 Guide** on the Tool tab also has **Duplicate Guide**, **Make a Pair** and **Remove Guide**.
- **Remove Guide** removes the left/right partner too. The six automatic guides can be removed as well (**Rebuild Auto Guides** brings them back). A guide with pieces placed round it cannot be removed.
- While editing, a large red **Done** shows, and a red line shows in the 3D view's header. Press **Done** when finished. Another AC9 operation during editing finishes the edit first and then runs.

## Add cylinder and box guides {#add-guides}

Where the six guides are not enough (a bent arm, a tail, a bag, accessories), add guides in the **Body** panel while **Edit Guides** is on.

![The Body panel while editing: Done, L/R together, Add from 2 Points, New Guide and Remove Guide](../img/d_body_panel_edit.png)

[![Select a shoulder and wrist to create cylinder guides for both arms](../../ja/img/new-guide.gif)](../../ja/img/new-guide.gif)

After entering Edit Guides, use Add from 2 Points and click the shoulder, then the wrist. Cylinder guides appear around both arms.

- **Add from 2 Points**: click twice on the body (a shoulder and a wrist; the first point is the root) to add a cylinder between them. Its width is measured from the body around it. If the body continues on the other side, a mirrored one is added too. An added guide is measured once, when it is made; changing the pose later does not measure it again.
- **New Guide**: adds an upright cylinder on the 3D cursor (its bottom at the cursor). It does not need a body, so you can use it for a bag or other items.
- **Guide Shape** in **AC9 Guide** on the Tool tab turns an added guide into a **Cylinder** or a **Box**.

![AC9 Guide on the Tool tab: a guide made a box, with its width, depth and height](../img/d_tool_guide.png)

Pieces go on cylinders and boxes differently.

- **Cylinder**: pieces are wrapped around it. The top and bottom faces take flat pieces too.
- **Box**: pieces are not wrapped; they are laid flat on the face they hit.
- With **Inside** on, the near face is passed through and the piece goes on the inside of the far face. **Flip Over** places the piece turned over.

Placing pieces (dragging, placing by click, snapping) is in [Place pieces in 3D](placement.md#place-pieces).
