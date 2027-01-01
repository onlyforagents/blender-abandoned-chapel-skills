---
name: bloom-and-colour-grading
description: Turns a plain Blender render into a film picture in the compositor with bloom and colour grading (color grading) - bloom, the glow round lamps and bright windows, deep blacks that keep their detail, a colour finish, darker corners, fine grain and a trace of lens fringe, in the right order. Use when a finished scene looks flat, grey or "computer made", when lamps do not glow, when an existing glow or grade looks hazy, crushed or orange, or to measure whether a picture needs a finish at all.
---

# How to add bloom and colour grading

![The finished picture](images/finish.jpg)

**What you see:** the flames have a soft light round them, and so has the wax right beside them. Nothing else glows. The shadows are cool, the candlelight stays warm, and you can still make out the leaves in the dark.

![Before and after](images/before-after.jpg)

**Use it for:** any finished scene, by day or by night, a still or a moving shot.
**Not for:** repairing the light. The finish changes the picture and never the scene: no lamp, no material, no camera. A room that is lit badly stays lit badly. Also not for false colours, masks
or product pictures whose colours have to stay exact.

**Needs:** Blender 5.0 or newer (tested in 5.2.0). No add-ons.

## The one command

```
blender -b your_scene.blend -P scripts/film_finish.py -- finished.blend picture=after.png before=before.png
```

It renders your scene once, untouched, at its own size and samples. It measures that picture, works out every value, prints them, and saves a **new** file with one node more: "Film finish", in front of
the compositing output. Your own compositing nodes stay and still work. Both pictures come from the same render. Without a `.blend` it builds a small room with a bulb, so you can try it on an empty file.

The command on a whole room, the chapel with its sun rays:

![The chapel, before and after the command](images/chapel.jpg)

The same command somewhere else:

![A back alley at night, before and after](images/anywhere.jpg)

*What changed for this place: 23% of the alley was black, so it got `shadows=0.375` and no contrast, where the first room got contrast 1.2. Its corners were dark and its colours strong already, so corners and warm stayed at 0.*

**Read what it prints:**

| Line | What it tells you |
|---|---|
| `MEASURED` | the untouched picture, in numbers from 0 to 255 |
| `BRIGHT` | how bright a part has to be to glow, and how much of the picture is |
| `GLOW` | what the glow adds close to the bright parts and in the dark quarter |
| `FINISHED` | the same numbers after the finish |
| `CHOSE` | every value, in the words you can give back to the command |
| `CHANGED` | what is new in the file |
| `LOOK OUT` | what does not fit: no light source, a picture that is finished already, a glow of your own, a wrong view transform |

**Switch it off:** in the Compositor, select the node "Film finish" and press M. **Turn one part up or down:** change its number on that node, or give it to the command: `glow=0.5`. What you give is
kept, and the rest is worked out round it. Running the command again on the finished file gives the same node new values and does not add a second one.

**Try values without rendering again.** The first run leaves `finished-untouched.exr` beside the new file. Give it back with `image=`, and only the finish is worked out:

```
blender -b your_scene.blend -P scripts/film_finish.py -- try2.blend image=finished-untouched.exr picture=try2.png glow=0.6
```

## Look at the picture first

1. **What is the light source in the picture?** A lamp, a flame, a window with sun in it, a sunlit edge. Only that may glow. If there is none, there is no glow, and that is right.
2. **Is it finished already?** See "When a picture needs less or nothing".
3. **Which view transform?** Render Properties > Color Management. It should be AgX. With Standard, all light above 1 is cut off and a lamp stays a flat white patch; `view=AgX` changes that, and with it the look of the whole picture, so the script only does it when you ask.
4. **Is there a glow, a lens distortion or grain in the compositing nodes?** The script finds Glare and Lens Distortion nodes and groups with "grain" in their name, and leaves that part out.
5. **Still or moving?** For a moving shot, read "Moving shots" before you run it.

## The values

What the script works out, and what we saw when we went too low and too high. Brightness is measured in the finished picture, from 0 to 255.

| Part | Option | How it is worked out | What we tried |
|---|---|---|---|
| Glow from | `above=` | Twice the brightness of the lit surfaces, and never under 1, which is a white wall in full light. If more than 1% of the picture is above that, only the brightest 1% glows, or all that has a third of the brightest light | At night 1 is right, in a kitchen by day with lamps on 4.1. 0.04 lets the walls glow: the whole picture 11 brighter, and hazy. At 4 only the brightest lamp still glows |
| Glow | `glow=` | The strongest that adds at most 18 close to the bright parts and 2.5 in the dark quarter, and brings at most 0.15% more of the picture near white. We got 0.6 to 1.2 | 0.4 faint, 1.2 right, 8 burns out the wall round the lamp |
| Glow size | `reach=` | 0.6 | 0.1 is a thin ring, 1 reaches over the whole picture |
| Lens fringe | `fringe=` | 0.003 | you see it only at the edge and close up; 0.02 is smeared |
| Contrast | `contrast=` | Up to 1.25, until the darkest twentieth of the picture is down at 10. The mean brightness stays where it was | 1 leaves grey blacks, 1.2 right, 1.7 burns out windows: near white from 0.5% to 1.8% |
| Shadows | `shadows=` | Only when more than 14% of the picture is black: raises the darkest parts until 14% is left | At night 0 left 19% black, 0.375 left 14%, and at 2 the night was gone |
| Warm and cool | `warm=` | 0.03: light parts warmer, dark parts cooler. 0 when they differ already | 0.25 pours orange over everything: colour a third stronger |
| Colour | `colour=` | Under 1, by as much as the contrast made the colours louder | 0.91 beside contrast 1.2. 1.6 times the colour is loud |
| Corners | `corners=` | In stops of light. 0.6; 0.3 when the corners have under half the light of the middle; 0 when they have under 0.3 of it | 2 is a tunnel |
| Grain | `grain=` | 0.05 | 0.1 is clearly seen, 0.25 with size 4 looks like dirt |
| Grain size | `grainsize=` | 1.6 pixels in a picture 1080 high; it grows with the picture | 4 is lumps |

![Each part too low, right, and too high](images/ranges.jpg)

On the node, "Glow from" is the light before the scene's Exposure, so it differs from the printed `above=` when Exposure is not 0: divide `above=` by 2 to the power of Exposure.

## The order of the parts

Glow > lens fringe > contrast with warm and cool > shadows > colour > corners > grain.

- **Glow first.** It needs the full light of the lamps. After contrast, or in a saved PNG, a lamp and a sheet of paper are the same white.
- **Fringe after the glow**, because the lens bends the glow too.
- **Corners after contrast and colour**, or the contrast makes them black.
- **Grain last**, or the glow and the fringe blur it. With the glow last the picture looked nearly the same in our test, only its grain came out a quarter softer. So a wrong order is easy to miss: look at the nodes, not at the picture.

All of this happens on the scene's full light, before the view transform turns it into a picture.

## Make it more cinematic

`cinema=yes` adds up to four things. It looks at your picture first and prints for each one whether it took it or left it out, and why.

![One step at a time](images/better.jpg)

| Step | What it does | Skip it when |
|---|---|---|
| `halation=0.8` | a red edge round the lamps, as on film | nothing in the picture glows |
| `soft=0.25` | lays a soft copy over the picture, a quarter strong: gentler skin, stone, leaves | the picture is pale (its dark parts are over 40): nothing in it gains, and edges get less sharp. Also when small writing has to stay sharp |
| `warm=0.08` | warmer lamps, cooler shadows | light and dark parts have different colours already, for example orange lamps and a blue night. Also when white has to stay white |
| corners 0.2 more | the eye goes to the middle | the corners have under 0.3 of the light of the middle: they go black (14% to 19% of our night picture). Also when something you need stands in a corner |

**`bars=2.39` is never added by itself.** Black bars cut off a quarter of the picture's height. In the first room they took the reflections on the floor. Use them only when nothing you need is at the top or the bottom.

![Where a step does not fit](images/skip.jpg)

The steps are small on purpose. If the picture is still dull after them, the light or the camera is the reason, and no finish mends that.

## When a picture needs less or nothing

Measure any picture, from any program. This needs no scene, and changes nothing:

```
blender -b -P scripts/film_finish.py -- measure=picture.png
```

`NEEDS less or nothing` is printed when **both** are true: the darkest twentieth of the picture is at 17 or below, **and** 0.2% or more of it is near white (240 and above). The blacks are deep and the lights
are bright already. The script then leaves contrast and colour alone and gives half the glow. If the picture has its glow too, use `glow=0`, or leave it as it is.

- **A pale room by day** has no light source in view. It gets contrast and darker corners, and no glow. White walls that glow look like fog.
- **A bright scene that has to stay bright:** `contrast=1 corners=0`. What is left is the grain, a trace of warmth and the glow of a real lamp.
- **Do not finish a finished picture.** The second time adds the contrast, the corners and the grain once more. Always start from the untouched render.

![Finished already, and a pale room](images/less.jpg)

![Finished once and twice](images/twice.jpg)

## Check it before showing anyone

This works for any two saved pictures of the same size, whoever made the finish:

```
blender -b -P scripts/film_finish.py -- measure=after.png against=before.png
```

It prints `OK` or `MISS` for each check, and which value to change:

| # | Check | Good | A bad one we made |
|---|---|---|---|
| 1 | Black: under 5 of 255 | at most 15% of the picture, or no more than before | 51% with crushed blacks |
| 2 | Near white: 240 and above | at most 0.5 points more than before | +2.4 with haze |
| 3 | Mean brightness | at most 10 up or down | +23 with haze, -28 with corners 2 |
| 4 | The darkest quarter of the picture | at most 4 brighter | +8.6 with glow 8 |
| 5 | Close round the brightest parts | at most 25 brighter. The glow of a lamp at night gave +10 and more, two small bulbs in a bright kitchen only +1, and you see both. Near 0 is right when there is no light source | +65 with glow 8 |
| 6 | Colour | at most 1.15 times as strong | 1.6 times |
| 7 | Corners against the middle | at least 0.6 of what they were | 0.27 with corners 2 |
| 8 | Grain, in the smoothest parts | at most 1 rougher | +1.1 with grain like dirt |

Black bars are found and left out by themselves. Then look yourself, because these are not measured:

9. **What glows?** Point at each glow and name its light source. If you can't, raise `above=`.
10. **The darkest corner at full size:** can you still tell what is there?
11. **Something white or grey**, a wall, a shirt, stone: is it still white, or has it turned orange?
12. **Grain at full size, on something smooth.** You should have to look for it.

## Moving shots

A still never shows flicker. We finished 16 pictures of a moving camera in five ways and measured how far each picture jumps from its neighbours.

![One set of values, and every picture its own](images/moving.jpg)

| Way | Jump round the lamp, average and largest (0 to 255) |
|---|---|
| Untouched | 0.02, 0.05 |
| One set of values for all pictures | 0.02, 0.05 |
| Every picture its own values | 0.19, 0.44: ten times as uneven. Small here, because the view hardly changed; a lamp that comes into the picture changes the values far more |
| "Glow from" set at the lamp's own brightness | 0.02, 0.05 |

**Measure once for the whole shot:** `frames=first,brightest,darkest,last`, with your frame numbers:

```
blender -b your_scene.blend -P scripts/film_finish.py -- finished.blend frames=1,60,120 picture=after.png
```

It measures these pictures, uses one threshold for all, and keeps the most careful value of each part.

- **The same in every picture of the shot:** all of them. Glow, glow from, glow size, contrast and its middle tone, shadows, colour, corners, and the size and strength of the grain. Never run the command once for each picture.
- **New in every picture:** only the pattern of the grain. The node takes it from the frame number. Grain that stands still looks like dirt on the lens.
- **A lamp close to the threshold:** the glow starts softly, so our steady lamp did not flicker there. A flame or a lamp that changes its own brightness can cross it back and forth, and we have not tested that. Keep `above=` at most half as bright as that lamp at its darkest.
- **Before the whole shot,** render 15 to 20 pictures in a row and look at them one after another, enlarged, round each lamp and in the dark.

## If it looks wrong

![The usual mistakes and their fixes](images/mistakes.jpg)

| What you see | Why | Fix |
|---|---|---|
| 1. Everything is hazy | `above=` is so low that ordinary walls glow | Raise it to twice the brightness of the lit walls, and at least 1 |
| 2. White walls glow | The threshold is under white | `above=1` or more. No lamp in the picture: `glow=0` |
| 3. Black holes in the shadows | Too much contrast for a dark picture | `contrast=1`, and raise `shadows=` until at most 14% is black |
| 4. Orange and teal over everything | `warm=` too high | 0.03, at most 0.08. The colour belongs in the lamps, not in the finish |
| 5. Corners like a keyhole | `corners=` too high, or the corners were dark already | 0.3 to 0.6, or 0 |
| 6. Grain like dirt | Too strong or too large | `grain=0.05 grainsize=1.6` |
| 7. Lamps are flat white patches, colours hard | The view transform is Standard, or the finish was set under another view than the one you render with | `view=AgX`, then let the script measure again |
| 8. Glow round white paper and pale walls alike | The finish was put on a saved PNG or JPG, where nothing is brighter than white | Finish the render itself, or an OpenEXR file (`image=`) |
| No glow outside the objects | The background is see-through (Film > Transparent) | Put the background in before the node |
| Single bright dots glow | Noise | Switch Denoise on in the render settings |
| The finish does not show at all | Compositing is off, or the video sequencer has strips | Output Properties > Post Processing: Compositing on, Sequencer off |

## By hand with Blender's own nodes, as in the video

The short version: bloom and colour, without our node. These are the nodes, in this order between Render Layers and the output. The picture is nine candles in front of dark ivy.

| Node | Set it to | What we tried |
|---|---|---|
| Glare | Type Bloom, Strength 4. Leave Quality at Medium and Size at 0.5 | Type Fog Glow at strength 1.5 to 16 stayed so tight round these small flames that you hardly saw it. Bloom alone at 4 changes 31% of the picture. Quality High and Medium look the same. Size 0.1 is a thin ring |
| Glare, Highlights | Threshold 1: only the flames glow, and the wax right beside them, 1% of the picture | 0: everything glows. The whole picture went from 47 to 117 of 255, and that is haze |
| Color Balance, Gamma | the colour: hex C8DFFF, blue: cool shadows | The darkest quarter went from RGB 23 13 6, brown, to 6 10 18, cool. F3F9FF left it brown (19 11 7). B4D2FF is blue enough to tint the candles too |
| Color Balance, Gamma number | 1.25, the field above the colour: gives back the brightness the blue takes | The brightness of the whole picture is 47 of 255 before and after. At 1, and with the paler blue DCECFF, 12% of the picture went black and it only looked darker, not coloured |
| Color Balance, Gain | hex FFF0DC, a little orange: the lights stay warm | The lightest parts are RGB 200 163 140 |
| Color Balance, Lift | leave it alone | F0F5FF on a render turned 39% of the picture black |

3% of the finished picture is black; 15% is the limit. In an alley at night the same values gave the same cool shadows and warm lamps, with 24% black before and after.
This glow is stronger than the one the command chooses by itself. Darker corners are left out, because the corners of this picture are dark already.

It has no contrast, fringe or grain, and it measures nothing: in another scene look at the threshold first.

## By hand with our node

You do not need the command to use the node.

1. **Get it into your file:** File > Append, choose a file the script has made, then NodeTree > "Film finish". In the Compositor: Add > Group > Film finish, in the last link before the output. Every part starts at "off".
2. **Glow from**, then **Glow**: raise the first until only light sources glow, then the second until you see it round them and not on the walls.
3. **Contrast** until the darkest parts are nearly black. "Middle" is the brightness that stays as it is: 0.18 divided by 2 to the power of Exposure. If the picture gets darker, lower Middle.
4. **Shadows** if you lose something in the dark. **Colour** down until it is as strong as before.
5. **Warm and cool, Corners, Lens fringe, Grain** from the table.
6. Save a picture before and after, and run the checks.

From Python, inside Blender with the scene open:

```python
import sys
sys.path.append('scripts')           # the folder of film_finish.py
import bpy
import film_finish

film_finish.install(bpy.context.scene, film_finish.build(), {
    'Glow': 1.0, 'Glow from': 1.0, 'Glow size': .6, 'Lens fringe': .003,
    'Contrast': 1.15, 'Corners': .3, 'Grain': .05})
```

## Tested

26 and 27 December 2026, Blender 5.2.0, Cycles.

- **The one command on whole scenes:** the sunlit room at the top, the alley at night, a white kitchen by day with two lamps on, and the empty file. The first three pass the 8 checks, also with `cinema=yes` in the first two.
- **Beside a scene's own nodes:** in small rooms with a glow of their own, with a colour node, with nodes shared by two scenes, under Standard, with one lamp, four lamps, no lamp and a big window. Rendering the finished file gives exactly the
  picture the command made, and objects, materials and render settings are as they were.
- **Time:** the first room took 3 and a half minutes at 1920 x 1080: 2 minutes for its own render, the rest for working out the values. The larger the picture, the longer.
- **Not tested:** EEVEE, pictures larger than 1920 x 1080, a lamp or flame that flickers by itself, and a whole film from start to end. For the moving shot we finished 16 pictures.
- **The numbers do not judge taste.** A picture can pass all 8 checks and still be dull, so look at it.

Files here:

- `scripts/film_finish.py`: the node, the measuring, the checks and the small try-out room.
