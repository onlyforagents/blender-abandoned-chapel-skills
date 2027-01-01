"""Sun rays through a window, for Blender 5.2.

In your own scene. It writes a new file and leaves yours alone:

    blender -b your_room.blend -P sun_rays.py -- out.blend window=2.5,4,2 low=-2.5,0,0 high=2.5,10,3 fill=auto picture=out.png

    window     the middle of the window the camera sees best. One sun serves every window in that wall
    low, high  two opposite corners of the room, on the inside faces of its walls
    picture    a file to render to                          samples    512 when left out
    size       of the picture, 640x360 for a test           threshold  noise threshold; left out: your own stays. 0.002 with samples=2048 cleans dark walls
    fog        no: leaves the fog out, to check the patch of sun first
    slats      auto, or how many shafts you want (3): boards outside the window that this camera cannot see. They split the light and leave the window as it is.
               Not for one window the camera sees well: the light then misses part of its glass.
               Windows side by side get them by themselves, with the sun straight across the room; no: leaves them out and turns the sun instead
    bars       auto, or a number: puts that many bars in the window where you can see them, running the way that gives separate rays from this camera; level or upright to choose
    near       keep: leaves the sun in windows outside the picture whose light passes close in front of the camera. Left out: each gets a hidden board, or it veils a corner
    walls      0 to 1: how much of their colour the walls, floor and ceiling keep. 0.4 keeps two fifths, so a smaller number is darker
    fill       watts of a weak lamp by the camera, or auto; left out: none
    sky        strength of a pale blue sky; left out: your own sky stays
    floor      where the sun should land. Left out: it tries 66 directions and takes the one whose rays this camera sees best
    turn       degrees the sunlight turns along the wall instead of coming straight in, as SUN prints it; + is towards higher x or y
    height     degrees of the sun above the horizon, 35 when only turn is given
    strength   of the sun. Left out: worked out from how much sun gets through that wall. 430 for strong coloured glass
    colour     of the sun, 1,0.76,0.48 is warm              angle      of the sun, 0.5 degrees when left out
    density    of the fog, worked out from the room         anisotropy 0 to 0.8, 0.4 when left out
    uneven     0 to 1, patchy fog                           glass      what ordinary glass in that wall is swapped for: clean, dirty or frosted
    dirt       0 to 1, how dark the dirt on dirty glass is, 0.6; the sun gets half as strong again to make up for it

LOOK OUT names what spoils rays. Ordinary glass in the window wall is swapped for glass that lets the sun in, and other lamps are switched off
(fix=no leaves both as they are). With a picture it also prints how bright the air is on a line straight across the rays.

With no window= it builds a plain test room first, so it runs on an empty file:

    blender -b --factory-startup -P sun_rays.py -- out.blend picture=out.png

It can also be imported: every step is a function. Metres and degrees throughout.
"""
import sys
from math import atan2, cos, degrees, radians, sin

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

FOG_RULE, THINNEST, THICKEST = 0.6, 0.03, 0.07             # density = rule / the longer side of the room, kept between the two
FILL_RULE = 1.1                                            # watts of fill light for each square metre of floor, for walls with a Base Color of about 0.15 to 0.2; darker walls need more


def fog_density(length):
    return min(THICKEST, max(THINNEST, FOG_RULE / length))


def put(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def nodes_of(name):
    """A new material with nothing in it but its output."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    return mat, mat.node_tree, mat.node_tree.nodes.new('ShaderNodeOutputMaterial')


def add_sun(window, floor, strength=100.0, angle=0.5, colour=(1, 1, 1)):
    """Only the direction counts: from the window down to the place on the floor. A sun gives the same light wherever it stands."""
    sun = put(bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN')))
    sun.data.energy, sun.data.angle, sun.data.color = strength, radians(angle), colour
    sun.location = window
    sun.rotation_euler = (Vector(floor) - Vector(window)).to_track_quat('-Z', 'Y').to_euler()
    return sun


def window_wall(window, low, high):
    """Which wall the window is in: its axis (0 for x, 1 for y), and the way into the room (1 or -1)."""
    return min(((abs(window[a] - end), a, way) for a in (0, 1) for end, way in ((low[a], 1), (high[a], -1))))[1:]


def aim(window, low, high, eye=None):
    """A place on the floor for the sun to land: one and a half times the window's height into the room, and half of it along the wall towards the camera."""
    axis, way = window_wall(window, low, high)
    up, spot = window[2] - low[2], [window[0], window[1], low[2]]
    spot[axis] += way * min(1.5 * up, .8 * (high[axis] - low[axis]))
    if eye:
        spot[1 - axis] += .5 * up * (1 if eye[1 - axis] > window[1 - axis] else -1)
    return spot


def lets_light_in(ob):
    """Glass of any kind: the swap below makes sure the sun gets through it."""
    mats = [s.material for s in ob.material_slots if s.material and s.material.node_tree]
    return bool(mats) and all(any(n.type in ('BSDF_GLASS', 'BSDF_TRANSPARENT') or n.type == 'BSDF_PRINCIPLED' and n.inputs['Transmission Weight'].default_value > .5
                                  for n in m.node_tree.nodes) for m in mats)


def hit(start, way, far=200.0):
    """The first solid thing from start: (place, object, the way its surface faces), or None. Goes through glass, the fog box and things that are not rendered."""
    scene, graph = bpy.context.scene, bpy.context.evaluated_depsgraph_get()
    start, way = Vector(start), Vector(way).normalized()
    while far > 0:
        ok, place, facing, _, ob, _ = scene.ray_cast(graph, start, way, distance=far)
        if not ok:
            return None
        if not (ob.hide_render or ob.display_type == 'BOUNDS' or lets_light_in(ob)):
            return place, ob, facing
        far -= (place - start).length + .001
        start = place + way * .001


def in_wall(window, low, high, along, up, inside=.02):
    """A point on the inside face of the window's wall."""
    axis, way = window_wall(window, low, high)
    spot = Vector((0, 0, up))
    spot[axis], spot[1 - axis] = (low[axis] if way > 0 else high[axis]) + way * inside, along
    return spot


def opening(window, low, high, step=.05):
    """Measures the window: (from, to) along the wall, (from, to) upwards, and how thick the wall is."""
    axis, way = window_wall(window, low, high)
    out = Vector((0, 0, 0))
    out[axis] = -way
    line = lambda a, b: [a + step * (i + .5) for i in range(int((b - a) / step))]
    across, ups = line(max(low[1 - axis], window[1 - axis] - 3), min(high[1 - axis], window[1 - axis] + 3)), line(low[2], high[2])
    free = {(a, u) for a in across for u in ups if hit(in_wall(window, low, high, a, u), out, 2.0) is None}

    def reach(values, middle):          # outwards from the middle, over bars and over up to 40 cm of wall, so windows close together count as one row
        got = [v for v in values if abs(v - middle) <= .4]
        for side in (sorted(v for v in values if v > middle), sorted((v for v in values if v <= middle), reverse=True)):
            last = middle
            for v in side:
                if abs(v - last) > .4:
                    break
                got.append(v)
                last = v
        return (min(got) - step / 2, max(got) + step / 2) if got else (middle - .5, middle + .5)
    wide = reach({a for a, u in free if abs(u - window[2]) < 1.5}, window[1 - axis])
    tall = reach({u for a, u in free if wide[0] <= a <= wide[1]}, window[2])
    thick = []                          # from outside back to the wall, just beside the window
    for a in (wide[0] - .15, wide[1] + .15):
        far = hit(in_wall(window, low, high, a, sum(tall) / 2, -3), -out, 3.0)
        if far:
            thick.append(abs(far[0][axis] - in_wall(window, low, high, a, 0, 0)[axis]))
    return wide, tall, min(thick) if thick else .3


def openings(window, low, high, wide, tall, step=.05, least=.2):
    """How many windows stand side by side in there: strips of wall of 20 cm or more, closed from top to bottom, divide them."""
    out = Vector((0, 0, 0))
    out[window_wall(window, low, high)[0]] = -window_wall(window, low, high)[1]
    count, solid = 1, 0
    for i in range(round((wide[1] - wide[0]) / step)):
        shut = all(hit(in_wall(window, low, high, wide[0] + step * (i + .5), u), out, 2.0) for u in grid(tall, 8))
        solid = solid + step if shut else 0
        count += least - .001 <= solid < least + step - .001
    return count


def direction(window, low, high, height, turn):
    """The way the light goes, from the sun's height and how far it turns along the wall."""
    axis, way = window_wall(window, low, high)
    to = Vector((0, 0, -sin(radians(height))))
    to[axis], to[1 - axis] = way * cos(radians(height)) * cos(radians(turn)), cos(radians(height)) * sin(radians(turn))
    return to


def shafts_ahead(window, low, high, to, land, places=49, deep=16):
    """Works out, before rendering, what across_the_rays will find: how much lit air the camera looks through at each place on that line.
    Returns (number of separate shafts, brightness between them) like count_shafts."""
    scene, cam = bpy.context.scene, bpy.context.scene.camera
    eye, ratio = cam.matrix_world.translation, scene.render.resolution_y / scene.render.resolution_x
    _, right, corner, top = (cam.matrix_world @ c for c in cam.data.view_frame(scene=scene))
    flat = lambda place: Vector((lambda v: (v.x, v.y * ratio))(world_to_camera_view(scene, cam, place)))
    a, b = flat(Vector(window)), flat(Vector(land))
    side, row = (b - a).orthogonal().normalized() * .96 / places, []
    for i in range(-(places // 2), places // 2 + 1):
        x, y = (a + b) / 2 + side * i
        if not (0 < x < 1 and 0 < y < ratio):
            continue
        look = (corner + (right - corner) * x + (top - corner) * y / ratio - eye).normalized()
        end = hit(eye, look, 40)
        far = (end[0] - eye).length if end else 40
        air = [eye + look * far * (k + .5) / deep for k in range(deep)]
        row.append(far / deep * sum(all(low[j] <= p[j] <= high[j] for j in range(3)) and hit(p, -Vector(to)) is None for p in air))
    glow = .15 * max(row or [0])                            # the room is never quite black between the shafts
    return count_shafts([v + glow for v in row]) if glow else (0, [])


def grid(span, count):
    return [span[0] + (span[1] - span[0]) * (i + .5) / count for i in range(count)]


def best_way(window, low, high, wide, tall, row=False, turns=range(-50, 51, 10)):
    """The direction of the sun whose rays this camera sees best: enough sun through the thickness of the wall, long shafts on the picture,
    their patches in view, and not running away from the camera. With row, for windows side by side, also dark air between their shafts. Returns (direction, share of the window the sun gets through, share of its patches in view)."""
    scene, cam = bpy.context.scene, bpy.context.scene.camera
    eye, ratio = cam.matrix_world.translation, scene.render.resolution_y / scene.render.resolution_x
    starts, best = [in_wall(window, low, high, a, u) for a in grid(wide, 6) for u in grid(tall, 6)], None

    def seen(place):                    # where it is on the picture, or None
        x, y, far = world_to_camera_view(scene, cam, place)
        if far <= 0 or not (.02 < x < .98 and .02 < y < .98):
            return None
        stop = hit(eye, place - eye, (place - eye).length - .05)
        return None if stop else Vector((x, y * ratio))
    for height in range(30, 41 if row else 56, 5):          # in a row a steep sun separates the shafts too, but leaves them short
        for turn in turns:
            to = direction(window, low, high, height, turn)
            points, lit, patches = 0, 0, 0
            for start in starts:
                if hit(start, -to):
                    continue
                lit += 1
                end = hit(start, to)
                if not end:
                    continue
                shaft = [seen(start.lerp(end[0], i / 6)) for i in range(7)]
                away = max(0, to.dot((start.lerp(end[0], .5) - eye).normalized()))
                patches += shaft[-1] is not None
                points += sum((b - a).length for a, b in zip(shaft, shaft[1:]) if a and b) * (1 if shaft[-1] else .4) * (1 - away) ** 3
            end = hit(in_wall(window, low, high, sum(wide) / 2, sum(tall) / 2), to) if row and points else None
            if end:
                # a gap half as bright as its shaft already reads as separate, so darker ones earn no more
                points *= .2 + sum(min(.5, 1 - gap) for gap in shafts_ahead(window, low, high, to, end[0])[1] if gap <= .75)
            if best is None or points > best[0]:
                best = points, to, lit / len(starts), patches / max(1, lit)
    return best[1:]


def straight_across(window, low, high, wide, tall, thick, eye, counts):
    """For windows side by side: the sun straight in from their wall, as anyone expects it, and hidden boards that keep the shafts apart. Turns the sun
    only as far as it must, 20 degrees at most. Returns (direction, share of sun, share of patches in view, number of shafts), or None if no try gives separate shafts."""
    best = None
    for turn in (0, 10, -10, 20, -20):
        to, through, seen = best_way(window, low, high, wide, tall, turns=(turn,))
        end = hit(in_wall(window, low, high, sum(wide) / 2, sum(tall) / 2), to)
        if not end or seen < .3:
            continue
        for count in counts:
            there = set(bpy.data.objects)
            add_slats(window, low, high, wide, tall, thick, to, (Vector(window) + end[0]) / 2, eye, count)
            bpy.context.view_layer.update()
            shafts, gaps = shafts_ahead(window, low, high, to, end[0])
            for ob in set(bpy.data.objects) - there:
                bpy.data.objects.remove(ob)
            bpy.context.view_layer.update()
            clear = sum(g <= .75 for g in gaps) + 1
            if clear >= count:
                return to, through, seen, count
            if clear > 1 and (best is None or clear > best[0]):
                best = clear, (to, through, seen, count)
    return best and best[1]


def sunlit(window, low, high, to, step=.1):
    """How many square metres of that wall the sun comes through, for every window in it: bars and the thickness of the wall count."""
    other = 1 - window_wall(window, low, high)[0]
    line = lambda a, b: [a + step * (i + .5) for i in range(int((b - a) / step))]
    return step * step * sum(hit(in_wall(window, low, high, a, u), -Vector(to)) is None for a in line(low[other], high[other]) for u in line(low[2], high[2]))


def sun_strength(area, floor):
    """100 when the sun comes through a tenth of the floor's size, and more for less, up to 450."""
    return min(450.0, max(100.0, 100 * (.1 * floor / max(area, .001)) ** .7))


def bars_that_show(window, low, high, to, middle, eye):
    """Bars leave dark gaps in the air only when the camera looks along the sheet of shadow behind them. Returns 'level' or 'upright'."""
    along = Vector((0, 0, 0))
    along[1 - window_wall(window, low, high)[0]] = 1
    view = (Vector(middle) - Vector(eye)).normalized()
    face_on = lambda bar: abs(bar.cross(Vector(to)).normalized().dot(view))
    return 'level' if face_on(along) <= face_on(Vector((0, 0, 1))) else 'upright'


def lit_part(window, low, high, wide, tall, to):
    """The places in the opening the sun really gets through; a thick wall shades the rest. As (along the wall, up)."""
    return [(a, u) for a in grid(wide, 16) for u in grid(tall, 16) if hit(in_wall(window, low, high, a, u), -Vector(to)) is None] or [(sum(wide) / 2, sum(tall) / 2)]


def add_slats(window, low, high, wide, tall, thick, to, middle, eye, shafts=3):
    """Boards outside the window that the camera cannot see. Each hangs a sheet of shadow in the air, and the boards are tilted so that the camera looks along
    those sheets: the light falls apart into shafts from any camera, and the window keeps its own look. Returns (width of a board, width of a gap)."""
    axis, way = window_wall(window, low, high)
    to, view = Vector(to), Vector(middle) - Vector(eye)
    along = view - to * (view[axis] / to[axis])             # where the plane of the sun and the camera's view cuts the wall
    along[axis] = 0
    if along.length < .05:                                  # the camera looks along the sun: no way is better than another
        along[1 - axis] = 1
    along.normalize()
    across = Vector((0, 0, along[1 - axis]))
    across[1 - axis] = -along.z
    spots = [in_wall(window, low, high, a, u, 0) for a, u in lit_part(window, low, high, wide, tall, to)]
    first, last = min(p.dot(across) for p in spots), max(p.dot(across) for p in spots)
    gap = (last - first) / (shafts + .8 * (shafts - 1))
    board, long = .8 * gap, .5 * ((wide[1] - wide[0]) ** 2 + (tall[1] - tall[0]) ** 2) ** .5 + .1
    centre = sum(spots, Vector()) / len(spots)
    centre += across * ((first + last) / 2 - centre.dot(across)) - to * ((thick + .15) / abs(to[axis]))     # back along the sun, to outside the wall
    mat = bpy.data.materials.new('Hidden slat')
    mat.use_nodes = True
    mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0, 0, 0, 1)
    for i in range(shafts - 1):
        at = centre + across * (gap + board) * (i - (shafts - 2) / 2)
        mesh = bpy.data.meshes.new('Hidden slat')
        mesh.from_pydata([at + along * a * long + across * b * board / 2 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [], [(0, 1, 2, 3)])
        mesh.materials.append(mat)
        slat = put(bpy.data.objects.new('Hidden slat', mesh))
        slat.visible_camera = slat.visible_diffuse = slat.visible_glossy = slat.visible_transmission = slat.visible_volume_scatter = False       # only its shadow is left
    return board, gap


def cover_near(window, low, high, thick, to, eye, step=.1):
    """A window outside the picture whose light passes close in front of the camera veils a whole corner. Hangs a hidden board outside each of those.
    Close: nearer than half the way to the window the rays are made for. Returns the middles of the covered windows along the wall."""
    scene, cam, to = bpy.context.scene, bpy.context.scene.camera, Vector(to)
    axis = window_wall(window, low, high)[0]
    other, close = 1 - axis, .5 * (Vector(window) - Vector(eye)).length
    line = lambda a, b: [a + step * (i + .5) for i in range(int((b - a) / step))]

    def depth(place):                       # how far in front of the camera, or None outside the picture
        x, y, far = world_to_camera_view(scene, cam, place)
        return far if far > 0 and 0 < x < 1 and 0 < y < 1 else None
    groups = []                             # the sunny places of one window after the other
    for a in line(low[other], high[other]):
        spots = [(a, u) for u in line(low[2], high[2]) if hit(in_wall(window, low, high, a, u), -to) is None]
        if spots and groups and a - groups[-1][-1][0] <= .4:
            groups[-1] += spots
        elif spots:
            groups.append(spots)
    covered = []
    for spots in groups:
        starts = [in_wall(window, low, high, a, u) for a, u in spots]
        if any(depth(p) is not None for p in starts):
            continue
        veils = 0
        for p in starts:
            end = hit(p, to)
            far = [depth(p.lerp(end[0], i / 12)) for i in range(13)] if end else []
            veils += any(d is not None and d < close for d in far)
        if veils < .25 * len(starts):
            continue
        (a, b), (c, d) = ((min(v) - .15, max(v) + .15) for v in zip(*spots))
        back = to * ((thick + .15) / abs(to[axis]))
        mesh = bpy.data.meshes.new('Hidden board')
        mesh.from_pydata([in_wall(window, low, high, x, z, 0) - back for x, z in ((a, c), (b, c), (b, d), (a, d))], [], [(0, 1, 2, 3)])
        board = put(bpy.data.objects.new('Hidden board', mesh))
        board.visible_camera = board.visible_diffuse = board.visible_glossy = board.visible_transmission = board.visible_volume_scatter = False
        covered.append(round((a + b) / 2, 2))
    return covered


def add_bars(window, low, high, wide, tall, thick, which, count=None, to=None):
    """Flat bars as wide as the gaps between them, inside the thickness of the wall. They are counted in the part the sun gets through and go on over
    the rest of the opening. Without a count: three, or two in a small window, because bars under 9 cm blur together; none (0, 0) where two do not fit."""
    axis, way = window_wall(window, low, high)
    mat = bpy.data.materials.new('Bar')
    mat.use_nodes = True
    mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.03, .03, .03, 1)
    span = tall if which == 'level' else wide
    lit = [spot[which == 'level'] for spot in lit_part(window, low, high, wide, tall, to)] if to else span
    half = (span[1] - span[0]) / 32 if to else 0            # half a step of lit_part's grid
    start, length = min(lit) - half, max(lit) - min(lit) + 2 * half
    fits = min(3, int((length / .09 - 1) / 2))
    if not count and fits < 2:
        return 0, 0                                         # one bar only makes one slab with a stripe in it
    count = count or fits
    size, face = length / (2 * count + 1), in_wall(window, low, high, 0, 0, 0)[axis]
    deep = sorted((face - way * thick * .25, face - way * (thick * .25 + .03)))
    for i in range(-99, 99):
        a, b = max(span[0], start + size * (2 * i + 1)), min(span[1], start + size * (2 * i + 2))
        if b - a < .01:
            continue
        one, two = Vector((0, 0, a if which == 'level' else tall[0])), Vector((0, 0, b if which == 'level' else tall[1]))
        one[axis], two[axis] = deep
        one[1 - axis], two[1 - axis] = wide if which == 'level' else (a, b)
        box('Bar', one, two, mat)
    return count, size


def darken_room(low, high, keep):
    """Multiplies the Base Color of everything the room's own faces are made of: walls, floor and ceiling. Furniture keeps its colour, and so
    does what covers less than a tenth of its wall: skirting, sills, door frames."""
    middle, faces = (Vector(low) + Vector(high)) / 2, {}
    for a in range(0, 360, 15):
        for u in range(-85, 86, 10):
            got = hit(middle, (cos(radians(a)) * cos(radians(u)), sin(radians(a)) * cos(radians(u)), sin(radians(u))))
            for i in range(3):
                if got and abs(got[2][i]) > .9 and min(abs(got[0][i] - low[i]), abs(got[0][i] - high[i])) < .05:
                    seen = faces.setdefault((i, got[0][i] > middle[i]), {})
                    # each look covers as much wall as its distance squared, over how squarely it meets the wall
                    part = (got[0] - middle).length_squared * cos(radians(u)) / max(.05, abs((got[0] - middle).normalized()[i]))
                    for mat in {s.material for s in got[1].original.material_slots if s.material and s.material.node_tree}:
                        seen[mat] = seen.get(mat, 0) + part
    mats = {mat for seen in faces.values() for mat, part in seen.items() if part >= .1 * sum(seen.values())}
    for mat in mats:
        tree = mat.node_tree
        for shader in [n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED']:
            colour = shader.inputs['Base Color']
            if not colour.is_linked:
                colour.default_value = (*(c * keep for c in colour.default_value[:3]), 1)
                continue
            mix = tree.nodes.new('ShaderNodeMix')
            mix.data_type, mix.blend_type, mix.inputs[0].default_value = 'RGBA', 'MULTIPLY', 1
            mix.inputs[7].default_value = (keep, keep, keep, 1)
            tree.links.new(colour.links[0].from_socket, mix.inputs[6])
            tree.links.new(mix.outputs[2], colour)
    return sorted(m.name for m in mats)


def across_the_rays(picture, window, to, land):
    """Brightness, 0 to 255, at 97 places on a line straight across the middle of the shaft."""
    scene, cam = bpy.context.scene, bpy.context.scene.camera
    shot = bpy.data.images.load(picture)
    shot.colorspace_settings.name = 'Non-Color'
    (wide, tall), pixels = shot.size, shot.pixels[:]
    flat = lambda place: Vector((lambda v: (v.x * wide, v.y * tall))(world_to_camera_view(scene, cam, place)))
    a, b = flat(Vector(window)), flat(Vector(land))
    side = (b - a).orthogonal().normalized() * wide * .005
    row = []
    for i in range(-48, 49):
        x, y = (int(v) for v in (a + b) / 2 + side * i)
        if 4 <= x < wide - 4 and 4 <= y < tall - 4:
            got = [pixels[(j * wide + k) * 4:(j * wide + k) * 4 + 3] for j in range(y - 2, y + 3) for k in range(x - 2, x + 3)]
            row.append(round(255 * sum(.2126 * r + .7152 * g + .0722 * b for r, g, b in got) / len(got)))
    return row


def count_shafts(row):
    """How many separate shafts that line crosses, and how bright the air between them is, as a share of the weaker shaft beside it."""
    row = [sorted(row[max(0, i - 2):i + 3])[len(row[max(0, i - 2):i + 3]) // 2] for i in range(len(row))]       # single specks of dust don't count
    tops, gaps, high, low, rising = [], [], 0, 0, True
    for v in row + [0]:
        if rising:
            high = max(high, v)
            if v < .9 * high:
                if high >= .5 * max(row):
                    tops.append(high)
                    gaps.append(v)
                rising, low = False, v
        else:
            low = min(low, v)
            if gaps:
                gaps[-1] = min(gaps[-1], v)
            if v * .9 > low:
                rising, high = True, v
    return len(tops), [round(gap / min(pair), 2) for gap, pair in zip(gaps, zip(tops, tops[1:]))]


def look_out(sun, window, low, high, fix=False, glass='clean', dirt=.6):
    """Finds what spoils the rays: ordinary glass in the window's wall, and lamps other than our sun. With fix it mends both."""
    axis, clear = window_wall(window, low, high)[0], None
    bpy.context.view_layer.update()
    for ob in bpy.data.objects:
        if ob.type == 'LIGHT' and ob is not sun and not ob.hide_render and not ob.name.startswith('Fill'):
            ob.hide_render = fix or ob.hide_render
            print(f'LOOK OUT: {ob.name} also lights the fog' + (', switched off' if fix else ''))
        if ob.type != 'MESH':
            continue
        middle = sum((ob.matrix_world @ Vector(c) for c in ob.bound_box), Vector()) / 8
        if abs(middle[axis] - window[axis]) > .5:
            continue
        for slot in ob.material_slots:
            nodes = slot.material.node_tree.nodes if slot.material and slot.material.node_tree else []
            glass = any(n.type == 'BSDF_GLASS' or n.type == 'BSDF_PRINCIPLED' and n.inputs['Transmission Weight'].default_value > .5 for n in nodes)
            if glass and not any(n.type == 'LIGHT_PATH' for n in nodes):
                print(f'LOOK OUT: {slot.material.name} on {ob.name} is ordinary glass and stops the sun' + (', swapped' if fix else ''))
                if fix:
                    slot.material = clear = clear or window_glass(glass, dirt=dirt)


def add_fill(low, high, eye, at, watts=None):
    """A large, weak, pale blue lamp above the camera, so the shadow side can be read. It lights the room and not the air."""
    lamp = put(bpy.data.objects.new('Fill', bpy.data.lights.new('Fill', 'AREA')))
    lamp.data.size, lamp.data.color = min(2.5, .5 * min(high[0] - low[0], high[1] - low[1])), (.75, .85, 1)
    lamp.data.energy = FILL_RULE * (high[0] - low[0]) * (high[1] - low[1]) if watts is None else watts
    keep = lamp.data.size / 2 + .05                         # the whole lamp stays inside the room, or the walls swallow its light
    lamp.location = [min(high[i] - keep, max(low[i] + keep, v)) for i, v in enumerate((eye[0], eye[1], low[2] + .7 * (high[2] - low[2])))]
    lamp.rotation_euler = (Vector(at) - lamp.location).to_track_quat('-Z', 'Y').to_euler()
    lamp.visible_volume_scatter = False
    return lamp


def box(name, low, high, mat=None):
    x, y, z = zip(low, high)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(a, b, c) for c in z for b in y for a in x], [], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (1, 3, 7, 5), (3, 2, 6, 7), (2, 0, 4, 6)])
    if mat:
        mesh.materials.append(mat)
    return put(bpy.data.objects.new(name, mesh))


def add_fog(low, high, density=None, anisotropy=0.4, uneven=0.0, past=0.3):
    """One box over the whole room, and past its walls, so it takes in the windows. uneven (0 to 1) makes the air patchy."""
    if density is None:
        density = fog_density(max(high[0] - low[0], high[1] - low[1]))
    fog = box('Fog', [v - past for v in low], [v + past for v in high])
    fog.display_type = 'BOUNDS'
    mat, tree, out = nodes_of('Fog')
    air = tree.nodes.new('ShaderNodeVolumeScatter')
    air.inputs['Density'].default_value, air.inputs['Anisotropy'].default_value = density, anisotropy
    tree.links.new(air.outputs['Volume'], out.inputs['Volume'])      # Volume, never Surface
    if uneven:
        place, noise, level = (tree.nodes.new(f'ShaderNode{k}') for k in ('TexCoord', 'TexNoise', 'MapRange'))
        noise.inputs['Scale'].default_value, noise.inputs['Detail'].default_value = .5, 2
        tree.links.new(place.outputs['Object'], noise.inputs['Vector'])
        for name, value in (('From Min', .3), ('From Max', .7), ('To Min', density * (1 - uneven)), ('To Max', density * (1 + uneven))):
            level.inputs[name].default_value = value
        tree.links.new(noise.outputs[0], level.inputs['Value'])
        tree.links.new(level.outputs[0], air.inputs['Density'])
    fog.data.materials.append(mat)
    return fog


def window_glass(kind, colour=(.9, .35, .12), dirt=.6):
    """Glass that lets the sun in. The camera sees glass; everything else goes through it as if it were only a colour.
    clean, dirty, coloured, frosted. 'plain' is the ordinary glass that blocks the sun, to see the mistake."""
    mat, tree, out = nodes_of(f'Glass, {kind}')
    new, join = tree.nodes.new, tree.links.new
    seen = new('ShaderNodeBsdfGlass')
    seen.inputs['Roughness'].default_value = .35 if kind == 'frosted' else 0
    if kind == 'plain':
        join(seen.outputs[0], out.inputs['Surface'])
        return mat
    light, path, mix = new('ShaderNodeBsdfTransparent'), new('ShaderNodeLightPath'), new('ShaderNodeMixShader')
    if kind == 'coloured':
        seen.inputs['Color'].default_value = (*colour, 1)
        light.inputs['Color'].default_value = (*(c ** 1.6 for c in colour), 1)       # deeper than the glass looks, or the rays turn white
    if kind == 'dirty':
        place, noise, level = new('ShaderNodeTexCoord'), new('ShaderNodeTexNoise'), new('ShaderNodeMapRange')
        noise.inputs['Scale'].default_value, noise.inputs['Detail'].default_value = 4, 6
        level.inputs['From Min'].default_value, level.inputs['From Max'].default_value = .35, .65
        level.inputs['To Min'].default_value, level.inputs['To Max'].default_value = 1, 1 - dirt
        join(place.outputs['Object'], noise.inputs['Vector'])
        join(noise.outputs[0], level.inputs['Value'])
        join(level.outputs[0], light.inputs['Color'])
        join(level.outputs[0], seen.inputs['Color'])
    join(path.outputs['Is Camera Ray'], mix.inputs[0])      # not Is Shadow Ray: that leaves a false glow on the floor under the window
    join(light.outputs[0], mix.inputs[1])
    join(seen.outputs[0], mix.inputs[2])
    join(mix.outputs[0], out.inputs['Surface'])
    return mat


def render_settings(samples=512, threshold=None):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples, scene.cycles.use_denoising = samples, True
    if threshold:
        scene.cycles.use_adaptive_sampling, scene.cycles.adaptive_threshold = True, threshold
    scene.cycles.volume_biased = True                      # Volumes > Biased: the fog stays clean


def dim_sky(strength=0.5, colour=(.35, .5, .8)):
    scene = bpy.context.scene
    scene.world = scene.world or bpy.data.worlds.new('World')
    scene.world.use_nodes = True
    tree = scene.world.node_tree
    sky = next((n for n in tree.nodes if n.type == 'BACKGROUND'), None)
    if sky is None:
        sky, out = tree.nodes.new('ShaderNodeBackground'), tree.nodes.new('ShaderNodeOutputWorld')
        tree.links.new(sky.outputs[0], out.inputs['Surface'])
    sky.inputs['Color'].default_value, sky.inputs['Strength'].default_value = (*colour, 1), strength


def test_room(length=10.0, width=5.0, height=3.0, size=(1.2, 1.7), panes=(2, 3), every=3.3, both_sides=False, glass=None, dark=1.0, bar=0.06):
    """A bare room along y, with windows in its right wall. dark below 1 makes the walls and floor darker. Returns the middle of the window the camera sees best, and the two corners."""
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)

    def paint(name, colour, rough):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        shader = mat.node_tree.nodes['Principled BSDF']
        shader.inputs['Base Color'].default_value, shader.inputs['Roughness'].default_value = (*(c * dark for c in colour), 1), rough
        return mat
    wall, floor, frame = paint('Wall', (.32, .29, .26), .9), paint('Floor', (.2, .14, .1), .5), paint('Frame', (.08, .06, .05), .6)
    half, t, (wide, tall) = width / 2, .25, size
    sill = (height - tall) * .55
    count = max(1, round(length / every))
    middles = [length * (i + .5) / count for i in range(count)]
    box('Floor', (-half - t, -t, -t), (half + t, length + t, 0), floor)
    box('Ceiling', (-half - t, -t, height), (half + t, length + t, height + t), wall)
    box('Wall behind', (-half - t, -t, 0), (half + t, 0, height), wall)
    box('Wall ahead', (-half - t, length, 0), (half + t, length + t, height), wall)
    for side in (1, -1):
        a, b = sorted((side * half, side * (half + t)))
        if side < 0 and not both_sides:
            box('Left wall', (a, 0, 0), (b, length, height), wall)
            continue
        box('Below', (a, 0, 0), (b, length, sill), wall)
        box('Above', (a, 0, sill + tall), (b, length, height), wall)
        edges = [0] + [m + s * wide / 2 for m in middles for s in (-1, 1)] + [length]
        for y0, y1 in zip(edges[::2], edges[1::2]):
            box('Between', (a, y0, sill), (b, y1, sill + tall), wall)
        x = side * (half + t / 2)
        for m in middles:
            for i in range(1, panes[0]):
                y = m - wide / 2 + wide * i / panes[0]
                box('Bar', (x - .03, y - bar / 2, sill), (x + .03, y + bar / 2, sill + tall), frame)
            for i in range(1, panes[1]):
                z = sill + tall * i / panes[1]
                box('Bar', (x - .03, m - wide / 2, z - bar / 2), (x + .03, m + wide / 2, z + bar / 2), frame)
            if glass:
                box('Pane', (x - .003, m - wide / 2, sill), (x + .003, m + wide / 2, sill + tall), glass)
    middle = middles[min(1, count - 1)]
    return Vector((half, middle, sill + tall / 2)), (-half, 0, 0), (half, length, height)


def camera(spot, at, lens=24):
    cam = put(bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera')))
    cam.data.lens, cam.location = lens, spot
    cam.rotation_euler = (Vector(at) - Vector(spot)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = cam
    return cam


def main(words):
    given = dict(w.split('=', 1) for w in words if '=' in w)
    out = next(w for w in words if '=' not in w)
    spot = lambda name: tuple(float(v) for v in given[name].split(','))
    number = lambda name, other: float(given.get(name, other))
    if 'window' in given:
        window, low, high = (spot(k) for k in ('window', 'low', 'high'))
    else:
        window, low, high = test_room()
        camera((-1.6, .4, 1.5), (1.2, high[1] * .6, 1.3))
        dim_sky()
    bpy.context.view_layer.update()
    cam, middle = bpy.context.scene.camera, [(a + b) / 2 for a, b in zip(low, high)]
    eye = tuple(cam.matrix_world.translation) if cam else None
    wide, tall, thick = opening(window, low, high)
    row = openings(window, low, high, wide, tall)
    print(f'WINDOW {wide[1] - wide[0]:.2f} m wide, {tall[1] - tall[0]:.2f} m tall, in a wall {thick:.2f} m thick' + (f': {row} windows side by side, taken together' if row > 1 else ''))
    if 'turn' in given or 'height' in given:
        to = direction(window, low, high, number('height', 35), number('turn', 0))
    elif 'floor' in given or not eye:
        to = (Vector(spot('floor') if 'floor' in given else aim(window, low, high)) - Vector(window)).normalized()
    else:
        across, wish = None, given.get('slats', 'auto')
        if row > 1 and wish != 'no' and given.get('bars', 'no') == 'no':
            across = straight_across(window, low, high, wide, tall, thick, eye, [int(wish)] if wish.isdigit() else sorted({min(row, 4), 3, 2}, reverse=True))
        if across:
            to, through, seen, count = across
            given['slats'] = str(count)
        else:
            to, through, seen = best_way(window, low, high, wide, tall, row > 1)
        axis, way = window_wall(window, low, high)
        print(f'SUN height={degrees(to.angle(Vector((0, 0, 1)))) - 90:.0f} turn={degrees(atan2(to[1 - axis], way * to[axis])):.0f}, through {through:.0%} of that window, {seen:.0%} of its patch in view')
        if seen < .3:
            print('LOOK OUT: this camera hardly sees where the sun lands; turn it, or choose floor= yourself')
    end = hit(in_wall(window, low, high, sum(wide) / 2, sum(tall) / 2), to)
    land = end[0] if end else Vector(window) + to * 3
    print('SUN lands at', [round(v, 2) for v in land], 'on', end[1].name if end else 'nothing')
    if eye:
        which = bars_that_show(window, low, high, to, (Vector(window) + land) / 2, eye)
        print(f'BARS that run {which} split the light into separate rays here; the other way they hardly show in the air')
        slats = given.get('slats', 'no')
        if given.get('bars', 'no') != 'no':
            count, size = add_bars(window, low, high, wide, tall, thick, given['bars'] if given['bars'] in ('level', 'upright') else which, int(given['bars']) if given['bars'].isdigit() else None, to)
            if count:
                print(f'BARS added: {count} where the sun gets through, {size * 100:.0f} cm wide' + ('. Under 9 cm they blur together: use fewer, or slats=auto' if size < .09 else ''))
            else:
                print('BARS not added: two of 9 cm do not fit where the sun gets through, so hidden boards do it (slats=auto)')
                slats = 'auto' if slats == 'no' else slats
        if slats != 'no':
            board, gap = add_slats(window, low, high, wide, tall, thick, to, (Vector(window) + land) / 2, eye, int(slats) if slats.isdigit() else 3)
            print(f'SLATS {board * 100:.0f} cm wide with gaps of {gap * 100:.0f} cm, outside the window and hidden from the camera')
        bpy.context.view_layer.update()
        for along in cover_near(window, low, high, thick, to, eye) if given.get('near') != 'keep' else []:
            print(f'LOOK OUT: the window at {"yx"[window_wall(window, low, high)[0]]} {along}, outside the picture, sends its light close past the camera and veils a corner, covered with a hidden board')
        bpy.context.view_layer.update()
    if eye:
        shafts, gaps = shafts_ahead(window, low, high, to, land)
        print(f'EXPECT {shafts} separate shaft{"s" if shafts != 1 else ""} across the middle of the light' + ('' if shafts > 1 else ': one slab. Another turn=, or slats=auto, divides it'))
    ground = (high[0] - low[0]) * (high[1] - low[1])
    area = sunlit(window, low, high, to)
    strength = number('strength', 0) or sun_strength(area, ground) * (1.5 if given.get('glass') == 'dirty' else 1)
    print(f'SUN strength {strength:.0f}: it comes through {area:.2f} square metres, the floor is {ground:.0f}')
    sun = add_sun(window, Vector(window) + to, strength, number('angle', .5), spot('colour') if 'colour' in given else (1, 1, 1))
    look_out(sun, window, low, high, given.get('fix') != 'no', given.get('glass', 'clean'), number('dirt', .6))
    if 'walls' in given:
        print('DARKER', darken_room(low, high, number('walls', 1)))
    if 'sky' in given:
        dim_sky(number('sky', .5))
    if 'fill' in given:
        add_fill(low, high, eye or middle, middle, None if given['fill'] == 'auto' else number('fill', 0))
    if given.get('fog') != 'no':
        add_fog(low, high, number('density', 0) or None, number('anisotropy', .4), number('uneven', 0), max(.3, thick + .1))
    render_settings(int(number('samples', 512)), number('threshold', 0))
    if 'size' in given:
        render = bpy.context.scene.render
        (render.resolution_x, render.resolution_y), render.resolution_percentage = (int(v) for v in given['size'].split('x')), 100
    bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath(out))
    if 'picture' in given:
        bpy.context.scene.render.filepath = given['picture']
        bpy.ops.render.render(write_still=True)
        if cam:
            row = across_the_rays(given['picture'], window, to, land)
            shafts, gaps = count_shafts(row)
            print('ACROSS THE RAYS', *row[::3])
            print('SHAFTS', shafts, 'and the air between them is at', ', '.join(f'{g:.0%}' for g in gaps) or 'nothing: one slab', 'of the shaft beside it (aim for 75% or less)' if gaps else '')


if __name__ == '__main__':
    main(sys.argv[sys.argv.index('--') + 1:])
