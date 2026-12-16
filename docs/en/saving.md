---
title: Saving, frames and backups
sidebar_position: 6.6
---

# Saving, frames and backups

Use this reference when moving work, making backups or freeing disk space. For your first session, follow [Before you start](before-start.md).

## Save a separate copy before working {#save-first}

Save the project under another name as a **.blend** so the original remains separate. This is your project's location, not Blender's installation folder.

![File Explorer: Sample.blend beside AC9_ClothSim_jobs, with files inside a run folder shown below](img/entry_folder.png)

This is an actual project folder. **Sample.blend is the project file; AC9_ClothSim_jobs is a folder.** The lower part shows one run's numbered folder, containing playback files such as `drape.pc2`. You do not need to edit those files individually.

The pattern, placement, settings and saved garment shape are stored in the .blend at the time you save. To keep frames as well, also keep the adjacent result folder. Before the project has been saved, results use temporary storage; choosing the project location first helps you identify which folder to back up.

## Separate the last shape from recorded frames {#shape-and-frames}

Keeping the last shape does not guarantee playback. The frame number can change even without recorded frames. **Check whether the garment changes shape when you change frames.**

| State | Changing the timeline frame |
|---|---|
| Recorded frames are loaded | Displays shapes within the recorded range, including sewing |
| Frames were deleted with Delete Frames | Cannot retrieve that run's intermediate shapes; the last shape remains |

| What to keep | Required setting and data |
|---|---|
| Last shape | A .blend saved with the shape; frames are optional (the default) |
| Every frame from the start to the stop | Keep Simulate Frames on; recording stops at its limit |

Timeline frames and solver steps are not necessarily one-to-one. Check the recorded range in Result. See [Keeping frames](features/run.md#recording-progress) for the recording limit and what happens if a run fails. For Phase Sim, see [Run](features/run.md).

## Where data is saved {#storage}

| Data | Location | Purpose |
|---|---|---|
| Patterns, seams, placement, settings and saved garment shape | Inside the .blend | Reopen, edit and continue calculating |
| Recorded frames and result files | Adjacent `AC9_ClothSim_jobs` folder | Playback and inspection |
| Working data and prepared mesh | Simulation working directory | Calculation and preparing the next run |
| A recovery copy before results reach the project folder | Temporary recovery storage | Holds results until copying finishes; not a project backup |

Calculation writes to working storage and copies results to `AC9_ClothSim_jobs` beside the saved .blend. An unsaved project has no destination yet. Before moving files, wait for copying to finish and resolve any missing destination message. See the [folder example](#save-first).

## What deleting frames or old runs changes {#cache}

| Kind | Deletion | What remains |
|---|---|---|
| Recorded frames | Delete Frames deletes playback frames and files; Undo does not restore the files | Pattern, settings and the last garment shape; the identical old frames cannot be recreated |
| Old run folders | Delete Old Runs removes unneeded older results; current references are protected | Latest result and the .blend; deleted old frames cannot be restored |
| Prepared mesh | Separate from the Delete Frames button | Rebuilt when preparation needs it |
| GPU program cache | Not a routine deletion target; Delete Frames does not remove it | Regeneration takes preparation time |

Shared Python components such as Newton are not these caches. For removal, follow [Installation](install.md). [Run](features/run.md#recording-progress) explains Delete Frames and result status.

## Before deleting or moving {#before-moving}

- Decide whether you need the shape alone or recorded frames too.
- If you need frames, wait for copying to finish and back up the result folder. Saving the .blend under another name alone does not duplicate the frame files.
- Deleted frames and old results cannot be restored as the same calculation.
- Check free space on the backup disk; size depends on the garment and recording range.

## Another PC and backups {#backup}

| Purpose | Take with you | Check |
|---|---|---|
| View the saved shape and continue | The .blend and externally referenced avatars, images and other assets | The destination needs a compatible add-on and calculation environment |
| Play recorded frames too | Also the adjacent `AC9_ClothSim_jobs` | Copy `AC9_ClothSim_jobs` beside the .blend and test playback on the destination PC |
| Import the source again | Also the required BOM, FBX, DXF and other source files | Different from merely viewing an already imported pattern |

Moving folders does not guarantee that every reference is repaired. Seeing the last shape alone does not prove the frames were copied successfully.
