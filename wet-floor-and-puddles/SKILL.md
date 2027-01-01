---
name: wet-floor-and-puddles
description: Makes a floor or a street wet in Blender, with puddles that mirror the windows, lamps and signs (wet asphalt, rain-soaked alley, damp stone, flooded warehouse). Use when dry ground should look as if it has rained or leaked, on whatever material the ground has already, or when existing puddles look like plastic, like one big mirror, or show no reflection.
---

# How to make a wet floor with puddles

![The finished wet floor, with the windows, candles and benches upside down in the water](images/finish.jpg)

*The last picture of the video, from the steps under "By hand, node by node, as in the video".*

![The whole chapel, made with the script](images/chapel.jpg)

*Made with the script below and three values of its own: `cinema=yes pattern=3.7 walls=0.7`. `pattern=3.7` because it shows most of the window; `walls=0.7` because these walls were dark already.*

![A back alley at night: dry, and after the one command](images/anywhere.jpg)

The plain command in a back alley, same camera and exposure, with no values of its own. The lit house at the end of the alley and its street lamp stand upside down in the water. With `cinema=yes` a second puddle near the camera mirrors the house as well.

**What you see:** a third of the floor lies under still, dark water, in ragged patches. In the water stands the bright thing of the scene, upside down and nearly as bright as the
real one. Round each puddle the ground is damp: half as bright and twice as shiny as the dry, with its own relief. The rest is dry.

**Use it for:** streets and alleys at night, warehouses, cellars, churches, car parks, tunnels: any flat ground with something bright beyond it.
**Not for:** ground steeper than about 3°, where water would run off; deep water, waves or falling rain; or a camera that looks straight down.

**Needs:** Blender 5.2 with Cycles. No add-ons, no pictures, nothing to model. Any floor material works: a scanned one, one made of nodes, a plain colour, or none.

![Before, and after the one command](images/before-after.jpg)

![The same command on asphalt, concrete, dirt and tiles, and with cinema=yes in a lane at night](images/grounds.jpg)

## Look at the scene first

A puddle has no light of its own. It only shows what stands behind it, so look at the light before the floor.

1. **What is bright, and does the camera see it?** A window, a lamp, a sign, a lit wall, a pale sky. If nothing is, light something first: see "Nothing bright to mirror".
2. **How high is the camera above the ground, and how steeply does it look down at the place where the puddle will be?** Water seen at 10° mirrors 38% of the light, at 15° 24%, at 20° 16%,
   at 30° 8%, and from straight above 3%. Stay under 20° if you can; above 30° lower the camera.
3. **How much of the picture is ground?** A quarter to a half is good. Under an eighth, tilt the camera down.
4. **Is the ground flat?** Water lies level and fills the low places. On a slope of more than 3° use `water=0.1` or none.
5. **Which lamps have no lamp to be seen?** Blender's point, spot and area lights are invisible to the camera, but water mirrors them as white balls and squares.
6. **How dark are the walls?** Puddles look deep when they mirror something dark next to something bright. With pale walls all round (Base Color above 0.4) the water looks milky.

## What to leave alone

Run the plain command first. It gives the same look in every place, and the same values each time it runs on the same file.

| Group | What is in it |
|---|---|
| **Leave alone, this is the look** | how smooth the water and the damp ground are, how dark the damp ground gets, the water's edge, the ragged shape of the puddles |
| **The script measures it for your room, do not set it** | how wide the puddles are, where the water lies, how much of it lies in front of the camera |
| **Yours** | furniture, lamps, the materials of walls and ground, the camera |

If you have a finished picture to match, change nothing in the first group. The options further down are for when a check fails or somebody asks for something else.

## The recipe

All shares are parts of 1, and brightness is measured in the finished picture from 0 to 255.

| Setting | Start here | What we tried |
|---|---|---|
| Water | 0.35 of the ground **you see in the picture** | 0.1 is one small patch, 0.2 to 0.5 all read as puddles, from 0.7 it is a flooded room, 0.9 is one big mirror |
| Damp ground round it | another 0.4 of it; what is left, 0.25, stays dry | 0: the water looks cut out and pasted on. 0.6: no dry ground is left to compare with |
| Width of a puddle | a third of the picture's width at the place where the main puddle lies, but 3.2 m at most. Only if 3.2 m is under 0.12 of the picture's width there, take 0.12 of it | In a car park with the bright door 14 m away a third was 7.1 m, one flooded floor; 3.2 m gave puddles. As shares of the picture's width: 0.05 gives small spots that crumble the reflection; 0.12 to 0.6 works; at 1.2 the puddles have no shape any more |
| Shape | Noise Texture, 4D, Detail 5, Roughness 0.7 | Roughness 0.35 gives round blobs, 0.5 soft bays, 0.7 ragged shores with small islands, 0.85 crumbs |
| Water's edge | soft over 0.025 of the noise's value | 0.002 is cut with a knife; 0.06 still works; at 0.15 there is no edge any more, only shiny ground |
| Water, Roughness | 0.02 | 0 to 0.03 mirror clearly; 0.06 softens it and loses fine patterns, such as coloured glass; 0.12 blurs the window's bars; at 0.25 it is a glow, not a reflection |
| Water, relief | none: the normal points straight up | with the ground's own relief left in, the reflection breaks into streaks |
| Water, movement | none: `ripple=0` | 0.1 is a faint tremble; at 0.25 a window's bars are ragged and coloured glass is only speckle; from 0.5 the bars break up |
| Damp ground, Roughness | its own, times 0.45 | times 1 looks dry and only dark; times 0.2 is lacquer |
| Damp ground, colour | keeps 0.45 of its brightness (multiply by 0.45); under water it keeps 0.285 | keeps 1: varnished, not wet. Keeps 0.7: weak. Keeps 0.2: black holes on dark ground |
| IOR, Specular IOR Level | 1.45 and 0.5, Blender's own defaults | many downloaded floors have Specular at 0: then nothing is mirrored |
| Samples | 512 with the denoiser | 96 to 128 for checks |

![Too little, right, too much](images/ranges.jpg)

## Where the puddle has to lie

A mirror shows the lamp only where the angle to the camera equals the angle to the lamp. Work it out on the ground, along the straight line from below the camera to below the bright thing:

**distance from the camera = D × h ÷ (h + H)**

- `h` is the height of the camera above the ground, `H` the height of the middle of the bright thing above it, and `D` the distance between the two, measured on the ground.
- Example: camera 1.1 m up, window 10.5 m away with its middle 2.05 m up: 10.5 × 1.1 ÷ 3.15 = 3.7 m from the camera, towards the window.
- The same sum for the top and for the bottom of the window gives the near and the far end of its reflection: with 3.2 m and 0.9 m, from 2.7 m to 5.8 m. The puddle has to cover at least half of that stretch.
- The camera looks down at that place at an angle whose tangent is (h + H) ÷ D: here 0.3, which is 17°.
- If the place is outside the picture, move or tilt the camera. No puddle elsewhere will show that lamp.

`wet_floor.py` does this by itself: it renders the scene once, small, with a perfect mirror for a floor, and sees where the bright things fall.

## Steps, in the quickest order

1. **Place the camera**, and light the scene. Find the bright thing and work out its place on the ground with the sum above.
2. **Hide the lamps nobody should see from the water:** on every point, spot and area light above the ground, Object > Visibility > Ray Visibility > Glossy off. They light the room as before. A lamp
   you did model, a glowing tube or a sign, stays visible: that is what the water is for.
3. **Measure the puddle's width:** 0.33 × the width of the picture at that place. That width is distance × sensor width ÷ focal length: at 3.7 m with a 24 mm lens on Blender's 36 mm sensor,
   3.7 × 36 ÷ 24 = 5.6 m, so puddles of 1.8 m. If it comes to more than 3.2 m, take 3.2 m.
4. **Make the mask** in the ground's own material: Geometry > Position into a Noise Texture (4D, Detail 5, Roughness 0.7). **Scale = 0.6 ÷ the puddle's width in metres**, so 0.33 here. Position, not UV: then the
   pattern is in metres and does not stretch with the object.
5. **Cut the water out of it** with a Map Range (Smoothstep). The table says which value of the noise leaves how much ground under water; From Min is 0.0125 below it, From Max 0.0125 above it, To 0 and 1:

   | Share of the ground above this value | 0.1 | 0.2 | 0.3 | 0.35 | 0.45 | 0.6 | 0.75 | 0.8 | 0.9 |
   |---|---|---|---|---|---|---|---|---|---|
   | Value of the noise | 0.573 | 0.549 | 0.531 | 0.523 | 0.508 | 0.486 | 0.462 | 0.453 | 0.428 |

   Water on 0.35: 0.523. The damp ring is a second Map Range, from the value for water and damp together (0.75: 0.462) up to where the water starts.
6. **Bring the water to the right place.** Add up to 0.06 to the noise round the place from step 1, fading out over one puddle's width. Then try values of the noise's **W**, 0, 3.7, 7.4 and on, until about three quarters
   of the reflection is in the water and the shore breaks its edge. More than 0.15 added makes a round pond.
   Then look at the ground in front of the camera, the nearest third of it: if less than 15% of that is water, add the same 0.06 round a second place there and go through the values of W again.
7. **Join it to the material**, three things, all by the mask:
   - colour: the ground's own, multiplied by 0.45 where damp and by 0.285 under water;
   - roughness: the ground's own times 0.45 where damp, 0.02 under water;
   - normal: the ground's own where damp, straight up (0, 0, 1) under water. Real displacement is multiplied by 0 under water.
8. **Render small** and go through the checks below. Change one value at a time.
9. **Then the cinematic layer**, and the full picture.

**By hand, node by node, as in the video.** These are the values of the chapel; in another scene work out Scale and W with steps 3, 4 and 6.

| Node | Set it to | Where it goes |
|---|---|---|
| Noise Texture | 4D, Scale 0.33, Detail 5, Roughness 0.7, W 11.1 | Vector: the Position of a Geometry node |
| Map Range, the puddles | From Min 0.51, From Max 0.535 | its Value: the noise. About a third of the floor is water |
| Mix, the roughness | A: the stone's roughness, B: 0.02 | Factor: the puddles. Result into the shader's Roughness |
| Invert Color, the relief | the puddles, inverted | into the Strength of the Bump node, so the bump is 1 on the stone and 0 under the water |
| Map Range, the damp ring | From Min 0.46, From Max 0.51 | its Value: the noise |
| Hue Saturation Value | Value 0.45 | Color: the stone's colour. Fac: the damp ring. Color into the shader's Base Color |

Two things are left out here because they can hardly be seen on this dark stone: the extra shine of the damp ground (its own roughness times 0.45) and the darker stone under the water (0.285). The script does both.
Bump Strength 0 and a normal straight up are the same thing as long as the relief comes from a Bump node on a flat floor.

**The same, by script.** It writes a new file and leaves yours alone. Nothing has to be measured or named:

```
blender -b your_scene.blend -P scripts/wet_floor.py -- out.blend picture=out.png
blender -b your_scene.blend -P scripts/wet_floor.py -- out.blend picture=out.png cinema=yes
```

It finds the ground through the camera, looks at what a mirror lying there would show, sizes the puddles for this camera, tries 12 patterns and takes the best, gives the ground in front of the camera a puddle too if it would stay dry, and puts one node group, **Wet floor**, in front of the shader of
every material of the ground. Your textures stay as they are. Take the group out and the floor is dry again. **`cinema=yes` changes the room round the floor too** (darker walls, glow, contrast,
darker corners, and a warm lamp if nothing bright is there), so ask first if the scene is somebody else's.

**Read what it prints:**

| Line | What it tells you |
|---|---|
| `FLOOR` | which objects and materials it took for the ground, and at what height. Wrong ones: name the right ones with `floor=Street,Pavement` |
| `ALSO FLAT and left dry` | flat things next to it, such as a pavement: add their names to `floor=` to wet them |
| `PUDDLES` | their width, the pattern, the distance and the angle of the main one |
| `NEAR` | only when the ground in front of the camera would have stayed nearly dry: where the second puddle lies |
| `WATER` | how much of the ground is water, how much of the bright reflection it catches (60% to 90% is good), and how much of the ground in front of the camera it covers (15% or more) |
| `MIRROR` | how many times brighter the reflection is than the wet ground: under 3 there is nothing to see |
| `CHECK` | checks 1, 2 and 3 below, measured in the finished picture. All three should say `good`; check 2 names its one exception |
| `LOOK OUT` | what would have spoiled it, and what the script did about it (`fix=no` only says it), or what you have to do |

**How long it takes** before the picture itself starts: about 5 seconds in a plain room, and 70 seconds in the scene at the top, which has 12,600 objects (eight processor threads and an RTX 2080 Ti). That
scene's picture then takes 4 to 6 minutes at 1920 x 1080 and 512 samples. Nothing is wrong when it is quiet for a minute in a full scene.

**If you share the graphics card:** one command renders twice, one small look at the scene and then the picture, and a third time if it adds a warm lamp. The patterns are tried without rendering, so `pattern=` saves no time. Give it only
to keep the arrangement you have, with the number from the `PUDDLES` line, when you change something else.

To change something: `water=0.2` less water, `puddle=0.8` puddles of 0.8 m, `pattern=7.4` another arrangement, `at=1.5,4` the main puddle at that place, `near=1.5,2` a second puddle at that place in front of the camera (`near=yes` lets the script choose the place, `near=no` leaves it out), `"hide=Street lamp"` a lamp or glowing thing the water must not show, `exposure=0.8` the scene's Exposure (`exposure=auto` raises it only if the picture comes out too dark), `damp=0.3` less damp ground and more dry, `dark=0.6` damp ground that keeps 0.6 of its brightness, `edge=0.06` a softer shore, `level=0.2` the height of the ground in metres if `FLOOR` prints a wrong one, `ripple=0.1` a faint
tremble on the water, `eye=0.6` the camera 0.6 m above the ground, `tilt=15` the camera turned down by 15 degrees, `dry=Rug` a thin thing on the ground that must
stay dry, `size=640x360 samples=96` a small picture to check with. The top of the script explains each. With no scene to open it builds a plain hall first.

The heart of it, if you build it by hand. It turns the material `Floor` wet; the numbers at the top come from steps 1 to 5:

```python
import bpy

FLOOR, SPOT, LEVEL = 'Floor', (0.3, 4.2), 0.0              # the ground's material; where the bright thing is mirrored; the ground's height
PUDDLE, PATTERN = 1.8, 0.0                                 # width in metres; another number is another arrangement
WATER, DAMP = 0.523, 0.462                                 # values of the noise, from the table: 0.35 water, 0.4 damp

tree = bpy.data.materials[FLOOR].node_tree
shader = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')


def put(value, socket):
    if hasattr(value, 'links'):
        tree.links.new(value, socket)
    else:
        socket.default_value = value


def node(kind, *inputs, **settings):
    n = tree.nodes.new('ShaderNode' + kind)
    for k, v in settings.items():
        setattr(n, k, v)
    for value, socket in zip(inputs, n.inputs):
        if value is not None:
            put(value, socket)
    return n


def maths(how, a, b):
    return node('Math', a, b, operation=how).outputs[0]


def rise(value, low, high):                                # 0 below low, 1 above high
    return node('MapRange', value, low, high, 0.0, 1.0, interpolation_type='SMOOTHSTEP').outputs[0]


place = node('NewGeometry').outputs['Position']
noise = node('TexNoise', place, noise_dimensions='4D')
for name, value in (('W', PATTERN), ('Scale', 0.6 / PUDDLE), ('Detail', 5), ('Roughness', 0.7)):
    noise.inputs[name].default_value = value
away = node('VectorMath', place, (*SPOT, LEVEL), operation='DISTANCE').outputs['Value']
value = maths('ADD', noise.outputs[0], maths('MULTIPLY', maths('SUBTRACT', 1.0, rise(away, 0.2 * PUDDLE, 0.65 * PUDDLE)), 0.06))
water, damp = rise(value, WATER - 0.0125, WATER + 0.0125), rise(value, DAMP, WATER - 0.0125)

old = {k: shader.inputs[k].links[0].from_socket if shader.inputs[k].is_linked else None for k in ('Base Color', 'Roughness', 'Normal')}
keep = maths('SUBTRACT', maths('SUBTRACT', 1.0, maths('MULTIPLY', damp, 0.55)), maths('MULTIPLY', water, 0.165))     # 1 dry, 0.45 damp, 0.285 water
grey = node('CombineColor', keep, keep, keep).outputs[0]
colour = node('Mix', data_type='RGBA', blend_type='MULTIPLY')
put(1.0, colour.inputs[0])
put(old['Base Color'] or shader.inputs['Base Color'].default_value[:], colour.inputs[6])
put(grey, colour.inputs[7])
put(colour.outputs[2], shader.inputs['Base Color'])
rough = maths('MULTIPLY', old['Roughness'] or shader.inputs['Roughness'].default_value, maths('SUBTRACT', 1.0, maths('MULTIPLY', damp, 0.55)))
put(maths('ADD', maths('MULTIPLY', rough, maths('SUBTRACT', 1.0, water)), maths('MULTIPLY', water, 0.02)), shader.inputs['Roughness'])
flat = node('Mix', data_type='VECTOR')
put(water, flat.inputs[0])
put(old['Normal'] or node('NewGeometry').outputs['Normal'], flat.inputs[4])
put((0, 0, 1), flat.inputs[5])
put(flat.outputs[1], shader.inputs['Normal'])
shader.inputs['Specular IOR Level'].default_value, shader.inputs['IOR'].default_value = 0.5, 1.45
```

It wets every surface with this material, walls too if they share it. The script also keeps walls and steps dry, follows uneven ground and flattens real displacement.

## Check it before showing anyone

Brightness is the average of a patch of about 10 x 10 pixels in the finished picture, from 0 to 255. The script measures checks 1, 2 and 3 by itself, in the picture it renders. After you have added furniture or lamps and rendered again,
measure the new picture with this; it changes nothing, and it works as long as the camera has not moved:

```
blender -b out.blend -P scripts/wet_floor.py -- check=your_picture.png
```

1. **Does the water mirror something?** The reflection should be at least twice as bright as the damp ground, taken over the whole picture (ours: 223 against 38 in a car park, 210 against 46 in the hall by day, 2.4 times in the back alley, where lamps light the
   ground too). A hall with nothing bright in it gave 20 against 13, and there was nothing to see in the water. Below 2, go back to "Where the puddle has to lie".
2. **Is the other water dark?** Away from the reflection the water should be darker than the damp ground (ours: 11 to 27 against 33 to 45). If it is paler, it mirrors pale walls: darken them. The one exception is water that mirrors a wall
   with a lamp on it.
3. **Is the picture light enough?** The first two compare parts of the picture with each other, so a nearly black picture passes them. A quarter of the picture should be brighter than 45. Our good pictures gave 54 to 103, and the ones that
   were too dark 23 to 42. If it is lower, the script prints the Exposure that mends it: give that number as `exposure=`, or give `exposure=auto`. It never changes the exposure by itself. If it asks for more than 2 steps, the scene needs
   more light, not more exposure. `cinema=yes` darkens the walls, so in a dark room give it together with `exposure=auto`, or with `walls=1` to leave the walls as they are.
4. **Is it a puddle and not a mirror?** Three kinds of ground should be in the picture: water, damp and dry, with water on a fifth to a half of it. The shore should cross the reflection at least once, so that a part of the window or lamp is missing.
5. **Is the water flat and the stone not?** Inside a puddle, straight things in the reflection, such as a window's bars, are straight. On the damp ground beside it you still see joints, cracks or grain.
6. **Is the damp ground darker than the dry?** Compare it with a dry patch in the same light: about half as bright.
7. **Is every bright spot in the water also in the picture above it?** Go through them one by one. There are two kinds with nothing above them. A white ball or square is a lamp without a body: the script turns its Glossy off. A spot of
   colour can be a real lamp or sign that the camera does not see, for example a street lamp behind the beam over a door. `LOOK OUT: the water shows ...` names it and says where it is. Move the lamp or the camera until both are in the
   picture, or keep it out of the water with `"hide=its name"`; it goes on lighting the scene.
8. **Does it hold still when the camera moves?** A still never shows this. Before a moving shot, render 8 pictures in a row at the final size and samples, and look at them one after another, enlarged 4 times, in four places: the
   reflection of the smallest lamp, the finest pattern in the water, a shore in the middle distance, and the damp ground farthest away. A reflection may slide along, but it must stay the same picture.
   To measure it, shift each picture onto the one before until that place fits best, and take the mean difference, 0 to 255: under 4 is good. Ours, at 1920 x 1080, 512 samples and 2 cm of camera movement for each picture: coloured
   glass 3.8, shore 3.9, a candle 3.2, damp ground 1.1. With `ripple=0.25` the glass was 5.1 and the shore 6.1, and you could see it shimmer.

## Nothing bright to mirror

Black water with nothing in it is the usual disappointment, and no setting of the floor can cure it. In this order:

1. **Turn the camera down or lower it**, if the window or lamp is in the picture but its place on the ground is not (the sum above). In a small room this is nearly always the reason: in a cell of 4 m the window was mirrored below the
   picture's edge. The script says by how many degrees: `tilt=15`.
2. **Light the wall that the puddle mirrors**, not the floor: a warm spot light close to the wall, 1.1 m in front of it and under the ceiling, or 2 m above the place on the wall that is mirrored if there is no ceiling; pointing down the wall, cone 125°, Blend 1, radius
   0.15 m, colour (1, 0.5, 0.2), 240 watts for each metre between the camera and that wall, Glossy off. The wall then carries a soft pool of light, and the water shows the pool. `lamp=auto` does this.
3. **Make the lamp or sign itself brighter**: Emission Strength 10 to 20 for a thing the camera sees.

![A hall with no window: without the lamp, with one of 150 watts, and with lamp=auto](images/lamp.jpg)

## On other ground

The same values work on all of these. The script changes only what the last column says.

| Ground | What is special |
|---|---|
| Asphalt, concrete | Nothing. Dark asphalt shows water best at night: the whole street turns black, and only signs and lamps are left |
| Dirt, mud, rough ground | Water lies in the hollows. The script lowers the noise's value where the ground is high, by 0.15 over the whole height of the bumps, so that 11 cm of bumps get puddles between them |
| Tiles, slabs, boards | The joints stay visible in the damp part and disappear under the water |
| A scanned floor with real displacement | Under water the displacement is multiplied by 0, or stones stick out of the mirror |
| A shiny or varnished floor | It is a mirror already. Raise its own Roughness to 0.5 or more first, or the puddles do not stand out |
| Painted lines, manhole covers, thin things lying on the ground | Objects of their own: they have to be wet too, or a dry white line runs through the puddle. The script takes everything flat that is no more than 2 cm above the ground |

![Seven kinds of floor material](images/floors.jpg)

## Make it more cinematic

![One change at a time, then together](images/better.jpg)

Strongest first. `cinema=yes` does 1, 3 and 4 at once, and the lamp from "Nothing bright to mirror" when the water needs it. **Leave out what the scene has already or should not have:** `walls=no` when the walls are dark, or when you are going to give
them materials of your own; `finish=no` when it has its own contrast and dark corners; `glow=no` for a clean product look; `lamp=no` when a warm light would not belong there.

**In a scene you are still furnishing:** put in walls, large furniture and lamps first, then run the script on that file, because it places the puddles by what the water will mirror. Small things can come after. Start each new run from the dry file.

1. **Darken the large surfaces round the floor:** walls and ceiling keep half of their Base Color (`walls=0.5`). The water between the reflections turns black and looks deep: its brightness went from 11 to 6 in the hall, and to 4 with everything in `cinema=yes`.
2. **Lower the camera** to between 0.5 and 0.8 m above the ground (`eye=0.6`), looking at the same place. The puddles become long and flat, and the reflection stronger. This changes the shot, so the script does it only when asked.
3. **Contrast and darker corners:** View > Look: AgX Medium High Contrast; and in the compositor an Ellipse Mask of 0.95 x 0.95, blurred by 0.22 of the picture's width, multiplied over the picture at 0.55 (`finish=yes`).
4. **Glow:** Glare node, Fog Glow, High, Threshold 1, Strength 0.6, Size 0.6 (`glow=0.6`). It goes round the lamp and round its reflection alike.
5. **Thin haze** (`haze=auto`: density 0.25 divided by the longest side of what the camera sees, 0.04 at most). It suits a night street with lamps. In a dark room it makes the blacks grey, and that is why it is not part of `cinema=yes`.
6. **Two colours of light:** a warm lamp and a cold window or sign, each with its own reflection. Aim to have one of each in the water.
7. **A breath of movement on the water,** only when it mirrors something plain, such as a lamp or a window without a pattern: `ripple=0.1`. Leave it out of a shot in which the camera moves.

## If it looks wrong

![The usual mistakes](images/mistakes.jpg)

| What you see | Why | Fix |
|---|---|---|
| The puddle is black and empty | Nothing bright stands where the mirror looks | "Nothing bright to mirror" |
| The window is mirrored, but in streaks | The ground's relief is still there under the water | Normal straight up inside the water's mask; displacement times 0 |
| The whole floor is one mirror, or shiny plastic | One low roughness everywhere | Roughness by the mask: 0.02 in the water, the ground's own times 0.45 where damp, its own where dry. Water on 0.35 of the ground |
| Varnish: shiny, but not wet | The ground was made shinier and not darker | Multiply the colour by 0.45 where damp, by 0.285 under water |
| Puddles look cut out with scissors | A hard edge and no damp ring | Soften over 0.025 of the noise's value; damp ring on 0.4 of the ground |
| White balls or squares in the water | Lamps without a body are mirrored | Ray Visibility > Glossy off on those lamps |
| A spot of colour in the water with nothing above it | A real lamp that the camera does not see | `"hide=its name"`, or move the lamp or the camera |
| The whole picture is nearly black | Too little light for this Exposure, or `cinema=yes` in a dark room | The `exposure=` the script prints, or `exposure=auto` |
| The ground in front of the camera is dry | All the water lies where the bright thing is mirrored, far away | `near=yes`, or `near=x,y` for a place of your own |
| Many small spots, the reflection in crumbs | Puddles too small for this camera | Width a third of the picture's width at that place: lower the noise's Scale |
| One round pond in the middle | Too much was added to the noise there | Add 0.06, not more than 0.15 |
| No reflection at all on a downloaded floor | Its Specular IOR Level is 0 | Set it to 0.5, IOR to 1.45 |
| The water looks milky | It mirrors pale walls or a pale sky, or the camera looks down steeply | `walls=0.5`; camera lower, under 20° |
| Puddles stretched | The noise uses UV or Object coordinates of a scaled object | Geometry > Position |
| Puddles huge, one flooded floor | The bright thing is far away, and the width was taken from the picture alone | 3.2 m at most |
| Walls or a pavement are wet too | They share the material | Limit the mask to faces that point up at the ground's height; the script does |
| The reflection shimmers in a moving shot | Ripples break fine detail into bits smaller than a pixel, and they come out differently in every picture | `ripple=0`. If a fine pattern still shimmers, set Water roughness to 0.06 on the Wet floor group in each ground material: it went from 3.8 to 1.4, but the pattern turns into soft colour |

## Goes well with

Other effects you may want in the same picture. None of them is needed here.

- **Sun rays through a window:** make the floor wet first and the rays after it, because dark ground throws less light back into the room.
- **Coloured glass:** its patches of colour lie on the dry ground, and the window itself stands in the water. The water must not cover the patches: a mirror shows no coloured light that falls on it.
- **Bloom and colour grading:** do that last. `cinema=yes` has a simple version of it.

## Tested

26 December 2026, Blender 5.2.0, Cycles. 110 small pictures in a plain hall (11 m), and in a cell of 4 m, a shed of 30 m and a lane at night; on a scanned floor, a floor made of nodes, a plain colour and
no material at all; then three places the script had never seen: the chapel at the top, the back alley below it, and a car park with painted lines, pillars, a lamp without a body and a floor whose Specular was 0. In the car park one
command was enough. On 27 December the script was mended after a test by an agent that did not know the skill: puddles of 3.2 m at most, water in front of the camera, the check for a dark picture, and the lamps the camera does not see.
The car park now gives, twice in a row from the same file: puddles of 3.20 m, pattern 11.1, 36% of the ground in front of the camera under water, the reflection 5.7 times as bright as the damp ground. The Python block above was run as it stands. Brightness is measured in the finished pictures, from
0 to 255, with the AgX view.

- `scripts/wet_floor.py`: finds the ground, places the puddles, checks the result, and does the cinematic layer.
