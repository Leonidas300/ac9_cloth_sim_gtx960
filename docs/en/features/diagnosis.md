---
title: Diagnose Placed and Simulated Shapes
sidebar_position: 14
---

# Diagnose Placed and Simulated Shapes

<a id="diagnosis"></a>

Diagnosis checks the currently displayed cloth for penetration, intersections, stretch, and other issues. It works on placed pieces, simulated pieces, or a mixture. It does not change their shapes.

1. Select the pieces to inspect and press **Diagnose** in the Diagnose panel. Selected pieces and their linked partners are checked. With nothing selected, all displayed eligible pieces are checked.
2. Open **Diagnosis Results** and read the targets, counts, and unchecked items. Inspect the per-piece details and crossing partners.
3. Find the marked locations in 3D and on the pattern. Compare the views to identify the corresponding garment part.
4. Diagnose again after repositioning or editing the pattern.

Selecting only pieces that are not displayed does not silently turn this into a whole-garment check. Verify the reported targets.

## Read the result

| Display | Meaning and next check |
|---|---|
| Red diagnosis locations | Confirmed penetration, intersections, or other findings. Inspect the marks and details |
| Yellow crossing candidates | Crossings whose relationship to sewing could not be verified. Keep them separate from confirmed crossings |
| Not checked | That item could not be evaluated. It does not mean there is no issue |
| Maximum stretch and diamond | Stretch relative to the pattern and a representative maximum location; not a quality verdict |

The number of crossing faces is not the number of crossing locations. No red does not establish correct seam connections or a finished garment.

## Switch the display

| Diagnosis Display | What it shows |
|---|---|
| Diagnosis Locations | Squares for penetration/crossings; a diamond for a representative maximum-stretch location |
| 3D Stretch Map | Current displayed cloth colored by stretch ratio |
| Face Side | Blue for the front, red for the back. Seeing a back face does not itself count as an issue |
| None | Hides the diagnosis display |

Diagnosis Display in Overlays controls the same setting. **Switching the display does not diagnose again.** Numbers and the diamond describe the diagnosis time; the stretch map uses the shape currently displayed. The pattern uses a diamond for the stretch location, while face coloring appears in 3D.

Immediately after diagnosis, Diagnosis Locations is selected. A diamond appears when the maximum stretch among checked faces exceeds 1.05 times. Ties use one representative point. Partially unchecked results say checked items only; an entirely unchecked result is not displayed as 1.00 times.

## When to diagnose again

Changing cloth or body shapes, visible targets, the pattern, sewing, particle distance, or related inputs makes the previous diagnosis stale. When old results stop displaying, diagnose again. Rotating the view alone does not invalidate them. Diagnose again after reopening a file or using Undo/Redo.

Starting-shape warnings and the most recent run's inspection records are separate information. Current-shape diagnosis does not validate every input for the next simulation.

## Diagnosis examples {#diagnosis-examples}

The front was deliberately widened for these examples. These are not garment-quality references.

![Example of diagnosis targets, counts, and maximum stretch](../img/d_diagnosis_panel.png)

![Match squares and the diamond between 3D and the pattern](../img/d_diagnosis_views.png)

The same shape with 3D Stretch Map selected. Red face coloring indicates stretch ratio, unlike the red location marks.

![Stretch of the displayed cloth shown with face colors](../img/d_diagnosis_stretch.png)

In the example below, data needed to evaluate stretch is missing. Stretch is unchecked, and crossings that cannot be distinguished from sewing are yellow candidates. Zero confirmed crossings does not remove candidates or unchecked items.

![Unchecked stretch and yellow crossing candidates](../img/d_diagnosis_unchecked.png)

## Scope and limits of diagnosis

Diagnosis checks cloth surfaces before display thickness. It inspects penetration into the body, collision objects, and floor, plus crossings with other pieces and self-intersections.

Penetration checks cover depths greater than 0.5 mm and no more than 50 mm, excluding opening rims. Arm surfaces are checked like any other surface. Crossing checks look for intersections through face interiors. A face pair near sewing is excluded only when a sewing edge directly connecting the two faces can be verified. Degenerate faces and other untestable items are marked unchecked.

Coplanar contact, correct seam connections, and final garment quality are not guaranteed by diagnosis. Occluded marks use dashed or faint indicators; nearby marks may be grouped.
