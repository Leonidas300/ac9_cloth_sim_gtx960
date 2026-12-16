---
title: Hold the garment with pins
sidebar_position: 12.5
---

# Hold the garment with pins

Paint part of a piece, and that part stays where it is while Simulate runs. Use it to hold the shoulders of a garment on a hanger, the waist of a skirt that slides down, or any place you want to keep still while you look at the rest. While Simulate runs, you can grab a painted pin and move or turn it, and the garment follows.

## Make a pin and paint it {#paint}

Pins are kept one by one in the **Pins** tab of the **Lists** panel.

![The Pins tab of Lists: each pin's color, the count of pieces painted and the checkbox that uses it](../img/d_lists_pins.png)

1. **New** adds an empty pin. If you start painting with no pin at all, one is made for you.
2. Press **Paint in 3D** or **Paint on Pattern**.
   - **Paint in 3D**: paint in the 3D view on the pieces as placed or dressed. Pieces hidden in 3D cannot be painted. After a Simulate, if some pieces are selected, only those are painted.
   - **Paint on Pattern**: paint in the pattern view on all the pieces, laid out as the pattern.
3. Red holds, blue is free. Under the list, the brush switches between **Paint** and **Erase**, and has **Radius** and **Strength**.
4. Press the red **Finish Painting** button when you are done.

![Painting a pin: red holds, the pin being painted at the top center of the 3D view, the red Finish Painting](../img/d_pin_paint.png)

- While you paint, the name of the pin being painted shows at the top center of the 3D view.
- If you press an AC9 action that changes the file while painting, painting is finished first and then the action runs. **Simulate** also finishes painting before it starts. One Ctrl+Z takes you back to painting.
- Paint is not copied to the other side of a left-right pair. To hold both sides, paint both.

## Manage pins {#manage}

### Select and switch pins in the list

- Click a row to choose that pin; while painting, the brush paints the chosen pin. Each pin has its own color, and the row shows how many pieces it is painted on (**empty** when nothing is painted yet).
- **Use Pin** (the checkbox on the row): clear it to rest the pin. A resting pin keeps its paint and holds nothing. Its row is dimmed.
- If you rename or delete a piece after painting it, the row shows "!". The **Tool** tab names the pieces no longer in the pattern; paint the pin again.
- **Remove All Pins**: under the list. It removes all pins without asking, and Ctrl+Z brings them back.

### Edit the selected pin in the Tool tab

The pin chosen in the list shows in **AC9 Pin** in the Properties editor's **Tool** tab.

![AC9 Pin on the Tool tab: its name, the pieces painted and its actions](../img/d_tool_pin.png)

- **Name**: change it in the first field. It shows in the list and the run's log. Two pins cannot share a name.
- **Remove Pin**: removes the pin with its paint. Ctrl+Z brings it back.
- **Clear Paint**: removes only the paint; the pin stays, empty, to paint again.

Pins are saved in the .blend file. A file saved while painting opens in the middle of the same painting.

## How pins act in Simulate {#simulate}

- A pin pulls the painted part back to where it was when Simulate started. It is about as strong as letting the garment hang from the pins with 0.4 mm of sag. How strongly you paint (the brush's Strength) sets how strongly each point is held.
- The pattern stores the painted area, so the pin acts on the same area after the mesh is rebuilt.
- Resting pins are not used.
- Runs that only generate shapes do not use pins.

## Move a pin while Simulate runs {#move-in-simulate}

While **Simulate** runs, painted pins show as colored areas in the 3D view (Overlays › **Pieces** › **Pins**, on by default). The pin under the mouse is stronger, and the selected pin has a white outline. Resting pins show as gray lines only.

![While Simulate runs: the pins' colored areas, the selected pin's white outline and handles](../img/d_pin_live.png)

[![Lift a painted sleeve pin, let the cloth follow, and release to hold the pin in place; sped up](../../ja/img/pin-live.gif)](../../ja/img/pin-live.gif)

**This footage is sped up.** It shows a painted pin being lifted, the surrounding cloth following, and the pin staying in place after release. For painting, see [Make a pin and paint it](#paint).

- **Drag it**: drag on a pin with the left button. It moves parallel to the screen, and the garment follows. Releasing without moving only selects the pin. A click outside the pins deselects. A right-click or Esc during the drag puts the pin back where it was, and Simulate goes on (as with G / R). On the selected pin, a press moves the pin, not the handle ring that lies over it.
- **Grab the cloth**: Ctrl+drag grabs the cloth, even on a pin.
- **Handles**: the selected pin has arrows (move along X / Y / Z), rings (turn about X / Y / Z) and a circle in the middle (move parallel to the screen).
- **Keys**: G moves, R turns. X / Y / Z keep an axis; the same key again frees it. Click (or Enter / Space) to keep, right-click or Esc to put it back.
- **Numbers**: in the **Tool** tab's **AC9 Pin**, **Move** and **Turn** take the amount from where Simulate started.
- **Rest and use again**: the checkbox on the row works while Simulate runs. A pin used again starts from where the cloth hangs now and moves back to its place (for a pin moved during the run, its last target position) step by step, at the same speed as any other move.

![The Tool tab while Simulate runs: Move and Turn in AC9 Pin](../img/d_tool_pin_live.png)

At the bottom of the image, look under **AC9 Pin** for the displacement in **Move** and the rotation angle in **Turn**.

Tips:

- A pin moves toward its target by up to 3.8 mm per frame. A white line marks the target and disappears when the pin reaches it.
- If the target is too far away for the garment to follow, the pin stops partway to avoid tearing the cloth. A dashed yellow line marks the target. Move it back a little or wait for the garment to catch up.
- When you release a drag, the pin moves a short distance from the cloth's current position and stops. With handles, keys or numeric input, it continues to the target.
- Pins cannot be grabbed in the pattern view.
- How far you moved a pin while Simulate ran is not saved. The garment stays in its shape, and the next Simulate starts from it.

## What you cannot do {#limits}

- While **Simulate** runs, pins cannot be added, removed, painted or cleared (the buttons are gray with "Stop the Simulate first").
- There is no field to change how stiff a pin is.
