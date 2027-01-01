---
name: dolly-in-push-in
description: How to dolly in (push-in) in Blender. Adds a dolly in with ease in and ease out to a still scene, so that it becomes a film shot; also a dolly out (pull-out), a truck left or right (tracking shot, sideways) and a pedestal up or down (crane or boom shot, rise). The camera starts from or ends on the picture you already have. Also searched for as slow camera move, camera push or moving shot. Use when a scene has a good camera view but nothing moves, or when a camera move is jerky, too fast, starts and stops dead, or goes through a wall.
---

# How to dolly in (push-in)

![The last frame of the shot in the video](images/finish.jpg)

*Made by hand, as in the video: "Build it as in the video" below has every setting.*

**What you see:** the end of a dolly in, or push-in: the camera itself has travelled down the middle of the chapel towards the altar for 6 seconds. It has ease in and ease out: it starts so gently that you do not notice when, and it settles the same way. The altar stays in the middle of
the picture and gets 14% larger, while the ends of the benches go past on both sides. Near things pass faster than far ones, and that is what makes a flat picture look like a place.

![The one command in the same chapel, towards the statue: the first frame, the last frame, and five frames in a row](images/chapel-strip.jpg)

*The same chapel with the one command below and one option, `fps=30`: a dolly in towards the statue. The film itself: [chapel.mp4](images/chapel.mp4).*

**A dolly is not a zoom.** In a dolly the camera travels and the lens stays as it is. In a zoom the camera stands still and the lens changes (Focal Length), so near and far things grow alike and the picture stays flat. This skill never changes the lens.

**Use it for:** the opening of a film, a still scene that needs life, a shot of a room, a statue, a product or a building.
**Not for:** following somebody who walks, flying through a building, a camera that goes round something, or an action scene. Those need a path or more than two keys.

**Needs:** Blender 5.2, a scene with one camera. No add-ons. Made in Blender 5.2.0.

## The one command

Place the camera on the best picture of the scene first. The move ends on that picture, or starts from it. Then:

```
blender -b your_scene.blend -P scripts/dolly_in.py -- out.blend preview=move.mp4
```

It writes a new file and leaves yours alone. In the new file there is a second camera, **Moving camera**, with two keys. Your own camera is still there, unchanged. `preview=` makes a small grey film of the move in about a minute, so
that you can look at it before you render anything. If the script prints nothing that starts with `LOOK OUT` or `STOP`, and its last `CHECK` line says `all good`, there is nothing to set.

To render the shot, one numbered picture for each frame:

```
blender -b your_scene.blend -P scripts/dolly_in.py -- out.blend frames=shot
```

On an RTX 2080 Ti at 640 x 360 a frame took 0.7 seconds in a small room and 5 in the chapel; a full computer makes it slower. It continues where it stopped when you run it again. Its last line gives you the command that joins the pictures to a film. When you change the scene or the move, name a new folder: a picture that is there already is not made again.

![The same command in a warehouse](images/anywhere.jpg)

*The same command in a warehouse, between two rows of pillars. By itself the script took 2.46 m instead of 0.87 m, because the far window is 20 m away and not 7 m. It ends on the picture that was
there; in the chapel it starts from it, because a wall stands 0.9 m behind the camera. The curve, the two keys and the 6 seconds stayed the same.*

## What to set, and what not

| Leave alone, this is the look | The script measures it for your scene | Yours |
|---|---|---|
| Two keys, one at each end, and none between them | What the shot is about, and how far away it is | The kind of move: `move=push` (dolly in, default), `pull` (dolly out), `slide` (truck), `rise` (pedestal up) |
| Ease in and ease out: a Bezier curve with flat handles, each a third of the way long | The length of the way: 12% of that distance, 8% for a pedestal | Another subject: `subject=Name`, or a place `subject=1.2,3,0.8` |
| The horizon stays level | The time: 6 seconds; up to 8 when things would pass too fast, 4 when they hardly move | The length of the shot: `seconds=5` |
| The subject stays on its spot in the picture | Whether the move ends on your picture or starts from it, and which side is free | The way in metres: `size=0.5` |
| | Whether the way is free and nothing comes in front of the subject | Which end is your picture: `keep=end` or `keep=start` |
| | | Which way it goes: `side=left` or `side=right` for a truck (slide), `side=down` for a pedestal down |
| | | `first=101`, the frame it starts on, and `fps=30`, frames a second |

Set only what somebody has asked for. Every option you leave out is measured.

## Look at your scene first

1. **Is the still picture good?** A move does not mend a bad picture. Render the still and place the camera until it is good.
2. **What is the shot about?** It has to be in the picture. The script takes the focus object of the camera, or the thing nearest to the middle, and prints it as `SUBJECT`. If it is the wrong one, name yours with `subject=`.
3. **Is there something near the camera?** A pillar, a bench, a door frame, a branch. A dolly in past near things looks deep. In an empty room with bare walls a truck (slide) shows nothing.
4. **Which move?** The four moves answer four wishes:

| Film name | In everyday words | You want to say | Option |
|---|---|---|---|
| Dolly in (push-in) | closer | Look at this | `move=push` |
| Dolly out (pull-out) | away | See how large the place is, or: it is over | `move=pull` |
| Truck left, truck right (tracking shot) | a slide sideways | This place is deep, look round | `move=slide`, with `side=left` or `side=right` |
| Pedestal up (often called a crane or boom shot); pedestal down | a rise; down | See what lies on the floor or behind the bench | `move=rise`; `move=rise side=down` |

In the truck and the pedestal the camera also turns, so that the subject stays on its spot.

![Dolly out, truck and pedestal up in the chapel](images/moves.jpg)

## How far and how fast

![3%, 12% and 40% of the distance](images/ranges.jpg)

| What | Too little | Right | Too much |
|---|---|---|---|
| Way, as a part of the distance to the subject | 3%: nobody sees a move | 12% (pedestal: 8%) | 40%: another picture, and the room is lost |
| How fast things pass, as a part of the picture's width in a second | under 0.4%: hardly seen | 1% to 7% | over 14%: the eye cannot follow |

The length is 6 seconds in every place we made. The way in metres says nothing by itself: 0.4 m is right in a small study, and in a hall it cannot be seen.

| Place | Distance to the subject | Way | Time | Things pass at |
|---|---|---|---|---|
| Small study, a globe, 50 mm lens | 3.35 m | 0.40 m | 6 s | 1.0% a second |
| Plain room, a pot, 28 mm | 5.43 m | 0.65 m | 6 s | 1.4% |
| Chapel, a statue, 20 mm | 7.29 m | 0.87 m | 6 s | 1.7% |
| Warehouse, a far window, 24 mm | 20.46 m | 2.46 m | 6 s | 6.0% |

![The same command in a small study](images/small-room.jpg)

*The study was built after the script was finished. The plain command worked the first time ([study.mp4](images/study.mp4)).*

## Read what it prints

| Line | What it tells you |
|---|---|
| `SUBJECT` | what the shot is about, how far away it is, and how that was found |
| `TRIED` | a way that was not free, and what stood there |
| `MOVE` | the film name of the move, its way, its time, and which end is your picture |
| `KEYS` | the two keys: frame and place |
| `EXPECT` | how much larger or smaller the subject gets, and how fast things pass |
| `CHOSE` | why the way is shorter than usual |
| `CHANGED` | everything in the new file that is not as it was in yours |
| `CHECK` | the checks below, measured on every frame |
| `LOOK OUT` | what may spoil the shot, and the option that mends it |
| `STOP` | no move was made, and why |

## Build it as in the video

Two keys by hand, on the camera you already have. Here it stands in the middle of the chapel, 1.2 m high, with a 31 mm lens, and the move starts from its picture.

| What | Set it to | Why |
|---|---|---|
| Camera and lens | The camera moves, the lens stays | That is a dolly. When only the lens changes, it is a zoom |
| Frame Rate | 30 frames a second | |
| End | 180, so the film is 6 s long | The length in every place we made |
| First key | Frame 1: select the camera, Object Properties, pointer on Location, press I | The move starts from the picture that is there |
| Last key | Frame 180 (Shift + Right Arrow): pointer in the 3D view, G Z Z -0.3, Enter, then I on Location again | Z twice is the camera's own line of sight, and minus is ahead |
| Too short | 0.3 m, 3% of the way to the altar | Nobody sees a move. This is the try that goes wrong in the video |
| Way | 1.3 m, 12% of the 10.8 m to the front of the altar | In the video: G Z Z -1 on the last frame, after the 0.3 m, and the key again |
| Keys | 2, with the Bezier curve they get by themselves | A third key makes the camera slow down and start again |

## Check it before showing anyone

The script measures 1 to 4 by itself. After you have changed the scene or a key, run the checks alone. This changes and saves nothing:

```
blender -b out.blend -P scripts/dolly_in.py -- check=yes table=speed.txt
```

`table=` writes the place and the speed of the camera on every frame into a text file.

1. **Is the speed even?** From one frame to the next it may change by no more than 10% of the top speed, and it speeds up once and slows down once. Ours: 2 to 3%. A move that starts dead jumps by 100%.
2. **Is it slow enough?** At the fastest moment four fifths of the picture pass at 7% of its width a second or less. Ours: 1.0 to 6.6%.
3. **Is the way free?** The camera goes through nothing and comes no nearer to anything than its own size.
4. **Does the subject stay in view?** Nothing comes between the camera and the subject on the way.
5. **Look at the whole film once at normal speed.** Can you say when the camera started? If yes, the start is too hard.
6. **Look at the last frame alone.** It has to be a good picture by itself.

![The speed on every frame](images/speed.jpg)

## If it looks wrong

![The good move and three mistakes](images/mistakes.jpg)

| What you see | Why | Fix |
|---|---|---|
| The camera starts and stops with a jerk | No ease in and ease out: the curve is a straight line | Graph Editor: select both keys, T > Bezier, V > Auto Clamped |
| It slows down in the middle and starts again | There is a third key | Delete every key between the first and the last |
| It is hectic | Too far in too little time | Leave out `size=` and `seconds=`, or `seconds=8` |
| Nobody sees that it moves | The way is too short for the distance | `size=` with 12% of the distance the script prints |
| The film starts or ends black, or inside a wall | The camera goes through something | Leave out `keep=` and `side=`, so the script can look for a free way |
| Something slides in front of the subject | It stands beside the way | The other side with `side=`, or `move=push` |
| The subject drifts out of the picture | The camera moves and does not turn with it | `subject=Name` |
| The horizon tips | The camera was turned by eye | Run the script again; it keeps the horizon level |
| The film jumps to another camera | A marker in the timeline switches cameras | The script takes such markers off; look at the `CHANGED` lines |
| The dust or the fog stops the script | It takes them for solid things | `ignore=Name,Name`. Names that begin with Dust or Fog are passed over already |
| `STOP`, no free way | The camera stands in a corner | Move the camera away from the wall, or take a move the `STOP` line names |

## More cinematic

![The plain move, with focus, and all together](images/better.jpg)

Strongest first. `cinema=yes` does all three at once. The finished picture above was made without it.

1. **Soft background** (`focus=yes`). What stands behind the subject gets soft, so the eye goes to the subject. The script puts the focus on an Empty called **Focus point**, so it stays sharp while the camera comes nearer, and it
   works out the f-stop. `focus=2.8` sets it by hand; a smaller number is softer. It needs a lens of 50 mm or more, or a near subject. With a wide lens in a large room everything stays sharp, and the script says so. That is right for a
   shot that shows the place.
2. **A hand on the camera** (`hand=yes`). A sway of 0.15 degrees, as if a person holds the camera and breathes. `hand=0.3` is twice that. It should be felt and not seen: turn it off for a quiet, solemn place.
3. **Motion blur** (`blur=yes`), half a frame long, as in a film camera. At this slow speed it hardly shows. It matters when something else in the scene moves.

Two things help every move and are not in the script: something near the lens at the side of the picture, and a wide picture of 2.37 to 1 (1920 x 810).

## A scene that has to stay as it is

Your file is never changed. The new file has the same scene with these differences, and the `CHANGED` lines list them:

- One more camera, and it is the active one. To go back, select your own camera and press Ctrl + Numpad 0.
- The first and last frame of the film are those of the move. Anything that moves in your scene now plays only for that long.
- With `fps=`: the frames a second.
- Markers that switch cameras no longer do so.

If your camera already moves, the new one does not follow it. It takes the picture of the frame that was open when the file was saved.

## Goes well with

- **Dust in the light and sun rays:** near specks pass faster than far ones, so the move shows how deep the room is.
- **Wet floors and mirrors:** the reflections slide while the camera moves.
- **Glow and film finish:** do those last, and check them on the first and on the last frame.
- **A dolly on a curved rail** (a glide: a camera that follows a drawn path and looks at an Empty): for a way that bends. That is another lesson.

## By hand

Only when the script cannot be run. A dolly in that ends on your picture:

1. Select the camera. Shift + D, then Esc: this copy will move. Press Ctrl + Numpad 0 to make it the active camera.
2. Measure the distance from the camera to the subject. The way is 0.12 times that.
3. Set End to 180 and Frame Rate to 30. Go to frame 180.
4. In the sidebar (N) > Item, right-click on Location > Insert Keyframes.
5. Go to frame 1. Press G, Z, Z, type the way, press Enter. The camera goes straight back. Insert Keyframes again.
6. Graph Editor: press A, then T > Bezier, then V > Auto Clamped. The curves start flat and end flat.
7. Play it through the camera (Numpad 0). Stop on frame 1, 90 and 180: is the camera inside anything?

The same in Python. Change the name in the third line:

```python
import bpy
s = bpy.context.scene
subject = bpy.data.objects['Pot'].matrix_world.translation.copy()
old = s.camera
cam = bpy.data.objects.new('Moving camera', old.data.copy())
s.collection.objects.link(cam)
cam.matrix_world = old.matrix_world
end = cam.location.copy()
way = (subject - end) * 0.12
for frame, place in ((1, end - way), (180, end)):
    cam.location = place
    cam.keyframe_insert('location', frame=frame)
s.camera, s.frame_start, s.frame_end, s.render.fps = cam, 1, 180, 30
```

New keys are Bezier with Auto Clamped handles, and with two keys that is the right curve. This does not look for walls: run the script with `check=yes` afterwards.

## All other options

| Option | What it does |
|---|---|
| `strip=strip.png` | five frames from start to end, side by side, each 480 pixels wide |
| `pixels=640x360` | the size of the strip, the preview and the frames |
| `samples=64` | Cycles samples for the strip and the frames |

With no scene to open, the script builds a plain room with a pot on a table, to try it out.

## Tested

27 December 2026, Blender 5.2.0. The two clips are 640 x 360 and 6 seconds long: the chapel with 30 frames a second, the study with 25:

- A chapel with 614 objects, fog and dust; a warehouse, 20 m to the subject; the script's own plain room: all four moves, every check good.
- A small study the script had not seen, with a camera that hangs on an Empty and a film that starts at frame 101: the plain command, every check good.
- Fourteen awkward scenes, among them a boxed-in camera, a pane of glass, something that crosses the way, only sky, no camera and a flat (orthographic) camera. It finds another way or stops and says why.
- In the chapel and in the warehouse the camera was measured on every frame, and it is even on all of them.
- Not tested: scenes outdoors with much grass or many trees, cameras for 360 degree pictures, and other versions of Blender.

Files here:

- `scripts/dolly_in.py`: the move, the measuring, the checks and the plain room.
