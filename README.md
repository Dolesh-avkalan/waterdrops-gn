# WaterDrops GN

![WaterDrops GN: three stills from the showcase loop](images/stills_row.jpg)

Procedural water drops, frost, an ice spiral and cold mist for Blender, built in Geometry Nodes.
Select any mesh, click a button, render. Free and CC0: use it in anything, commercial work included.

**Blender 5.2 or newer.**

## What it does

| button | what you get |
|---|---|
| **Add Drops** | static beads, running drops with stick-slip motion and trails, fine condensation; sized to your object automatically |
| **Drops + Frost** | the same plus a frost layer that is wiped clean where drops run and slowly grows back |
| **Frost: On/Off** | toggles the frost on the active object |
| **Add Ice Spiral** | melted ice cubes spiralling around the active object, never touching it or each other; select a curve too to use your own path |
| **Add Cold Mist** | a looping volume mist rolling off the top of the active object and sinking down its sides (best in Cycles) |

Everything stays editable: every setting is in the Geometry Nodes modifier panel
(drop size, density, trail length, drip speed, frost thickness, camera LOD, ...).

## Install

1. Download **[waterdrops_gn-1.0.0.zip](https://github.com/Dolesh-avkalan/waterdrops-gn/raw/main/waterdrops_gn-1.0.0.zip)** (don't unzip it).
2. Blender: **Edit > Preferences > Get Extensions**, the arrow menu (top right) > **Install from Disk...**, pick the zip.
   Or drag the zip into Blender's window.
3. In the 3D Viewport press **N** and open the **WaterDrops** tab.

## Tips

- Drops, frost, ice cubes and mist all size themselves to the object (tested from a 12 cm can to a 1.8 m prop): about 20,000 drops per object.
- Bigger or smaller drops: **Drop Size** in the WaterDrops tab (the modifier's **Global Master Scale**). More or fewer: **Density**.
- Fine condensation mist on the surface is off by default (it adds millions of points); turn on **Use Condensation** in the modifier for close-ups.
- Running drops loop over the scene's frame range: set the range first, then add the effect.
- Camera LOD keeps drops close to the camera as full geometry and makes far ones light. Set the scene camera before adding drops.
- To keep drops off part of the object, paint a vertex group called `WaterDrops_Mask`, then turn on **Use Vertex Group**.
- Spiral: animate your object's spin and the cubes keep clear of it on every frame.

## How it works

![The ten stages of the drop system](images/how_it_works.jpg)

![The whole WaterDrops node tree](images/node_tree.jpg)

## Showcase

<p>
<img src="images/still_0001.jpg" width="32%"> <img src="images/still_0170.jpg" width="32%"> <img src="images/still_0230.jpg" width="32%">
</p>

Rendered in Cycles, 4K, from a 300-frame seamless loop. The drink can model and label in the showcase are
from BlenderKit and are **not** included; everything in this add-on is procedural and CC0.

## License

CC0 1.0 (public domain). No credit needed, but it's always nice: **WaterDrops GN by Dolesh**.
