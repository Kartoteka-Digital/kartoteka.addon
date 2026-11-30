<div align="center">

<img src="assets/icon.png" width="96" alt="Kartoteka Addon">

# Kartoteka Addon

**Blender add-on for preparing Kartoteka catalog content** — clean up meshes, set pivots, split by
material, scale UVs to the 1 m² standard, render 1:1 previews and form icons, morph shapes — all
from one sidebar tab.

![Status](https://img.shields.io/badge/status-active-2ea043)
![Version](https://img.shields.io/badge/version-1.2.7-4c9a4f)
![Blender](https://img.shields.io/badge/Blender-4.0%2B-E87D0D?logo=blender&logoColor=white)
![Python](https://img.shields.io/badge/Python-bpy-3776AB?logo=python&logoColor=white)

</div>

---

## Install

1. Download `kartoteka_addon.zip` (or zip the `kartoteka_addon/` folder).
2. Blender → **Edit › Preferences › Add-ons › Install…** → pick the zip → enable **Kartoteka Addon**.
3. The panels appear in the 3D Viewport sidebar (`N`) under the **Kartoteka** tab.

Blender **4.0+**; ships `bl_ext.json` for the 4.2 extension format as well.

The UI is available in 19 languages: it follows Blender's interface language, or pick one in the add-on preferences (**Language**).

<img src="images/thumbnail.png" width="320" alt="Kartoteka sidebar">

## Panels

### Helper
- **Fast Apply** — All Transforms → Unlink → Merge By Distance in one click
- **Place Pivot** — snap the pivot to one of 6 sides (Top, Bottom, Left, Right, Front, Back)
- **Add Modifiers** — Decimate Collapse (on), Decimate Planar (off), Weighted Normals (off)
- **Create New Group**

### Materials on the Objects
- **Split by Materials** — separate selected meshes into independent objects per material slot
- **UV Scale 1 m** — scale the active UV map to the 1 m² texture-tile reference (a default Blender cube face mapped 0..1)
- **UV 1m World** — project UVs in world space at the same 1 m² reference: walls run horizontally along the wall and straight up, floors and roofs by X/Y, so bricks never end up sideways or upside down
- **Rename for Tag** — rename the single material of selected objects to a fixed tag (default `tag_wall-outside`); objects with 0 or ≥ 2 materials are skipped

### Quest Check
Panel that checks the selected objects (or the whole scene) for Meta Quest:
- **Draw calls**, small objects and texture memory on Quest
- **Same material, separate objects** — click a row to select those objects, merge them per material or **Merge All by Material**
- **Not power of two** textures (not compressed on Quest) — click to select the objects using the image, resize to the nearest power of two or pick other sizes from the dropdowns, or **Resize All to Nearest**. UVs and tiling stay the same; resized images are packed into the .blend

### Kartoteka Export
Panel right after Quest Check:
- **Export GLB** — glTF binary with the baked AO; modifiers are always applied

### Bake AO
Soft ambient occlusion in corners, baked into a separate texture on a second UV map and exported as glTF occlusion (works in the Kartoteka viewer, design and the apps):
- **Prepare** — finds the large surfaces (walls, floors, roofs, paving, `tag_*`, `*-outside`) and selects them in Edit Mode so you can adjust the selection
- Works on the selected objects (the whole scene if nothing is selected)
- **Bake** — unwraps those faces into one atlas and bakes AO on the GPU; in Edit Mode it uses your face selection. Small separate parts, glass and trees get no AO but small parts still occlude others
- **Strength**, **Distance**, **Minimum**, **Small parts up to**, **Samples**, **Resolution**
- **Preview AO** / **AO Only** — show the bake in the viewport (Material Preview); switched off automatically for .blend saves and the Export GLB button
- **Clear AO** — removes the AO UV map and nodes

### Previews & Icons
- **Create a 1:1 preview** and **Create a form icon (3:4)** — EEVEE Next render with a chosen camera framing and distance
- **Render / Skybox / Compositing settings** — HDRI, rotation, blur, output path

### Morph: Stretch by Size
- Stretch points by given parameters and start sizes (Full Width, Proportional, Direction)

### Custom Properties
- Edit Kartoteka custom properties on the selected object

## Layout

```
kartoteka_addon/
├── __init__.py            bl_info, registration
├── helper_panel.py        Helper panel
├── fast_apply.py place_pivot.py add_modifiers.py new_group.py
├── material_tools.py uv_scale.py quest_check.py
├── preview_panel.py render_utils.py camera_utils.py skybox_manager.py compositing_manager.py
├── morph.py
├── custom_properties.py
├── operators.py node_utils.py prefs.py
└── bl_ext.json            Blender 4.2 extension manifest
```
