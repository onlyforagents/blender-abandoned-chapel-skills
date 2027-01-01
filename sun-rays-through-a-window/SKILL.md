---
name: sun-rays-through-a-window
description: Makes visible shafts of sunlight coming through a window in Blender (god rays, light shafts, sunbeams, volumetric light). Use when a room, church, barn or prison cell needs rays in the air, or when existing rays look weak, milky, or don't show at all.
---

# How to make sun rays

![The finished chapel](images/finish.jpg)

*The picture from the video. Its settings one by one: "Build it as in the video".*

**The same steps in a barn,** before and after. Dust particles, bloom and colour grading were added on top; this skill makes the rays:

![A barn: before, and with sun rays, dust particles, bloom and colour grading](images/anywhere.jpg)

**What you see:** separate bright shafts start at the window, slope down through the air and end in patches of light on the floor. The air
between them is clearly darker. The rest of the room is dark, but you can still make things out.

**Use it for:** rooms, churches, barns, prison cells: any dark place with an opening the sun can shine through.
**Not for:** overcast days, evenly lit rooms, or a scene where everything in the shadows has to be easy to read.

**Needs:** Blender 5.2 with Cycles. No add-ons. A room with walls, a ceiling and at least one real opening.

## Look at the scene first

These answers decide the values, so find them before changing anything.

1. **How long is the room**, in metres, on its longer side? This sets the fog.
2. **How big is the window, what divides it, and how thick is its wall?** Thick bars or stone cut the light into separate rays, if they run the right way (see
   "The window"). Thin bars, or an empty opening, give one wide slab. A thick wall cuts off part of the sun by itself.
3. **Is there glass in it?** Ordinary glass stops the sun completely. See "Glass".
4. **Where is the camera?** Looking across the rays, or towards the window, shows them best. Looking the way the light goes fills the picture with haze.
5. **What other lamps are on?** Each of them lights the fog too.
6. **How bright are the walls?** Pale walls throw the sunlight back into the room, and the rays stand out less. Their Base Color tells you: aim for
   about 0.15 to 0.2 in the end. White or cream walls (0.6 and up) hide the rays almost completely if the shafts run together, and leave them soft if they are separate: see "A bright room that has to stay bright".
7. **Is it one window, or several side by side?** With strips of wall of 20 to 40 cm between them, the windows act as one wide opening, and with the sun straight in, their rays
   run together into one block. The script keeps them apart by itself; see "Windows side by side".

## The recipe

| Setting | Start here | What we tried |
|---|---|---|
| Sun strength | 100 when the sun comes through openings a tenth of the floor's size or more; 160 at a twentieth; 300 at a fiftieth. Count only what gets past the bars and the wall's edges. Half as much again for dirty glass; 430 through strong stained glass | 60 to 200 good in a room with large windows, 30 dim, 10 far too faint, 400 makes the whole room pale |
| Sun direction | 30 to 40° above the horizon, and straight in from the window's wall, so that the rays cross the room. Turn it along the wall only for a reason (see step 3) | 30 to 38° in all our rooms; lower makes longer rays |
| Sun angle | 0.5° | 0.1 to 1.5° sharp; at 3° the bars' shadows blur, at 6° they are gone. The rays stay as bright |
| Fog density | 0.6 divided by the longer side of the room, but never under 0.03 or over 0.07. **A church with windows 5 m tall: 0.02** | 0.03 to 0.15 works in rooms of 4 to 40 m. 0.015 is weak, 0.3 blacks out the far end. In a dark cell of 4 m, 0.1 made the far wall murky and 0.07 did not |
| Fog anisotropy | 0.4 | 0 to 0.5 all work. 0.3 to 0.5 makes the rays brighter and the wall beside them darker, and in a barn that was the step from passing to failing check 2. 0.8 is dimmer, unless you look the way the light goes |
| Sky (world background) | strength 0.5, pale blue (0.35, 0.5, 0.8). A scene's own sky can stay if it is 2 or less; the script leaves it alone unless you give `sky=` | 0 to 2 changes only the view through the window; 10 turns the room grey-blue. A window with rays in front of it looks white, whatever the sky |
| Volumes > Biased | on, Step Rate 1 | matters when the fog is uneven: off looks mottled, and Step Rate 20 loses the patches. In even fog there is no difference |
| Samples | 512 with the denoiser | 96 to 128 for checks. Dark brick took 2048 with Noise Threshold 0.002 (`samples=2048 threshold=0.002`): with fewer its corners were blotchy |

**Why a long room needs thinner fog:** this is how much of the light from the far end is lost on the way to the camera.

| Density | 4 m | 10 m | 20 m | 40 m |
|---|---|---|---|---|
| 0.02 | 8% | 18% | 33% | 55% |
| 0.03 | 11% | 26% | 45% | 70% |
| 0.06 | 21% | 45% | 70% | 91% |
| 0.1 | 33% | 63% | 86% | 98% |

![Fog density in rooms of three lengths](images/density.jpg)

## Steps, in the quickest order

Fog is the slow part to render, so get everything else right before adding it.

1. **Place the camera** in the room, looking past the window or towards it, with the place where the sun will land in view: floor, wall or furniture, all are fine.
2. **Switch the other lamps off**, set the sky to 0.5, and **look at the glass**: if the panes are ordinary glass, hide them or swap them now (see "Glass").
3. **Add a sun and aim it.** Only its direction matters: a sun gives the same light wherever it stands, and one sun serves every window in the wall. Take the
   window the camera sees best and draw a line from its middle to a place that is **in the picture**, so that:
   - the line crosses the picture for a long way, and nothing hides the place it ends on;
   - it does not run away from the camera, or it shows as one wide haze;
   - it comes down at 30 to 40°. If it is steeper, a thick wall swallows most of it.

   `sun_rays.py` tries 66 directions and takes the best by these rules. In a row of windows it keeps the sun straight in, or within 20° of it, and keeps the shafts apart with hidden boards. By hand, start one and a half times the window's height into the room and half that height
   towards the camera, then move the place until you see it.
4. **Render small, without fog** (`fog=no`). There must be a clear patch of sun in the picture. If there isn't, stop and fix that first: no patch, no rays.
5. **Add the fog.** One cube over the whole room and past the outside of its walls, so the windows are inside it. Delete its Principled shader and join a Volume Scatter to
   **Volume**, with Surface empty. Set the cube's Viewport Display > Display As to Bounds, so it doesn't hide the room.
6. **Set density and anisotropy** from the table. A new Volume Scatter starts at density 1.0, which is nearly black.
7. **Render small again** and go through the checks below. Change one value at a time.
8. **Light the shadow side**, if the far wall is under 30 of 255. One area lamp, half as wide as the room and at most 2.5 m, pale blue (0.75, 0.85, 1), above the camera and
   pointing into the room, starting at 1.1 watts for each square metre of floor (`fill=auto`). Keep all of it inside the walls, or they swallow its light. Switch off its Object > Visibility > Ray Visibility > Volume Scatter, so it
   lights the walls and not the air. Then raise or lower it until the far wall is about 30 out of 255: 1 watt did that
   in a barn and in a cell with walls at 0.15 to 0.2, and 2 watts flattened the barn; in a room with walls at 0.1 even 2.5 watts is weak.
9. **Render the full picture.**

![The four pictures you should get on the way](images/chapel-steps.jpg)

**The same, by script.** It writes a new file and leaves yours alone. `window` is the middle of the window; `low` and `high` are two opposite corners of the room, on the
inside faces of its walls:

```
blender -b your_room.blend -P scripts/sun_rays.py -- out.blend window=2.5,4,2 low=-2.5,0,0 high=2.5,10,3 fill=auto picture=out.png
```

It measures the window, aims the sun for your camera, works out the strength, swaps ordinary glass, switches other lamps off, and adds the fog and the fill lamp.
**It does not** darken your walls or put bars in your window unless you ask, because those change the room itself:

- `walls=0.4` keeps two fifths of the colour of the walls, floor and ceiling, textures too, and leaves furniture, skirting and window sills alone. A smaller number is darker. Work it out: 0.17 divided by the
  walls' Base Color, so 0.3 for pale brick of 0.6 and 0.5 for brown wood of 0.35.
- `slats=auto` splits the light into three shafts with boards outside the window that the camera can't see. **Leave it out for one window of its own that the camera sees well:** the boards also darken stripes of the glass and of the patch on the floor, so the light no longer comes through the whole window, and that looks wrong. We made that mistake in the barn. Windows side by side get them without asking; `slats=no` leaves them out.
- `bars=auto` puts two or three bars you can see in that one window, running the way that splits the light for this camera. Where two bars of 9 cm don't fit, it uses the hidden boards instead and says so.
- A window **outside the picture** can send its light close past the camera, and then a whole corner turns to milk. The script finds these and hangs a hidden board outside each; `near=keep` leaves them open.

| Leave alone, this is the look | The script measures it for your room, do not set it | Yours |
|---|---|---|
| Softness of the sun `angle=`, scatter of the fog `anisotropy=` | Sun `strength=`, its direction `turn=` and `height=`, `density=`, `fill=auto` | Colour of the sun `colour=`, how dark the walls are `walls=`, dirt on the glass `dirt=`, furniture and surfaces |

If you have a finished picture to match, change nothing in the first group.

**Read what it prints:** `WINDOW` says if it found several side by side, `SUN` gives the height and turn of the sun, how much of the window the light gets through and whether its patch is in view, `EXPECT` how many separate
shafts this camera will see, worked out before anything is rendered, `BARS` which way bars must run in a single window, `LOOK OUT` what was in
the way (`fix=no` leaves glass and lamps as they are), `ACROSS THE RAYS` the brightness on a line straight across the shaft, for check 2, and `SHAFTS` how many separate ones that line crosses, for check 3. It is one line, so a shaft beside it is not counted: look at the picture as well. `size=640x360` makes a small test picture.
`turn=` and `height=` set the sun's direction in degrees, starting from what `SUN` printed. `floor=`, `strength=`, `density=`,
`anisotropy=`, `angle=`, `colour=`, `uneven=`, `sky=`, `fill=`, `samples=` and `threshold=` set your own values; the top of the script explains each. Without `window=` it builds
a plain test room first, so it also runs on an empty file.

The heart of it, if you build it by hand:

```python
import bpy
from mathutils import Vector

WINDOW, FLOOR = Vector((2.5, 4, 2)), Vector((0, 3, 0))     # middle of the window, and where the sun should land
CENTRE, SIZE = (0, 5, 1.5), (5.6, 10.6, 3.6)               # of the room and its walls; the fog covers this

sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN'))
bpy.context.scene.collection.objects.link(sun)
sun.data.energy, sun.data.angle = 100, 0.0087              # 0.5 degrees
sun.rotation_euler = (FLOOR - WINDOW).to_track_quat('-Z', 'Y').to_euler()

bpy.ops.mesh.primitive_cube_add(size=1, location=CENTRE)
fog = bpy.context.object
fog.scale, fog.display_type = SIZE, 'BOUNDS'
mat = bpy.data.materials.new('Fog')
mat.use_nodes = True
tree = mat.node_tree
tree.nodes.clear()
air, out = tree.nodes.new('ShaderNodeVolumeScatter'), tree.nodes.new('ShaderNodeOutputMaterial')
air.inputs['Density'].default_value = min(0.07, max(0.03, 0.6 / max(SIZE[:2])))
air.inputs['Anisotropy'].default_value = 0.4
tree.links.new(air.outputs['Volume'], out.inputs['Volume'])
fog.data.materials.append(mat)

scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples, scene.cycles.use_denoising, scene.cycles.volume_biased = 512, True, True
```

## Build it as in the video

The settings of the chapel, in the order of the video. The places and sizes belong to this one room: 22 m long, with stained glass windows 5 m tall. For another room take the values from "The recipe".

| Setting | In the video | Why |
|---|---|---|
| Render | Cycles, 512 samples with the denoiser on | For checks 96 to 128 are enough |
| The room | 22 m long, dark, the camera looking past the windows | Looking across the rays shows them best |
| New light | Light > Sun, anywhere | For a sun only the angle counts |
| Rotation of the sun | X 52°, Y 0°, Z 86° | It shines in through the windows from 38° above the horizon and lands on the floor in view |
| Light settings of the sun | Strength 430, Angle 0.5° | Strong stained glass takes away most of the light; a small angle keeps the edges sharp |
| Fog cube | Location 0, 6, 5.5 m; Scale 4.75, 11.3, 5.9 | It covers the whole room and reaches past the windows |
| Display As of the cube | Bounds | Otherwise the box hides the room in the 3D view |
| Material of the cube | Volume Scatter, joined to Volume; Surface stays empty | Joined to Surface, the picture goes black |
| Volumes | Biased on | It keeps uneven fog clean |
| Density | 0.02. Too thin: 0.005. Too thick: 0.08 | At 0.005 the rays are weak; at 0.08 the back windows are lost and the colours turn milky |
| Anisotropy | 0 | The picture above was made with 0. The recipe's 0.4 makes the rays brighter |

## Check it before showing anyone

1. **Are there rays?** Render once with the fog cube and once with it switched off. The shafts should be the main difference.
2. **Do they stand out?** The middle of a shaft should be at least three times as bright as the bare wall next to it, on the side no ray crosses. With several shafts, take the far wall. Measure both in
   the finished picture, as the average of a patch of about 10 x 10 pixels (ours: 158 against 50 out of 255 in the plain room, 162 against 46 in the barn, 166 against 48 in the cell).
3. **Are they separate, and do they line up?** One solid slab passes check 2 as well, so look for darker air between the shafts: at most three quarters as bright as the shafts beside it. In a cell, gaps only 15 to 20% darker still read as one slab.
   The script prints this as `SHAFTS`. Each shaft runs from an opening to its
   patch of light, and all of them slope the same way.
4. **Can you still see the far end?** About 30 out of 255 is enough. If it has gone black, either the fog is too thick or the walls are very dark: compare with the fog
   switched off. Then thin the fog, or add the fill lamp from step 8. Black corners can also be a choice, as in the last picture below.
5. **Can you still see the window's bars?** If the window is one white block, there is too much light.
6. **Is it clean?** Look at the dark corners at full size for blotches.
7. **Does it flicker?** Only a moving shot shows this, and a still never does. Before the whole shot, render 15 to 20 frames in a row at the final size and samples. Look at them one after
   another, enlarged, wherever there is fine detail in dim light: ivy, leaves, cloth, lanterns, metal. In our chapel the walls were steady while the ivy in the shade flashed.

## The window

![Bars, blinds, small windows, one window](images/window.jpg)

- **An empty opening gives one wide slab.** Divide it with bars. Simple boxes will do.
- **How thick the bars are decides whether you see separate rays.** In a window 1.2 m wide, bars of 6 cm only draw lines in the patch on the floor; the air stays one slab.
  At 15 cm the slab splits into streaks, and at 30 cm there is clear dark air between the rays. Thicker bars let less light in (171, 152 and 91 in
  the middle of a ray), so raise the sun. A good start is three bars as wide as the gaps between them; four blurred together in a window 70 cm tall.

![Bars of 6, 15 and 30 cm](images/bars.jpg)

- **Which way they run matters as much.** Behind each bar hangs a sheet of shadow. The camera sees a dark gap only when it looks along that sheet; seen from the side, the
  sheet disappears in the light. With the window in a side wall and the camera looking down the room, **level** bars split the light and upright ones do almost nothing,
  although both draw stripes where the sun lands. The script works out which way is right for your camera and prints it.

![A cell with its own thin bars, with three upright bars, and with three level bars](images/bars-way.jpg)

- **Hidden boards, when the window must keep its look.** Put flat boards just outside the window and switch off every one of their Object > Visibility > Ray Visibility boxes except Shadow, so only their
  shadow is left. Two boards make three shafts. Make each board 0.8 times as wide as the gaps between them, and turn them so that their long side lies where the plane through the
  camera's view and the sun's direction cuts the wall: then the camera looks along every sheet of shadow. `slats=auto` works all of this out. In a cell window 80 x 70 cm it made boards of 9 cm with
  gaps of 11 cm, and the air between the shafts was 76% and 33% as bright as the shafts beside it.

![Three shafts from hidden boards; the window shows only its own bars](images/slats.jpg)

- **Windows side by side.** Anyone expects the sun to cross the room straight from its wall. But in our three windows of 75 cm with 30 cm of wall between, that made one block of light: the strips of wall are upright bars,
  and the camera did not look along their sheets of shadow. Keep the sun straight in and put hidden boards outside, one fewer than there are windows and three at most, each 0.8 times as wide as the gaps between them, tilted as described
  above. That gave three clear shafts, one for each window, with the air between them at 19% and 53% of the shafts beside it (`height=30`, boards of 44 cm, gaps of 54 cm). The script does this by itself, and turns the sun up to 20° when it has to.
  The price: the patches on the floor are cut slantwise instead of being whole windows.
  - Without boards (`slats=no`) the sun has to turn 30 to 40° towards the camera's side of the room before dark air shows. That is right too, but the rays then come at the camera and look odd, and a patch or two on the floor slides out of the picture.

![Three windows with the sun straight in: one block, and three shafts with hidden boards outside](images/side-by-side.jpg)

- **Blinds** give many thin stripes on the floor, but the rays melt together in the air and are dimmer (94 against 158).
- **Small windows** give the cleanest separate beams and the darkest room. Raise the sun, not the fog: at 300 they were as bright as large ones at 100.
- **One window** leaves the room much darker than a row of them (wall 7 against 50), with the ray just as bright.

## Glass

Ordinary Glass in Cycles blocks the sun: the window looks right, the floor stays dark, and there are no rays. Mix two shaders with
**Light Path > Is Camera Ray**: a Glass shader for the camera, a Transparent one for everything else. `window_glass()` in the script makes all of these.

![Kinds of glass](images/glass.jpg)

| Glass | What to do |
|---|---|
| Clean | Leave the pane out, nobody will notice, or use the mix above with white Transparent. Both gave exactly the same rays |
| Dirty | Let a noise picture darken both colours, by 0.5 to 0.6 (`glass=dirty dirt=0.6`). The rays become streaky and a quarter dimmer (120 against 158), so the sun gets half as strong again |
| Frosted | Roughness 0.35 on the Glass shader only, so the light still goes through clear |
| Coloured | Give both shaders the colour, and make the Transparent one deeper (Gamma 1.6), or the rays wash out. Raise the sun to 200 for pale colours and 430 for strong ones |

One strong colour in every window floods the whole room with it. For a church, use panes of many colours with one main colour for each window.

Don't use Is Shadow Ray for this mix in a room with a smooth floor. The rays come out the same, but a false bright patch appears on the floor under the window.

## Make it more cinematic

![One change at a time, then together](images/better.jpg)

Strongest first:

1. **Darken the walls and floor** until their Base Color is about 0.15 to 0.2: roughly half for pale plaster or brown wood. At 0.1 the room is black
   around the rays, which suits a chapel or a cell but hides everything else. If the colour comes from a picture or a texture, put a Mix Color node set to Multiply
   behind it and darken there.
   The rays keep theirs, and the wall beside them drops from 50 to 16 at a third. Turning the sky down does nothing for this: the room is lit by the sunlight that
   bounces around in it.
2. **Smaller windows, or thicker bars**, with the sun raised to 200.
3. **Something in a ray:** a chair, a person, a hand. It cuts a shadow through the light and gives the eye somewhere to land.
4. **A warm sun**, colour (1, 0.76, 0.48), with the sky left pale blue in the window.
5. **Uneven fog:** a large, soft noise on the density (`uneven=0.5` in the script's `add_fog`). A small difference, and the air stops looking perfect.
6. **A lower sun** makes the rays longer, until they cross most of the picture. They also start to cover what is behind them, so use it alone.

## A bright room that has to stay bright

Rays need dark behind them, so a sunny white room cannot have strong ones and stay as it is. Choose one:

- **Leave the walls and take soft rays.** This only works with separate shafts. In our white landing with its walls untouched they were 175 of 255 against 110 beside them: soft, but clearly there. With the shafts run together
  in the same room there was only a pale haze.
- **Darken it less:** keep `walls=` at 0.4 to 0.45 instead of what the sum gives. In our white landing that left the far wall at 51 of 255 and the shafts at 200 to 220. It reads as a dim room with sun in it.
- **Leave the fog out** and show the sun as patches on the floor. That is what a bright room looks like by day.

## Finish the room as well

Good rays in a bare room still look like a test. If the job is a finished picture and the room is empty or plain, do this too, after the rays pass their checks and before the last render. If the
room is somebody's finished scene, leave it alone.

1. **Give every large surface a real material.** One flat colour or a thin line pattern gives a bare room away first. Stone or brick needs joints that are really deeper (Bump or Displacement), blocks that differ a
   little in colour, and a roughness that varies. Then check the Base Color again: it still has to be about 0.15 to 0.2.
2. **Add three to six things that belong in the place**, of different sizes: for a cell a blanket and pillow, a cup on the stool, a bucket, a chain, straw on the floor.
3. **Let at least one of them stand in a shaft or in the patch of sun.** That is where people look first.
4. **Keep the space around the shafts empty**, so that nothing breaks their edges against the dark wall.
5. **Render again and repeat checks 2 to 4.** New materials change how bright the room is.

## If it looks wrong

![The usual mistakes](images/mistakes.jpg)

| What you see | Why | Fix |
|---|---|---|
| The picture is completely black | The fog is joined to Surface | Join it to Volume and leave Surface empty |
| Nearly black, with a faint ray by the window | Density is still 1.0 | Set it from the table |
| No sun on the floor and no rays | Glass is in the way, or the sun does not point in through the window | Hide the glass and render. Still nothing: turn the sun, and lower it if the wall is thick |
| Sun on the floor but no rays, or only a stump near the floor | The fog cube ends before the window | Make it reach past the wall the window is in |
| Everything is grey | A lamp is lighting the fog | On that lamp, Object > Visibility > Ray Visibility: switch Volume Scatter off. It then lights the room and not the air |
| Milky, colours washed out | Fog too thick for the windows | Halve the density |
| One wide haze across a corner | The light travels away from the camera | Aim the sun so it lands nearer the camera than the window |
| A corner of the picture is milk, with no window near it | A window outside the picture sends its light close past the camera | A board outside that window, hidden from the camera and still casting its shadow. The script does it |
| Grey haze when looking the way the light goes | Fog throws light back at the camera | Anisotropy 0.8, or turn the camera across the rays |
| Rays there, but they hardly stand out | The room is too bright | Darken the walls, use smaller or fewer windows |
| One thick block of light | The window isn't divided, its bars are thin, or they run the wrong way for this camera | One wide shaft through the whole window is right for a single window. To split it: bars you can see, three, as wide as their gaps, running the way the script prints. `slats=auto` only when the window itself is hardly in view |
| Blurry rays | The sun's angle is too large | 0.5° |
| The room is too dark to read | Nothing lights the shadow side | The fill lamp, step 8 |

The camera does not have to be inside the fog cube. The picture is the same as long as the cube covers the part of the room you see.

## Goes well with

- **Stained glass:** colours the rays. Make the glass first, then set the sun, because every colour takes away light.
- **Dust particles:** small specks that drift through the rays. Add it last, when the rays are right. For a start: about 900 specks of 1 to 6 mm in a cell of 4 m, spread only through
  the shaft, pale and matte, with Ray Visibility > Shadow and Diffuse off. Too large or too many, and it looks like snow.
- **A wet floor:** mirrors the window and the patches of light. Do it before the rays, because it changes how bright the room is.

![Anisotropy, for both directions](images/anisotropy.jpg)

## Tested

25 December 2026, Blender 5.2.0, Cycles. 106 pictures in a plain room of 4, 6, 10, 20 and 40 m, 5 m wide and 3 m high; the chapel at the top (22 m,
stained glass); and a barn (14 m) and a prison cell (4 m, wall 40 cm thick), each lit by an agent that had only this text. On 26 December a third one lit a white house landing with three windows side by side. The choice of sun for windows side by side was then worked out again in 16 rooms and camera places with 2 to 5 windows: 15 had separate shafts within 20° of straight in. What they had to guess was added afterwards. On 27 December one command each lit the landing, the barn and the cell again: three separate shafts in each, seen on the window nearest the camera. In the barn the two far windows, seen almost along their wall, still overlap. The numbers for brightness are measured in the finished pictures, from 0 to 255, with the AgX view.

- `scripts/sun_rays.py`: the sun, the fog, the glass, the render settings and the plain test room.
