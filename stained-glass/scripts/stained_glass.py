"""Glass that colours the light passing through it, for Blender 5.2 with Cycles.

In your own scene. It writes a new file and leaves yours alone:

    blender -b your_scene.blend -P stained_glass.py -- out.blend picture=out.png

Coloured glass that is already there (a pane, a bottle, a picture on a sheet) keeps its look and starts to colour the light. If there is none, the
windows get coloured panes. Then it finds the sun or the lamp that shines through, or adds one, and sets it so that the colours do not burn out.

    glass      names of the objects to use, with commas; * stands for any letters. new: hang new panes, whatever is there
    image      a picture file to use as the window              window     x,y,z: only the window nearest to this point
    kind       of new panes: medallions when left out, diamonds (both leaded, as in a church) or panes (large and plain)
    main       the main colour of each window, the biggest in the picture first: blue,gold when left out; also ruby, green, violet or r/g/b.
               Bands in one window: blue+gold+ruby
               together with glass=: colours the clear glass that is there. Separate panes get a colour each, one large sheet gets drawn panes
    clear      0.4: this share of the panes stays clear glass     pane, lead   size of a pane and width of the lines, in metres
    deep       2: how much deeper the light's colour is than the glass looks
    glow       1: how bright a new pane looks from inside. sky: look through it at your own sky
    floor      auto: the light value of the coloured patch, 1 or as much less as it takes to keep the colours from washing out. A number sets it
               (0.5 dim, 3 pale). strength= sets the sun or lamp yourself instead
    fog        auto, or a density: adds air that shows the rays. Left out: none is added; fog you already have is used
    more       1: over 1 the light behind the glass is brighter than the lamp. Only for glass that is there already
    air        auto: how bright the rays get, measured in a small picture. The number that is printed is where to start from: half of it is half as bright
    fill       auto, or watts: a weak pale blue lamp by the camera that lifts the dark parts. auto measures how much they need
    angle      of the sun, 0.5 degrees                             to         x,y,z: where the light should land
    better     all, or some of walls,cold,dust,halo,grade,wet: the cinematic layer. all is everything but wet, which puts puddles on the floor
    walls      0.5: what is left of the brightness of walls, floor and ceiling                      dust       auto, or the number of flakes
    keep       names of your lamps and objects that must stay as they are, with commas; * stands for any letters
    fix        no: leaves your glass, sun and lamps as they are and only names what is wrong
    bands      level or upright: how the colours of blue+gold+ruby are stacked. Left out: the way whose rays this camera sees apart
    rays       one: one sun for the floor and the air      airstrength   strength of the sun for the air, in place of air=
    switch     camera for flat glass, shadow for thick. Left out: found from the shape
    picture    a file to render to                                samples    512 when left out
    size       100: percent of the finished width to render picture= at. Lines and dust stay as wide as in the finished picture

A scene that was changed afterwards: this runs only the checks, on the scene as it is, and saves no scene. A picture that is there already is measured,
otherwise it is rendered first (samples= and size= work here too):

    blender -b changed.blend -P stained_glass.py -- check=final.png

With nothing in the file but Blender's own cube it builds a plain hall first, so it runs on an empty file.
LOOK OUT names what spoils the colours. It can also be imported: every step is a function. Metres and degrees throughout.
"""
import colorsys
import fnmatch
import os
import sys
import time
from math import asin, atan2, cos, degrees, log2, pi, radians, sin, sqrt, tan

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Vector
from mathutils.bvhtree import BVHTree

UP = Vector((0, 0, 1))
RUBY, BLUE, SKY, GOLD, GREEN, PALE, VIOLET, AMBER = (.80, .02, .03), (.02, .10, .72), (.10, .42, .90), (1., .56, .06), (.03, .45, .16), (1., .80, .45), (.36, .06, .55), (1., .43, .03)
# what each colour is used for:  petals  field   field 2  rings  border  thin lines, few
FAMILIES = {'blue': (GOLD, BLUE, SKY, RUBY, VIOLET, PALE, VIOLET), 'gold': (RUBY, AMBER, GOLD, BLUE, GREEN, PALE, RUBY),
            'ruby': (GOLD, RUBY, (.90, .10, .03), BLUE, VIOLET, PALE, AMBER), 'green': (GOLD, GREEN, (.05, .55, .40), RUBY, BLUE, PALE, GOLD),
            'violet': (GOLD, VIOLET, (.50, .12, .75), GREEN, BLUE, PALE, RUBY)}
# medallions are mostly petals and rings: here those have the main colour as well, or every window looks alike
MEDALLIONS = {'blue': ((.03, .28, 1.), BLUE, (.02, .14, .80), RUBY, BLUE, GOLD, RUBY), 'gold': (GOLD, AMBER, (1., .66, .12), RUBY, AMBER, PALE, BLUE),
              'ruby': ((.95, .10, .04), RUBY, (.70, .02, .08), (.10, .20, .75), RUBY, GOLD, AMBER), 'green': ((.12, .70, .25), GREEN, (.05, .55, .40), (.02, .28, .30), GREEN, GOLD, RUBY),
              'violet': ((.55, .16, .85), VIOLET, (.50, .12, .75), (.85, .10, .35), VIOLET, PALE, GOLD)}
KIND, ORDER = 'medallions', ('blue', 'gold')                 # the look of the finished picture
FLOOR, GLOW, DEEP, WALLS = 1.0, 1.0, 2.0, .5                 # WALLS: what better=walls leaves of their brightness
PATCH = 110                                                 # of 255, before the fill lamp adds its 10: a brighter patch turns pale, so floor=auto goes lower
# measured in small pictures of the scene itself, so they fit a small room and a hall. Light values:
RAYS, VEIL = .14, .25                                       # the lit air; at most this share of the patch's own light in front of it
DARK = .012, .08, .045                                      # the darkest quarter of the room: .08 x the root of what it had before, so a dark place stays dark. Never under .012 or over .045
HAZE, PER_FLAKE = .2, 450                                   # fog on the way to the far wall (density x metres); one flake for so many pixels of lit air


# ---- what is in the room -------------------------------------------------------------------------------------------------------------

def put(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def named(ob, names):
    return any(fnmatch.fnmatch(ob.name, n) for n in names or ())


def is_glass(mat):
    for n in mat.node_tree.nodes if mat and mat.node_tree else ():
        if n.type in ('BSDF_GLASS', 'BSDF_TRANSPARENT', 'BSDF_REFRACTION') or n.type == 'BSDF_PRINCIPLED' and (
                n.inputs['Transmission Weight'].default_value > .5 or not n.inputs['Alpha'].is_linked and n.inputs['Alpha'].default_value < .5):
            return True
    return False


def is_fog(ob):
    return any(m and m.node_tree and any(n.type == 'OUTPUT_MATERIAL' and n.inputs['Volume'].is_linked and not n.inputs['Surface'].is_linked for n in m.node_tree.nodes)
               for m in (s.material for s in ob.material_slots))


class Room:
    """Casts rays through the scene. Glass, fog and things that are not rendered do not stop them. Everything goes into one search tree first:
    Blender's own ray cast asks every object in turn, which is very slow in a full scene. The answers are the same."""

    def __init__(self):
        self.look_again()

    def look_again(self):
        bpy.context.view_layer.update()
        graph, points, faces, whose, self.parts, n = bpy.context.evaluated_depsgraph_get(), [], [], [], [], 0
        for one in graph.object_instances:
            ob, turn = one.object, one.matrix_world.copy()
            if not one.show_self or ob.type not in ('MESH', 'CURVE', 'SURFACE', 'FONT') or ob.original.hide_render or ob.display_type == 'BOUNDS' or is_fog(ob):
                continue
            mats = [m.material for m in ob.material_slots] or [None]
            clear = [is_glass(m) for m in mats]
            mesh = ob.data if ob.type == 'MESH' else ob.to_mesh()
            many = len(mesh.loop_triangles) if mesh else 0
            if not many:
                continue
            co, tri, slot = np.empty(len(mesh.vertices) * 3, np.float32), np.empty(many * 3, np.int32), np.empty(many, np.int32)
            mesh.vertices.foreach_get('co', co)
            mesh.loop_triangles.foreach_get('vertices', tri)
            mesh.loop_triangles.foreach_get('material_index', slot)
            m = np.array(turn, np.float32)
            points.append(co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3])
            faces.append(tri.reshape(-1, 3) + n)
            whose.append(np.minimum(slot, len(mats) - 1) + len(self.parts))
            self.parts += [(ob.original, g, k and k.original) for g, k in zip(clear, mats)]
            n += len(mesh.vertices)
        self.whose = np.concatenate(whose) if whose else np.zeros(0, int)
        self.tree = BVHTree.FromPolygons(np.concatenate(points).tolist(), np.concatenate(faces).tolist(), all_triangles=True) if points else None

    def hit(self, start, way, far=200.0, glass=None):
        """The first solid thing: (place, the way its surface faces, object, material), or None. Glass on the way is added to the list `glass`."""
        start, way = Vector(start), Vector(way).normalized()
        for _ in range(60 if self.tree else 0):
            place, facing, face, gone = self.tree.ray_cast(start, way, far)
            if place is None:
                return None
            ob, clear, mat = self.parts[self.whose[face]]
            if not clear:
                return place, facing, ob, mat
            if glass is not None:
                glass.append((ob, place))
            far -= gone + .001
            start = place + way * .001
            if far <= 0:
                return None


def sphere(n):
    """n directions, evenly over a ball."""
    turn = pi * (3 - sqrt(5))
    return [Vector((cos(turn * i) * sqrt(1 - z * z), sin(turn * i) * sqrt(1 - z * z), z)) for i, z in ((i, 1 - 2 * (i + .5) / n) for i in range(n))]


def find_walls(room, eye):
    """Upright flat faces round the camera: [(way into the room, how far along it, the places that were hit)], and two corners of the room."""
    spots, walls = [], {}
    eyes = [Vector(eye)]
    long_ = max(((room.hit(eye, (cos(a), sin(a), 0)) or (Vector(eye),))[0] for a in (radians(k * 10) for k in range(36))), key=lambda p: (p - eyes[0]).length)
    eyes += [eyes[0].lerp(long_, .4), eyes[0].lerp(long_, .75)]
    for e in eyes:
        for d in sphere(5000):
            got = room.hit(e, d)
            if not got:
                continue
            place, facing = got[:2]
            facing = -facing if facing.dot(d) > 0 else facing
            spots.append(place)
            if abs(facing.z) < .1:
                a = round(degrees(atan2(facing.y, facing.x)) / 3) * 3 % 360
                n = Vector((cos(radians(a)), sin(radians(a)), 0))
                walls.setdefault((a, round(place.dot(n) / .06)), []).append(place)
    joined = []
    for (a, k), got in sorted(walls.items(), key=lambda w: -len(w[1])):
        n = Vector((cos(radians(a)), sin(radians(a)), 0))
        for w in joined:
            if w[0].dot(n) > .998 and abs(w[1] - np.median([p.dot(n) for p in got])) < .1:
                w[2].extend(got)
                break
        else:
            joined.append((n, float(np.median([p.dot(n) for p in got])), list(got)))
    ends = np.percentile(np.array([tuple(p) for p in spots]), (1, 99), axis=0)
    return joined, Vector(ends[0]), Vector(ends[1])


def patches(free, join):
    """Groups of free cells, also across gaps of `join` cells."""
    left, out = set(map(tuple, np.argwhere(free))), []
    while left:
        todo, got = [left.pop()], []
        while todo:
            i, j = todo.pop()
            got.append((i, j))
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                for k in range(1, join + 2):
                    q = (i + di * k, j + dj * k)
                    if q in left:
                        left.remove(q)
                        todo.append(q)
        out.append(got)
    return out


def shape_at(room, centre, side, reach):
    """The outline of the hole round this point, in the plane of the glass: 720 rays in a ring. None if it is open to one side."""
    out = []
    for i in range(720):
        a = 2 * pi * i / 720
        got = room.hit(centre, side * cos(a) + UP * sin(a), reach)
        if not got:
            return None
        far = (got[0] - centre).length
        out.append((far * cos(a), far * sin(a)))
    return out


def silhouette(open_at, reach, step=.03):
    """The same for a wall with no thickness: walk outwards until the way out is shut for more than 10 cm, then close in on the edge."""
    out = []
    for i in range(180):
        c, s, last, far = cos(2 * pi * i / 180), sin(2 * pi * i / 180), 0.0, 0.0
        while far < reach and far - last < .1:
            far += step
            if open_at(far * c, far * s):
                last = far
        a, b = last, last + step
        for _ in range(6):
            m = (a + b) / 2
            a, b = (m, b) if open_at(m * c, m * s) else (a, m)
        out.append((a * c, a * s))
    return out


def area_of(line):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(line, line[1:] + line[:1]))) / 2


def straighten(line, off=.004):
    """Leaves out points that lie on a straight line between their neighbours."""
    pts = [Vector(p) for p in line]

    def cut(a, b):
        way = pts[b] - pts[a]
        far = [abs(way.cross(p - pts[a])) / way.length if way.length > 1e-6 else (p - pts[a]).length for p in pts[a + 1:b]]
        if not far or max(far) < off:
            return [a]
        k = a + 1 + far.index(max(far))
        return cut(a, k) + cut(k, b)
    first = max(range(len(pts)), key=lambda i: pts[i].length)
    pts = pts[first:] + pts[:first] + [pts[first]]
    half = max(range(len(pts)), key=lambda i: (pts[i] - pts[0]).length)
    return [tuple(pts[i]) for i in cut(0, half) + cut(half, len(pts) - 1)]


def find_windows(room, eye, doors=False):
    """Every opening in the walls that leads outside. Each is a dict: at (middle, on the plane of the glass), into (the room), side (to the right,
    seen from inside), line (the outline round the middle), thick (of the wall), old (glass that is in it now)."""
    walls, low, high = find_walls(room, eye)
    if not room.hit(eye, UP):
        print('LOOK OUT: there is no roof over the camera, so sunlight and sky come in from above and the colours will be weak')
    out = []
    for into, far, places in walls:
        if len(places) < 60:
            continue
        side = (-into).cross(UP)
        a0, a1 = (f(p.dot(side) for p in places) for f in (min, max))
        if a1 - a0 < .4:
            continue
        step = max(.04, sqrt((a1 - a0) * (high.z - low.z) / 30000))
        spot = lambda a, u, deep=-.02: into * (far - deep) + side * a + UP * u
        along, ups = [a0 + step * (i + .5) for i in range(int((a1 - a0) / step))], [low.z + step * (i + .5) for i in range(int((high.z - low.z) / step))]
        outside = lambda a, u: room.hit(spot(a, u), -into, 2.0) is None and room.hit(spot(a, u, 2.0), UP) is None
        free = np.array([[outside(a, u) for u in ups] for a in along])
        todo, taken = [(p, True) for p in patches(free, int(.10 / step))], np.zeros_like(free)
        while todo:
            cells, whole = todo.pop(0)
            i, j = zip(*cells)
            box = (along[min(i)] - step / 2, along[max(i)] + step / 2, ups[min(j)] - step / 2, ups[max(j)] + step / 2)
            if len(cells) * step * step < .04 or min(box[1] - box[0], box[3] - box[2]) < .12:
                continue
            if box[2] < low.z + .25 and not doors:
                print(f'DOOR left alone: an opening {box[1] - box[0]:.1f} m wide that reaches the floor')
                continue
            ma, mu = (box[0] + box[1]) / 2, (box[2] + box[3]) / 2
            ca, cu = min(((along[x], ups[y]) for x, y in cells), key=lambda c: (c[0] - ma) ** 2 + (c[1] - mu) ** 2)
            thick = [f for f in ((far - got[0].dot(into)) for got in (room.hit(spot(a, u, 3), into, 3.1) for a, u in ((box[0] - .12, mu), (box[1] + .12, mu), (ma, box[2] - .12))) if got) if -.01 < f < 2]
            thick, old = max(0.0, min(thick)) if thick else 0.0, []
            for a, u in [(ca, cu)] + [(along[x], ups[y]) for x, y in cells[::max(1, len(cells) // 12)]]:
                room.hit(spot(a, u), -into, max(thick, .1) + .3, old)
            best, was = None, float(np.median([far - p.dot(into) for _, p in old])) - .006 if old else None
            for deep in ([was] if was is not None else []) + [thick * (k + .5) / 8 for k in (5, 4, 3, 6, 2, 1, 7, 0)] if thick > .03 else []:
                line = shape_at(room, spot(ca, cu, deep), side, 12)
                if line is None or not all(box[0] - .12 < ca + x < box[1] + .12 and box[2] - .12 < cu + y < box[3] + .12 for x, y in line):
                    continue
                if best is None or area_of(line) > best[0] * 1.03:
                    best = area_of(line), line, deep
            if best and best[0] < .6 * len(cells) * step * step and whole:   # bars as deep as the wall: every gap gets its own glass
                one = np.zeros_like(free)
                one[i, j] = True
                todo += [(p, False) for p in patches(one, 0)]
                continue
            if best is None:                               # a wall like paper: the glass stands just outside it
                best = 0, silhouette(lambda x, y: room.hit(spot(ca + x, cu + y), -into, 2.0) is None, 12), thick + .01
                if max(sqrt(x * x + y * y) for x, y in best[1]) > 11.9:   # it never ends: open air beside or above the wall
                    print(f'OPEN AIR left alone: no wall all round it within 12 m, near ({", ".join(f"{v:.1f}" for v in spot(ca, cu))})')
                    continue
            line = straighten(best[1])
            xs, ys = zip(*line)
            if area_of(line) < .2 * (max(xs) - min(xs)) * (max(ys) - min(ys)):
                print(f'CRACK left alone: {area_of(line):.2f} square metres, near ({", ".join(f"{v:.1f}" for v in spot(ca, cu))})')
                continue
            mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
            edge = to_edge(np.array([[along[x] - ca for x in i]]), np.array([[ups[y] - cu for y in j]]), line)[0][0]
            mine, rest = [c for c, e in zip(cells, edge) if e > -step], [c for c, e in zip(cells, edge) if e <= -step]
            if sum(taken[c] for c in mine) > .15 * len(mine):   # round a corner of an opening that has its glass already
                continue
            for c in mine:
                taken[c] = True
            if rest:                                       # bars thinner than a cell: the other gaps get their own glass
                one = np.zeros_like(free)
                one[tuple(zip(*rest))] = True
                todo += [(p, False) for p in patches(one, 0)]
            out.append(dict(at=spot(ca + mx, cu + my, best[2]), into=into, side=side, line=[(x - mx, y - my) for x, y in line], thick=thick, deep=best[2],
                            old=sorted({o.name for o, _ in old}), wide=max(xs) - min(xs), tall=max(ys) - min(ys)))
    return out, low, high


# ---- the picture of the glass --------------------------------------------------------------------------------------------------------

def key(*parts):
    """One whole number for each different combination: that is one pane."""
    k = np.zeros(np.broadcast(*parts).shape, np.int64)
    for p in parts:
        k = k * 1024 + (np.asarray(p).astype(np.int64) + 400)
    return k


def rosette(x, y, r, first, turn=0.0):
    """A round medallion: a ring of blocks, petals, a flower in the middle. Gives (inside, pane, what the colour is used for)."""
    d, a = np.hypot(x, y) / r, (np.arctan2(y, x) / (2 * np.pi) + turn) % 1
    pane, col = np.zeros(d.shape, np.int64), np.zeros(d.shape, np.int8)

    def lay(where, p, c):
        pane[where], col[where] = np.broadcast_to(p, d.shape)[where], np.broadcast_to(c, d.shape)[where]
    blocks = 24 if r > .22 else 16
    seg = np.floor(a * blocks).astype(int)
    lay(d <= 1, key(first, 1, seg), np.where(seg % 2, 0, 3))
    if r > .22:
        lay(d <= .84, key(first, 2, np.floor(a * 48).astype(int)), 5)
    seg = np.floor(a * 8).astype(int)
    mid = np.abs(a * 8 - seg - .5) * 2                      # 0 in the middle of a petal, 1 between two
    lay(d <= .78, key(first, 3, seg), 1)
    petal = (d < .76 - .34 * mid ** 1.7) & (d > .25)
    lay(petal, key(first, 4, seg), np.where(seg % 2, 3, 0))
    if r > .22:
        lay(petal & (d < .56 - .30 * mid ** 1.5), key(first, 5, seg), np.where(seg % 2, 0, 5))
        lay(d <= .30, key(first, 6, np.floor(a * 8 + .5).astype(int) % 8), 2)
    lay(d <= (.15 if r > .22 else .27), key(first, 7), 3)
    return d <= 1, pane, col


def to_edge(x, y, line):
    """For every point: metres in from the outline (minus outside), and how far along the outline its nearest place is."""
    if len(x) > 32:                                         # in strips: the same numbers, many times faster than whole pictures at once
        return tuple(np.concatenate(v) for v in zip(*(to_edge(x[k:k + 32], y[k:k + 32], line) for k in range(0, len(x), 32))))
    far, along, inside, gone = np.full(x.shape, 1e9, np.float32), np.zeros(x.shape, np.float32), np.zeros(x.shape, bool), 0.0
    for (ax, ay), (bx, by) in zip(line, line[1:] + line[:1]):
        dx, dy = bx - ax, by - ay
        long_ = max(1e-9, sqrt(dx * dx + dy * dy))
        t = np.clip(((x - ax) * dx + (y - ay) * dy) / long_ ** 2, 0, 1)
        d = np.hypot(x - ax - t * dx, y - ay - t * dy)
        near = d < far
        far[near], along[near] = d[near], (gone + t * long_)[near]
        if ay != by:
            inside ^= ((ay > y) != (by > y)) & (x < dx * (y - ay) / dy + ax)
        gone += long_
    return np.where(inside, far, -far), along


def near(edge, reach):
    """Pixels to the nearest edge, right up to `reach`."""
    h, w = edge.shape
    at = np.arange(w, dtype=np.float32)[None]
    left = np.maximum.accumulate(np.where(edge, at, -1e6), axis=1)
    right = np.minimum.accumulate(np.where(edge, at, 1e6)[:, ::-1], axis=1)[:, ::-1]
    row = np.minimum(np.minimum(at - left, right - at), reach).astype(np.float32) ** 2
    out = row.copy()
    for k in range(1, reach + 1):
        out[k:] = np.minimum(out[k:], row[:-k] + k * k)
        out[:-k] = np.minimum(out[:-k], row[k:] + k * k)
    return np.minimum(np.sqrt(out), reach)


def cloud(rng, shape, cell):
    """Soft random patches, -1 to 1, `cell` pixels large (down, across)."""
    grid, got = rng.uniform(-1, 1, [int(s / c) + 3 for s, c in zip(shape, cell)]).astype(np.float32), None
    for axis, (s, c) in enumerate(zip(shape, cell)):
        t = np.arange(s, dtype=np.float32) / c
        i, f = t.astype(int), t % 1
        f = f * f * (3 - 2 * f)
        got = grid if got is None else got
        a, b = np.take(got, i, axis), np.take(got, i + 1, axis)
        f = f[:, None] if axis == 0 else f[None]
        got = a * (1 - f) + b * f
    return got


def draw(line, main='blue', kind='panes', pane=.088, lead=.008, seed=7, bands='level', clear=0.0, image=None):
    """Draws the window. Gives the colour, the lead (0 to 1), the height for the bump, and (left, right, bottom, top) in metres."""
    rng = np.random.default_rng(seed)
    xs, ys = zip(*line)
    m = .03                                                 # the sheet goes this far into the wall, all lead
    x0, x1, y0, y1 = min(xs) - m, max(xs) + m, min(ys) - m, max(ys) + m
    px = min(1000.0, max(300.0, sqrt(3e6 / ((x1 - x0) * (y1 - y0)))))
    nx, ny = round((x1 - x0) * px), round((y1 - y0) * px)
    x, y = np.meshgrid(((np.arange(nx) + .5) / px + x0).astype(np.float32), ((np.arange(ny) + .5) / px + y0).astype(np.float32))
    d, along = to_edge(x, y, line)
    wide, tall = max(xs) - min(xs), max(ys) - min(ys)
    small, area = min(wide, tall), area_of(line)
    if kind == 'panes':                                      # a plain grid of large panes
        n = [max(1, round(v / pane)) for v in (wide, tall)]     # whole panes, all of one size
        i, j = (np.clip(np.floor((p + v / 2) / v * k), 0, k - 1).astype(int) for p, v, k in ((x, wide, n[0]), (y, tall, n[1])))
        ids, col = key(9, i, j), np.array([1, 0, 2, 1, 3, 2, 1, 4])[(i * 3 + j * 5) % 8]
    else:                                                    # small diamonds, now and then one of another colour
        i, j = np.floor((x + y * .62) / pane).astype(int), np.floor((x - y * .62) / pane).astype(int)
        ids, col = key(9, i, j), np.where((i + j) % 3 == 0, 2, np.where((i - j) % 5 == 0, 6, 1))
    border = min(.142, .15 * small)
    if kind == 'medallions':
        spots = []
        if .93 < wide / tall < 1.07 and abs(area / (pi / 4 * wide * tall) - 1) < .04:
            spots, border = [(0.0, 0.0, small / 2, 1 / 16)], 0
        else:
            w, h = wide - 2 * border, tall - 2 * border
            n = [max(1, round(w / min(w, h, .9))), max(1, round(h / min(w, h, .9)))]
            cell = [w / n[0], h / n[1]]
            r = .47 * min(cell)
            for b in range(n[1]):
                for a in range(n[0]):
                    cx, cy = -w / 2 + cell[0] * (a + .5), -h / 2 + cell[1] * (b + .5)
                    if to_edge(np.array([[cx]]), np.array([[cy]]), line)[0][0, 0] > r + border * .8:
                        spots.append((cx, cy, r, (a + b) % 2 / 16))
            for _ in range(3):                               # the head of an arch: smaller ones where there is room
                cy = np.linspace(-tall / 2, tall / 2, 200)[:, None]
                room = to_edge(np.zeros_like(cy), cy, line)[0] - border * .9
                for a, b, r2, _ in spots:
                    room = np.minimum(room, np.hypot(a, cy - b) - r2 - .02)
                k = int(np.argmax(room))
                if room[k, 0] < max(.09, .12 * small):
                    break
                spots.append((0.0, float(cy[k, 0]), min(float(room[k, 0]), r), 0))
        for n, (cx, cy, r, turn) in enumerate(spots):
            box = np.ix_(np.abs(y[:, 0] - cy) < r + .01, np.abs(x[0] - cx) < r + .01)
            ins, p, c = rosette(x[box] - cx, y[box] - cy, r, 20 + n, turn)
            ids[box], col[box] = np.where(ins, p, ids[box]), np.where(ins, c, col[box])
    if border and kind != 'panes':                          # rows of blocks that follow the stone, from the inside outwards
        for part, k, step, a, b in ((1, 1, .16, 4, 4), (.86, 2, .115, 0, 3), (.24, 3, .055, 5, 5)):
            at, w = np.floor(along / max(step, pane * .9 if k < 3 else step)).astype(int), d < border * part
            ids, col = np.where(w, key(k, at), ids), np.where(w, np.where(at % 2, a, b), col)
    names = main.split('+')
    pos = (y - y0) / (y1 - y0) if bands == 'level' else (x - x0) / (x1 - x0)
    band = np.minimum((pos * len(names)).astype(int), len(names) - 1)
    use = [((MEDALLIONS if kind == 'medallions' else FAMILIES)[n] if n in FAMILIES else [tuple(float(v) for v in n.split('/'))] * 7) for n in names]
    ids = ids * 4 + band if len(names) > 1 else ids
    what = col + 8 * band

    edge = d <= 0
    edge[1:] |= ids[1:] != ids[:-1]
    edge[:, 1:] |= ids[:, 1:] != ids[:, :-1]
    reach = int(max(.02, lead) * px) + 2
    far = near(edge, reach) / px                             # metres to the middle of the nearest lead line
    lines = np.clip(.5 + (lead / 2 - far) * px, 0, 1)
    lines[d <= 0] = 1
    _, first, back = np.unique(ids, return_index=True, return_inverse=True)
    table = np.zeros((len(first), 3), np.float32)
    for i, c in enumerate(what.ravel()[first]):
        h, s, v = colorsys.rgb_to_hsv(*use[c // 8][c % 8])
        table[i] = colorsys.hsv_to_rgb((h + rng.normal(0, .012)) % 1, min(1, s * rng.uniform(.88, 1.04)), min(1, v * rng.uniform(.64, 1.12)))
        if rng.random() < clear:
            table[i] = .92, .95, .90
    streak, soft, seeds = cloud(rng, d.shape, (.2 * px, .02 * px)), cloud(rng, d.shape, (.08 * px, .08 * px)), cloud(rng, d.shape, (6, 6))
    shade = (.5 + .5 * np.clip((far - lead / 2) / .016, 0, 1) ** .7) * (1 + .25 * streak + .18 * soft) * (1 + .10 * seeds)
    rgb = np.clip(table[back.reshape(ids.shape)] * shade[..., None], 0, 1)
    if image:                                                # your picture instead; its own dark lines stop the light by themselves
        rgb, lines = np.clip(cover(image, x1 - x0, y1 - y0, px)[:ny, :nx], 0, 1), (d <= 0).astype(np.float32)
        lines = np.maximum(lines, np.clip(.5 + (lead / 2 - d) * px, 0, 1))
    return rgb, lines, np.clip(.45 + .10 * soft + .05 * streak + .02 * seeds + .45 * lines, 0, 1), (x0, x1, y0, y1), len(first)


def picture_of(name, rgb, plain):
    h, w = rgb.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=False)
    if plain:
        im.colorspace_settings.name = 'Non-Color'
    else:
        rgb = np.where(rgb <= .0031308, rgb * 12.92, 1.055 * np.maximum(rgb, 1e-6) ** (1 / 2.4) - .055)
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = rgb
    im.pixels.foreach_set(px.ravel())
    im.update()
    im.pack()                                                # inside the .blend, so nothing is lost when it moves
    return im


# ---- the glass in the scene ----------------------------------------------------------------------------------------------------------

def colour_socket(mat, any_kind=False):
    """The input that gives a glass its colour, or None. any_kind: also of a picture on a sheet that is no glass at all."""
    tree = mat and mat.node_tree
    for kind, name in (('BSDF_GLASS', 'Color'), ('BSDF_REFRACTION', 'Color'), ('BSDF_PRINCIPLED', 'Base Color'), ('BSDF_TRANSPARENT', 'Color')) + ((('EMISSION', 'Color'), ('BSDF_DIFFUSE', 'Color')) if any_kind else ()):
        for n in tree.nodes if tree else ():
            if n.type == kind and (any_kind or kind != 'BSDF_PRINCIPLED' or n.inputs['Transmission Weight'].default_value > .5 or n.inputs['Alpha'].default_value < .5):
                return n.inputs[name]


def mean_colour(socket):
    """The colour of a socket. For a picture: its average, with the strong colours counting most."""
    todo = [socket]
    while todo:
        q = todo.pop(0)
        if not q.is_linked:
            if q.type == 'RGBA':
                return Vector(q.default_value[:3])
            continue
        n = q.links[0].from_node
        if n.type == 'TEX_IMAGE' and n.image and n.image.size[0]:
            c = np.array(n.image.pixels[:], np.float32).reshape(-1, 4)[::max(1, n.image.size[0] * n.image.size[1] // 20000), :3]
            c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4) if n.image.colorspace_settings.name == 'sRGB' else c
            w = c.max(1) - c.min(1) + .01
            return Vector((c * w[:, None]).sum(0) / w.sum())
        if n.type == 'RGB':
            return Vector(n.outputs[0].default_value[:3])
        todo += [i for i in n.inputs if i.type == 'RGBA']
    return Vector((1, 1, 1))


def strength_of_colour(c):
    return (max(c) - min(c)) / max(max(c), 1e-4)


def own_glass(names=None):
    """Coloured glass that is in the scene and in the picture already: [object]. Clear glass counts only if it is named."""
    scene, out = bpy.context.scene, []
    for ob in scene.objects:
        if ob.type != 'MESH' or ob.hide_render or is_fog(ob):
            continue
        if names:
            if named(ob, names):
                out.append(ob)
            continue
        if any(is_glass(m.material) and strength_of_colour(mean_colour(colour_socket(m.material))) > .15 for m in ob.material_slots):
            spots = [world_to_camera_view(scene, scene.camera, ob.matrix_world @ Vector(c)) for c in ob.bound_box]
            if any(p.z > 0 and -.3 < p.x < 1.3 and -.3 < p.y < 1.3 for p in spots):
                out.append(ob)
    return out


def layers(ob, way):
    """How many surfaces of this object the light has to pass: 1 for a sheet, 2 for a slab, 4 for a bottle."""
    graph, back = bpy.context.evaluated_depsgraph_get(), ob.matrix_world.inverted()
    ev, way = ob.evaluated_get(graph), (back.to_3x3() @ Vector(way)).normalized()
    low, high = (Vector([f(c[i] for c in ob.bound_box) for i in range(3)]) for f in (min, max))
    across, counts = (high - low).length, []
    a = way.orthogonal().normalized()
    b = way.cross(a)
    for i in range(81):
        start, n = (low + high) / 2 + (a * ((i % 9) / 8 - .5) + b * ((i // 9) / 8 - .5)) * across - way * across, 0
        while n < 12:
            ok, place, _, _ = ev.ray_cast(start, way, distance=across * 3)
            if not ok:
                break
            n, start = n + 1, place + way * across * 1e-4
        if n:
            counts.append(n)
    return int(np.median(counts)) if counts else 1


def as_window(ob, eye):
    """A glass object as a window: its middle, a way through it towards the camera's side, and its outline. flat: a sheet or a pane."""
    pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    at = sum(pts, Vector()) / 8
    thin = min(range(3), key=lambda k: ob.dimensions[k])
    others = sorted(ob.dimensions)
    flat = others[0] < .08 and others[1] > max(.25, others[0] * 4)
    into = Vector((eye[0] - at.x, eye[1] - at.y, 0)).normalized()
    if flat:
        n = (ob.matrix_world.to_3x3() @ Vector([k == thin for k in range(3)])).normalized()
        if abs(n.z) < .8:
            n = Vector((n.x, n.y, 0)).normalized()
            into = n if n.dot(Vector(eye) - at) > 0 else -n
    side = (-into).cross(UP)
    flatly = [((p - at).dot(side), (p - at).z) for p in pts]
    x0, x1, y0, y1 = min(p[0] for p in flatly), max(p[0] for p in flatly), min(p[1] for p in flatly), max(p[1] for p in flatly)
    keep = 1 if flat else .8
    return dict(at=at, into=into, side=side, line=[(x * keep, y * keep) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], thick=0.0, deep=0.0, old=[], wide=x1 - x0, tall=y1 - y0,
                glass=ob, flat=flat)


def switch_on(tree, seen, colour, deep=DEEP, by='shadow', more=1.0):
    """The heart of it. `seen` is the shader the camera gets. Light gets a Transparent shader in `colour`, made deeper. Gives the Mix Shader.
    by='shadow': Is Shadow Ray, seen in the first socket, Transparent in the second. For bottles, blocks and anything thick.
    by='camera': Is Camera Ray (and mirrors), the sockets the other way round. For flat panes. more: over 1 is brighter than the lamp."""
    new, join = (lambda kind: tree.nodes.new(f'ShaderNode{kind}')), tree.links.new
    rich, light, path, mix = new('Gamma'), new('BsdfTransparent'), new('LightPath'), new('MixShader')
    rich.inputs['Gamma'].default_value = deep
    rich.label = "Deeper colour for the light"
    if hasattr(colour, 'links'):
        join(colour, rich.inputs['Color'])
    else:
        rich.inputs['Color'].default_value = (*colour[:3], 1)
    last = rich.outputs[0]
    if more != 1:
        up = new('VectorMath')
        up.operation = 'SCALE'
        up.inputs['Scale'].default_value = more
        join(last, up.inputs[0])
        last = up.outputs[0]
    join(last, light.inputs['Color'])
    if by == 'shadow':
        join(path.outputs['Is Shadow Ray'], mix.inputs[0])
        pair = seen, light.outputs[0]
    else:
        either = new('Math')
        either.operation = 'MAXIMUM'
        join(path.outputs['Is Camera Ray'], either.inputs[0])
        join(path.outputs['Is Glossy Ray'], either.inputs[1])
        join(either.outputs[0], mix.inputs[0])
        pair = light.outputs[0], seen
    join(pair[0], mix.inputs[1])
    join(pair[1], mix.inputs[2])
    return mix


def let_light_through(ob, way, deep=DEEP, by=None, glow=0.0, more=1.0):
    """Makes glass that is already there colour the light. Its own look stays; a picture or a colour in it is used for the light as well."""
    n, flat, done = layers(ob, way), as_window(ob, Vector())['flat'], []
    for slot in ob.material_slots:
        mat = slot.material
        colour = colour_socket(mat, any_kind=not any(is_glass(s.material) for s in ob.material_slots))
        if not colour or mat.get('colours the light'):
            continue
        tree = mat.node_tree
        out = next((q for q in tree.nodes if q.type == 'OUTPUT_MATERIAL' and q.is_active_output), None)
        if not out or not out.inputs['Surface'].is_linked:
            continue
        seen = out.inputs['Surface'].links[0].from_socket
        old = seen.node                                      # a mix by Light Path with a white Transparent: clear for the light. Its glass is used again
        if old.type == 'MIX_SHADER' and old.inputs[0].is_linked and old.inputs[0].links[0].from_node.type == 'LIGHT_PATH':
            for q in old.inputs[1:]:
                if q.is_linked and q.links[0].from_node.type != 'BSDF_TRANSPARENT':
                    seen = q.links[0].from_socket
        if glow:                                             # a pane with nothing bright behind it looks black: it gets a glow of its own colour
            shine, both = tree.nodes.new('ShaderNodeEmission'), tree.nodes.new('ShaderNodeAddShader')
            shine.inputs['Strength'].default_value = glow
            if colour.is_linked:
                tree.links.new(colour.links[0].from_socket, shine.inputs['Color'])
            else:
                shine.inputs['Color'].default_value = colour.default_value
            tree.links.new(seen, both.inputs[0])
            tree.links.new(shine.outputs[0], both.inputs[1])
            seen = both.outputs[0]
            mat.cycles.emission_sampling = 'NONE'
        mix = switch_on(tree, seen, colour.links[0].from_socket if colour.is_linked else colour.default_value, deep / n, by or ('camera' if flat else 'shadow'), more ** (1 / n))
        tree.links.new(mix.outputs[0], out.inputs['Surface'])
        mat['colours the light'] = True
        done.append(mat.name)
    if done:
        c = mean_colour(colour_socket(ob.material_slots[0].material, True))
        print(f'GLASS {ob.name}: {"a flat pane" if flat else "a thick thing"}, {n} surfaces for the light to pass, colour {tuple(round(v, 2) for v in c)}: its light is now {deep:g} times as deep')
    return n


def colour_panes(ob, main, clear=0.0, deep=DEEP, glow=GLOW, seed=7):
    """Clear glass that is there already: gives each of its panes a colour. A pane is a piece of the mesh that hangs together. `clear` is the share that
    stays as it is. A coloured pane keeps a quarter of its old look, so dirt and reflections stay. Gives the mean light of a pane."""
    ob.data = mesh = ob.data.copy()
    root = list(range(len(mesh.vertices)))

    def top(i):
        while root[i] != i:
            root[i] = i = root[root[i]]
        return i
    for e in mesh.edges:
        root[top(e.vertices[0])] = top(e.vertices[1])
    panes, rng, made, light = {}, np.random.default_rng(seed), {}, []
    for p in mesh.polygons:
        panes.setdefault(top(p.vertices[0]), []).append(p)
    colours = FAMILIES[main] if main in FAMILIES else [tuple(float(v) for v in main.split('/'))] * 7
    todo = sorted(panes.values(), key=lambda ps: (round(ps[0].center.z, 2), ps[0].center.x, ps[0].center.y))
    keep = set(rng.permutation(len(todo))[:round(clear * len(todo))].tolist())
    for i, ps in enumerate(todo):
        if i in keep:
            light.append(.8)
            continue
        c = colours[(1, 0, 2, 1, 3, 2, 1, 4)[rng.integers(8)]]
        light.append(sum(v ** deep for v in c) / 3)
        slot = ob.material_slots[ps[0].material_index].material if ob.material_slots else None
        if (slot, c) not in made:
            mat = slot.copy() if slot else clear_material()
            tree = mat.node_tree
            end = next(q for q in tree.nodes if q.type == 'OUTPUT_MATERIAL' and q.is_active_output)
            seen, new = end.inputs['Surface'].links[0].from_socket, (lambda kind: tree.nodes.new(f'ShaderNode{kind}'))
            tint, both = new('BsdfTransparent' if glow == 'sky' else 'Emission'), new('MixShader')
            tint.inputs['Color'].default_value, both.inputs[0].default_value = (*c, 1), .75
            if glow != 'sky':
                tint.inputs['Strength'].default_value = glow
            tree.links.new(seen, both.inputs[1])
            tree.links.new(tint.outputs[0], both.inputs[2])
            tree.links.new(switch_on(tree, both.outputs[0], c, deep, 'camera').outputs[0], end.inputs['Surface'])
            mat.name, mat['colours the light'], mat.cycles.emission_sampling = 'Coloured pane', True, 'NONE'
            mesh.materials.append(mat)
            made[slot, c] = len(mesh.materials) - 1
        for p in ps:
            p.material_index = made[slot, c]
    print(f'GLASS {ob.name}: {len(todo) - len(keep)} of its {len(todo)} panes are coloured now, mostly {main}')
    for slot in ob.material_slots:                           # the panes that stay clear must let the light through too
        m = slot.material
        if m and not m.get('colours the light') and not any(n.type == 'LIGHT_PATH' for n in m.node_tree.nodes):
            end = next((q for q in m.node_tree.nodes if q.type == 'OUTPUT_MATERIAL' and q.is_active_output), None)
            if end and end.inputs['Surface'].is_linked:
                m.node_tree.links.new(switch_on(m.node_tree, end.inputs['Surface'].links[0].from_socket, (.92, .95, .90), 1, 'camera').outputs[0], end.inputs['Surface'])
                m['colours the light'] = True
    return sum(light) / len(light)


def cover(file, wide, tall, px):
    """A picture file, cut to the shape of the window, as light values (up, across, 3)."""
    im = bpy.data.images.load(os.path.abspath(file), check_existing=True)
    w, h = im.size
    c = np.array(im.pixels[:], np.float32).reshape(h, w, 4)[..., :3]
    if im.colorspace_settings.name == 'sRGB' and not im.is_float:
        c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    part = min(w / wide, h / tall)                           # pixels of the picture for a metre of window
    nx, ny = round(wide * px), round(tall * px)
    i, j = ((np.arange(n) + .5 - n / 2) / px * part + size / 2 for n, size in ((nx, w), (ny, h)))
    return c[np.clip(j, 0, h - 1).astype(int)[:, None], np.clip(i, 0, w - 1).astype(int)[None]]


def glass_material(name, colour, relief, deep=DEEP, glow=GLOW, switch='camera'):
    """The camera, and a mirror, see a pane that glows in its own colour. The sun and all other light go straight through and take a deeper one. The
    lead stops both. switch='ordinary' is a Glass shader, 'shadow' the mix by Is Shadow Ray: the mistakes, for comparing."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    new, join = (lambda kind: tree.nodes.new(f'ShaderNode{kind}')), tree.links.new

    def mix(a, b, factor):
        n = new('MixShader')
        if hasattr(factor, 'links'):
            join(factor, n.inputs[0])
        else:
            n.inputs[0].default_value = factor
        join(a.outputs[0], n.inputs[1])
        join(b.outputs[0], n.inputs[2])
        return n

    def maths(how, a, b):
        n = new('Math')
        n.operation = how
        for i, v in enumerate((a, b)):
            if hasattr(v, 'links'):
                join(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]
    pic, rel, split, bump, out = new('TexImage'), new('TexImage'), new('SeparateColor'), new('Bump'), new('OutputMaterial')
    pic.image, rel.image, pic.extension, rel.extension = colour, relief, 'EXTEND', 'EXTEND'
    join(rel.outputs['Color'], split.inputs[0])
    join(split.outputs['Green'], bump.inputs['Height'])
    bump.inputs['Distance'].default_value = .006
    shine, lead = new('BsdfGlossy'), new('BsdfPrincipled')
    shine.inputs['Roughness'].default_value = .12
    lead.inputs['Base Color'].default_value, lead.inputs['Roughness'].default_value, lead.inputs['Metallic'].default_value = (.05, .05, .055, 1), .5, .8
    for n in (shine, lead):
        join(bump.outputs['Normal'], n.inputs['Normal'])
    if switch == 'ordinary':
        seen = new('BsdfGlass')
        join(pic.outputs['Color'], seen.inputs['Color'])
        pane = seen
    else:
        if glow == 'sky':
            seen, more = new('BsdfTransparent'), new('Gamma')
            more.inputs['Gamma'].default_value = 1.7
            join(pic.outputs['Color'], more.inputs['Color'])
            join(more.outputs[0], seen.inputs['Color'])
        else:
            seen, back = new('Emission'), new('NewGeometry')  # bright from the room, dull from outside
            join(pic.outputs['Color'], seen.inputs['Color'])
            join(maths('MULTIPLY', maths('SUBTRACT', 1, maths('MULTIPLY', back.outputs['Backfacing'], .92)), glow), seen.inputs['Strength'])
        seen = mix(seen, shine, .04)
        pane = switch_on(tree, seen.outputs[0], pic.outputs['Color'], deep, switch)
    join(mix(pane, lead, split.outputs['Red']).outputs[0], out.inputs['Surface'])
    mat.cycles.emission_sampling = 'NONE'                   # only looked at: it is not a lamp
    if switch != 'ordinary':
        mat['colours the light'] = True                     # a second run leaves its colour as it is
    tree.nodes.active = pic
    return mat


def add_glass(win, name, mat, ends):
    """One sheet in the shape of the opening, 3 cm larger all round, so its edge is inside the wall."""
    x0, x1, y0, y1 = ends
    n = len(win['line'])
    pts = [Vector(p) for p in win['line']]
    turn = 1 if sum(a.cross(b) for a, b in zip(pts, pts[1:] + pts[:1])) > 0 else -1
    big = []
    for i, p in enumerate(pts):                              # push every corner outwards by 3 cm, square corners too
        a, b = (p - pts[i - 1]).normalized(), (pts[(i + 1) % n] - p).normalized()
        na, nb = Vector((a.y, -a.x)) * turn, Vector((b.y, -b.x)) * turn
        way = na + nb
        big.append(p + way * (.029 / max(.35, way.dot(na))) if way.length > .01 else p)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([win['side'] * p.x + UP * p.y for p in big], [], [tuple(range(n)) if turn > 0 else tuple(reversed(range(n)))])
    uv = mesh.uv_layers.new(name='UVMap')
    for loop in mesh.loops:
        p = big[loop.vertex_index]
        uv.data[loop.index].uv = (p.x - x0) / (x1 - x0), (p.y - y0) / (y1 - y0)
    mesh.materials.append(mat)
    ob = put(bpy.data.objects.new(name, mesh))
    ob.location = win['at']
    return ob


def pixel_size(place):
    """How many metres one pixel of the finished picture covers at this place."""
    scene, cam = bpy.context.scene, bpy.context.scene.camera
    far = max(.3, -(cam.matrix_world.inverted() @ Vector(place)).z)
    return 2 * tan(cam.data.angle_x / 2) * far / (scene.render.resolution_x * scene.render.resolution_percentage / 100)


def glaze(windows, main=None, kind=KIND, pane=None, lead=None, deep=DEEP, glow=GLOW, switch='camera', bands='level', clear=0.0, image=None, first=1):
    """Draws and hangs the glass. Windows of the same size and colour share one picture."""
    mains, made, out, hung = main or ORDER, {}, [], []
    for i, w in enumerate(windows):
        # a colour not used yet, in the order given; then the one that hangs farthest from here, so that neighbours differ
        one = max(mains, key=lambda c: min((round((w['at'] - at).length, 1) for at, used in hung if used == c), default=1e9))
        hung.append((w['at'], one))
        small = min(w['wide'], w['tall'])
        size = pane or (min(.5, max(.12, small / 2.5)) if kind == 'panes' else min(.2, max(.05, small / 8)))
        wire = lead or min(.2 * size, max(.008, 1.5 * pixel_size(w['at'])))
        same = one, round(w['wide'], 2), round(w['tall'], 2), round(area_of(w['line']), 2)
        if same not in made:
            rgb, lines, high, ends, count = draw(w['line'], one, kind, size, wire, 7 + i, bands, clear, image)
            pics = picture_of(f'Glass {i + first} colour', rgb, False), picture_of(f'Glass {i + first} lead', np.stack([lines, high, high], 2), True)
            light = float((((rgb ** deep) * (1 - lines)[..., None]).mean(axis=2)).mean())
            made[same] = glass_material(f'Stained glass {i + first}', *pics, deep, glow, switch), ends, count, light
        mat, ends, count, w['light'] = made[same]
        w['glass'] = add_glass(w, f'Stained glass {i + first}', mat, ends)
        what = f'the picture {os.path.basename(image)}' if image else f'mostly {one}, {count} panes of about {size * 100:.0f} cm, lines of {wire * 1000:.0f} mm'
        place = 'in place of your sheet' if 'flat' in w else f'{w["deep"] * 100:.0f} cm into a wall {w["thick"] * 100:.0f} cm thick'
        print(f'GLASS {i + first}: {w["wide"]:.2f} x {w["tall"]:.2f} m, {what}, {place}, middle at {tuple(round(v, 2) for v in w["at"])}')
        out.append(w['glass'])
    return out


def clear_material():
    mat = bpy.data.materials.new('Clear')
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    tree.links.new(tree.nodes.new('ShaderNodeBsdfTransparent').outputs[0], tree.nodes.new('ShaderNodeOutputMaterial').inputs[0])
    return mat


# ---- the light -----------------------------------------------------------------------------------------------------------------------

def grid(line, n=6):
    """Places inside an outline."""
    xs, ys = zip(*line)
    pts = [(min(xs) + (max(xs) - min(xs)) * (i + .5) / n, min(ys) + (max(ys) - min(ys)) * (j + .5) / n) for i in range(n) for j in range(n)]
    d = to_edge(np.array([[p[0] for p in pts]]), np.array([[p[1] for p in pts]]), line)[0][0]
    return [p for p, q in zip(pts, d) if q > 0]


def judge_way(room, win, to, far=200.0):
    """How well this camera sees the light of one window for one direction of the sun: (points, share of the glass the sun reaches, share of its patch in view)."""
    scene, cam = bpy.context.scene, bpy.context.scene.camera
    eye, ratio = cam.matrix_world.translation, scene.render.resolution_y / scene.render.resolution_x
    starts = [win['at'] + win['side'] * a + UP * u for a, u in grid(win['line'])]

    def seen(place):
        x, y, far = world_to_camera_view(scene, cam, place)
        if far <= 0 or not (.02 < x < .98 and .02 < y < .98) or room.hit(eye, place - eye, (place - eye).length - .05):
            return None
        return Vector((x, y * ratio))
    points, lit, lands = 0, 0, 0
    for start in starts:
        end = None if room.hit(start, -to, far) else room.hit(start, to)
        if not end or (end[0] - start).length < (.02 if 'flat' in win else .5):   # shut out, or swallowed by the thickness of the wall
            continue
        lit += 1
        shaft = [seen(start.lerp(end[0], k / 6)) for k in range(7)]
        away = max(0, to.dot((start.lerp(end[0], .5) - eye).normalized()))
        lands += shaft[-1] is not None
        gone = (end[0] - eye).length
        flat = abs(end[1].dot((end[0] - eye).normalized())) * 6 / max(6, gone)     # a patch far off or seen from the side is a thin line
        points += sum((b - a).length for a, b in zip(shaft, shaft[1:]) if a and b) * (1 if shaft[-1] else .3) * (1 - away) ** 2 + (1.2 * flat if shaft[-1] else 0)
    return points, lit / max(1, len(starts)), lands / max(1, lit)


def best_way(room, win, far=200.0):
    """The best direction for a light: 30 to 55 degrees down, up to 50 to the side. far: how much free space it needs behind the glass."""
    best = None
    for height in range(30, 56, 5):
        for turn in range(-50, 51, 10):
            h, t = radians(height), radians(turn)
            to = win['into'] * cos(h) * cos(t) + win['side'] * cos(h) * sin(t) - UP * sin(h)
            got = judge_way(room, win, to, far)
            if best is None or got[0] > best[0]:
                best = (*got, to)
    return best


def in_view(win):
    """How much of the picture this window fills, roughly."""
    scene, cam = bpy.context.scene, bpy.context.scene.camera
    pts = [world_to_camera_view(scene, cam, win['at'] + win['side'] * a + UP * u) for a, u in win['line']]
    return sum(p.z > 0 and 0 < p.x < 1 and 0 < p.y < 1 for p in pts) / len(pts) * win['wide'] * win['tall'] / max(1, (win['at'] - cam.matrix_world.translation).length) ** 2


def add_sun(name, to, at, strength, angle, colour=(1, 1, 1)):
    sun = put(bpy.data.objects.new(name, bpy.data.lights.new(name, 'SUN')))
    sun.data.energy, sun.data.angle, sun.data.color, sun.location = strength, radians(angle), colour, at
    sun.rotation_euler = to.to_track_quat('-Z', 'Y').to_euler()
    return sun


def way_of(sun):
    return (sun.matrix_world.to_quaternion() @ Vector((0, 0, -1))).normalized()


def bars_that_show(win, to, eye):
    """Bands of colour split the air only when the camera looks along the sheet between them: 'level' or 'upright'."""
    view = (win['at'] + to * 2 - eye).normalized()
    face_on = lambda edge: abs(edge.cross(to).normalized().dot(view))
    return 'level' if face_on(win['side']) <= face_on(UP) else 'upright'


def beam(lamp, place):
    """From this place to the lamp: (way, distance), or None if the lamp does not shine here."""
    data = lamp.data
    if data.type == 'SUN':
        return -way_of(lamp), 200.0
    away = lamp.matrix_world.translation - Vector(place)
    off = way_of(lamp).dot(-away.normalized())               # 1 straight in front of the lamp
    if data.type == 'SPOT' and off < cos(data.spot_size / 2) or data.type == 'AREA' and off <= 0:
        return None
    return away.normalized(), away.length - .02


def where_lit(room, lamp, ours, wide=160):
    """For a small picture: which pixels show a place this lamp reaches through our glass, which show the glass itself, and those places."""
    scene, cam = bpy.context.scene, bpy.context.scene.camera
    tall = round(wide * scene.render.resolution_y / scene.render.resolution_x)
    frame, turn, eye = cam.data.view_frame(scene=scene), cam.matrix_world, cam.matrix_world.translation
    tr, br, bl, tl = [turn @ v for v in frame]
    lit, glass, land = np.zeros((tall, wide), bool), np.zeros((tall, wide), bool), []
    for j in range(tall):
        for i in range(wide):
            on, passed = bl + (br - bl) * ((i + .5) / wide) + (tl - bl) * ((j + .5) / tall), []
            got = room.hit(eye, on - eye, 200, passed)
            glass[j, i] = any(o.name in ours for o, _ in passed)
            if not got or glass[j, i]:
                continue
            up, passed = beam(lamp, got[0]), []
            facing = got[1] if got[1].dot(eye - got[0]) > 0 else -got[1]
            if up and facing.dot(up[0]) > 0 and room.hit(got[0] + up[0] * .01, up[0], up[1], passed) is None and any(o.name in ours for o, _ in passed):
                lit[j, i] = True
                land.append(got[0])
    return lit, glass, land


def lamps_on():
    return [ob for ob in bpy.context.scene.objects if ob.type == 'LIGHT' and not ob.hide_render]


def spoils(lamp, at):
    """Why this lamp cannot draw clear colours through glass at this place, or nothing. A sun wider than 2 degrees, a lamp with a radius over 10% of its
    distance, a lamp that is strongly coloured itself."""
    data, why = lamp.data, []
    if data.type == 'SUN':
        if degrees(data.angle) > 2:
            why.append(f'{degrees(data.angle):.1f} degrees wide')
    else:
        far = max(.05, (lamp.matrix_world.translation - at).length)
        half = max(data.size, data.size_y if data.shape in ('RECTANGLE', 'ELLIPSE') else 0) / 2 if data.type == 'AREA' else data.shadow_soft_size
        if half > .1 * far:
            why.append(f'{half * 200:.0f} cm wide at {far:.1f} m, which blurs the colours into one')
    if strength_of_colour(data.color) > .6:
        why.append('strongly coloured itself')
    return ' and '.join(why)


def shines_through(room, lamp, wins):
    """How well a lamp that is there already does the job: (share of the glass it reaches, share of that light which lands in the picture).
    A lamp on the camera's side of a window shines out through it, not in, so it does not count."""
    best = 0.0, 0.0
    for w in wins:
        up = beam(lamp, w['at'])
        if up and (not w.get('flat', True) or up[0].dot(w['into']) < 0):
            got = judge_way(room, w, -up[0], up[1])
            best = max(best, got[1:], key=lambda g: g[0] * g[1])
    return best


def shoot(path, samples, share=None, straight=False):
    """Renders. straight keeps the picture as light values and gives them back."""
    scene = bpy.context.scene
    r, kept = scene.render, (scene.render.resolution_percentage, scene.render.image_settings.file_format, scene.cycles.samples, scene.compositing_node_group)
    scene.cycles.samples = samples
    if share:
        r.resolution_percentage = max(1, round(share))
    if straight:
        r.image_settings.file_format, scene.compositing_node_group = 'OPEN_EXR', None
    r.filepath = path
    bpy.ops.render.render(write_still=True)
    r.resolution_percentage, r.image_settings.file_format, scene.cycles.samples, scene.compositing_node_group = kept
    im = bpy.data.images.load(path, check_existing=False)
    if not straight:
        im.colorspace_settings.name = 'Non-Color'
    w, h = im.size
    px = np.array(im.pixels[:], np.float32).reshape(h, w, 4)[..., :3]
    bpy.data.images.remove(im)
    return px


def developed(px):
    """Light values as the finished picture shows them: exposure, view and look of this scene."""
    scene, (h, w) = bpy.context.scene, px.shape[:2]
    im, kept, file = bpy.data.images.new('light', w, h, float_buffer=True), scene.render.image_settings.file_format, bpy.path.abspath(scene.render.filepath) + '-look.png'
    im.pixels.foreach_set(np.concatenate([px, np.ones((h, w, 1))], 2).astype(np.float32).ravel())
    scene.render.image_settings.file_format = 'PNG'
    im.save_render(file, scene=scene)
    scene.render.image_settings.file_format = kept
    bpy.data.images.remove(im)
    im = bpy.data.images.load(file, check_existing=False)
    im.colorspace_settings.name = 'Non-Color'
    out = np.array(im.pixels[:], np.float32).reshape(h, w, 4)[..., :3]
    bpy.data.images.remove(im)
    return out


def view_length(room):
    """How far this camera looks through the air: three quarters of the picture end nearer than this."""
    scene, turn = bpy.context.scene, bpy.context.scene.camera.matrix_world
    tr, br, bl, tl = [turn @ v for v in scene.camera.data.view_frame(scene=scene)]
    eye, far = turn.translation, []
    for i in range(32):
        for j in range(18):
            on = bl + (br - bl) * ((i + .5) / 32) + (tl - bl) * ((j + .5) / 18)
            got = room.hit(eye, on - eye, 60)
            far += [(got[0] - eye).length] if got else []
    return float(np.percentile(far, 75)) if far else 20.0


def spread(mask, shape):
    """A small mask at the size of a picture."""
    h, w = shape[:2]
    return mask[(np.arange(h) * mask.shape[0] // h)[:, None], (np.arange(w) * mask.shape[1] // w)[None]]


def measure(px, lit, glass):
    """Brightness (0 to 255) and colour (0 grey to 1 pure) of the patch and of the glass in a finished picture, the tint of all the rest, and
    how bright its darkest quarter is."""
    lum = lambda c: 255 * (c @ np.array([.2126, .7152, .0722], np.float32))
    colour = lambda c: ((c.max(1) - c.min(1)) / np.maximum(c.max(1), .02))
    out = {}
    for name, mask in (('patch', lit), ('glass', glass), ('rest', ~(lit | glass))):
        c = px[spread(mask, px.shape)]
        if len(c):
            out[name] = dict(bright=round(float(lum(c).mean())), colour=round(float(colour(c).mean()), 2), burnt=round(float((c.min(1) > .8).mean()), 2),
                             tint=round(float(colour(c.mean(0)[None])[0]), 2), dark=round(float(np.percentile(lum(c), 25))))
    return out


def report(got, air, before=None):
    """The checks of a finished picture, each with what is right. air: there is fog."""
    top, wrong = 145 if air else 135, []
    if 'patch' in got:
        m = got['patch']
        print(f'PATCH, the colours on the floor: brightness {m["bright"]} of 255 (right: 100 to {top}), colour {m["colour"]:.2f} (right: 0.45 or more), burnt out {m["burnt"]:.0%} (right: at most 1%)')
        wrong += ['the patch is dark: raise floor='] * (m['bright'] < 90) + ['the patch is bright: lower floor='] * (m['bright'] > top)
        wrong += ['the patch is pale: lower air= or floor=, raise deep=, or turn down the lamps that shine on it'] * (m['colour'] < .45) + ['part of the patch is burnt out: lower floor=, unless it is only candles or lamps in front of it'] * (m['burnt'] > .01)
    if 'glass' in got:
        m = got['glass']
        print(f'GLASS, seen by the camera: brightness {m["bright"]} of 255 (right: 90 to 160), colour {m["colour"]:.2f} (right: 0.40 or more)')
        wrong += ['the glass is dark: raise glow='] * (m['bright'] < 60) + ['the glass is nearly white: lower glow='] * (m['bright'] > 190)
    if 'rest' in got:
        m = got['rest']
        limit = max(.4, (before or 0) + .1)
        print(f'REST, all but patch and glass: brightness {m["bright"]} of 255, its darkest quarter {m["dark"]} or less (right: 10 to 45), tint {m["tint"]:.2f} (right: under {limit:.2f}' + (f'; before the glass it was {before:.2f})' if before is not None else ')'))
        wrong += ['the dark parts are black: raise fill='] * (m['dark'] < 8) + ['the room has one single colour: a cool and a warm main= side by side, or lower air='] * (m['tint'] > limit)
    for w in wrong:
        print('LOOK OUT:', w)


def fog_box(low, high, density):
    x, y, z = zip(low, high)
    mesh = bpy.data.meshes.new('Fog')
    mesh.from_pydata([(a, b, c) for c in z for b in y for a in x], [], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (1, 3, 7, 5), (3, 2, 6, 7), (2, 0, 4, 6)])
    fog = put(bpy.data.objects.new('Fog', mesh))
    fog.display_type = 'BOUNDS'
    mat = bpy.data.materials.new('Fog')
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    air, out = mat.node_tree.nodes.new('ShaderNodeVolumeScatter'), mat.node_tree.nodes.new('ShaderNodeOutputMaterial')
    air.inputs['Density'].default_value, air.inputs['Anisotropy'].default_value = density, .4
    mat.node_tree.links.new(air.outputs['Volume'], out.inputs['Volume'])
    mesh.materials.append(mat)
    return fog


def add_fill(low, high, eye, at, watts, colour=(.75, .85, 1)):
    """A large, weak, pale blue lamp above the camera. It lights the room and not the air."""
    lamp = put(bpy.data.objects.new('Fill', bpy.data.lights.new('Fill', 'AREA')))
    lamp.data.size, lamp.data.color, lamp.data.energy = min(2.5, .5 * min(high.x - low.x, high.y - low.y)), colour, watts
    keep = lamp.data.size / 2 + .05                         # the whole lamp stays inside the room, or the walls swallow its light
    lamp.location = [min(high[i] - keep, max(low[i] + keep, v)) for i, v in enumerate((eye[0], eye[1], low.z + .7 * (high.z - low.z)))]
    lamp.rotation_euler = (Vector(at) - lamp.location).to_track_quat('-Z', 'Y').to_euler()
    lamp.visible_volume_scatter = lamp.visible_glossy = False
    return lamp


# ---- more cinematic ------------------------------------------------------------------------------------------------------------------

def big_surfaces(room, eye, low, high, leave=()):
    """The materials of walls, floor and ceiling: {name: (places on the floor, places elsewhere)}. Large things count, and small ones that lie in one
    plane with them, such as the piece of wall between two windows. Furniture with the same material gets to keep it: the walls get a copy."""
    long_, ground, hits = max(high.x - low.x, high.y - low.y), (room.hit(eye, -UP) or (low,))[0].z, []
    for d in sphere(4000):
        got = room.hit(eye, d, 60)
        if got and got[3] and got[3].node_tree and any(n.type == 'BSDF_PRINCIPLED' for n in got[3].node_tree.nodes) and not named(got[2], leave):
            facing = -got[1] if got[1].dot(d) > 0 else got[1]
            hits.append((got[2], got[3], got[0], facing, (got[3].name, *(round(v * 10) for v in facing), round(got[0].dot(facing) / .05))))

    def big(ob):
        size = sorted(ob.dimensions)
        return size[2] >= min(3, .5 * long_) and size[1] > .25
    flat, mine, out = {(*h[4][:4], h[4][4] + k) for h in hits if big(h[0]) for k in (-1, 0, 1)}, {}, {}
    for ob, mat, place, facing, plane in hits:
        if big(ob) or plane in flat:
            mine.setdefault(mat.name, set()).add(ob)
            c = out.setdefault(mat.name, [0, 0])
            c[0 if facing.z > .7 and place.z < ground + .15 else 1] += 1
    out = {k: v for k, v in out.items() if sum(v) > 30}
    for name in list(out):
        mat, users, stays = bpy.data.materials[name], [], []
        for ob in bpy.context.scene.objects:
            if any(s.material == mat for s in ob.material_slots):
                z = [(ob.matrix_world @ Vector(c)).z for c in ob.bound_box]
                stands = ob not in mine[name] and not big(ob) and abs(min(z) - ground) < .06 and max(z) < ground + 1.4
                (stays if named(ob, leave) or stands else users).append(ob)
        if stays and users:
            new = mat.copy()
            new.name = f'{name}, walls'
            for ob in users:
                for s in ob.material_slots:
                    if s.material == mat:
                        s.link = 'OBJECT'
                        s.material = new
            print(f'WALLS and floor get their own copy of {name}, so that it stays as it is on {", ".join(ob.name for ob in stays[:6])}')
            out[new.name] = out.pop(name)
    return out, ground


def feed(tree, socket):
    """What goes into a socket now, as something that can be joined to another node."""
    if socket.is_linked:
        return socket.links[0].from_socket
    if socket.type == 'RGBA':
        n = tree.nodes.new('ShaderNodeRGB')
    else:
        n = tree.nodes.new('ShaderNodeValue')
    n.outputs[0].default_value = socket.default_value
    return n.outputs[0]


def darker(names, keep=WALLS):
    """Walls, floor and ceiling lose light, whatever their colour comes from. The furniture is left alone."""
    for name in names:
        tree = bpy.data.materials[name].node_tree
        for s in [n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED']:
            now, less = feed(tree, s.inputs['Base Color']), tree.nodes.new('ShaderNodeMix')
            less.data_type, less.blend_type, less.inputs[0].default_value = 'RGBA', 'MULTIPLY', 1
            tree.links.new(now, less.inputs[6])
            less.inputs[7].default_value = keep, keep, keep, 1
            tree.links.new(less.outputs[2], s.inputs['Base Color'])


def wet(names, mirror, reach=1.4, much=.5, ground=0.0):
    """Puddles on the floor: a soft noise says where water lies. There the floor goes dark and mirror smooth. More of it lies round `mirror`, the
    place on the floor where the camera sees the glass upside down. much: 0 dry, 1 flooded. Nothing over `ground` gets wet, whatever its material."""
    for name in names:
        tree = bpy.data.materials[name].node_tree
        new, join = (lambda kind, **v: _set(tree.nodes.new(f'ShaderNode{kind}'), v)), tree.links.new

        def maths(how, a, b):
            n = new('Math', operation=how, use_clamp=True)
            for i, v in enumerate((a, b)):
                join(v, n.inputs[i]) if hasattr(v, 'links') else setattr(n.inputs[i], 'default_value', v)
            return n.outputs[0]

        def ramp(v, low, high):
            n = new('MapRange', interpolation_type='SMOOTHSTEP')
            join(v, n.inputs['Value'])
            n.inputs['From Min'].default_value, n.inputs['From Max'].default_value = low, high
            return n.outputs['Result']
        for s in [n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED']:
            geo, noise, far, up = new('NewGeometry'), new('TexNoise'), new('VectorMath', operation='DISTANCE'), new('SeparateXYZ')
            noise.inputs['Scale'].default_value, noise.inputs['Detail'].default_value = .8, 5
            join(geo.outputs['Position'], noise.inputs['Vector'])
            join(geo.outputs['Position'], far.inputs[0])
            far.inputs[1].default_value = mirror
            join(geo.outputs['True Normal'], up.inputs[0])
            near = maths('SUBTRACT', 1, ramp(far.outputs['Value'], reach * .3, reach * 1.6))
            n = maths('ADD', noise.outputs[0], maths('MULTIPLY', near, .16))
            high = new('SeparateXYZ')
            join(geo.outputs['Position'], high.inputs[0])
            level = maths('MULTIPLY', maths('GREATER_THAN', up.outputs['Z'], .9), maths('LESS_THAN', high.outputs['Z'], ground + .15))
            edge = .62 - .2 * much
            water, damp = (maths('MULTIPLY', ramp(n, a, b), level) for a, b in ((edge, edge + .025), (edge - .10, edge + .015)))
            colour, rough, dark = feed(tree, s.inputs['Base Color']), feed(tree, s.inputs['Roughness']), new('Mix', data_type='RGBA', blend_type='MULTIPLY')
            join(damp, dark.inputs[0])
            join(colour, dark.inputs[6])
            dark.inputs[7].default_value = .5, .5, .5, 1
            join(dark.outputs[2], s.inputs['Base Color'])
            dry = maths('SUBTRACT', rough, maths('MULTIPLY', damp, .25))
            join(maths('MAXIMUM', maths('MULTIPLY', dry, maths('SUBTRACT', 1, water)), .02), s.inputs['Roughness'])
            if s.inputs['Normal'].is_linked and 'Strength' in s.inputs['Normal'].links[0].from_node.inputs:   # water is flat
                bump = s.inputs['Normal'].links[0].from_node
                join(maths('MULTIPLY', feed(tree, bump.inputs['Strength']), maths('SUBTRACT', 1, water)), bump.inputs['Strength'])


def _set(n, values):
    for k, v in values.items():
        setattr(n, k, v)
    return n


def dust(room, lamp, wins, count=None):
    """Flakes that hang only in the coloured light, so none is a dark dot. One mesh. In the finished picture they are 1.5 pixels wide, because anything
    under a pixel flickers, up to 1/384 of its width. count left out: as many as the lit air has pixels for."""
    scene, cam, rng = bpy.context.scene, bpy.context.scene.camera, np.random.default_rng(4)
    eye, pts, faces, places, left = cam.matrix_world.translation, [], [], [], 160000
    shape = [Vector(v) for v in ((1, 0, 0), (-1, 0, 0), (0, .7, 0), (0, -.7, 0), (0, 0, .2), (0, 0, -.2))]
    sides = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
    spots, cells, want = [(w, grid(w['line'], 14)) for w in wins], set(), max(3000, count or 0)
    while len(places) < want and left:
        left -= 1
        w, on = spots[rng.integers(len(spots))]
        a, u = on[rng.integers(len(on))]
        start = w['at'] + w['side'] * (a + rng.normal(0, .02)) + UP * (u + rng.normal(0, .02))
        up = beam(lamp, start)
        end = up and room.hit(start - up[0] * .01, -up[0])
        if not end:
            continue
        at = start.lerp(end[0], rng.random())
        x, y, far = world_to_camera_view(scene, cam, at)
        if not (0 < x < 1 and 0 < y < 1) or far < 1 or room.hit(eye, at - eye, (at - eye).length - .02):
            continue
        places.append(at)
        cells.add((int(x * 48), int(y * 27)))
    wide = scene.render.resolution_x * scene.render.resolution_percentage / 100
    share, large = len(cells) / (48 * 27), max(2.0, wide / 384)
    count = round(share * wide * wide * scene.render.resolution_y / scene.render.resolution_x / PER_FLAKE) if count is None else count
    for at in places[:count]:
        size = pixel_size(at) / 2 * (1.5 + (large - 1.5) * rng.random() ** 4)
        turn, k = Euler(rng.uniform(0, 6.28, 3)).to_matrix(), len(pts)
        pts += [at + turn @ v * size for v in shape]
        faces += [tuple(k + i for i in f) for f in sides]
    mesh = bpy.data.meshes.new('Dust')
    mesh.from_pydata(pts, [], faces)
    mat = bpy.data.materials.new('Dust')
    mat.use_nodes = True
    s = mat.node_tree.nodes['Principled BSDF']
    s.inputs['Base Color'].default_value, s.inputs['Roughness'].default_value = (.8, .78, .75, 1), .35
    mesh.materials.append(mat)
    ob = put(bpy.data.objects.new('Dust', mesh))
    ob.visible_shadow = ob.visible_diffuse = ob.visible_glossy = False
    print(f'DUST {len(faces) // 8} flakes, all in the coloured light, which covers {share:.0%} of the picture. They are 1.5 to {large:.1f} pixels wide in the finished picture')


def halo(strength=.6, threshold=1.0, size=.5):
    """A soft glow round what is really bright. In the compositor, before the view's contrast."""
    scene = bpy.context.scene
    if scene.compositing_node_group:
        print('LOOK OUT: the scene has a compositor of its own, so the halo is not added. Put a Glare node set to Fog Glow behind its Render Layers')
        return
    tree = bpy.data.node_groups.new('Glow', 'CompositorNodeTree')
    tree.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    pic, glow, out = (tree.nodes.new(k) for k in ('CompositorNodeRLayers', 'CompositorNodeGlare', 'NodeGroupOutput'))
    for name, v in (('Type', 'Fog Glow'), ('Quality', 'High'), ('Threshold', threshold), ('Strength', strength), ('Size', size)):
        glow.inputs[name].default_value = v
    tree.links.new(pic.outputs['Image'], glow.inputs['Image'])
    tree.links.new(glow.outputs['Image'], out.inputs[0])
    scene.compositing_node_group = tree


def grade(look='AgX - Medium High Contrast'):
    """The colour finish: deeper blacks and richer colours."""
    if bpy.context.scene.view_settings.view_transform == 'AgX':
        bpy.context.scene.view_settings.look = look


def mirrored(room, eye, at):
    """The place on the floor where the camera sees this point upside down, or None."""
    under = room.hit(eye, -UP) or room.hit(Vector(at), -UP)
    if not under:
        return None
    z = under[0].z
    a, b = eye[2] - z, max(.01, at.z - z)
    return Vector((eye[0] + (at.x - eye[0]) * a / (a + b), eye[1] + (at.y - eye[1]) * a / (a + b), z)) if a > 0 else None


# ---- all together --------------------------------------------------------------------------------------------------------------------

def hall(shapes=((1.1, 2.6), (1.1, 2.6)), wide=6.0, long_=10.0, tall=4.2, dark=1.0):
    """A plain hall with openings in its right wall, and a camera. For trying things out."""
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)

    def paint(name, colour, rough):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        s = mat.node_tree.nodes['Principled BSDF']
        s.inputs['Base Color'].default_value, s.inputs['Roughness'].default_value = (*(c * dark for c in colour), 1), rough
        return mat

    def box(name, low, high, mat):
        x, y, z = zip(low, high)
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([(a, b, c) for c in z for b in y for a in x], [], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (1, 3, 7, 5), (3, 2, 6, 7), (2, 0, 4, 6)])
        mesh.materials.append(mat)
        return put(bpy.data.objects.new(name, mesh))
    wall, floor, t, x = paint('Wall', (.20, .185, .17), .9), paint('Floor', (.20, .17, .15), .6), .35, wide / 2
    box('Floor', (-x - t, -t, -.2), (x + t, long_ + t, 0), floor)
    box('Ceiling', (-x - t, -t, tall), (x + t, long_ + t, tall + .2), wall)
    box('Wall behind', (-x - t, -t, 0), (x + t, 0, tall), wall)
    box('Wall ahead', (-x - t, long_, 0), (x + t, long_ + t, tall), wall)
    box('Left wall', (-x - t, 0, 0), (-x, long_, tall), wall)
    y = 0.0
    for i, (w, h) in enumerate(shapes):
        m, sill = long_ * (i + 1) / (len(shapes) + 1), (tall - h) * .6
        box('Right wall', (x, y, 0), (x + t, m - w / 2, tall), wall)
        box('Below', (x, m - w / 2, 0), (x + t, m + w / 2, sill), wall)
        box('Above', (x, m - w / 2, sill + h), (x + t, m + w / 2, tall), wall)
        y = m + w / 2
    box('Right wall', (x, y, 0), (x + t, long_, tall), wall)
    cam = put(bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera')))
    cam.location, cam.data.lens = (-2.3, .35, 1.75), 21
    cam.rotation_euler = (Vector((1.0, 5.2, 1.35)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    scene = bpy.context.scene
    scene.camera, scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = cam, 1920, 1080, 100
    scene.world = scene.world or bpy.data.worlds.new('World')
    scene.world.use_nodes = True
    sky = scene.world.node_tree.nodes['Background']
    sky.inputs['Color'].default_value, sky.inputs['Strength'].default_value = (.35, .5, .8, 1), .5


def wash(room, lamp, land, strongest, to, leave=(), fix=False):
    """Lamps that put white light on the patch of a sun. fix: turns them down."""
    there, colour = sum(land, Vector()) / len(land), lamp.data.energy * strongest * abs(to.z)
    for ob in [ob for ob in lamps_on() if ob is not lamp and ob.data.type != 'SUN' and not ob.get('set by the script')]:
        up = beam(ob, there)
        if not up or room.hit(there + up[0] * .05, up[0], up[1] - .1):
            continue
        # an area lamp gives less to the side of where it points, and slanting light counts less on the floor, as it does for the sun above
        aimed = max(0.0, way_of(ob).dot(-up[0])) if ob.data.type == 'AREA' else 1.0
        white = ob.data.energy * aimed * abs(up[0].z) / ((pi if ob.data.type == 'AREA' else 4 * pi) * max(.3, up[1]) ** 2)
        if white > .05 * colour:
            part, mend = .03 * colour / white, fix and not named(ob, leave)
            print(f'LOOK OUT: your lamp "{ob.name}" puts white light on the patch, {white / colour:.0%} of what {lamp.name} gives there'
                  + (f'. Turned down from {ob.data.energy:.1f} to {ob.data.energy * part:.1f} watts; keep="{ob.name}" leaves it alone' if mend else ', left as it is' if fix else ''))
            if mend:
                ob.data = ob.data.copy()
                ob.data.energy *= part


def check(file, **o):
    """Measures a picture of the scene as it is now. Saves no scene."""
    scene, room = bpy.context.scene, Room()
    ours = [ob for ob in scene.objects if not ob.hide_render and (named(ob, o['glass'].split(',')) if 'glass' in o else 'light through the glass' in ob or ob.name.startswith('Stained glass'))]
    ours = ours or own_glass()
    if not ours:
        raise SystemExit('LOOK OUT: no coloured glass found in this scene. Name yours with glass=')
    wins = sorted((as_window(ob, scene.camera.matrix_world.translation) for ob in ours), key=in_view, reverse=True)
    lamps = [ob for ob in lamps_on() if ob.visible_diffuse]
    lamp = next((ob for ob in lamps if ob.get('for the glass')), None) or max(lamps, key=lambda ob: np.prod(shines_through(room, ob, wins[:4])), default=None)
    if not lamp:
        raise SystemExit('LOOK OUT: no lamp or sun is on in this scene')
    print(f'CHECK of {len(ours)} pieces of coloured glass with the light of {lamp.name}. No scene is saved')
    lit, glass, land = where_lit(room, lamp, {ob.name for ob in ours})
    print(f'PATCH fills {lit.mean():.1%} of the picture, the glass {glass.mean():.1%}')
    if os.path.isfile(file):
        im = bpy.data.images.load(file, check_existing=False)
        im.colorspace_settings.name = 'Non-Color'
        px = np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], -1)[..., :3]
        print(f'PICTURE {file} was there already ({time.strftime("%d %b %H:%M", time.localtime(os.path.getmtime(file)))}) and is measured')
        if os.path.getmtime(file) < os.path.getmtime(bpy.data.filepath):
            print('LOOK OUT: this picture is older than the scene. Give check= a new name to have it rendered again')
    else:
        scene.render.engine = 'CYCLES'
        px = shoot(file, int(o.get('samples', scene.cycles.samples)), scene.render.resolution_percentage * float(o.get('size', 100)) / 100)
    if lamp.data.type == 'SUN' and land:
        wash(room, lamp, land, max(ob.get('light through the glass', .2) for ob in ours), way_of(lamp))
    got = measure(px, lit, glass)
    report(got, any(is_fog(ob) and not ob.hide_render for ob in scene.objects if ob.type == 'MESH'), scene.get('tint before the glass'))
    return dict(measured=got, lit=lit, glass=glass, sun=lamp, windows=wins)


def make(out, **o):
    """Everything, in order. Returns what it found and set, for tests."""
    scene = bpy.context.scene
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    fix, number = o.get('fix') != 'no', lambda name, other: float(o.get(name, other))
    if not [ob for ob in bpy.data.objects if ob.type == 'MESH' and len(ob.data.polygons) > 0 and ob.name != 'Cube']:
        print('EMPTY FILE: building a plain hall')
        hall()
    if not scene.camera:
        raise SystemExit('LOOK OUT: the scene has no camera. Place one so that it sees the glass, or the place where its light lands, and run again')
    scene.render.engine = 'CYCLES'
    scene.cycles.use_denoising = scene.cycles.volume_biased = True
    scene.cycles.transparent_max_bounces = max(16, scene.cycles.transparent_max_bounces)
    room = Room()
    eye, bright = scene.camera.matrix_world.translation.copy(), 2 ** scene.view_settings.exposure
    better, leave = set(filter(None, o.get('better', '').split(','))), list(filter(None, o.get('keep', '').split(',')))
    better |= {'walls', 'cold', 'dust', 'halo', 'grade'} if 'all' in better else set()
    small, share = os.path.splitext(out)[0], max(1, round(16000 / scene.render.resolution_x))
    for one in leave:
        if not any(named(ob, [one]) for ob in scene.objects):
            print(f'LOOK OUT: keep={one} fits no object of this scene')
    px = shoot(small + '-before.exr', 64, 48000 / scene.render.resolution_x, True)            # how dark and how tinted the room is by itself
    before, shade = developed(px), float(np.percentile(px @ np.array([.2126, .7152, .0722], np.float32), 25)) * bright
    shade = min(DARK[2], max(DARK[0], DARK[1] * shade ** .5))

    # 1. the glass: what is there already, or new panes in the windows
    names = o['glass'].split(',') if o.get('glass', 'new') != 'new' else None
    own = [] if o.get('glass') == 'new' or 'image' in o and not names else own_glass(names)
    if names and not own:
        raise SystemExit(f'LOOK OUT: no object is called {o["glass"]}. There are: ' + ', '.join(ob.name for ob in scene.objects if ob.type == 'MESH')[:600])
    if own:
        wins = sorted((as_window(ob, eye) for ob in own), key=in_view, reverse=True)
        spots = [p[0] for p in (room.hit(eye, d, 40) for d in sphere(3000)) if p]
        low, high = (Vector(v) for v in np.percentile(np.array([tuple(p) for p in spots]), (1, 99), axis=0))
        print(f'GLASS that is already here: {", ".join(ob.name for ob in own)}')
    else:
        wins, low, high = find_windows(room, eye, o.get('doors') == 'yes')
        if 'window' in o and wins:
            want = Vector([float(v) for v in o['window'].split(',')])
            wins = [min(wins, key=lambda w: (w['at'] - want).length)]
        if not wins:
            raise SystemExit('LOOK OUT: no coloured glass and no window found. Name your glass with glass=, or give this script a window: it looks from the camera for '
                             'holes in flat, upright walls with open air behind them. Hide anything solid that stands within 2 m outside the hole')
        wins.sort(key=in_view, reverse=True)
        print(f'ROOM {high.x - low.x:.1f} x {high.y - low.y:.1f} x {high.z - low.z:.1f} m, {len(wins)} windows')
        clear = None                                         # ordinary glass stops the sun
        for name in sorted({n for w in wins for n in w['old']}):
            for slot in bpy.data.objects[name].material_slots:
                if is_glass(slot.material):
                    print(f'LOOK OUT: {slot.material.name} on {name} is in the way of the sun' + (', made clear' if fix else ''))
                    if fix:
                        slot.link = 'OBJECT'
                        slot.material = clear = clear or clear_material()
    room.look_again()

    # 2. the light: one that shines through already, or a new one
    lamp, to, kept = None, None, False
    if 'to' not in o:
        tried = [(shines_through(room, ob, wins[:4]), ob) for ob in lamps_on()]
        tried = [t for t in tried if t[0][0] > .3 and t[0][1] > .25]
        for t in list(tried):
            why = spoils(t[1], wins[0]['at'])
            if named(t[1], leave):                           # it stays as it is, so the glass gets a light of its own
                tried.remove(t)
            elif why:
                print(f'LOOK OUT: your lamp "{t[1].name}" behind the glass is {why}' + (', switched off. A small one takes its place' if fix else ''))
                if fix:
                    t[1].hide_render = True
                    tried.remove(t)
        if tried:
            got, lamp = max(tried, key=lambda t: t[0][0] * t[0][1] * (t[1].data.type == 'SUN' or min(1, t[1].data.energy / 50)))
            kept, up = True, beam(lamp, wins[0]['at'])
            to = -up[0] if up else way_of(lamp)
            print(f'LIGHT {lamp.name} is kept: it reaches {got[0]:.0%} of the glass and {got[1]:.0%} of what comes through lands in the picture')
    outdoors = not own or wins[0]['flat'] and room.hit(wins[0]['at'] - wins[0]['into'] * .3, -wins[0]['into'] + UP * .7, 60) is None
    if not lamp:
        if 'to' in o:
            to = (Vector([float(v) for v in o['to'].split(',')]) - wins[0]['at']).normalized()
        else:
            points, through, seen, to = max((best_way(room, w, 200.0 if outdoors else 1.0) for w in wins[:3]), key=lambda g: g[0])
            print(f'LIGHT comes down at {degrees(asin(-to.z)):.0f} degrees, through {through:.0%} of the glass, {seen:.0%} of it lands in the picture')
            if seen < .3:
                print('LOOK OUT: this camera hardly sees where the colours land. Turn it towards the floor beside the glass, or set to=')
        for s in [ob for ob in lamps_on() if ob.data.type == 'SUN'] if outdoors else ():
            stays = not fix or named(s, leave)
            print(f'LOOK OUT: your sun "{s.name}" does not shine in through the coloured glass of this picture' + (', left as it is' if stays else f'. Switched off; a new sun, "Sun for the room", takes its place. keep="{s.name}" leaves it on'))
            s.hide_render = not stays
        if outdoors:
            lamp = add_sun('Sun for the room', to, wins[0]['at'], 60, number('angle', .5))
        else:                                                # a small spot lamp behind the glass
            behind = room.hit(wins[0]['at'] - to * .3, -to, 3)
            away = min(3.0, (behind[0] - wins[0]['at']).length - .1) if behind else 3.0
            lamp = add_sun('Lamp for the glass', to, wins[0]['at'] - to * away, 200, .5)
            lamp.data.type = 'SPOT'
            lamp.data.energy, lamp.data.spot_size, lamp.data.spot_blend, lamp.data.shadow_soft_size = 200, min(2.0, 3 * max(w['wide'] + w['tall'] for w in wins[:1]) / away), .6, .01 * away
        scene.view_layers[0].update()
    is_sun = lamp.data.type == 'SUN'

    # 3. the switch: the camera keeps the glass, the light gets the colour
    glow = 'sky' if o.get('glow') == 'sky' else number('glow', GLOW if not own else 0) / bright
    if own:
        for i, w in enumerate(wins):
            if ('main' in o or 'image' in o) and w['flat'] and len(w['glass'].data.polygons) < 7:   # one sheet: panes are drawn on it
                w['glass'].hide_render, mains = True, o.get('main', 'blue').split(',')
                glaze([w], [mains[i % len(mains)]], o.get('kind', KIND), number('pane', 0) or None, number('lead', 0) or None, number('deep', DEEP),
                      'sky' if glow == 'sky' else number('glow', GLOW) / bright, o.get('switch', 'camera'), o.get('bands') or bars_that_show(w, to, eye), number('clear', 0), o.get('image'), i + 1)
                continue
            if 'main' in o:                                  # clear panes get colours
                mains = o['main'].split(',')
                w['light'] = colour_panes(w['glass'], mains[i % len(mains)], number('clear', 0), number('deep', DEEP), 'sky' if glow == 'sky' else number('glow', GLOW) / bright, 7 + i)
                continue
            if o.get('switch') != 'ordinary':
                let_light_through(w['glass'], to, number('deep', DEEP), o.get('switch'), 0.0 if glow == 'sky' else glow, number('more', 1))
            c = mean_colour(colour_socket(w['glass'].material_slots[0].material, True))
            w['light'] = max(.02, sum(v ** number('deep', DEEP) for v in c) / 3)
    else:
        main = o['main'].split(',') if 'main' in o else ['blue+gold+ruby'] if len(wins) == 1 and o.get('kind', KIND) != 'panes' else list(ORDER)
        glaze(wins, main, o.get('kind', KIND), number('pane', 0) or None, number('lead', 0) or None, number('deep', DEEP), glow, o.get('switch', 'camera'),
              o.get('bands') or bars_that_show(wins[0], to, eye), number('clear', 0), o.get('image'))

    # 4. darker walls and a wet floor, before the light is measured
    if better & {'walls', 'wet'}:
        faces, ground = big_surfaces(room, eye, low, high, leave)
        if 'walls' in better:
            darker(faces, number('walls', WALLS))
            print(f'WALLS, floor and ceiling keep {number("walls", WALLS):.0%} of their brightness: {", ".join(faces)}')
        if 'wet' in better:
            at = mirrored(room, eye, wins[0]['at'])
            floors = [n for n, c in faces.items() if c[0] > 20]
            if at and floors:
                wet(floors, at, ground=ground)
                print(f'WET floor: {", ".join(floors)}, most of the water at {tuple(round(v, 1) for v in at)}, where the glass is mirrored')
    if 'grade' in better:
        grade()
    room.look_again()

    # 5. how strong the light has to be: a quick small picture without fog, and only this light on
    ours = {w['glass'].name for w in wins}
    fogs = [ob for ob in scene.objects if ob.type == 'MESH' and not ob.hide_render and is_fog(ob)]
    lit, glass, land = where_lit(room, lamp, ours)
    print(f'PATCH fills {lit.mean():.1%} of the picture, the glass {glass.mean():.1%}')
    if lit.sum() < 40:
        print('LOOK OUT: almost none of the coloured patch is in the picture')
    rest = [ob for ob in lamps_on() if ob is not lamp]
    alone = None                                             # the light of this lamp alone, at the strength it ends with
    if 'strength' in o:
        lamp.data.energy = number('strength', 60)
    elif lit.sum() >= 10:
        for ob in fogs + rest:
            ob.hide_render = True
        px = shoot(small + '-light.exr', 32, share, True)
        lamp.hide_render = True                              # what glows by itself: panes, candles, street lamps
        glows = shoot(small + '-light.exr', 32, share, True)
        lamp.hide_render = False
        for ob in fogs + rest:
            ob.hide_render = False
        got, want = float(np.percentile(px[spread(lit, px.shape)].max(axis=1), 75)) * bright, number('floor', FLOOR)
        if kept and not is_sun and 'floor' not in o:
            print(f'LIGHT the patch has a light value of {got:.2f} (best near {want:g}); {lamp.name} is yours and stays at {lamp.data.energy:.0f} watts. floor=1 sets it for you')
        elif kept and not fix:
            print(f'LOOK OUT: the patch has a light value of {got:.2f}; best near {want:g}')
        else:
            was, lamp.data.energy = lamp.data.energy, min(5000 if is_sun else 1e5, max(.5, lamp.data.energy * want / max(got, 1e-4)))
            alone = np.maximum(px - glows, 0) * lamp.data.energy / was
            print(f'LIGHT {lamp.name}: strength {lamp.data.energy:.0f}. At {was:.0f} the patch had a light value of {got:.2f}, wanted {want:g}')
    if land and is_sun:
        wash(room, lamp, land, max(w['light'] for w in wins), to, leave, fix)
    if not is_sun and lamp.data.type != 'AREA':
        away = (lamp.matrix_world.translation - wins[0]['at']).length
        if lamp.data.shadow_soft_size > .04 * away:
            print(f'LOOK OUT: {lamp.name} is {lamp.data.shadow_soft_size * 100:.0f} cm in radius, so the coloured patch is soft. {away:.1f} cm draws the shape of the glass')

    # 6. the air and the dark side. Light adds up: each lamp is measured by itself in a small picture, and its strength is worked out from that
    density, rays, fill, watts = None, None, None, 0.0
    if fogs:
        air = next((n for f in fogs for m in f.data.materials for n in m.node_tree.nodes if n.type in ('VOLUME_SCATTER', 'PRINCIPLED_VOLUME')), None)
        density = air.inputs['Density'].default_value if air else .03
        print(f'FOG {fogs[0].name} is kept, density {density:g}')
    elif o.get('fog', 'no') != 'no':
        deep = view_length(room)
        density = min(.07, max(.01, HAZE / deep)) if o['fog'] == 'auto' else number('fog', .05)
        ends = [Vector(low), Vector(high)] + [w['at'] - w['into'] * .15 for w in wins]
        fogs = [fog_box([min(e[i] for e in ends) - .1 for i in range(3)], [max(e[i] for e in ends) + .1 for i in range(3)], density)]
        print(f'FOG density {density:.3f}, for a camera that looks through {deep:.1f} m of air')
    if density and is_sun and fix and o.get('rays') != 'one':
        w = wins[0]
        one = 4 * pi / (w['light'] * density * min(w['wide'], w['tall']) * bright)   # the strength for air=1
        rays = add_sun('Sun for the air', to, w['at'], number('airstrength', 0) or min(5000, (.25 if o.get('air', 'auto') == 'auto' else number('air', 1)) * one), degrees(lamp.data.angle), lamp.data.color)
        rays.visible_diffuse = rays.visible_glossy = rays.visible_transmission = False
        lamp.visible_volume_scatter = False
    if 'fill' in o or 'cold' in better:
        watts = 5 * (high.x - low.x) * (high.y - low.y) / bright if o.get('fill', 'auto') == 'auto' else number('fill', 0)
        fill = add_fill(low, high, eye, (low + high) / 2, watts, (.42, .60, 1) if 'cold' in better else (.75, .85, 1))
        fill['set by the script'] = True
    whole, rest, lum = None, ~(lit | glass), lambda c: c @ np.array([.2126, .7152, .0722], np.float32)
    if rays or fill or lit.any():
        parts, extra = [], [ob for ob in (rays, fill) if ob]
        for on in [None] + extra:
            for ob in extra:
                ob.hide_render = ob is not on
            parts.append(shoot(small + '-light.exr', 64, share, True))
        for ob in extra:
            ob.hide_render = False
        whole, rest, lit_, glass_ = parts[0], spread(rest, parts[0].shape), spread(lit, parts[0].shape), spread(glass, parts[0].shape)
    if rays:
        beams = np.maximum(parts[1] - parts[0], 0)
        peak = beams.max(axis=2)
        seen = rest & (peak > .25 * np.percentile(peak[rest], 95))
        now = float(np.median(peak[seen])) * bright if seen.any() else 0.0
        veil = float(np.median(lum(beams)[lit_]) / max(1e-6, np.median(lum(whole)[lit_]))) if lit_.any() else 0.0
        if 'airstrength' not in o and o.get('air', 'auto') == 'auto' and now > 1e-4:
            part = min(RAYS / now, VEIL / max(veil, 1e-6), 5000 / rays.data.energy)
            rays.data.energy *= part
            beams, now, veil = beams * part, now * part, veil * part
        whole = whole + beams
        print(f'RAYS have a sun of their own, "{rays.name}", that lights only the air: strength {rays.data.energy:.0f}, which is air={rays.data.energy / one:.3f}. In the picture the lit air has a light value of {now:.2f}')
        if veil > .5:
            print(f'LOOK OUT: the lit air in front of the patch is {veil:.0%} as bright as the patch itself, so the colours look pale. Lower air=')
    look = lambda part: developed(whole - (1 - part) * alone if alone is not None else whole)
    if alone is not None and 'floor' not in o and fix and lit.any():
        there = spread(lit, whole.shape)
        shown = lambda part: look(part)[there]
        own_light = shown(0).min(axis=1) > .8                # burnt out without this lamp: a candle in front of the patch
        part, fits = 1.0, lambda c: not len(c) or (c.min(axis=1) > .8).mean() <= .01 and 255 * lum(c).mean() <= PATCH
        while part > .42 and not fits(shown(part)[~own_light]):
            part *= .97
        lamp.data.energy *= part
        whole = whole - (1 - part) * alone
        print(f'FLOOR the patch gets a light value of {FLOOR * part:.2f} (floor={FLOOR * part:.2f}): {lamp.name} at {lamp.data.energy:.0f}' + ('. Brighter, its colours would turn pale' if part < 1 else ''))
        alone = None
    if fill:
        each = np.maximum(parts[-1] - parts[0], 0) / max(watts, 1e-6)
        dark = lambda watt: float(np.percentile(lum(whole + each * watt)[rest], 25)) * bright
        if o.get('fill', 'auto') == 'auto':
            a, b = 0.0, watts * 20
            for _ in range(30):
                a, b = ((a + b) / 2, b) if dark((a + b) / 2) < shade else (a, (a + b) / 2)
            fill.data.energy = watts = b if b > .5 else 0.0
        whole = whole + each * watts
        print(f'FILL lamp of {watts:.0f} watts: the darkest quarter of the room gets a light value of {dark(0):.3f} (black: under 0.01)')
    if whole is not None and lit.any():                      # what the picture will look like, before it is rendered
        m = measure(developed(whole), lit, glass)
        print(f'EXPECT a patch of {m["patch"]["bright"]} of 255 with colour {m["patch"]["colour"]:.2f}, {m["patch"]["burnt"]:.0%} burnt out' + (f'; the darkest quarter of the room at {m["rest"]["dark"]} or less' if 'rest' in m else ''))
    if 'dust' in better:
        dust(room, lamp, wins[:4], None if o.get('dust', 'auto') == 'auto' else int(number('dust', 0)))
    if 'halo' in better:
        halo()

    lamp['for the glass'] = True                             # for check=
    for w in wins:
        w['glass']['light through the glass'] = float(w['light'])
    was = measure(before, lit, glass).get('rest', {}).get('tint')
    if was is not None:
        scene['tint before the glass'] = was
    scene.cycles.samples = int(number('samples', 512))
    bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath(out))
    found = dict(windows=wins, sun=lamp, rays=rays, to=to, lit=lit, glass=glass, room=room, fogs=fogs, low=low, high=high)
    if 'picture' in o:
        found['measured'] = got = measure(shoot(o['picture'], scene.cycles.samples, scene.render.resolution_percentage * number('size', 100) / 100), lit, glass)
        report(got, bool(fogs), was)
    return found


if __name__ == '__main__':
    words = sys.argv[sys.argv.index('--') + 1:]
    given = dict(w.split('=', 1) for w in words if '=' in w)
    if 'check' in given:
        check(os.path.abspath(given.pop('check')), **given)
        raise SystemExit
    make(os.path.abspath(next(w for w in words if '=' not in w)), **given)
