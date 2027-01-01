---
name: dust-particles
description: Adds dust particles (fine dust) to a Blender scene that hangs in a beam of light or under a lamp, drifts slowly and glints as it turns (sun through a window, hanging lamp, torch, spot). Use when the air in a room looks empty, when a light beam needs life, or when existing dust looks like snow, like noise, jumps, twinkles, or disappears after denoising.
---

# How to add dust particles

![Dust in a beam of sunlight](images/finish.jpg)

*The picture from the video, built node by node: "Build it as in the video".*

![The chapel, with the one command](images/chapel.jpg)

*Made with the one command below and no option.*

**What you see:** thousands of tiny flakes hang in the air, only where the light passes. Most are faint points one pixel wide; one in seven is larger, and as they turn a few flash in the colour of the
light. They drift slower than you can follow. Out of the light there is nothing.

**Use it for:** a sunbeam in a church, attic, barn or workshop, the cone under a hanging lamp, a torch in a cellar, a spot on a stage or a table, with or without fog.
**Not for:** dust kicked up by feet or cars, smoke, snow or rain; a room without any beam or lamp near the camera's view; clean rooms such as a hospital or a laboratory.

**Needs:** Blender 5.2 with Cycles. No add-ons, no pictures, nothing to model.

## The one command

Light the scene and place the camera first: the dust is measured on the picture. Then:

```
blender -b your_scene.blend -P scripts/dust_in_light.py -- out.blend picture=out.png
```

It writes a new file and leaves yours alone. The dust is one object, **Dust**. Hide it and the air is empty again. Then go through "Check it before showing anyone". If the script prints nothing that starts with `LOOK OUT`
or `STOP`, and its last `CHECK` line says good, there is nothing to set.

![Before, and after the one command](images/before-after.jpg)

![Another place, the same command: a warehouse under one lamp](images/anywhere.jpg)

*The same command in the warehouse. By itself the script took another lamp (the hanging lamp instead of the sun), 54 specks a cubic metre instead of 8 because the lit air is nearer to the camera and fills more of the picture, and
0.31 times the lamp's light instead of 1.0 because the wall behind is dark. Everything in the first column of the table below stayed the same.*

## What to set, and what not

| Leave alone, this is the look | The script measures it for your room | Yours |
|---|---|---|
| Width: 1 to 5.5 pixels of a picture 1920 wide, five of six under 3 (`small=1`, `large=5.5`) | Which lamp or sun makes the beam | More or less dust: `amount=2` is an old attic, `amount=0.5` a clean room |
| Shape: thin flakes, 1 x 0.7 x 0.16 | How many specks a cubic metre | Another arrangement: `seed=3` |
| Material: colour (0.36, 0.345, 0.32), 30% shine, hides a fifth of what is behind it | How many millimetres wide a speck is at its distance | Another lamp for the beam: `light=Sun` or `light=Sun,Lamp`, by name |
| Movement: drift of 2.8 cm a second, eddies, slow turning (`speed=1`, `drift=-0.022,0.012,0.014`, `wander=0.9`) | How bright the light on the dust is, from what is behind the beam and from what glass and fog let through | A film that repeats: `loop=8`, in seconds |
| No speck within 0.8 m of the lens (`near=0.8`) | The size of the box that holds the dust | A cinematic layer that also changes the room: `cinema=yes`, see "More cinematic" |
| 512 samples, OpenImageDenoise with Albedo and Normal (`samples=512`) | The window pane that would stop the sun (`glass=keep` leaves it as it is) | |

The options named in the first column exist to mend a fault that a check has found, not to taste. `bright` belongs there too: it multiplies the light that was measured.

![Too little, right, too much](images/ranges.jpg)

## Look at the scene first

Dust has no light of its own. It shows the light that is there.

1. **Which lamp crosses the air in front of the camera?** A beam or a cone between the camera and a wall is what you need. A lamp that only lights the floor from above, outside the picture, shows no dust.
2. **How much of the picture is lit air?** A tenth is enough (our window: 12%). Under 3%, turn the camera or the lamp first.
3. **What is behind the beam?** Dark is best. In front of the sky or a bright window dust is not seen, and must not be: there it looks like falling snow. Turn the camera so that at least half of the beam stands in front of a wall.
4. **Is there a beam at all?** When light falls on more than 80% of the picture, as under a ceiling lamp in a white room, every speck shows everywhere, and that looks like confetti. Turn that lamp off and let one lamp or window make a beam.
5. **Is the light made by a glowing thing instead of a lamp?** A tube with an Emission material, or a sky picture, lights the room but not our dust. Put a real lamp of the same colour at the same place.

![The same command under six lights. Each is a part of the picture at its full size](images/lights.jpg)

## Read what it prints

| Line | What it tells you |
|---|---|
| `LIGHT` | which lamps light the dust, on how much of the picture, and how many times their light the dust gets. Wrong lamp: name the right one with `light=` |
| `DUST` | specks a cubic metre, the size of the box, and the widths in millimetres at 3 m |
| `THROUGH` | how much of the light coloured glass, leaves or fog let through. It is counted in already |
| `EXPECT` | how many specks will be in the light and in the picture |
| `MOVES` | how fast they go, and check 5 below |
| `CHANGED` | everything it did to your scene besides adding the dust |
| `CHECK` | checks 1 and 2 below, measured in the finished picture, with the option that mends it. In front of stained glass, leaves or bricks a speck cannot be told from the pattern, so only the specks in front of something calm are judged |
| `LOOK OUT` | what spoils the dust: light on more than 80% of the picture, a beam in front of nothing but sky or white wall, glass that stops the sun, a film rendered smaller than its size |
| `STOP` | no lamp reaches the air you see. See "No beam in the room" |

**How long it takes** before the picture itself starts, on an RTX 2080 Ti: about 20 seconds in a chapel with thousands of objects, 5 in a small room, and more when the graphics card is busy.

A quick look: `crop=auto` renders only the 640 x 360 pixels with the most dust, `crop=0.3,0.5` the part whose lower left corner is there, as shares of the picture. With no scene to open, the script builds a plain room: `room=window`, `lamp`, `torch` or `spot`.

## Check it before showing anyone

Look at the picture at its full size: in a picture made smaller the dust is gone. The script measures 1, 2 and 5 by itself. After you have changed the scene, run the checks alone; this changes and saves nothing:

```
blender -b out.blend -P scripts/dust_in_light.py -- check=yes picture=check.png
```

1. **Can the dust be seen?** At least 50% of the lit specks should be 8 or more brighter than the median of the edge of a square of 13 x 13 pixels round them, from 0 to 255. Ours: 53 to 84%. Less: `bright=2`.
2. **Is it dust and not snow?** No more than 35% should be 40 or more brighter. Ours: 7 to 33%. More: `bright=0.5`.
3. **Is it only in the light?** Follow the edge of the beam. Outside it you see no specks, or a tenth as many. If they are everywhere, another lamp lights them.
4. **Has it the colour of the light?** Warm under a warm lamp, blue-white under a torch. Neutral white everywhere means it has light of its own.
5. **Does no speck jump or pop?** The script follows each one over 9 pictures: none faster than 50 cm a second, none that changes its width by more than half a pixel at once.
6. **Is there a black dot in front of a lit wall?** Then the flakes hide what is behind them: the Transparent is missing.
7. **Does it twinkle when the camera moves?** A still never shows this. Before a moving shot, render 15 pictures in a row at the final size and samples (`crop=auto moving=15`), enlarge one place 4 times and look at them one after another. A speck may
   get slowly brighter and darker as it turns; it may not be there, gone, and there again.

## If it looks wrong

![The usual mistakes](images/mistakes.jpg)

| What you see | Why | Fix |
|---|---|---|
| Nothing, and `STOP` | No light in the air you see | "No beam in the room" |
| Nothing at all, although the object is there | The picture was made smaller, or the denoiser wiped it | Look at 100%; 512 samples; Albedo and Normal for the denoiser; flakes not darker than 0.33; no speck under 1 pixel |
| Snow | The specks are too bright, or white with light of their own | `bright=0.5`; no Emission |
| Snow in the window only | The flakes add light to the sky | Transparent of colour 0.8 and not 1.0; turn the camera until the beam stands in front of a wall |
| Confetti in the whole picture | Light falls on everything, so there is no beam | Turn the lamp that lights everything off and make a beam, see "No beam in the room" |
| Large flakes, wood chips | Too large for this room | 1 to 5.5 pixels wide |
| Dots in the whole room, also in the dark | Every lamp lights them | Light linking: only the lamp of the beam |
| Black dots in front of a lit wall | The flakes hide the wall | Add a Transparent BSDF with an Add Shader |
| Bubbles | Round balls | Flakes of 1 x 0.7 x 0.16 |
| All specks change size and angle at once | Points are deleted, so the rest get new numbers | Set ID (Index) before anything moves, and shrink instead of deleting |
| A speck jumps to the other side | It is still visible where the drift brings it back in | Shrink by the distance to the side of the box *before* the wandering is added |
| Twinkling in a moving shot | Too few samples: the denoiser decides anew in each picture | 512 samples; `small=1.5` if it stays |
| A blob crosses the picture | A speck close to the lens | `near=0.8` or more |

## No beam in the room

The script stops when no lamp and no sun reaches the air you see. In this order:

1. **A window in the picture:** a Sun, Strength 50, colour (1, 0.82, 0.6), Angle 0.5°, pointing in through the window and down at 40° to 50°, across the picture and not away from the camera.
2. **No window:** a Point lamp of 120 watts, radius 0.03 m, colour (1, 0.68, 0.38), inside a shade 2.3 m above the floor, 3 to 5 m from the camera.
3. **At night, or in a cellar:** a Spot of 900 watts, cone 26°, Blend 0.5, radius 0.02 m, held 1.3 m high at one side of the picture and pointing across it.

Those are the lamps of our plain rooms, 5 x 7 x 3.2 m; `room=window`, `lamp` and `torch` build them to look at.

## In a bright room that has to stay bright

The dust itself changes nothing in the room, so the plain command is safe there. Leave `cinema=yes` out: it darkens the walls.

- **There is a beam:** in front of pale walls (Base Color 0.7) the script gives the dust four times as much light as in front of dark ones, and two of three specks can be seen. If you want more, use `amount=2` before `bright=2`: more faint dust still
  reads as dust, brighter dust reads as snow.
- **The light is everywhere:** the script prints `LOOK OUT` and puts in less than half as many. That is a thin sprinkling, and no more can be had without a beam. Leave the dust out, as in a real clean
  room, or turn that lamp off and make a beam as in "No beam in the room".

## How number and size depend on the room

There is no right number of specks for a room and no right size in millimetres: 1500 flakes that are fine in a hall are confetti in a small room. Both follow from the picture, and the script works them out.

- **Number:** 7500 x the share of the picture that is lit air (count no more than 0.45 of it), divided by the cubic metres of lit air in view. A narrow beam needs few specks, packed closely. A hall needs many, far apart.
- **Size:** 1 to 5.5 pixels at the place where the speck is. In millimetres that is pixels x distance in metres x sensor width / focal length / 1.92. Twice as far away is twice as large, twice the focal length is half as large.
- **A smaller film:** no speck may be narrower than one real pixel. In a film 1280 wide the smallest is 1.5 of these pixels, in one 640 wide 3. The largest stays 5.5, or twice the smallest if that is more.

| Room | Lit air, share of the picture | Specks a cubic metre | Specks in the light and in the picture | Widths, 3 m from the camera |
|---|---|---|---|---|
| Small room, 5.4 x 3.3 x 2.6 m, sun through one window | 20% | 432 | 1731 | 2.2 to 11.9 mm |
| Plain room, 5 x 7 x 3.2 m, sun through one window | 12% | 527 | 875 | 2.0 to 11.0 mm |
| The same room, one hanging lamp | 41% | 257 | 722 | 2.0 to 11.0 mm |
| Workshop, 9 x 4.6 x 3.8 m, skylight, film 1280 wide | 7% | 207 | 599 | 2.8 to 10.3 mm |
| White room, 5.4 x 3.2 x 2.6 m, ceiling lamp on everything, film 1280 wide | 100% | 98 | 4070, and a `LOOK OUT` | 4.2 to 15.5 mm |
| Chapel, lit air 19 x 18 x 13 m, sun through stained glass | 23% | 7.9 | 2148 | 2.8 to 15.5 mm |
| Warehouse, one lamp, lit air 6 x 6 x 5 m | 65% | 54 | 4747 | 2.6 to 14.1 mm |

Real dust is far finer than this. These are the smallest flakes that a picture of this size can show, and that is why they have to be this small and no larger.

![A small room, before and after the one command](images/small-room.jpg)

## In a moving shot

1. Movement comes from the seconds of the film, so nothing has to be baked and any frame can be rendered alone.
2. The dust is laid out for all the camera sees between the first and the last frame. Set the frame range before you run the script, and run it again if the camera changes.
3. For a film that repeats, `loop=8`: after 8 seconds each speck is where it began. There is no drift then, only wandering.
4. Render with 512 samples and never with 64: with few samples the denoiser decides anew in each picture which faint specks to keep, and they twinkle.
5. Leave motion blur on if the film has it: at this speed a speck goes 0.4 of a pixel a picture, so it stays a point.

## More cinematic

![One change at a time, then together](images/better.jpg)

`cinema=yes` does 1 to 4 at once, strongest first. **It changes the room round the dust,** so ask first if the scene is somebody else's. The chapel picture above was made without it.

1. **Thin haze** (`haze=auto`: density 0.25 divided by the longest side of the air in view, 0.04 at most). The beam itself becomes visible and the dust has something to hang in. The script adds none where there is fog already.
2. **Darker walls:** the large surfaces keep half of their Base Color (`walls=0.5`), so the specks stand against something dark.
3. **Glow** round what is bright: Glare node, Fog Glow, High, Threshold 1, Strength 0.6, Size 0.6 (`glow=0.6`). It goes round the window and the lamp; single specks are too faint for it, and that is right.
4. **Contrast and darker corners:** View > Look: AgX Medium High Contrast; and an Ellipse Mask of 0.95 x 0.95, blurred by 0.22 of the picture's width, multiplied over the picture at 0.55 (`finish=yes`).
5. **Soft discs near the lens** (`focus=1.4`): f/1.4, in focus on what stands in the middle of the picture. It costs dust: without it 89% of the specks can be seen, at f/4 66%, at f/1.4 26%. It is never done unless asked for.

## Together with other things in the scene

- **Fog, haze or visible sun rays:** make those first. The dust measures the brightness of the beam and gets the light it needs in front of it.
- **Water and mirrors:** the dust is not mirrored in them, and nobody misses it.
- **Glow, contrast and colour:** do those last. `cinema=yes` has a simple version, and it adds no second glow where there is one.
- **A lamp or window that changes during the shot:** the dust gets brighter and dimmer with it.

## Build it as in the video

The simple way, node by node, for one beam in front of a dark wall. It has no wandering, no turning and nothing that keeps a flake from leaving the box, so it is for a still or a shot of a few seconds. For anything longer use the script.

| Node | Set it to | Why |
|---|---|---|
| Volume Cube | Min -4, 5, 0 and Max 4, 11, 6, in metres: a box round the beam | It begins about a metre in front of the camera. A flake right in front of the lens is a blob |
| Distribute Points in Volume | Density 200 | At 150, with slightly smaller flakes, dust could be seen in 41% of the picture; at 200 with these sizes in 68% |
| Ico Sphere | Radius 1, behind the snow test with 0.02 m, which is 2 cm | At 2 cm, round and all the same it is snow |
| Transform Geometry, behind the Ico Sphere | Scale 1, 0.7, 0.16 | Flat flakes glint when they turn; balls look like bubbles |
| Random Value into Scale | Min 0.002, Max 0.007: flakes 4 to 14 mm wide | Real dust is smaller than a pixel, and nobody would see it. These were chosen from test pictures with a 50 mm lens and a beam that begins about a metre in front of it |
| Random Value into Rotation | Vector, Max 6.28 on all three | Every flake turned another way |
| Scene Time > Vector Math (Multiply) > Offset of Set Position | -0.022, 0.012, 0.014 | Metres a second: slower than you can follow |
| Light Linking on every lamp but the sun | sun only: the dust left out | Otherwise it shows in the dark as well |
| Material | Diffuse, Translucent and Glossy, all grey 0.1, plus a Transparent of 0.8 with an Add Shader | With grey 0.5 the light that bounces round the room shows the dust in the shade too: 332 pixels in 10,000 there, against 3 with grey 0.1, from the same camera. This holds for our sun of strength 430 behind coloured glass. With a weaker sun take 0.36 |
| Fog in the room (stands ready in the video) | Volume Scatter, Density 0.005 | With 0.012 the beam itself was the picture and the dust came second |
| Render | Cycles, 512 samples with the denoiser on | With fewer the denoiser wipes faint flakes out |

## By hand, everything the script does

The full version, when the script cannot be run.

1. **Let the sun in:** on a window pane, Object > Visibility > Ray Visibility > Shadow off. Cycles lets no sharp sunlight through a Glass material.
2. **Work out the light the dust should get.** Measure the brightness behind the beam in a small render, 0 to 255:

   | Behind the beam | 15 or less | 60 | 95 | 135 |
   |---|---|---|---|---|
   | Light on the dust, watts a square metre | 2 | 3 | 6 | 21 |

   Then work out what the lamp gives in the middle of the beam. Sun: its Strength. Point or spot: watts ÷ 12.6 ÷ distance², distance in metres. Area: watts ÷ 3.1 ÷ (distance² + a quarter of its size²).
   The first number divided by the second says how many times the lamp's light the dust gets. A sun of 50 on a dark wall: 2 ÷ 50 = 0.04 times. This holds for Exposure 0; every step up in Exposure halves it.
   Behind stained glass, divide by what the glass lets through as well: ours let 0.08 of the sun through.
3. **Work out how many:** 7500 × the share of the picture that is lit air, 0.45 at most, ÷ the cubic metres of lit air in view. Our window: 7500 × 0.105 ÷ 1.5 = 525 a cubic metre.
4. **Put these numbers at the top of this block** and run it in the scene. LOW and HIGH are the corners of a box round the lit air, 0.4 m larger on every side.

```python
import math
import bpy

LOW, HIGH = (-2.5, 2.5, 0.0), (1.1, 6.6, 3.2)              # two corners of a box round the lit air, 0.4 m larger than the beam on every side
DENSITY, WANTED, LIGHT = 525, 2, 50                        # specks a cubic metre (step 4); light the dust should get, light in the beam (step 3)
LAMPS = ['Sun']                                            # the lamps that make the beam
SMALL, LARGE, NEAR = 1.0, 5.5, 0.8                         # widths in pixels of a picture 1920 wide; metres from the lens
DRIFT, WANDER, SPIN = (-0.022, 0.012, 0.014), 0.9, 1.5     # metres a second; how far a speck strays; radians a second

scene, tree = bpy.context.scene, bpy.data.node_groups.new('Dust in the light', 'GeometryNodeTree')
camera = scene.camera
tree.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')


def node(nodes, kind, sockets=(), **settings):             # sockets: values or other sockets, in order or by name
    n = nodes.nodes.new(kind)
    for k, v in settings.items():
        setattr(n, k, v)
    open_ones = [s for s in n.inputs if s.enabled]
    for k, v in (sockets.items() if isinstance(sockets, dict) else enumerate(sockets)):
        s = open_ones[k] if isinstance(k, int) else next(s for s in open_ones if s.name == k)
        if hasattr(v, 'links'):
            nodes.links.new(v, s)
        else:
            s.default_value = v
    return n


def first(n):
    return next(s for s in n.outputs if s.enabled)


def maths(how, *values):
    return first(node(tree, 'ShaderNodeMath', values, operation=how))


def vector(how, *values):
    return first(node(tree, 'ShaderNodeVectorMath', values, operation=how))


def chance(low, high, seed):                               # a number, or three, that each speck keeps
    return first(node(tree, 'FunctionNodeRandomValue', {'Min': low, 'Max': high, 'Seed': seed}, data_type='FLOAT_VECTOR' if isinstance(low, tuple) else 'FLOAT'))


def rise(value, low, high):                                # 0 below low, 1 above high
    return first(node(tree, 'ShaderNodeMapRange', {'Value': value, 'From Min': low, 'From Max': high}, interpolation_type='SMOOTHSTEP'))


seconds, place = first(node(tree, 'GeometryNodeInputSceneTime')), first(node(tree, 'GeometryNodeInputPosition'))
box = node(tree, 'GeometryNodeVolumeCube', {'Min': LOW, 'Max': HIGH})
points = node(tree, 'GeometryNodeDistributePointsInVolume', {'Volume': first(box), 'Density': DENSITY})
points = node(tree, 'GeometryNodeSetID', {'Geometry': first(points), 'ID': first(node(tree, 'GeometryNodeInputIndex'))})
eddies = node(tree, 'ShaderNodeTexNoise', noise_dimensions='4D')
for name, value in (('Vector', place), ('W', maths('MULTIPLY', seconds, 0.11)), ('Scale', 0.9), ('Detail', 1.5)):
    tree.links.new(value, eddies.inputs[name]) if hasattr(value, 'links') else setattr(eddies.inputs[name], 'default_value', value)
gone = vector('ADD', place, vector('MULTIPLY', DRIFT, seconds))
stray = vector('MULTIPLY', vector('SUBTRACT', eddies.outputs['Color'], (0.5, 0.5, 0.5)), (WANDER,) * 3)
air = vector('WRAP', gone, HIGH, LOW)                      # out on one side, in on the other
x, y, z = node(tree, 'ShaderNodeSeparateXYZ', [vector('MINIMUM', vector('SUBTRACT', air, LOW), vector('SUBTRACT', HIGH, air))]).outputs
inside = rise(maths('MINIMUM', maths('MINIMUM', x, y), z), 0.02, 0.35)         # no width at the moment it changes sides, so nobody sees the jump
points = node(tree, 'GeometryNodeStoreNamedAttribute', {'Geometry': first(points), 'Name': 'inside', 'Value': inside}, data_type='FLOAT', domain='POINT')
points = node(tree, 'GeometryNodeSetPosition', {'Geometry': first(points), 'Position': vector('ADD', stray, air)})

here = first(node(tree, 'GeometryNodeInputPosition'))      # and shrink to nothing near the lens
lens = node(tree, 'GeometryNodeObjectInfo', {'Object': camera}, transform_space='RELATIVE').outputs['Location']
shows = maths('MULTIPLY', rise(vector('DISTANCE', here, lens), NEAR, 2 * NEAR), first(node(tree, 'GeometryNodeInputNamedAttribute', {'Name': 'inside'}, data_type='FLOAT')))
pixel = camera.data.sensor_width / camera.data.lens / 1920                    # how wide one pixel is, one metre from the camera
wide = maths('ADD', SMALL, maths('MULTIPLY', maths('POWER', chance(0.0, 1.0, 6), 5.0), LARGE - SMALL))
size = maths('MULTIPLY', maths('MULTIPLY', wide, shows), maths('MULTIPLY', vector('DISTANCE', here, tuple(camera.matrix_world.translation)), pixel / 2))
angle = vector('ADD', chance((0, 0, 0), (6.283,) * 3, 4), vector('MULTIPLY', chance((-SPIN,) * 3, (SPIN,) * 3, 5), node(tree, 'ShaderNodeCombineXYZ', [seconds] * 3).outputs[0]))
flake = node(tree, 'GeometryNodeTransform', {'Geometry': node(tree, 'GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 1}).outputs['Mesh'], 'Scale': (1, 0.7, 0.16)})
dust = node(tree, 'GeometryNodeInstanceOnPoints', {'Points': first(points), 'Instance': first(flake), 'Rotation': first(node(tree, 'FunctionNodeEulerToRotation', [angle])), 'Scale': size})

skin = bpy.data.materials.new('Dust flake')
skin.use_nodes = True
skin.node_tree.nodes.clear()
grey = (0.36, 0.345, 0.32, 1)                              # not darker, or the denoiser wipes them; the light on them is set at the end
body = node(skin.node_tree, 'ShaderNodeMixShader', [0.5, first(node(skin.node_tree, 'ShaderNodeBsdfDiffuse', [grey])), first(node(skin.node_tree, 'ShaderNodeBsdfTranslucent', [grey]))])
shiny = node(skin.node_tree, 'ShaderNodeMixShader', [0.3, first(body), first(node(skin.node_tree, 'ShaderNodeBsdfAnisotropic', [grey, 0.35]))])
clear = node(skin.node_tree, 'ShaderNodeBsdfTransparent', [(0.8, 0.8, 0.8, 1)])  # added, not mixed: a speck adds its light and hides only a fifth of what is behind it
node(skin.node_tree, 'ShaderNodeOutputMaterial', [first(node(skin.node_tree, 'ShaderNodeAddShader', [first(shiny), first(clear)]))])
node(tree, 'NodeGroupOutput', [first(node(tree, 'GeometryNodeSetMaterial', {'Geometry': first(dust), 'Material': skin}))])

ob = bpy.data.objects.new('Dust', bpy.data.meshes.new('Dust'))
scene.collection.objects.link(ob)
ob.modifiers.new('Dust', 'NODES').node_group = tree
ob.visible_shadow = ob.visible_diffuse = ob.visible_glossy = ob.visible_transmission = ob.visible_volume_scatter = False

# the lamps of the room leave the dust alone; the beam gets a twin that lights nothing but the dust
others, only = (bpy.data.collections.new(n) for n in ('Lights that leave the dust alone', 'Lit by the dust lights'))
for group, state in ((others, 'EXCLUDE'), (only, 'INCLUDE')):
    group.objects.link(ob)
    group.collection_objects[0].light_linking.link_state = state
for lamp in [o for o in scene.objects if o.type == 'LIGHT']:
    lamp.light_linking.receiver_collection = others
    if lamp.name in LAMPS:
        twin = bpy.data.objects.new('Dust light', lamp.data.copy())
        scene.collection.objects.link(twin)
        twin.parent, twin.visible_camera = lamp, False
        twin.data.exposure += math.log2(WANTED / LIGHT) - scene.view_settings.exposure
        twin.light_linking.receiver_collection = only
```

What it does, in this order: fills the box with points that each keep their own number (Set ID); moves the points, never the object; shrinks a speck to nothing before it reaches the side of the box or the lens; puts a flake on each point; and gives
the dust a copy of the lamp that lights nothing else. It takes the lamps' light as it is at the first frame. The script also follows a lamp that gets brighter or dimmer, keeps glowing things off the dust, and works for a moving camera.

## Tested

Blender 5.2.0, the plain command. All with the final script, except the two with fog: those were made just before the last change to how bright the dust is.

| Place | Light on the dust, times the lamp's | Can be seen | Glint | |
|---|---|---|---|---|
| Chapel, sun through stained glass | 1.0 | 79% | 22% | good |
| Warehouse, one lamp | 0.31 | 59% | 11% | good |
| Small room, sun through a window | 0.26 | 69% | 30% | good |
| Workshop, skylight | 0.15 | 64% | 23% | good |
| White room, ceiling lamp on everything | 3.1 | 55% | 7% | good, with a `LOOK OUT` |
| Plain room: window / lamp / torch / spot | 0.04 / 0.40 / 0.70 / 0.29 | 75% / 84% / 63% / 77% | 30% / 33% / 21% / 21% | good |
| Plain room, window, fog of 0.06 | 0.15 | 53% | 18% | good |
| Plain room, window, fog of 0.2 | 0.42 | 38% | 13% | too faint: fog this thick takes half of the light and hides the dust. Use thinner fog |

No speck jumped or popped in any of them. Not tested: pictures in a row with a moving camera in the chapel. For that there is check 7.

- `scripts/dust_in_light.py`: finds the beam, works out number, size and light of the dust, adds it, checks the result, and does the cinematic layer.
