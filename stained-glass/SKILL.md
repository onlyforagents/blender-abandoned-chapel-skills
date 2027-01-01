---
name: stained-glass
description: Makes a stained glass window, and makes any coloured glass throw its colours on the floor and into the air in Blender (stained glass, coloured panes, bottles, tinted glass, a picture used as a window). Use when coloured glass throws a black or grey shadow, when coloured light looks washed out, or when a room needs coloured windows.
---

# How to make a stained glass window

![A leaded stained glass window with the sun behind it](images/finish.jpg)

The window from the video: a drawn design on one flat sheet of glass, deep colours, and sunlight that comes through in those colours. The steps are under "Make the window by hand".

![A hall of 22 m with the same kind of windows](images/hall.jpg)

The one command, in a hall of 22 m that had only clear glass, its own fog and candles. In your room `fog=auto better=all` gives this look: medallions, blue and gold. This picture was made with `floor=0.5 air=0.06 better=all,wet`.

![A shop window in a back alley at night: before, and with coloured glass that lies on the ground](images/anywhere.jpg)

The same command in a back alley, same camera and exposure, with `"glass=Shop window glass" kind=diamonds main=blue+gold+ruby`: a clear sheet hung there already, one window has to carry all three colours, and small diamonds stay recognisable behind bars. No fog, so no rays.

**What you see:** the light that comes through the glass takes its colours along. The same panes you see in the window lie on the floor, clear enough to recognise, and with fog in the
air each colour draws its own ray. The rest of the room stays dark and keeps its own colours.

**It works on any glass, not only in a window.** Here the same change on a block, a bottle and a sheet under one lamp, without fog or rays:

![A block, a bottle and a sheet of coloured glass: ordinary, white, too deep, right](images/switch.jpg)

**Use it for:** coloured panes in any window, bottles, tinted glass, crystals, plastic strips, a picture used as a window. Under the sun or under a lamp.
**Not for:** the bright curved lines that a lens or a full glass of water draws. This method lets light go straight on.

**Needs:** Blender 5.2 with Cycles. No add-ons, no pictures to download.

## Look at the scene first

1. **Is there coloured glass already?** Then keep it: only what the light meets has to change. If not, you need an opening in a wall, and the script hangs panes in it.
2. **Is each glass flat or thick?** A pane is flat. A bottle, a block or a crystal is thick. They need a different switch (step 2).
3. **How many surfaces does the light pass?** A single sheet has 1, a slab or a solid block 2, a hollow bottle 4. Every one of them colours the light again.
4. **What shines through it?** The sun, or a lamp? How wide is the lamp, and how far away?
5. **What else shines on the place where the colours land?** White light on top of coloured light makes it pale.
6. **Can the camera see that place?** If not, there is nothing to look at, whatever the glass does.

## The recipe

Three words used below. **Patch**: the place where the coloured light lands. **Light value**: the brightness before Blender's view changes it, as saved in an EXR file; 1 is what a white sheet of paper
gives in good light. **Colour**: how far a pixel is from grey, worked out as (largest of red, green, blue − smallest) ÷ largest, averaged over the patch in the finished picture: 0 is grey, 1 is pure.

| Setting | Start here | What we tried |
|---|---|---|
| Switch for thick glass | Light Path > **Is Shadow Ray** into a Mix Shader: your glass in the first socket, Transparent in the second | Ordinary glass: dark shadows. White Transparent: a bright patch with no colour (0.03) |
| Switch for flat panes | Light Path > **Is Camera Ray**, the larger of it and Is Glossy Ray, sockets the other way round: Transparent first, glass second | See "Glass" |
| Colour of the glass | Your picture of the panes through a **Gamma** node of 2, into Color of the Glass shader | None: a window, but pale. **2**: ruby red and deep blue. Tried at these two |
| Colour of the Transparent | The same colour as the glass: the glass's own colour through a **Gamma** node of 2 divided by the number of surfaces: 2 for a sheet, 1 for a slab or a solid block, 0.5 for a hollow bottle | On panes 1 gives colour 0.44, 1.6 gives 0.57, **2 gives 0.61**, 2.6 gives 0.65, 3.5 gives 0.68 and a darker patch. On thick glass, 4 in place of 2 turned amber into red, 8 turned a bottle nearly black |
| Brightness of the patch | light value 1; in the finished picture 100 to 135 of 255. With lit air as low as 0.4, or it turns pale (`floor=auto`) | 0.2 dim, 0.5 fine, **1**, 2 paler (colour 0.54), 4 washed out (0.45) |
| Sun strength | Any, 60 for example, then correct it once: new strength = old strength x wanted light value ÷ measured light value | It came out anywhere from 40 to 290, by the glass, the floor and the angle, so no fixed number is right |
| Sun angle | 0.5° | 0.1 to 1.5° look the same, 4° is softer |
| Lamp radius | 1% of its distance to the glass (3 cm at 3 m) | 1 cm and 3 cm sharp, 10 cm soft at the edges, 30 cm one blurred colour |
| Size of the panes | 40 to 50 cm if the air should show separate coloured rays; 10 to 20 cm for a leaded window | 2 to 5 cm: the air has one even tint. 10 cm: clear in the window and on the floor. 20 cm: streaks begin in the air. 40 cm: separate rays |
| Dark lines between panes | a fifth of a pane at most, at least 8 mm and at least 1.5 pixels of the finished picture | 3 mm vanished in the window, 22 to 25 mm good, 50 mm took half the light |
| Colours | a main colour for each window, a different one in the next, first blue and gold | One flat red tinted the whole room (tint 0.84). Ruby in both windows 0.64, ruby and green 0.51, **blue and gold 0.25** |
| Glow of a pane, seen from inside | light value 1 times its colour | 0.2 dull, 0.5 fine, **1**, 3 pale, 10 white |
| Rays | a second sun for the air alone. Lit air of light value 0.14 in the picture, and in front of the patch at most a quarter as bright as the patch. The script measures both in a small picture (`air=auto`) | One sun for both: right on the floor, but faint in the air. The same strength does not fit two rooms: `air=0.25` was good in a hall of 10 m and a red veil over wall and floor in a room of 5 m, which took 0.07 to 0.1 |
| Samples | 512 with the denoiser for a still, 2048 for a moving shot with rays (`samples=2048`) | 96 for checks. 512 in a moving shot: the rays changed shape from frame to frame |
| Fog | density = 0.2 ÷ how many metres of air the camera looks through, between 0.01 and 0.07 | 0.07 in a room of 5 m hid the far wall; 0.04 did not |

![floor, deep and air, from too little to too much](images/ranges.jpg)

## Steps, in the quickest order

Leave fog and dust for the end: they are the slow part to render.

1. **Furnish the room and place the camera** so that it sees the glass and the place where its light will land. Whatever comes in later changes the light: check again (`check=` below).
2. **Put the switch in the glass.** Flat panes: Is Camera Ray. Thick glass: Is Shadow Ray. Each time the camera keeps your glass, and the light meets a Transparent shader in its colour.
3. **Set the Gamma** from the table by counting surfaces.
4. **Aim the light.** One sun serves every window in a wall. Point it through the middle of the glass at a place that is in the picture, 30 to 55° down and no more than 50° to the side. For an object, one small spot lamp behind it, up to 3 m
   away, on the line from the place where the colours should land through the glass.
5. **Switch off or turn down** every lamp that shines on that place. Keep each below a twentieth of what the coloured light gives there.
6. **Set the strength.** Render small, without fog. Take the average brightness of the patch: 100 to 135 of 255 is right. Below, raise the light; above, lower it. Change it by half or double, then finer.
7. **Read the colours.** Colour 0.45 or more is good, under 0.4 is pale: go to "If it looks wrong".
8. **Add the air**, if you want rays: a cube round the whole room, 10 cm past the walls and past the outside of the glass, with no Surface shader and a Volume Scatter in the Volume socket: Anisotropy 0.4, density from the table.
9. **Give the air its own sun:** copy the sun, and under Object > Visibility > Ray Visibility leave only Volume Scatter on, with Diffuse, Glossy and Transmission off. On the first sun switch Volume Scatter off. Now
   the rays and the patch can be set apart from each other. Raise the new one until the rays are plain to see and you can still read the wall behind them.
10. **Make it more cinematic** (below), then **render the full picture.**

**The same, by script.** It writes a new file and leaves yours alone:

```
blender -b your_scene.blend -P scripts/stained_glass.py -- out.blend picture=out.png
```

- **Coloured glass that is there already** keeps its look and starts to colour the light. `glass=Bottle*,Shade` limits it to those objects; `*` stands for any letters. A name with spaces goes in quotes: `"glass=Shop window glass"`.
- **No coloured glass:** it looks from the camera for openings in upright walls with open air behind them, measures their outline whatever their shape, and hangs panes in all of them.
- **`fog=auto better=all`** adds the rays and the whole cinematic layer, all measured in your room. Without them it changes neither the air nor the materials.
- **`keep=Ceiling lamp,Desk*`** leaves those lamps and objects as they are.
- **A quick look:** `size=50 samples=128`. The lines and the dust keep the width they have in the finished picture.
- **You changed the scene afterwards?** `blender -b changed.blend -P scripts/stained_glass.py -- check=final.png` runs only the checks and saves no scene. It measures `final.png`, or renders it if there is none.
- On an empty file it builds a plain hall first.

| Leave alone, this is the look | The script measures it for your room, do not set it | Yours |
|---|---|---|
| Design `kind=`, colour order `main=`, colour depth `deep=`, line width `lead=`, softness of the sun `angle=`, scatter of the fog (Anisotropy 0.4) | Sun `strength=`, `air=`, `fog=auto`, `floor=`, `fill=` | Furniture, surfaces, your own lamps (`keep=`) |

If you have a finished picture to match, change nothing in the first group.

It finds the sun or lamp that shines through, or adds one, aims it for your camera, measures the patch in tiny pictures, sets the strength, turns down lamps that wash out the patch of a sun and swaps ordinary glass that stops the sun. `fix=no`
only names these things. **Read what it prints:** `GLASS` what hangs where, `LIGHT`, `FOG`, `RAYS`, `FLOOR` and `FILL` the values it chose, `EXPECT` how the picture will come out, then `PATCH`, `GLASS` and `REST` with what is right for each, and `LOOK OUT` what spoils the colours, with the name of the lamp or object.

**It takes a while, and that is normal.** In an empty hall about 15 seconds before the picture starts. In a chapel of 22 m with 12 openings and 12,600 things in it: 2 minutes. During that time it looks through the scene and draws the glass; Blender shows
nothing, and it is not hanging. With `fog=` or `better=` it renders six tiny pictures first. The finished picture with fog at 1280 x 720 and 512 samples: about 2.5 minutes on an RTX 2080 Ti.

Values of your own: `kind= main= clear= pane= lead= deep= glow= floor= strength= fog= air= fill= angle= to= walls= dust= keep= samples= size=`. The top of the script explains each. Four that are seldom needed: `bands=level` or `bands=upright` if you want the colours stacked the other
way than the script picks; `airstrength=` the strength of the sun for the air itself, in place of `air=`; `rays=one` one sun for the floor and the air, so no second sun; `switch=camera` or `switch=shadow` if it took a thick glass for a flat one or the other way round.

The heart of it, if you build it by hand. It works on the material of any glass you have:

```python
import bpy

def let_light_through(mat, surfaces, flat):
    """The camera keeps this glass; the light gets its colour. surfaces: 1 sheet, 2 slab or solid block, 4 hollow bottle."""
    tree = mat.node_tree
    new, join = tree.nodes.new, tree.links.new
    out = next(n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL')
    seen = out.inputs['Surface'].links[0].from_socket               # your glass, as it is
    socket = next(n.inputs[k] for n in tree.nodes for k in ('Base Color', 'Color') if n.type in ('BSDF_PRINCIPLED', 'BSDF_GLASS') and k in n.inputs)
    gamma, clear, mix, path = new('ShaderNodeGamma'), new('ShaderNodeBsdfTransparent'), new('ShaderNodeMixShader'), new('ShaderNodeLightPath')
    gamma.inputs['Gamma'].default_value = 2 / surfaces
    gamma.inputs['Color'].default_value = socket.default_value
    if socket.is_linked:                                            # a picture or a pattern colours the light as well
        join(socket.links[0].from_socket, gamma.inputs['Color'])
    join(gamma.outputs[0], clear.inputs['Color'])
    if flat:
        see = new('ShaderNodeMath')
        see.operation = 'MAXIMUM'
        join(path.outputs['Is Camera Ray'], see.inputs[0])
        join(path.outputs['Is Glossy Ray'], see.inputs[1])
        join(see.outputs[0], mix.inputs[0])
        first, second = clear.outputs[0], seen
    else:
        join(path.outputs['Is Shadow Ray'], mix.inputs[0])
        first, second = seen, clear.outputs[0]
    join(first, mix.inputs[1])
    join(second, mix.inputs[2])
    join(mix.outputs[0], out.inputs['Surface'])

let_light_through(bpy.context.object.active_material, surfaces=1, flat=True)
bpy.context.scene.render.engine = 'CYCLES'
bpy.context.scene.cycles.transparent_max_bounces = 16               # a bottle behind a bottle is 8 already
```

## Check it before showing anyone

1. **Is the light coloured?** Colour of the patch 0.45 or more: the line `PATCH`. Ours: medallions 0.53 in a room of 5 m and 0.58 in a hall of 10 m, 0.73 diamonds in the alley, 0.58 block, bottle and sheet.
2. **Is it the right brightness?** The patch 100 to 135 of 255 without fog, up to 145 with fog and the cinematic layer, and at most 1% of it burnt out (all three colours over 204). Candles and lamps
   that stand in front of it do not count, though the script counts them. Behind window bars 90 is enough, because their shadows count: 98 in the alley.
3. **Can you recognise the glass on the floor?** Large panes: count them along one side of the window, then in the patch. Small leaded glass: find one ring or band of the window again on the floor. Either way in at least two different colours.
4. **Is the rest of the room free of one single colour?** Tint under 0.4 (the average colour of all pixels outside patch and glass, candles and lamps included, worked out like Colour): the line `REST`. One red window gave 0.84.
   Where the place has coloured lamps of its own, at most 0.1 more than before the glass went in; the script measures that first and prints both. The alley with its orange street lamps: 0.42 before, 0.55 after, so a little over.
5. **Do you see the glass itself?** From inside, its average brightness is 90 to 160 of 255, with colour of 0.4 or more. Under 60 it reads as black, over 190 as white.
6. **Is it clean?** Look at the dark corners and the thin lines at full size. The darkest quarter of the room is at 10 to 45 of 255 (`REST`): dark, and you can still read what stands there.
7. **Does it flicker?** Only a moving shot shows this. Before the whole shot, render 8 frames in a row at the final size and samples, and look at them one after another, enlarged: the lines between the panes, windows with many small panes, coloured patches in
   dim corners, the rays and the dust. In our hall of 22 m at 512 samples the windows, the lines, the patch on the floor, the dust and the dark corners were steady. The rays were not: their streaks changed shape in front of the benches
   and the wall, and the smallest panes of far windows shimmered. At 2048 samples the rays kept their shape.

## Glass

- **Why two switches.** Ordinary glass stops the light in Cycles, so its shadow is dark. With Is Shadow Ray the glass stays whole for the eye, back and front, and only the light meets the Transparent: right for anything thick. A flat pane in a window should also
  glow and be seen in a wet floor, and Is Camera Ray together with Is Glossy Ray does that.
- **On a smooth, shiny floor** both show a small white spot under the glass. It is the reflection of the lamp itself. Raise the floor's roughness, or switch off Glossy on the lamp under Ray Visibility.
- **The colour is counted once for every surface.** With full strength on each, a bottle's light went dark (patch 124 against 131 of 255, and the bottle's own patch far darker). Divide the 2, as in the table.

![Too light, right, too deep](images/thick.jpg)

- **A small lamp draws the shape, a wide one only a stain.** The script replaces a lamp whose radius is over 10% of its distance and warns above 4%.

![Lamp radius of 1, 3, 10 and 30 cm](images/lamp-size.jpg)

- **Making the lamp behind the glass count for more:** `more=2` lets twice as much light through and halves the lamp. The patch stays the same and everything the lamp hits beside the glass gets darker (107 against 123 of 255).

## Panes

![Plain panes, diamonds, medallions, a picture, a picture on your own sheet, some clear panes](images/panes.jpg)

- **`kind=panes`**: a plain grid. One pane is the narrow side of the window ÷ 2.5, between 12 and 50 cm. This gives the strongest separate rays, but it looks modern, and like a toy in an old room.
- **`kind=medallions`** (what you get without `kind=`) and **`kind=diamonds`**: small leaded glass, the narrow side ÷ 8, between 5 and 20 cm. Rich in the window and on the floor; in the air the colours melt into one tint. They swallow more light, so the sun is two to four times as strong. In medallions the petals and rings carry most of the light, so they need the main colour too, or every window looks alike.
- **Any shape and size.** The outline is measured: round, pointed, wide and low, 60 x 60 cm all worked with the same command. An opening that reaches the floor is taken for a door and left alone (`doors=yes` takes it too). A window divided by stone bars gets a sheet for every gap. Cracks, and open air that no
  wall closes within 12 m, are left alone and named.
- **By hand:** draw the panes as one picture on one flat sheet, set 2 to 3 cm into the wall all round. Line colour black, and use the same lines to block the light. Vary each pane: hue ±1%, brightness 0.64 to 1.12 times. Without that it looks printed.

![Panes of 2, 5, 10, 20 and 40 cm](images/pane-size.jpg)
![Round, pointed, wide and small](images/shapes.jpg)

- **Which way the colours are stacked matters for the rays.** Level bands (`main=blue+gold+ruby`) stay apart in the air when the window is in a side wall and you look down the room; upright bands melt together there. The script picks the way for your camera.
- **A pane glows by itself**, or it looks nearly black from inside: the light that lands on the floor does not come to your eye. `glow=1` is the start. `glow=sky` looks through to your own sky instead; that needs a sky of strength 0.5 to 3; at 15 the panes are pale.

![The glow of the panes, and looking through at the sky](images/glow.jpg)

## Colours

- **One main colour for each window, cool beside warm.** Blue and gold next to each other cancel out in the room and leave the walls nearly neutral. The same strong colour everywhere floods it.
- **One main colour is not one single colour.** Of every 8 panes about 3 have it, 2 a colour next to it, and the last 3 other colours. Many small panes in all colours mix to grey-violet in the air.
- **Clear panes** (`clear=0.1`) make it lighter: at 0.1 the colour is 0.55, at 0.2 it is 0.47, at 0.3 only 0.31. Stay at 0.2 or below.

![One flat red, ruby twice, ruby and green, blue and gold](images/mix.jpg)

## Make the window by hand

The steps of our video, for one flat sheet of glass in a window opening.

1. **One flat sheet** in the opening, set 2 to 3 cm into the wall all round, with the Glass shader. Unwrap it from the front, so a picture seen from the front fits it.
2. **Draw the design** as one flat picture: the lead lines first, black, then a colour of its own for every piece, a little lighter or darker than the piece beside it (hue ±1%, brightness 0.64 to 1.12 times), then shade along
   the lead and a few streaks.
3. **Image Texture > Gamma 2 > Color of the Glass shader.** Without the Gamma it is pale.
4. **Let the light through.** Add a Transparent shader and join the same Gamma to its colour. Add a Mix Shader: Transparent in the first socket, the glass in the second. Light Path > Is Camera Ray into its factor. If a wet or
   polished floor mirrors the window, take the larger of Is Camera Ray and Is Glossy Ray (a Math node set to Maximum).
5. **512 samples with the denoiser**, in Cycles.

## Your own picture as the window

`image=window.png` (give the full path of your picture) hangs it in every opening, cut to its shape; `glass=Sheet image=...` puts it on a flat sheet you have. What counts is that it has large areas of strong colour. We tried it with a drawn picture; pale skies and white
borders let white light through. Dark lines in the picture stop the light by themselves.

## Glass that is there already

- The script takes everything whose material is glass or half transparent and has a colour of its own. It keeps the material and adds the switch.
- **Clear glass that should become coloured:** `glass=Pane* main=blue,gold`. Separate panes get a colour each; one large sheet gets drawn panes.
- **One of several windows:** `window=x,y,z`, a point near its middle.
- **The light is yours too.** A sun that already shines through is kept and only made as strong as it has to be. A lamp of yours keeps its strength; `floor=1` sets it.
- **A lamp behind the glass that cannot draw a clear picture is replaced.** That is one with a radius over 10% of its distance to the glass, or one that is strongly coloured itself (Colour over 0.6). It is switched off, and a small white spot
  lamp takes its place behind the glass. The first `LOOK OUT` line names it. All other lamps in the scene stay on.

## Make it more cinematic

![One change at a time, then `better=all`](images/better.jpg)

Strongest first. Each is one word in `better=`. `better=all` takes all but `wet`, which is for places where water can lie: `better=all,wet`.
Leave out `walls` and `grade` where the room has to stay as bright and as coloured as it was, and `cold` where you have lit it yourself: `better=dust,halo`.

1. **`walls`: darker surroundings.** Walls, floor and ceiling keep half of their brightness (`walls=0.5`; a smaller number is darker). The room beside the light drops from 44 to 31 of 255 and the colours stand out. Furniture is left alone, also where it shares its material with a wall. Walls whose Base Color is over 0.4 lose the
   effect: at 0.7 the patch had colour 0.44, at 0.2 it had 0.61.
2. **`grade`: colour finish.** Render Properties > Color Management > Look: AgX - Medium High Contrast. Deeper blacks, and the patch goes from colour 0.57 to 0.63.
3. **`wet`: water on the floor**, most of it where the camera sees the window upside down, so the glass appears twice. In a patch of about 1.4 m round that place and in a few soft spots elsewhere the floor goes to half its brightness with roughness 0.02.
4. **`cold`: cold shadows.** One area lamp above the camera, colour (0.42, 0.60, 1), Volume Scatter and Glossy off, only as strong as the dark parts need: 36 watts in a room of 5 m, 167 in a dark hall of 10 m, none in the chapel with its candles. `fill=` sets the watts. Against it, gold and red look warmer.
5. **`dust`: flakes in the light.** Only inside the coloured light, one for every 450 pixels of it: 947 in a room of 5 m, 1568 in a hall of 10 m. Each 1.5 pixels wide, a few up to 1/384 of the width of the picture; pale (0.8), with Shadow, Diffuse and Glossy off under Ray Visibility. Three times as many look like confetti and
   show as dark dots in front of the window.
6. **`halo`: a soft glow** round the panes. Compositor > Glare: Fog Glow, Threshold 1, Strength 0.6, Size 0.5. You see it only side by side.

All together: the room goes from 36 to 25 of 255, the patch from colour 0.60 to 0.70.

![300, 1500 and 5000 flakes](images/dust.jpg)

## If it looks wrong

![The usual mistakes](images/mistakes.jpg)

| What you see | Why | Fix |
|---|---|---|
| A dark or grey shadow behind the glass | Ordinary glass stops the light | The switch, step 2 |
| A bright patch without colour | The Transparent is white | Give it the glass's colour through the Gamma node |
| Colours pale, nearly white | Too much light, white light on top, or too many clear panes | Lower the light until the patch is at 100 to 135 of 255. Turn lamps down that shine on it: one of 200 W took the colour from 0.57 to 0.49. `clear=` at 0.2 or below |
| Rays like a coloured veil: the wall or the floor behind them is hard to read, or the patch is pale | The lit air stacks up between the camera and the room. How much depends on the size of the room and the windows | Halve `air=` (the line `RAYS` prints the number in use). Then lower `floor=` (the line `FLOOR`): in a hall of 22 m half of it took the patch from colour 0.35 to 0.46 |
| The light of a bottle is nearly black, or amber turned red | The colour is counted on every surface | Gamma 2 ÷ number of surfaces |
| A coloured stain without a shape | The lamp is too wide | Radius 1% of its distance; a sun 0.5° |
| Everything in the room is red (or blue) | The same colour in every window | A cool and a warm main colour side by side |
| Grey-violet air | Many small panes mix | Panes of 40 cm or more, or level bands of one colour each |
| The window is black from inside | It has no glow and nothing bright behind it | Emission of light value 1 in the pane's colour (`glow=1`), or a sky of 0.5 to 3 behind it |
| The window is white | Glow or sky too strong | Glow 1, sky 3 or less |
| The room is too dark beside the light | Dark walls and little light of its own | Double `fill=` (the line `FILL` prints the number in use), or `walls=0.7` |
| Good floor, no rays | No fog, or one sun has to do both | `fog=auto`, and the second sun, step 9 |
| The lines between the panes vanish, or shimmer in a moving shot | They are thinner than 1.5 pixels | `lead=` wider, or a larger picture. The script measures it for your camera and picture size |
| The rays or far windows flicker in a moving shot | Too few samples for the lit air, so the denoiser guesses it anew in every frame | 2048 samples in place of 512: the change from frame to frame fell from 3.8 to 2.2 of 255 on the benches behind the rays, and from 5.2 to 3.6 at far windows. A lower Noise Threshold (0.002 in place of 0.01) changed nothing here |
| No window found | The hole has something solid within 2 m behind it, or the wall is not upright and flat | Hide what stands there, or name a sheet of your own: `glass=` |

## Goes well with

- **Sun rays through a window:** more on fog and on the direction of the sun. You do not need it for this. Do the glass first, then the sun, because every colour takes light away.
- **A wet floor with puddles:** more control over the water than `wet` gives. Do it before the light is measured.

## Tested

26 December 2026, Blender 5.2.0, Cycles. About 200 pictures: a plain hall of 6 x 10 m with two windows; a table with a block, a bottle and a sheet under one lamp; openings that are round, pointed, wide and small; a chapel of 22 m; a house landing; a back alley at night with a barred shop window. Brightness and colour are measured in the
finished pictures with the AgX view.

- `scripts/stained_glass.py`: everything above. It can also be imported; every step is a function.
