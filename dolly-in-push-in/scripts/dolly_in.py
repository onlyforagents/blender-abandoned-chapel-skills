"""A dolly in (push-in) for any Blender scene that has a camera; also a dolly out, a truck and a pedestal. Two keys with ease in and ease out, nothing in between. Blender 5.2.

    blender -b your_scene.blend -P dolly_in.py -- out.blend [name=value ...]
    blender -b out.blend -P dolly_in.py -- check=yes              measures a move again; changes and saves nothing

It copies the scene's camera, so your own camera stays as it is, and the copy ends on the picture you already have. Your file is not touched.

    move        push (default: dolly in, closer), pull (dolly out, away), slide (truck, sideways), rise (pedestal up)
    side        slide: left or right, the way the camera travels. rise: up or down. Without it the script takes the side that is free
    keep        end: the move ends on your picture. start: it starts from it. Without it the script tries the end first
    size        length of the way in metres. Without it: 0.12 of the distance to the subject (rise: 0.08)
    seconds     length of the shot. Without it: 6; up to 8 when things would pass too fast, 4 when they hardly move
    subject     what the shot is about: the name of an object, or a place x,y,z. Without it: the camera's focus object, or what stands in the middle of the picture
    first       frame on which the move starts. Without it: the first frame of the scene
    fps         frames a second. Without it: the scene's own
    ignore      names of things the camera may fly through, with commas: ignore=Dust,Smoke. What is called Dust... or Fog... is ignored anyway
    focus       yes: blur in front of and behind the subject. A number is the f-stop: focus=2
    hand        yes: a tiny sway, as if somebody holds the camera. A number is the size in degrees: hand=0.3
    blur        yes: motion blur, half a frame long
    cinema      yes: focus, hand and blur together
    strip       a picture: five frames from start to end, side by side
    preview     an mp4: the whole move in plain grey, made in seconds
    frames      a folder: every frame of the shot as a numbered picture. A frame that is there already is skipped
    pixels      size of these pictures: pixels=640x360
    samples     Cycles samples for these pictures
    table       a text file with the camera's place and speed on every frame
    check       yes: only measure
"""
import os
import sys
from math import atan, degrees, radians, sin, cos, pi, sqrt
from statistics import median

import bpy
from mathutils import Euler, Matrix, Vector

words = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
given = dict(w.split('=', 1) for w in words if '=' in w)
KNOWN = {'move', 'side', 'keep', 'size', 'seconds', 'subject', 'first', 'fps', 'ignore', 'focus', 'hand', 'blur', 'cinema', 'strip', 'preview', 'frames', 'pixels', 'samples', 'table', 'check'}
NAME, TARGET, OWNER = 'Moving camera', 'Focus point', 'copy_of'
FILM = {'push': 'dolly in', 'pull': 'dolly out', 'slide': 'truck', 'rise': 'pedestal'}
SHARE = {'push': .12, 'pull': .12, 'slide': .12, 'rise': .08}        # of the distance to the subject
CALM, FAST = 6, 14                                                   # how fast things may pass through the picture: % of its width a second
YES = ('yes', '1', 'true', 'on')
warned = []


def say(kind, text):
    print(f'{kind:9} {text}', flush=True)


def look_out(text):
    warned.append(text)
    say('LOOK OUT', text)


def stop(text):
    say('STOP', text)
    sys.exit(1)


def number(name, start=None):
    if name not in given:
        return start
    try:
        return float(given[name])
    except ValueError:
        stop(f'{name}={given[name]} is not a number')


def wants(name):
    return given.get(name, 'no').lower() not in ('no', '0', 'false', 'off')


# ---------------------------------------------------------------- the scene, asked with rays

def see_through(mat):
    """What a ray meets in this material: 'air' for fog, 'glass' for panes, or '' for a solid thing."""
    if not mat or not mat.node_tree:
        return ''
    out = next((n for n in mat.node_tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None)
    if not out:
        return ''
    if not out.inputs['Surface'].is_linked:
        return 'air'
    for n in mat.node_tree.nodes:
        if n.type == 'BSDF_GLASS' or n.type == 'BSDF_PRINCIPLED' and (n.inputs['Transmission Weight'].default_value > .5 or n.inputs['Alpha'].default_value < .5):
            return 'glass'
    return ''


class Scene:
    def __init__(self):
        self.s, self.kinds, self.shown = bpy.context.scene, {}, []
        for ob in self.s.objects:                                    # rays only meet what the viewport shows, the render shows more
            if not ob.hide_render and ob.type in ('MESH', 'CURVE', 'SURFACE', 'FONT', 'META') and (ob.hide_viewport or ob.hide_get()):
                self.shown.append((ob, ob.hide_viewport, ob.hide_get()))
                ob.hide_viewport = False
                ob.hide_set(False)
        self.refresh()

    def refresh(self):
        bpy.context.view_layer.update()
        self.deps = bpy.context.evaluated_depsgraph_get()

    def put_back(self):
        for ob, off, hidden in self.shown:
            ob.hide_set(hidden)
            ob.hide_viewport = off

    def kind(self, ob):
        if ob.name not in self.kinds:
            names = tuple(n for n in ('Dust', 'Fog', *given.get('ignore', '').split(',')) if n)
            if ob.hide_render or not ob.visible_camera or ob.name.startswith(names):
                self.kinds[ob.name] = 'air'
            else:
                found = {see_through(k.material) for k in ob.material_slots} or {''}
                self.kinds[ob.name] = '' if '' in found else 'glass' if 'glass' in found else 'air'
        return self.kinds[ob.name]

    def ray(self, start, way, far=1e6, glass=True):
        """The first solid thing on the way: its distance and object, or (None, None). glass=False looks through panes."""
        gone, way = 0, way.normalized()
        for _ in range(60):
            hit, at, _, _, ob, _ = self.s.ray_cast(self.deps, start + way * gone, way, distance=far - gone)
            if not hit:
                break
            gone += (at - (start + way * gone)).length
            ob = ob.original
            if self.kind(ob) == '' or glass and self.kind(ob) == 'glass':
                return gone, ob
            gone += max(1e-4, gone * 1e-5)
            if gone >= far:
                break
        return None, None


class Lens:
    """Turns a spot in the picture (0 to 1 from the left and from below) into a direction, and a place in the scene into such a spot."""

    def __init__(self, cam, scene):
        f = cam.data.view_frame(scene=scene)
        self.x0, self.x1 = min(p.x for p in f), max(p.x for p in f)
        self.y0, self.y1, self.d = min(p.y for p in f), max(p.y for p in f), -f[0].z
        self.wide = self.x1 - self.x0
        self.corner = sqrt(max(abs(self.x0), abs(self.x1)) ** 2 + max(abs(self.y0), abs(self.y1)) ** 2 + self.d ** 2) / self.d

    def way(self, turn, u, v):
        return turn @ Vector((self.x0 + u * self.wide, self.y0 + v * (self.y1 - self.y0), -self.d)).normalized()

    def spot(self, at, turn, place):
        p = turn.transposed() @ (place - at)
        if p.z > -1e-6:
            return None
        return Vector(((p.x / -p.z * self.d - self.x0) / self.wide, (p.y / -p.z * self.d - self.y0) / (self.y1 - self.y0)))


def middle_of(ob):
    box = [ob.matrix_world @ Vector(c) for c in ob.bound_box] if ob.type in ('MESH', 'CURVE', 'SURFACE', 'FONT', 'META') else [ob.matrix_world.translation]
    low, high = (Vector([pick(p[k] for p in box) for k in range(3)]) for pick in (min, max))
    return (low + high) / 2, max(high - low)


def find_subject(world, cam, lens, at, turn):
    """What the shot is about: its place, its object (or None) and how it was found."""
    asked = given.get('subject') or (cam.get('subject') if 'check' in given else None)
    if asked:
        if asked.count(',') == 2:
            try:
                return Vector([float(v) for v in asked.split(',')]), None, 'the place you gave'
            except ValueError:
                pass
        ob = bpy.data.objects.get(asked) or next((o for o in world.s.objects if o.name.lower() == asked.lower()), None)
        if not ob:
            near = [o.name for o in world.s.objects if asked.lower() in o.name.lower()][:12]
            stop(f'there is no object called "{asked}"' + (f'. Names like it: {", ".join(near)}' if near else ''))
        return middle_of(ob)[0], ob, 'named by you'
    if cam.data.dof.use_dof and cam.data.dof.focus_object and cam.data.dof.focus_object.name != TARGET:
        ob = cam.data.dof.focus_object
        return middle_of(ob)[0], ob, "the camera's focus object"
    met = {}
    for i in range(-7, 8):                                           # the middle third of the picture; what is nearer to the middle counts more
        for k in range(-7, 8):
            way = lens.way(turn, .5 + i * .024, .47 + k * .03)
            far, ob = world.ray(at, way, glass=False)
            if ob:
                met.setdefault(ob, []).append((far, at + way * far, 1 - sqrt(i * i + k * k) / 10))
    if met:
        weight = {o: sum(p[2] for p in met[o]) for o in met}
        size = {o: middle_of(o) for o in met}
        things = [o for o in met if len(met[o]) >= 6 and size[o][1] < .6 * met[o][0][0]]      # a thing, not a wall or a floor
        ob = max(things or met, key=weight.get)
        spots = sorted(met[ob], key=lambda p: p[0])
        far, place = spots[len(spots) // 2][:2]
        if not things:
            far, place = min(met[ob], key=lambda p: -p[2])[:2]
        return (size[ob][0] if things else place), ob, 'it stands in the middle of the picture'
    fars = [f for f in (world.ray(at, lens.way(turn, .1 + .2 * i, .1 + .2 * k), glass=False)[0] for i in range(5) for k in range(5)) if f]
    if not fars:
        stop('the camera sees nothing but sky, so there is no distance to work with. Name the subject: subject=Name or subject=x,y,z')
    look_out('the middle of the picture is empty sky. The distance is taken from the rest of the picture; name the subject with subject=')
    return at + lens.way(turn, .5, .5) * median(fars), None, 'the middle of the picture'


# ---------------------------------------------------------------- one candidate: is the way free, does it look calm

RING = [Vector((sin(b) * cos(a), cos(b), sin(b) * sin(a))) for b in (0, pi / 4, pi / 2, 3 * pi / 4, pi) for a in ([0] if b in (0, pi) else [k * pi / 4 for k in range(8)])]


def room_around(world, at, far):
    """Distance to the nearest solid thing around this place, and its name; far if there is nothing nearer."""
    best, who = far, None
    for way in RING:
        d, ob = world.ray(at, way, far)
        if d is not None and d < best:
            best, who = d, ob
    return best, who


def in_the_way(world, a, b, body):
    """The first thing a camera of this size would touch between two places."""
    way = b - a
    if way.length < 1e-6:
        return None
    side = way.orthogonal().normalized()
    up = way.normalized().cross(side)
    for off in [Vector()] + [(side * cos(k * pi / 4) + up * sin(k * pi / 4)) * body * r for r in (.5, .95) for k in range(8)]:
        d, ob = world.ray(a + off, way, way.length)
        if ob:
            return ob
    return None


def smooth(t):
    return t * t * (3 - 2 * t)


def look_at_path(world, lens, path, subject, points, own, body):
    """path: places and turns of the camera. Says what is wrong with it: a list, empty when it is good."""
    wrong = []
    for (a, _), (b, _) in zip(path, path[1:]):
        ob = in_the_way(world, a, b, body)
        if ob:
            wrong.append(('hits', ob.name))
            break
    for at, turn in path:
        d, ob = room_around(world, at, body)
        if ob:
            wrong.append(('close', ob.name, d))
            break
    for at, turn in path:
        hidden = {}
        for p in points:
            way = p - at
            d, ob = world.ray(at, way, way.length * .985, glass=False)
            if ob and ob != own:
                hidden[ob.name] = hidden.get(ob.name, 0) + 1
        if points and sum(hidden.values()) > .15 * len(points):
            wrong.append(('hides', max(hidden, key=hidden.get), sum(hidden.values()) / len(points)))
            break
        spot = lens.spot(at, turn, subject)
        if spot is None or not (.03 < spot.x < .97 and .03 < spot.y < .97):
            wrong.append(('leaves', ''))
            break
    return wrong


def covered(world, lens, at, turn, near):
    """Share of the picture taken by things nearer than this, and the thing that takes most of it."""
    met = {}
    for i in range(16):
        for k in range(9):
            d, ob = world.ray(at, lens.way(turn, (i + .5) / 16, (k + .5) / 9), near, glass=False)
            if ob:
                met[ob.name] = met.get(ob.name, 0) + 1
    return sum(met.values()) / 144, max(met, key=met.get) if met else ''


def passing(world, lens, at, turn, at2, turn2, seconds):
    """How fast things go through the picture between two places: % of its width a second. Four fifths of the picture are slower than this."""
    moved = []
    for i in range(24):
        for k in range(14):
            u, v = (i + .5) / 24, (k + .5) / 14
            way = lens.way(turn, u, v)
            d, _ = world.ray(at, way, glass=False)
            spot = lens.spot(at2, turn2, at + way * (d or 1e4))
            if spot:
                moved.append(sqrt((spot.x - u) ** 2 + ((spot.y - v) * (lens.y1 - lens.y0) / lens.wide) ** 2))
    moved.sort()
    return moved[int(len(moved) * .8)] / seconds * 100 if moved else 0


def hold(lens, at, turn, subject, spot):
    """Turns the camera at its new place until the subject stands on the same spot of the picture. The horizon stays level."""
    for _ in range(12):
        now = lens.spot(at, turn, subject)
        if now is None:
            break
        a, b = (turn.transposed() @ lens.way(turn, *p) for p in (now, spot))
        yaw, pitch = atan(a.x / -a.z) - atan(b.x / -b.z), atan(a.y / -a.z) - atan(b.y / -b.z)
        turn = Matrix.Rotation(-yaw, 3, 'Z') @ turn @ Matrix.Rotation(pitch, 3, 'X')
        if abs(yaw) + abs(pitch) < 1e-7:
            break
    return turn


# ---------------------------------------------------------------- measuring a finished move

def every_frame(s, frames):
    """Place and turn of the scene's camera on every frame, as Blender will render it."""
    got, now = [], s.frame_current
    for f in frames:
        s.frame_set(f)
        m = s.camera.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world
        got.append((m.translation.copy(), m.to_quaternion().to_matrix()))
    s.frame_set(now)
    return got


def curves_of(ob):
    data = ob.animation_data
    if not data or not data.action:
        return []
    return [c for layer in data.action.layers for strip in layer.strips for bag in strip.channelbags if bag.slot == data.action_slot for c in bag.fcurves]


def measure(world, cam, lens, subject, points, own, body):
    """The checks on every frame. True when all of them are good."""
    s = world.s
    rate, frames = s.render.fps / s.render.fps_base, list(range(s.frame_start, s.frame_end + 1))
    got = every_frame(s, frames)
    step = [(b[0] - a[0]).length * rate for a, b in zip(got, got[1:])]                       # metres a second

    def angle(a, b):
        d = a.transposed() @ b
        return degrees(atan(sqrt((d[2][1] - d[1][2]) ** 2 + (d[0][2] - d[2][0]) ** 2 + (d[1][0] - d[0][1]) ** 2) / 2))
    turned = [angle(a[1], b[1]) * rate for a, b in zip(got, got[1:])]
    hand = any(m.type == 'NOISE' for c in curves_of(cam) for m in c.modifiers)
    if 'table' in given:
        with open(given['table'], 'w', encoding='utf-8') as f:
            f.write('frame\tx\ty\tz\tmetres a second\tdegrees a second\n')
            for i, (at, _) in enumerate(got):
                f.write(f'{frames[i]}\t{at.x:.5f}\t{at.y:.5f}\t{at.z:.5f}\t{step[i - 1] if i else 0:.4f}\t{turned[i - 1] if i else 0:.4f}\n')
    fine, top, spin = True, max(step, default=0), max(turned, default=0)
    if top < 1e-4 and spin < 1e-3:
        look_out('the camera does not move at all in these frames')
        return False

    def even(values, most, what, unit):
        """One rise and one fall, and no jump from one frame to the next. Before the first and after the last frame the camera stands."""
        whole = [0, *values, 0]
        change = [b - a for a, b in zip(whole, whole[1:])]
        jump = max(abs(c) for c in change) / most
        signs = [c > 0 for c in change if abs(c) > .01 * most]
        turns = sum(a != b for a, b in zip(signs, signs[1:]))
        good = jump <= .1 and turns <= 1
        say('CHECK', f'even {what}: fastest {most:.3g} {unit}, largest jump between two frames {jump:.0%} of that (at most 10%), it speeds up and slows down {(turns + 1) / 2:g} time(s) (must be 1): {"good" if good else "NOT GOOD"}')
        if jump > .1:
            at = max(range(len(change)), key=lambda i: abs(change[i]))
            look_out(f'the {what} jumps at frame {frames[0] + at}: ' + ('the move starts or stops dead. Both keys need Bezier with flat handles (T > Bezier), or the move is far too short' if at < 2 or at > len(change) - 3 else 'there is a key, a cut or a jump in the middle'))
        if turns > 1:
            look_out(f'the {what} goes up and down more than once: take out the keys between the first and the last')
        return good

    if top > 1e-4:
        fine &= even(step, top, 'speed', 'm a second')
    if hand:
        say('CHECK', f'sway of the hand: it turns at most {spin:.2f} degrees a second, {"good" if spin < 1.5 else "NOT GOOD"} (under 1.5)')
        fine &= spin < 1.5
    elif spin > .05:
        fine &= even(turned, spin, 'turning', 'degrees a second')
    n = len(step)
    pace = max(passing(world, lens, *got[i], *got[i + 1], 1 / rate) for i in {int(n * .35), n // 2, int(n * .65), max(range(n), key=lambda k: step[k] + turned[k] * .05)})
    say('CHECK', f'slow enough: at its fastest, things pass at {pace:.1f}% of the picture\'s width a second: {"good" if pace <= 7 else "quick, look at the preview" if pace <= FAST else "TOO FAST"} (up to 7 is calm, over {FAST} is too fast)')
    if pace > FAST:
        look_out(f'too fast. Give it {pace / CALM * len(step) / rate:.0f} seconds, or a shorter way')
        fine = False
    few = got[::max(1, len(got) // 16)] + [got[-1]]
    wrong = look_at_path(world, lens, few, subject, points, own, body)
    say('CHECK', 'the way is free and the subject stays in view: ' + ('NOT GOOD' if wrong else 'good'))
    for w in wrong:
        tell(w)
    return fine and not wrong


def tell(w):
    kind, name = w[:2]
    look_out({'hits': f'the camera goes through "{name}"', 'close': f'the camera comes closer than its own size to "{name}"', 'hides': f'"{name}" comes between the camera and the subject',
              'leaves': 'the subject leaves the picture', 'covers': f'"{name}" fills much of the picture, close to the lens'}[kind])


# ---------------------------------------------------------------- pictures

def pictures(s, first, last):
    r, c = s.render, s.cycles
    if 'pixels' in given:
        r.resolution_x, r.resolution_y = (int(v) for v in given['pixels'].lower().split('x'))
        r.resolution_percentage = 100
    if 'samples' in given:
        c.samples = int(number('samples'))
    r.image_settings.media_type = 'IMAGE'
    r.image_settings.file_format, r.use_persistent_data = 'PNG', True
    c.denoising_use_gpu = True                                       # the same picture, sooner
    if 'strip' in given:
        import numpy as np
        size, rows = (r.resolution_x, r.resolution_y, r.resolution_percentage), []
        if 'pixels' not in given:
            r.resolution_x, r.resolution_y, r.resolution_percentage = 480, round(480 * size[1] / size[0]), 100
        for k in range(5):
            s.frame_set(round(first + (last - first) * k / 4))
            r.filepath = os.path.splitext(os.path.abspath(given['strip']))[0] + f'-{k + 1}.png'
            bpy.ops.render.render(write_still=True)
            im = bpy.data.images.load(r.filepath)
            im.colorspace_settings.name = 'Non-Color'                # the numbers as they are in the file, or the strip gets darker than the frames
            rows.append(np.array(im.pixels[:], dtype=np.float32).reshape(im.size[1], im.size[0], 4))
            bpy.data.images.remove(im)
        gap = np.ones((rows[0].shape[0], 6, 4), np.float32)
        whole = np.concatenate([x for p in rows for x in (p, gap)][:-1], axis=1)
        im = bpy.data.images.new('strip', whole.shape[1], whole.shape[0], is_data=True)
        im.pixels.foreach_set(whole.ravel())
        im.filepath_raw, im.file_format = os.path.abspath(given['strip']), 'PNG'
        im.save()
        r.resolution_x, r.resolution_y, r.resolution_percentage = size
        say('PICTURE', given['strip'])
    if 'preview' in given:
        keep = r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage
        r.engine = 'BLENDER_WORKBENCH'
        if 'pixels' not in given:
            r.resolution_y, r.resolution_x, r.resolution_percentage = round(640 * keep[2] / keep[1] / 2) * 2, 640, 100
        r.image_settings.media_type = 'VIDEO'
        r.image_settings.file_format = 'FFMPEG'
        r.ffmpeg.format, r.ffmpeg.codec, r.ffmpeg.constant_rate_factor = 'MPEG4', 'H264', 'HIGH'
        r.filepath = os.path.abspath(given['preview'])
        bpy.ops.render.render(animation=True)
        r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage = keep
        r.image_settings.media_type = 'IMAGE'
        r.image_settings.file_format = 'PNG'
        say('PICTURE', given['preview'])
    if 'frames' in given:
        folder = os.path.abspath(given['frames'])
        os.makedirs(folder, exist_ok=True)
        for f in range(first, last + 1):
            path = os.path.join(folder, f'{f:04d}.png')
            if not os.path.exists(path):
                s.frame_set(f)
                r.filepath = os.path.join(folder, 'now.png')
                bpy.ops.render.render(write_still=True)
                os.replace(r.filepath, path)
        say('PICTURE', f'{last - first + 1} frames in {given["frames"]}. Join them: ffmpeg -framerate {s.render.fps} -start_number {first} -i {given["frames"]}/%04d.png -pix_fmt yuv420p move.mp4')


# ---------------------------------------------------------------- an empty file gets a plain room

def plain_room():
    s = bpy.context.scene
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)

    def paint(name, colour, rough):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*colour, 1)
        mat.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = rough
        return mat

    def box(name, low, high, mat):
        bpy.ops.mesh.primitive_cube_add(size=1, location=[(a + b) / 2 for a, b in zip(low, high)])
        ob = bpy.context.object
        ob.name, ob.scale = name, [b - a for a, b in zip(low, high)]
        ob.data.materials.append(mat)

    wall, wood, clay = paint('Wall', (.35, .33, .3), .9), paint('Wood', (.2, .11, .06), .5), paint('Clay', (.5, .18, .08), .4)
    for name, low, high in (('Floor', (-3, 0, -.1), (3, 10, 0)), ('Ceiling', (-3, 0, 3), (3, 10, 3.1)), ('Back wall', (-3, 10, 0), (3, 10.1, 3)), ('Wall behind', (-3, -.1, 0), (3, 0, 3)),
                            ('Left wall', (-3.1, 0, 0), (-3, 10, 3)), ('Right wall', (3, 0, 0), (3.1, 10, 3))):
        box(name, low, high, wall)
    for k, (x, y) in enumerate(((-1.7, 4.2), (1.7, 4.2), (-1.7, 7.2), (1.7, 7.2))):
        box(f'Post {k + 1}', (x - .1, y - .1, 0), (x + .1, y + .1, 3), wood)
    box('Table', (-.7, 7.4, .7), (.7, 8.2, .76), wood)
    box('Table foot', (-.1, 7.7, 0), (.1, 7.9, .7), wood)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.22, location=(0, 7.8, .97), segments=48, ring_count=24)
    bpy.context.object.name = 'Pot'
    bpy.context.object.data.materials.append(clay)
    bpy.ops.object.shade_smooth()
    for at, watts, colour in (((0, 7.5, 2.7), 90, (1, .75, .5)), ((-2.3, 3, 2.6), 40, (.6, .75, 1))):
        lamp = bpy.data.objects.new('Lamp', bpy.data.lights.new('Lamp', 'POINT'))
        lamp.location, lamp.data.energy, lamp.data.color, lamp.data.shadow_soft_size = at, watts, colour, .08
        s.collection.objects.link(lamp)
    cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
    cam.location, cam.data.lens = (.4, 2.4, 1.4), 28
    cam.rotation_euler = (Vector((0, 7.8, 1.1)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    s.collection.objects.link(cam)
    s.camera, s.render.engine, s.cycles.samples = cam, 'CYCLES', 128
    say('ROOM', 'this file has no camera and no objects of its own, so a plain room was built')


# ---------------------------------------------------------------- the move

def main():
    for name in sorted(set(given) - KNOWN):
        stop(f'there is no option {name}=. The options are: {", ".join(sorted(KNOWN))}')
    s, only = bpy.context.scene, wants('check')
    out = next((w for w in words if '=' not in w), None)
    if not out and not only:
        stop('name the new file: -- out.blend')
    if out and bpy.data.filepath and os.path.abspath(out) == os.path.abspath(bpy.data.filepath):
        stop('the new file has the name of the open one. Give it another name, so that yours stays as it is')
    names = {o.name for o in s.objects}
    if not only and (not names or not bpy.data.filepath and names <= {'Cube', 'Light', 'Camera'}):
        plain_room()
    if not s.camera:
        s.camera = next((o for o in s.objects if o.type == 'CAMERA'), None)
        if not s.camera:
            stop('this scene has no camera. Place one on the picture you want to end on, then run this again')
        look_out(f'no camera was active; "{s.camera.name}" is taken')
    owner = s.camera
    if not only and owner.get(OWNER) and bpy.data.objects.get(owner[OWNER]):          # run a second time: start from the owner's camera again
        old, owner = owner, bpy.data.objects[owner[OWNER]]
        for m in s.timeline_markers:
            if m.camera == old:
                m.camera = owner
        s.camera = owner
        bpy.data.objects.remove(old)
        say('CHANGED', f'the earlier camera move was taken out; the picture of "{owner.name}" is the start again')
    kind = given.get('move', 'push').lower()
    if kind not in SHARE:
        stop(f'move={kind} is not known: push, pull, slide or rise')
    if owner.data.type == 'ORTHO' and kind in ('push', 'pull') and not only:
        stop('this camera is orthographic: going closer changes nothing in its picture. Set Lens > Type to Perspective, or use move=slide')
    world = Scene()
    rate_now = s.render.fps / s.render.fps_base
    m = owner.evaluated_get(world.deps).matrix_world
    at, turn = m.translation.copy(), m.to_quaternion().to_matrix()
    lens = Lens(owner, s)
    subject, own, how = find_subject(world, owner, lens, at, turn)
    far = (subject - at).length
    if far < 1e-3:
        stop('the subject is where the camera is. Name another one with subject=')
    spot, yours = lens.spot(at, turn, subject), 'your picture'
    if not only and (spot is None or not (.05 < spot.x < .95 and .05 < spot.y < .95)):
        turn = (subject - at).to_track_quat('-Z', 'Y').to_matrix()
        spot, yours = Vector((.5, .5)), 'the turned picture'
        look_out('the subject is not in your picture, so the camera was turned to put it in the middle')
    body = max(min(.2, .03 * far), owner.data.clip_start * lens.corner * 1.05)
    around, who = room_around(world, at, body)
    if who:
        body = max(around * .8, 1e-3)
    points = []                                                      # places on the subject that this camera sees; they have to stay in view
    size_in = middle_of(own)[1] / far / lens.wide * lens.d if own else .1
    reach = min(.5, max(.04, size_in * .7)) if own and size_in < .8 else .06
    if spot is not None:
        for i in range(13):
            for k in range(13):
                u, v = spot.x + (i / 6 - 1) * reach, spot.y + (k / 6 - 1) * reach * lens.wide / (lens.y1 - lens.y0)
                if 0 < u < 1 and 0 < v < 1:
                    d, ob = world.ray(at, lens.way(turn, u, v), glass=False)
                    if ob and (ob == own or own is None and abs(d - far) < .1 * far):
                        points.append(at + lens.way(turn, u, v) * d)
    say('SUBJECT', f'{own.name if own else "a place"}, {far:.2f} m from the camera ({how})')
    if only:
        if not points:
            look_out('the subject cannot be seen on the frame that is open, so nothing can be said about what comes in front of it')
        good = measure(world, owner, lens, subject, points, own, body)
        say('CHECK', 'all good' if good else 'not good yet: see LOOK OUT above')
        world.put_back()
        pictures(s, s.frame_start, s.frame_end)
        return
    if not points:
        look_out('something already stands in front of the subject in your own picture, so the script cannot tell whether the move hides it')

    # Every way to do this move, best first; the first one that is free is taken.
    whole = number('size') or SHARE[kind] * far
    to = (subject - at).normalized()
    flat = Vector((to.y, -to.x, 0))
    flat = (flat if flat.length > .05 else turn @ Vector((1, 0, 0))).normalized()          # to the right of the picture
    ways = {'push': [('', to)], 'pull': [('', -to)], 'slide': [('left', -flat), ('right', flat)], 'rise': [('up', Vector((0, 0, 1)))] + [('down', Vector((0, 0, -1)))] * (given.get('side', '').lower() == 'down')}
    keeps = [given['keep']] if 'keep' in given else ['end', 'start']
    if not set(keeps) <= {'end', 'start'}:
        stop('keep= is end or start')

    def plan(which, share, keep, way):
        step = way * whole_of(which) * share
        a, b = (at - step, at) if keep == 'end' else (at, at + step)
        if which in ('push', 'pull') and (b - a).length > .7 * min((subject - a).length, far):
            return None
        turns = [turn if p == at or which in ('push', 'pull') else hold(lens, p, turn, subject, spot) for p in (a, b)]
        return a, b, *turns

    def whole_of(which):
        return whole if which == kind else SHARE[which] * far

    def between(p, t):
        e1 = p[2].to_euler('XYZ')
        e2 = p[3].to_euler('XYZ', e1)
        return p[0].lerp(p[1], t), Euler([x + (y - x) * t for x, y in zip(e1, e2)]).to_matrix()

    def faults(p):
        path = [between(p, k / 14) for k in range(15)]
        if p[1] == at:
            path.reverse()                                          # start from the owner's place, which is known to be free
        wrong = look_at_path(world, lens, path, subject, points, own, body)
        if not wrong:
            before = covered(world, lens, at, turn, .08 * far)[0]
            share, name = max(covered(world, lens, *q, .08 * far) for q in (path[7], path[-1]))
            if share > before + .2:
                wrong.append(('covers', name))
        return wrong

    def search(which, sides, order):
        reasons = {}
        for share, keep in order:
            for side, way in sides:
                p = plan(which, share, keep, way)
                wrong = faults(p) if p else [('leaves', '')]
                if not wrong:
                    return (p, share, keep, side), reasons
                reasons.setdefault((keep, side), wrong[0])
        return None, reasons

    if 'side' in given:
        ways[kind] = [w for w in ways[kind] if w[0] == given['side'].lower()]
        if not ways[kind]:
            stop('side= is left or right for a slide, and up or down for a rise')
    order = [(x, k) for part in ((1, .8, .6), (.45, .33)) for k in keeps for x in part]
    found, reasons = search(kind, ways[kind], order)
    for (keep, side), w in reasons.items():
        text = {'hits': f'goes through "{w[1]}"', 'close': f'touches "{w[1]}"', 'hides': f'"{w[1]}" comes in front of the subject', 'leaves': 'the subject leaves the picture', 'covers': f'"{w[1]}" fills the picture close to the lens'}[w[0]]
        say('TRIED', f'{kind}{" (going " + side + ")" if side else ""}, your picture at the {keep}, full size: {text}')
    if not found:
        free = [k for k in SHARE if k != kind and search(k, ways[k], [(1, 'end'), (1, 'start'), (.6, 'end'), (.6, 'start')])[0]]
        world.put_back()
        stop(f'there is no free way for this {kind}, not even a third of it. ' + (f'These moves are free here: {", ".join("move=" + k for k in free)}' if free else 'No other move is free here either: give the camera more room'))
    p, share, keep, side = found
    if share < 1:
        look_out(f'only {share:.0%} of the way is free, so the move is {whole * share:.2f} m instead of {whole:.2f} m')

    # How long: from how fast things pass through the picture at the fastest moment.
    fps = number('fps', rate_now)
    tick = .02

    def pace_of(q, seconds):
        return max(passing(world, lens, *between(q, m - tick / 2), *between(q, m + tick / 2), seconds * tick / 1.5) for m in (.35, .5, .65))
    seconds, slower = number('seconds'), ''
    if not seconds:
        pace = pace_of(p, 6)
        seconds = round(min(8, max(4, 6 * pace / CALM)) * 2) / 2 if pace > CALM else 6 if pace > .5 else 4
        if 'size' not in given:
            for smaller in (.8, .6, .45, .33):
                if pace_of(p, seconds) <= 7 or share * smaller < .33:
                    break
                q = plan(kind, share * smaller, keep, dict(ways[kind])[side])
                if q and not faults(q):
                    p = q
                    slower = f'over the full {whole:.2f} m things would pass too fast, so the way is {(p[1] - p[0]).length:.2f} m'
    pace = pace_of(p, seconds)
    count = max(2, round(seconds * fps))
    first = int(number('first', s.frame_start))
    last = first + count - 1
    a, b, turn_a, turn_b = p
    length = (b - a).length

    # The copy of the camera, two keys, and the curve between them.
    world.put_back()
    cam = bpy.data.objects.new(NAME, owner.data.copy())
    cam.data.name = NAME
    cam.data.animation_data_clear()
    (owner.users_collection[0] if owner.users_collection else s.collection).objects.link(cam)
    cam[OWNER], cam['subject'] = owner.name, own.name if own else ','.join(f'{v:.4f}' for v in subject)
    cam.rotation_mode = 'XYZ'
    e1 = turn_a.to_euler('XYZ')
    for frame, place, e in ((first, a, e1), (last, b, turn_b.to_euler('XYZ', e1))):
        cam.location, cam.rotation_euler = place, e
        cam.keyframe_insert('location', frame=frame)
        cam.keyframe_insert('rotation_euler', frame=frame)
    for c in curves_of(cam):
        one, two = c.keyframe_points
        third = (two.co.x - one.co.x) / 3
        for k in (one, two):
            k.interpolation, k.handle_left_type, k.handle_right_type = 'BEZIER', 'FREE', 'FREE'
            k.handle_left, k.handle_right = (k.co.x - third, k.co.y), (k.co.x + third, k.co.y)
        c.update()
    done = [f'a new camera "{NAME}", a copy of "{owner.name}", is the scene\'s camera; "{owner.name}" is as it was']
    if owner.animation_data and owner.animation_data.action or owner.constraints or owner.parent:
        done.append(f'"{owner.name}" moves or follows something; the new camera does not. It uses the picture of frame {s.frame_current}')
    s.camera = cam
    bound = [m for m in s.timeline_markers if m.camera]
    if bound:                                                        # one bound marker anywhere, even after the shot, takes the camera away from us
        for m in bound:
            m.camera = None
        done.append(f'{len(bound)} timeline marker(s) that switch cameras no longer do so')
        s.camera = cam                                               # Blender chose again while the markers were changed
    if (s.frame_start, s.frame_end) != (first, last):
        done.append(f'frames {s.frame_start} to {s.frame_end} are now {first} to {last}')
    s.frame_start, s.frame_end = first, last
    if fps != rate_now:
        s.render.fps, s.render.fps_base = round(fps), 1
        done.append(f'{rate_now:g} frames a second are now {round(fps)}')

    # Focus, hand and blur.
    dof = cam.data.dof
    cinema = wants('cinema')
    want_focus = cinema if 'focus' not in given else wants('focus')
    if want_focus or dof.use_dof and not dof.focus_object:
        place = subject if want_focus else at + turn @ Vector((0, 0, -dof.focus_distance))
        empty = bpy.data.objects.get(TARGET) or bpy.data.objects.new(TARGET, None)
        if empty.name not in s.collection.all_objects:
            s.collection.objects.link(empty)
        empty.location, empty.empty_display_size = place, .02 * far
        dof.focus_object = empty
        done.append(f'the lens is focused on the Empty "{TARGET}", so it stays sharp while the distance changes')
    if want_focus:
        given_stop = given.get('focus', 'yes').lower()
        behind = [d for d in (world.ray(at, lens.way(turn, (i + .5) / 12, (k + .5) / 7), glass=False)[0] for i in range(12) for k in range(7)) if d and d > far * 1.15]
        back, f = median(behind) if behind else far * 3, cam.data.lens / 1000
        wide = cam.data.sensor_width / 1000
        fits = f * f * (1 / far - 1 / back) / (.004 * wide)            # blur of 0.4% of the picture's width at the usual background
        stop_at = float(given_stop) if given_stop not in YES else min(8, max(1.2, fits))
        dof.use_dof, dof.aperture_fstop = True, stop_at
        discs = f * f / stop_at * (1 / far - 1 / back) / wide
        done.append(f'f-stop {stop_at:.1f}: what stands {back:.1f} m away is blurred by {discs:.2%} of the picture\'s width')
        if discs < .0025:
            look_out(f'this lens ({cam.data.lens:.0f} mm) at {far:.1f} m keeps nearly everything sharp. Soft backgrounds need a longer lens or a nearer subject')
    if cinema if 'hand' not in given else wants('hand'):
        text = given.get('hand', 'yes').lower()
        sway = radians(.15 if text in YES else float(text))
        for c in curves_of(cam):
            if c.data_path == 'rotation_euler':
                noise = c.modifiers.new('NOISE')
                noise.blend_type, noise.scale, noise.strength = 'ADD', (2.2, 3.4, 2.7)[c.array_index] * fps, sway * 2 * (1, .4, 1)[c.array_index]
                noise.phase, noise.offset = 13.7 + 31.3 * c.array_index, 0
        done.append(f'a sway of {degrees(sway):.2f} degrees on the turning of the camera')
    if cinema if 'blur' not in given else wants('blur'):
        s.render.use_motion_blur, s.render.motion_blur_shutter = True, .5
        done.append('motion blur, half a frame long')

    s.frame_set(first)
    near, far_end = (subject - a).length, (subject - b).length
    say('MOVE', f'{FILM[kind]}{" " + side if side else ""} (move={kind}), {length:.2f} m in {count / fps:.1f} seconds ({count} frames at {fps:g}); {yours} is the {keep} of the move')
    say('KEYS', f'frame {first}: {a.x:.3f}, {a.y:.3f}, {a.z:.3f}   frame {last}: {b.x:.3f}, {b.y:.3f}, {b.z:.3f}   two keys, Bezier, flat handles')
    say('EXPECT', f'the subject is {near:.2f} m away at the start and {far_end:.2f} m at the end, so it {"keeps its size" if abs(near / far_end - 1) < .015 else f"gets {abs(near / far_end - 1):.0%} " + ("larger" if near > far_end else "smaller")}; things pass at {pace:.1f}% of the picture\'s width a second at most')
    if slower:
        say('CHOSE', slower)
    for text in done:
        say('CHANGED', text)
    if pace < .4:
        look_out('the move will hardly be seen. Give a longer way with size=')
    world = Scene()
    good = measure(world, cam, lens, subject, points, own, body)
    say('CHECK', 'all good' if good else 'not good yet: see LOOK OUT above')
    world.put_back()
    s.frame_set(first)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out), copy=False)
    say('SAVED', out)
    pictures(s, first, last)


if __name__ == '__main__':
    main()
