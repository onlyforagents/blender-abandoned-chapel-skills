# The abandoned chapel: six Blender skills

| Before | After |
|---|---|
| ![The bare chapel](images/before.jpg) | ![The finished chapel](images/after.jpg) |

Six skills that let an AI agent build this look in Blender. Use one on its own, or all six in this order.
They work on your own scene: a room, a street, a barn.

<table>
<tr>
<td width="50%" valign="top"><a href="stained-glass/SKILL.md"><img src="stained-glass/images/finish.jpg" alt="Stained glass"></a><br><b>1. <a href="stained-glass/SKILL.md">Stained glass</a></b><br>A leaded window that throws its colours into the room. Also works on a bottle or a sheet of glass you already have.</td>
<td width="50%" valign="top"><a href="sun-rays-through-a-window/SKILL.md"><img src="sun-rays-through-a-window/images/finish.jpg" alt="Sun rays (god rays)"></a><br><b>2. <a href="sun-rays-through-a-window/SKILL.md">Sun rays (god rays)</a></b><br>Shafts of sunlight through a window. It measures the room, aims the sun for your camera and sets the fog.</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="wet-floor-and-puddles/SKILL.md"><img src="wet-floor-and-puddles/images/finish.jpg" alt="Wet floor with puddles"></a><br><b>3. <a href="wet-floor-and-puddles/SKILL.md">Wet floor with puddles</a></b><br>A dry floor or street turns wet and mirrors your windows, lamps and signs. It keeps your own floor material.</td>
<td width="50%" valign="top"><a href="dust-particles/SKILL.md"><img src="dust-particles/images/finish.jpg" alt="Dust particles"></a><br><b>4. <a href="dust-particles/SKILL.md">Dust particles</a></b><br>Fine dust that hangs in a beam of light, drifts slowly and glints as it turns.</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="bloom-and-colour-grading/SKILL.md"><img src="bloom-and-colour-grading/images/finish.jpg" alt="Bloom and colour grading"></a><br><b>5. <a href="bloom-and-colour-grading/SKILL.md">Bloom and colour grading</a></b><br>Glowing lamps, cool shadows, warm lights, darker corners and fine grain, all in the compositor.</td>
<td width="50%" valign="top"><a href="dolly-in-push-in/SKILL.md"><img src="dolly-in-push-in/images/finish.jpg" alt="Dolly in (push-in)"></a><br><b>6. <a href="dolly-in-push-in/SKILL.md">Dolly in (push-in)</a></b><br>A slow camera move towards your subject. It works out the distance and speed, and checks that nothing is in the way.</td>
</tr>
</table>

## Use them

1. Download the set:

   ```
   git clone https://github.com/onlyforagents/blender-abandoned-chapel-skills.git
   ```

2. Tell your agent which skill to read and what you want:

   > Read `stained-glass/SKILL.md`. In `my_scene.blend`, put stained glass in the windows.

The result is saved as a new file. Your own file stays as it was.

To have Claude Code find the skills by itself, copy the six folders into `~/.claude/skills/`. Then you only need to ask:

| Skill | Ask for |
|---|---|
| `stained-glass` | "In `my_scene.blend`, put stained glass in the windows." |
| `sun-rays-through-a-window` | "In `my_scene.blend`, add sun rays through the window." |
| `wet-floor-and-puddles` | "In `my_scene.blend`, make the floor wet, with puddles." |
| `dust-particles` | "In `my_scene.blend`, add dust to the light beam." |
| `bloom-and-colour-grading` | "In `my_scene.blend`, add bloom and grade the colours." |
| `dolly-in-push-in` | "In `my_scene.blend`, make the camera dolly in slowly." |

## What you need

- Blender 5.2, rendering with Cycles. No add-ons.
- An agent that can run Blender on your computer, such as Claude Code or Codex.

## What is in each folder

- `SKILL.md`: the steps, the values that work, the checks, and how to fix what goes wrong.
- `scripts/`: one Python script that does the whole job in Blender.
- `images/`: what it should look like, and what the mistakes look like.

## Licence

See [LICENSE.txt](LICENSE.txt).
