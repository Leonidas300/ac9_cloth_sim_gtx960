---
title: Installation and Requirements 🎦
sidebar_position: 2
---

# Installation and Requirements 🎦

## Installation

### Install through Extensions (recommended) {#extensions-install}

<iframe class="manual-video" width="640" height="360" src="https://www.youtube.com/embed/-7DFz9I8_Tc?cc_load_policy=1&amp;cc_lang_pref=en&amp;hl=en&amp;playsinline=1" title="AC9 Cloth Sim installation video (English)" loading="lazy" referrerpolicy="strict-origin-when-cross-origin" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" allowfullscreen></iframe>

[Watch on YouTube](https://youtu.be/-7DFz9I8_Tc)

**[Open the Installation links](installation.md)**

1. Open Blender 5.2 and allow online access in Preferences.
2. Drag the add-on's button from that page into Blender. With several Blender versions installed, drop it on the 5.2 window (earlier versions do not accept it; see [Troubleshooting](troubleshooting.md#blender-version)).
3. If the repository is unknown, confirm adding it, then drag the same button again.
4. Install the add-on. In its preferences, use **Install Runtime** to add the compatible Runtime (Newton/Warp). Both are required on the first installation.
5. Later updates appear in Blender's extensions screen. Add-on updates reuse the Runtime if its compatible version has not changed. Existing all-in-one installations are not migrated automatically.

### Install the physics engine {#runtime-install}

After installing the main add-on, open AC9 Cloth Sim under Preferences > Add-ons and press **Install Runtime**. This installs the compatible physics engine from the main add-on's repository.

While the installed engine is being checked, you can close Preferences and begin creating patterns and placing pieces. With simulation fast startup enabled, initial compute preparation follows the check. A blue initial-preparation message and elapsed time appear in the pattern and 3D views, and Simulate is unavailable until preparation finishes. The blue message then disappears and the usual Simulate controls become available again.

### Install manually from a ZIP

1. Use Blender **5.2** (any 5.2.x); the distributed version does not install on earlier Blender versions.
2. Download the all-in-one ZIP (`ac9_cloth_sim-<version>-full.zip`) from the Assets of the [latest Release](https://github.com/openfashion-labs/ac9_cloth_sim/releases/latest). **Do not extract it**. A manual installation does not receive updates automatically.
3. Open Edit → Preferences → Add-ons.
4. Choose **Install from Disk…** from the **∨** menu at the top right, select the ZIP, and install it.
5. Check that **AC9 Cloth Sim** is enabled.

### After installation and updates

- Press **N** in the 3D viewport and check for the **AC9 Cloth Sim** sidebar tab.
- After updating, **quit Blender and start it again**; old modules may otherwise remain loaded. Restart if F3 Reload Scripts stalls too.
- For Japanese, select Japanese under Preferences → Interface → Translation → Language. Some labels remain in English.
- The first simulation takes time to prepare the GPU; the wait depends on the computer.

## System requirements and GPU verification

- Windows 64-bit, Blender 5.2 (any 5.2.x), about 1 GB free disk space. Mac is not supported.
- Blender 5.2.3 or later is recommended. In 5.2.0–5.2.2, a Blender bug can make "Update All" in Blender's Extensions remove the Runtime's physics engine files. AC9 Cloth Sim then restores them by itself and tells you when it is done (this takes a moment).
- GPU programs have been checked to build for NVIDIA GeForce RTX 20, 30, 40 and 50 series. Actual hardware testing used RTX 50 series.
- Non-RTX NVIDIA GPUs such as GTX 10 and 16 series, and non-NVIDIA GPUs, are outside the supported scope. Non-RTX operation is untested.
- Use current drivers. An old driver triggers an update notice at simulation start; update through NVIDIA App or NVIDIA's official site.
- Check the GPU name in Task Manager → Performance → GPU.
- This is alpha software; saved .blend files may not open in a later version.

<a id="requirements-for-the-calculation"></a>

## Calculation requirements

**Normally leave Newton Python empty.** The Extensions installation uses the additional Runtime; the all-in-one ZIP uses its bundled components. Supplying a custom development Python environment is a separate operation.

The target systems are Windows and NVIDIA GeForce RTX 20, 30, 40 and 50 series GPUs. Check the GPU in Windows Task Manager under **Performance > GPU**. Follow any driver-update or unsupported-GPU message shown during installation or startup.

## Install, repair and update Runtime {#runtime}

| Situation | Action |
|---|---|
| Only the main add-on is installed through Extensions | Press Install Runtime in the add-on preferences to add the matching components |
| Repair is requested | Restart Blender, then use Repair Runtime in the add-on preferences to restore missing files from installed components |
| Repair fails | Keep the message and reinstall Runtime using the distribution's instructions. Do not manually delete shared Python-component folders |
| Update the main add-on | Check for updates in Blender's extension manager for an Extensions installation; reinstall the new all-in-one ZIP for manual installation. Restart afterwards |
| Update Runtime | Check the matching version in the distribution instructions. A main add-on update that uses the same Runtime does not require downloading it again |

Initial preparation can take time. While status messages under AC9 Run are progressing, wait rather than repeatedly pressing Start. See the [settings reference](preferences.md) for Fast Simulation Start and working storage.

### Stop using or uninstall the add-on {#uninstall}

Save your project and stop simulation. Use the installed extension's removal action under **Edit > Preferences > Get Extensions**. If the separate Runtime is also no longer needed, remove it through the same manager. Disable the main add-on if you only want to stop using it temporarily. Removing extensions is separate from [cleaning up project data](saving.md#cache).

See the [Blender extension-management manual](https://docs.blender.org/manual/en/5.0/editors/preferences/extensions.html) for the manager itself.

<a id="what-to-do-first"></a>

## First preparations

Save your project and continue to [Before you start](before-start.md). For moving data, see [Saving, frames and backups](saving.md). Use an upright avatar facing -Y.
