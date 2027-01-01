"""Fine dust that hangs in a beam or under a lamp and glints where the light reaches it, for Blender 5.2.

In your own scene. It writes a new file and leaves yours alone:

    blender -b your_scene.blend -P dust_in_light.py -- out.blend picture=out.png

It finds the lamp or the sun that lights the air in front of the camera, works out how much dust that air needs and how large a speck has to be for this
picture, and adds one object, "Dust", that drifts by itself. Nothing has to be measured, named or keyed. All of these are optional:

    picture    a file to render to                          samples    512 when left out
    crop       auto, or left,bottom of a part (0 to 1): renders only 640 x 360 pixels of the picture, at its full size. This is the quick check
    amount     1 is the start; 2 is twice as many specks    seed       another number is another arrangement
    small      width of the smallest speck, in pixels of a picture 1920 wide (1.0; in a smaller film more, so that it is one real pixel)
    large      width of the largest (5.5); most are close to small
    bright     1 is the start; 2 is twice as bright. The specks get their light from copies of your lamps, dimmer or stronger
    light      names of the lamps that light the dust, a,b; left out: the strongest ones in the air you see
    speed      1 is the start: air that drifts 2.8 cm and turns over slowly every second; 0 stands still
    drift      x,y,z in metres a second (-0.022,0.012,0.014)
    wander     how far a speck strays from the drift, in the eddies of the air (0.9, that is up to about 20 cm; 0 is a straight line)
    loop       seconds: the movement repeats after this time without a jump (there is no drift then, only wandering)
    near       nothing nearer to the lens than this, in metres (0.8)
    moving     8: also renders that many pictures in a row of the crop, and checks that no speck jumps, pops or twinkles
    glass      keep: a window pane that stops the sun or a lamp stays as it is. Left out: it stops throwing a shadow, so that the light comes in
    room       window, lamp, torch or spot: the plain room for an empty file
    check      yes: only the checks, on a file that has its dust already. Nothing is changed or saved

More cinematic, only when asked for, because these change the picture around the dust. cinema=yes is all of them but focus:

    haze       auto, or a density: thin fog, so that the beam itself is seen (cinema=yes adds it only where there is none)
    walls      0 to 1: what the large surfaces keep of their colour (0.5)
    glow       0 to 1: glow round what is bright (0.6)      finish     yes: contrast and darker corners
    focus      f-stop, 1.4 for instance: the nearest specks turn into soft discs

LOOK OUT names what spoils the dust, CHANGED lists everything it did to your scene besides adding the dust. With no scene to open it builds a plain room first, so it also runs on an empty file:

    blender -b --factory-startup -P dust_in_light.py -- out.blend picture=out.png

It can also be imported: every step is a function. Metres throughout.
"""
import os
import sys
from math import cos, log2, pi, radians, sin, tan

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SMALL, LARGE, MANY_SMALL = 1.0, 5.5, 5.0                   # widths in 1/1920 of the picture; the higher the third, the fewer large ones
PER_SHARE = 7500.0                                         # specks that show, if the whole picture were lit air
FLOOR, LIFT, MORE = .06, 1.0, 28.0                         # in the bright part of the beam a small speck adds this much light, this many times what is behind it, and this many times its cube
MOST = .45                                                 # and never more than for this share: light on everything is no beam, and dust all over the picture is confetti
SHOWS = .15                                                # it shows where it adds at least this share
SKY, SKY_SEEN = .5, 175                                    # what is brighter than this behind the beam (light value; 0 to 255) is sky or a lit window: no dust is seen in front of it
BLOCKS = .2                                                # a flake takes this much from what is behind it, so that it does not shine in front of the sky
NEAR = .8                                                  # metres from the lens
WANDER, NOISE_SCALE, TURNOVER = .9, .9, .11                # how far a speck strays (times 0.2 m or so), how large the eddies are, how quickly they change
DRIFT, SPIN = (-.022, .012, .014), 1.5                     # metres a second; radians a second at most
COLOUR = (.36, .345, .32)                                  # not darker: below a third Cycles leaves the specks out of the denoiser's helper pictures, and it wipes them
LUMA = np.array((.2126, .7152, .0722))
CHANGED = []                                               # everything done to the scene besides adding the dust


# ---------------------------------------------------------------- looking at the scene

def surface(mat):
    """What light meets in this material: 'solid', 'clear' (it goes through, perhaps coloured), 'fog' or 'glass' (Cycles stops it, although the eye sees through)."""
    if not mat or not mat.node_tree:
        return 'solid'
    trees, seen = [mat.node_tree], []
    while trees:
        t = trees.pop()
        seen += t.nodes
        trees += [n.node_tree for n in t.nodes if n.type == 'GROUP' and n.node_tree]
    ends = [n for n in seen if n.type == 'OUTPUT_MATERIAL']
    if ends and all(n.inputs['Volume'].is_linked and not n.inputs['Surface'].is_linked for n in ends):
        return 'fog'
    kinds = {n.type for n in seen}
    if 'BSDF_TRANSPARENT' in kinds:
        return 'clear'
    if 'BSDF_GLASS' in kinds or 'BSDF_REFRACTION' in kinds:
        return 'glass'
    for n in seen:
        if n.type == 'BSDF_PRINCIPLED':
            if not n.inputs['Alpha'].is_linked and n.inputs['Alpha'].default_value < .5:
                return 'clear'
            if not n.inputs['Transmission Weight'].is_linked and n.inputs['Transmission Weight'].default_value > .5:
                return 'glass'
    return 'solid'


class Room:
    """Everything solid as search trees for rays, copies included. Blender's own scene.ray_cast walks past every leaf and candle with every ray, which takes
    minutes in a full scene."""
    def __init__(self, without=('Dust',)):
        graph, trees, boxes, self.parts, kinds, self.glass, self.panes = bpy.context.evaluated_depsgraph_get(), {}, [], [], {}, {}, False
        for i in graph.object_instances:
            ob = i.object
            if ob.type not in {'MESH', 'CURVE', 'SURFACE', 'FONT', 'META'} or not i.show_self or ob.hide_render or ob.display_type == 'BOUNDS':
                continue
            if ob.name.split('.')[0] in without or i.parent and i.parent.name.split('.')[0] in without:
                continue
            m = np.array(i.matrix_world)
            if abs(np.linalg.det(m[:3, :3])) < 1e-15:
                continue
            key = ob.name, ob.data.as_pointer(), i.is_instance
            if key not in trees:
                mesh, own = (ob.data, False) if ob.type == 'MESH' else (ob.to_mesh(), True)
                n = len(mesh.polygons) if mesh else 0
                slots, tree, looks = np.zeros(n, 'i'), None, []
                if n:
                    mesh.polygons.foreach_get('material_index', slots)
                    tree = BVHTree.FromPolygons([v.co[:] for v in mesh.vertices], [p.vertices[:] for p in mesh.polygons])
                    for s in ob.material_slots:
                        name = s.material.name if s.material else ''
                        kinds.setdefault(name, surface(s.material))
                        looks.append((name, kinds[name]))
                if own:
                    ob.to_mesh_clear()
                trees[key] = np.array(ob.bound_box), tree, slots, looks or [('', 'solid')], ob.visible_shadow
            box, tree, slots, looks, shades = trees[key]
            self.panes |= shades and any(k in ('clear', 'fog') for _, k in looks)
            if tree is None or all(k in ('clear', 'fog') for _, k in looks):
                continue
            corners = box @ m[:3, :3].T + m[:3, 3]
            back = i.matrix_world.inverted()
            boxes.append((corners.min(0) - 1e-4, corners.max(0) + 1e-4))
            self.parts.append((ob.name, tree, slots, looks, shades, i.matrix_world.copy(), back, back.to_3x3(), back.to_3x3().transposed()))
        if not boxes:
            sys.exit('STOP: nothing solid in this scene')
        self.low, self.high = np.array([b[0] for b in boxes]), np.array([b[1] for b in boxes])

    def cast(self, start, way, most=500.0, light=False):
        """The first solid thing on the way: (distance, name, slot, how it faces) or None. light=True asks as a lamp does: what casts no shadow lets it by."""
        a, w = np.asarray(start, float), np.asarray(way, float)
        with np.errstate(divide='ignore', invalid='ignore'):
            p, q = (self.low - a) / w, (self.high - a) / w
        enter, leave = np.nanmax(np.minimum(p, q), 1), np.nanmin(np.maximum(p, q), 1)
        some = np.flatnonzero((leave >= np.maximum(enter, 0)) & (enter < most))
        best, hit = most, None
        for k in some[np.argsort(enter[some])]:
            if enter[k] > best:
                break
            name, tree, slots, looks, shades, out, back, turn, tilt = self.parts[k]
            if light and not shades:
                continue
            here, there, gone = back @ Vector(start), turn @ Vector(way), 0
            while gone < 6:
                spot, face, index, _ = tree.ray_cast(here, there)
                if spot is None:
                    break
                slot = min(int(slots[index]), len(looks) - 1)
                far = ((out @ spot) - Vector(start)).length
                if looks[slot][1] in ('clear', 'fog') or looks[slot][1] == 'glass' and not light:
                    here, gone = spot + there.normalized() * 1e-4 * max(1, there.length), gone + 1
                    continue
                if far < best:
                    best, hit = far, (far, name, slot, (tilt @ face).normalized())
                    if light and looks[slot][1] == 'glass':
                        self.glass[name] = self.glass.get(name, 0) + 1
                break
        return hit


class Eye:
    """The camera at one moment: from places to the picture and back."""
    def __init__(self, scene):
        cam = scene.camera
        m = cam.matrix_world.normalized()
        self.eye, self.back, self.out = np.array(m.translation), np.array(m.inverted()), np.array(m.to_3x3())
        tr, _, bl, _ = cam.data.view_frame(scene=scene)
        self.low, self.size, self.deep = np.array(bl[:2]), np.array((tr - bl)[:2]), -bl.z
        r = scene.render
        self.wide, self.tall = r.resolution_x * r.resolution_percentage // 100, r.resolution_y * r.resolution_percentage // 100

    def where(self, spots):
        """Shares of the picture, 0 to 1 from the bottom left, and the depth."""
        p = np.asarray(spots) @ self.back[:3, :3].T + self.back[:3, 3]
        z = np.maximum(-p[:, 2], 1e-6)
        return (p[:, :2] / z[:, None] * self.deep - self.low) / self.size, -p[:, 2]

    def way(self, u, v):
        w = self.out @ np.array((self.low[0] + u * self.size[0], self.low[1] + v * self.size[1], -self.deep))
        return w / np.linalg.norm(w)

    def unit(self, far):
        """How wide 1/1920 of the picture's longer side is at this distance, in metres."""
        return far * max(self.size) / self.deep / 1920


def moments(scene, most=9):
    """Frames at which the camera is looked at: one when it stands still, else spread over the whole shot."""
    cam, now, first = scene.camera, scene.frame_current, None
    frames = sorted({round(f) for f in np.linspace(scene.frame_start, scene.frame_end, most)})
    poses = []
    for f in frames:
        scene.frame_set(f)
        poses.append(np.array(cam.matrix_world))
    scene.frame_set(now)
    if max(np.abs(p - poses[0]).max() for p in poses) < 1e-4:
        return [now]
    return frames


def air(room, view, near=NEAR, across=64, deep=4, seed=3):
    """Random places in the air the camera sees. Each stands for the same share of the picture, and for a piece of air as large as its weight."""
    r = np.random.default_rng(seed)
    down = max(8, round(across * view.tall / view.wide))
    spots, cells, weight, walls, ways = [], [], [], [], []
    for n in range(down * across):
        ways.append(view.way((n % across + r.random()) / across, (n // across + r.random()) / down))
        hit = room.cast(view.eye, ways[-1], 60.0)
        walls.append(hit[0] if hit else np.inf)
    ends = np.array(walls)
    most = 1.15 * float(np.quantile(ends[np.isfinite(ends)], .85)) if np.isfinite(ends).any() else 12.0
    walls = np.minimum(ends, most)                         # a view out of the window goes on for ever; the dust does not
    for j in range(down):
        for i in range(across):
            way, far = ways[j * across + i], walls[j * across + i]
            if far <= near * 1.5:
                continue
            slant = abs((view.back[:3, :3] @ way)[2])
            piece = view.size.prod() / view.deep ** 2 * slant ** 3 / across / down * (far ** 3 - near ** 3) / 3 / deep
            for k in range(deep):
                t = (near ** 3 + (k + r.random()) / deep * (far ** 3 - near ** 3)) ** (1 / 3)
                spots.append(view.eye + way * t)
                cells.append((j, i))
                weight.append(piece)
    return dict(spots=np.array(spots), cells=np.array(cells), weight=np.array(weight), grid=(down, across), walls=walls.reshape(down, across))


# ---------------------------------------------------------------- the light

def strength(ob):
    """Watts and colour of a lamp, with its exposure and a plain Emission node taken in."""
    d = ob.data
    colour, power = np.array(d.color[:]), d.energy * 2 ** getattr(d, 'exposure', 0)
    if d.use_nodes and d.node_tree:
        for n in d.node_tree.nodes:
            if n.type == 'EMISSION' and not n.inputs['Strength'].is_linked and not n.inputs['Color'].is_linked:
                power, colour = power * n.inputs['Strength'].default_value, colour * np.array(n.inputs['Color'].default_value[:3])
    return power, colour


def shine_on(ob, spots):
    """The light of one lamp at each place, in watts for each square metre facing it, as if nothing stood between. And the way to the lamp and its distance."""
    d, m = ob.data, ob.matrix_world
    ahead = np.array((m.to_3x3() @ Vector((0, 0, -1))).normalized())
    power, colour = strength(ob)
    power *= float(colour @ LUMA)
    if d.type == 'SUN':
        return np.full(len(spots), power), np.tile(-ahead, (len(spots), 1)), np.full(len(spots), 500.0)
    to = np.array(m.translation) - spots
    far = np.maximum(np.linalg.norm(to, axis=1), .05)
    to /= far[:, None]
    straight = np.clip(-(to @ ahead), 0, 1)
    if d.type == 'AREA':
        wide = max(d.size, d.size_y if d.shape in ('RECTANGLE', 'ELLIPSE') else d.size) / 2
        return power * straight / pi / (far ** 2 + wide ** 2), to, far
    got = power / 4 / pi / far ** 2
    if d.type == 'SPOT':
        edge = cos(d.spot_size / 2)
        soft = np.clip((straight - edge) / max(1e-4, (1 - edge) * d.spot_blend), 0, 1)
        got = got * soft * soft * (3 - 2 * soft)
    return got, to, far


def reaches(room, ob, spots, got, to, far):
    """The same light, but 0 where something stands between the place and the lamp."""
    got, gap = got.copy(), max(.02, getattr(ob.data, 'shadow_soft_size', 0) if ob.data.type in ('POINT', 'SPOT') else 0)
    floor = .002 * got.max() if len(got) else 0
    for i in np.flatnonzero(got > floor):
        hit = room.cast(spots[i], to[i], far[i], light=True)
        if hit and hit[0] < far[i] - gap:
            got[i] = 0
    got[got <= floor] = 0
    return got


def lamps_of(room, sample, only=None):
    """Which lamps light the air in view, strongest first: [(lamp, light at each place)]. Left out: those under a fifth of the strongest."""
    lamps = [o for o in bpy.context.scene.objects if o.type == 'LIGHT' and not o.hide_render and o.visible_get() and o.data.energy > 0 and o.name.split('.')[0] != 'Dust light']
    if only:
        lamps = [o for o in lamps if o.name in only]
    rough = []
    for ob in lamps:
        got, to, far = shine_on(ob, sample['spots'])
        rough.append((float(np.quantile(got, .97)), ob, got, to, far))
    rough.sort(key=lambda x: -x[0])
    found = []
    best = 0
    for top, ob, got, to, far in rough[:12]:
        if not only and top < .02 * best:
            break
        some, panes = np.arange(0, len(got), 6), sum(room.glass.values())
        if not reaches(room, ob, sample['spots'][some], got[some], to[some], far[some]).any() and not only and sum(room.glass.values()) == panes:
            continue
        found.append((ob, reaches(room, ob, sample['spots'], got, to, far)))
        best = max(best, top if found[-1][1].any() else 0)  # a lamp that is shut out does not make the others weak
    found = [(typical(e, sample), ob, e) for ob, e in found if e.any()]
    found.sort(key=lambda x: -x[0])
    return [(ob, e) for t, ob, e in found if only or t >= .2 * found[0][0]], [ob for _, ob, _ in found]


def at_share(values, weight, share):
    """The value that this share of the air stays under."""
    order = np.argsort(values)
    sums = np.cumsum(weight[order])
    return float(values[order][min(np.searchsorted(sums, share * sums[-1]), len(order) - 1)])


def typical(light, sample):
    """The light in the bright part of its beam: a tenth of the lit places are brighter."""
    return at_share(light[light > 0], sample['weight'][light > 0], .9)


def small_picture(wide=160, samples=48, denoise=True, bounces=None):
    """Renders the scene as it is now, small. Returns the light values, row 0 at the bottom."""
    scene = bpy.context.scene
    r, c, kind = scene.render, scene.cycles, scene.render.image_settings
    keep = [(r, k, getattr(r, k)) for k in ('engine', 'resolution_x', 'resolution_y', 'resolution_percentage', 'filepath', 'use_compositing', 'use_sequencer', 'film_transparent', 'use_border')]
    keep += [(c, k, getattr(c, k)) for k in ('samples', 'use_denoising', 'max_bounces')]
    keep += [(kind, k, getattr(kind, k)) for k in ('media_type', 'file_format', 'color_mode', 'color_depth')]
    path = os.path.join(bpy.app.tempdir, 'dust_look.exr')
    tall = max(8, round(wide * r.resolution_y / r.resolution_x))
    r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.use_border = 'CYCLES', wide, tall, 100, False
    r.filepath, r.use_compositing, r.use_sequencer, r.film_transparent = path, False, False, False
    c.samples, c.use_denoising, c.max_bounces = samples, denoise, c.max_bounces if bounces is None else bounces
    kind.media_type = 'IMAGE'
    kind.file_format, kind.color_mode, kind.color_depth = 'OPEN_EXR', 'RGB', '32'
    bpy.ops.render.render(write_still=True)
    values = pixels(path)
    for thing, k, v in keep:
        try:
            setattr(thing, k, v)
        except TypeError:                                  # a colour depth that belongs to another file type
            pass
    return values @ LUMA


def pixels(path):
    shot = bpy.data.images.load(str(path), check_existing=False)
    if not str(path).endswith('.exr'):
        shot.colorspace_settings.name = 'Non-Color'
    values, (wide, tall) = np.empty(len(shot.pixels), 'f'), shot.size
    shot.pixels.foreach_get(values)
    bpy.data.images.remove(shot)
    return values.reshape(tall, wide, -1)[..., :3].astype(float)


def let_through(room, view, sample, keys):
    """How much of the lamps' light comes through coloured panes, leaves and fog, 0 to 1. A ray can only tell that it is not stopped, so this is measured: small
    white cards are put in the lit air, rendered with the lamps and without them, and taken away again."""
    rows, cols = sample['grid']
    far = np.linalg.norm(sample['spots'] - view.eye, axis=1)
    lit = np.zeros(len(far))
    for lamp in keys:
        lit += reaches(room, lamp, sample['spots'], *shine_on(lamp, sample['spots']))
    cells = {(int(sample['cells'][k][0]), int(sample['cells'][k][1])): k for k in np.flatnonzero(lit > 0)}
    ways = np.array([view.way((i + .5) / cols, (j + .5) / rows) for j, i in cells])
    middle = view.eye + ways * far[list(cells.values())][:, None]
    wide = .45 * view.size[0] / view.deep / cols * far[list(cells.values())]
    side, up = view.out[:, 0], view.out[:, 1]
    corners = np.stack([middle + wide[:, None] * (a * side + b * up) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], 1).reshape(-1, 3)
    mesh, mat = bpy.data.meshes.new('Cards'), bpy.data.materials.new('Cards')
    mesh.from_pydata(corners.tolist(), [], [(4 * n, 4 * n + 1, 4 * n + 2, 4 * n + 3) for n in range(len(middle))])
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    t, white = Tree(mat.node_tree), (.8, .8, .8, 1)
    both = t.new('ShaderNodeMixShader', .5, t.new('ShaderNodeBsdfDiffuse', white).outputs[0], t.new('ShaderNodeBsdfTranslucent', white).outputs[0])
    t.new('ShaderNodeOutputMaterial', both.outputs[0])
    mesh.materials.append(mat)
    cards = bpy.data.objects.new('Cards', mesh)
    bpy.context.scene.collection.objects.link(cards)
    cards.visible_shadow = False
    shots = [small_picture(cols * 5, 64, False, 0)]
    was = [(o, o.hide_render) for o in keys]
    for o in keys:
        o.hide_render = True
    shots.append(small_picture(cols * 5, 64, False, 0))
    for o, hidden in was:
        o.hide_render = hidden
    bpy.data.objects.remove(cards)
    tall, broad = shots[0].shape
    got, ought = np.zeros(len(middle)), np.zeros(len(middle))
    for lamp in keys:
        e, to, away = shine_on(lamp, middle)
        ought += reaches(room, lamp, middle, e, to, away) * np.abs(to @ view.out[:, 2]) * .4 / pi
    for n, (j, i) in enumerate(cells):
        y, x = int((j + .5) * tall / rows), int((i + .5) * broad / cols)
        got[n] = np.median((shots[0] - shots[1])[max(0, y - 1):y + 2, max(0, x - 1):x + 2])
    some = ought > .2 * ought.max()
    return float(np.clip(np.median(got[some]) / np.median(ought[some]), .002, 1)) if some.sum() > 10 else 1.0


# ---------------------------------------------------------------- the dust

class Tree:
    """Short names for making and joining nodes."""
    def __init__(self, tree):
        self.t = tree

    def new(self, kind, *inputs, **values):
        n = self.t.nodes.new(kind)
        for k, v in values.items():
            setattr(n, k, v)
        for v, s in zip(inputs, [s for s in n.inputs if s.enabled]):
            if v is not None:
                self.join(v, s)
        return n

    def join(self, a, b):
        if hasattr(a, 'links'):
            self.t.links.new(a, b)
        else:
            b.default_value = a

    def maths(self, how, a, b=0.0, clamp=False):
        return self.new('ShaderNodeMath', a, b, operation=how, use_clamp=clamp).outputs[0]

    def vector(self, how, *inputs):
        return next(s for s in self.new('ShaderNodeVectorMath', *inputs, operation=how).outputs if s.enabled)

    def random(self, low, high, seed):
        vec = isinstance(low, tuple)
        n = self.new('FunctionNodeRandomValue', low, high, data_type='FLOAT_VECTOR' if vec else 'FLOAT')
        next(s for s in n.inputs if s.enabled and s.name == 'Seed').default_value = seed
        return next(s for s in n.outputs if s.enabled)


def flake_material():
    """Thin grey flakes: half lets the light through, half throws it back, with a little shine, so they flash as they turn. No light of their own.
    What is behind them stays nearly as bright as it is, so a speck in the shade is not a black dot in front of a lit wall."""
    mat = bpy.data.materials.new('Dust flake')
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    t = Tree(mat.node_tree)
    grey = (*COLOUR, 1)
    dull, through, shine = t.new('ShaderNodeBsdfDiffuse', grey), t.new('ShaderNodeBsdfTranslucent', grey), t.new('ShaderNodeBsdfGlossy', grey, .35)
    body = t.new('ShaderNodeMixShader', .5, dull.outputs[0], through.outputs[0])
    speck = t.new('ShaderNodeMixShader', .3, body.outputs[0], shine.outputs[0])
    t.new('ShaderNodeOutputMaterial', t.new('ShaderNodeAddShader', speck.outputs[0], t.new('ShaderNodeBsdfTransparent', (1 - BLOCKS,) * 3 + (1,)).outputs[0]).outputs[0])
    return mat


SLIDERS = [('Density', 'Float', 5.0), ('Small', 'Float', SMALL), ('Large', 'Float', LARGE), ('Speed', 'Float', 1.0), ('Wander', 'Float', WANDER), ('Drift', 'Vector', DRIFT),
           ('Near', 'Float', NEAR), ('Seed', 'Int', 0)]


def dust_tree(low, high, eye, unit, loop=0.0, **values):
    """The Geometry Nodes tree. unit: metres that 1/1920 of the picture is wide, one metre from the camera; eye: where the camera stood when that was measured."""
    tree = bpy.data.node_groups.new('Dust in the light', 'GeometryNodeTree')
    tree.is_modifier = True
    tree.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    for name, kind, value in SLIDERS:
        tree.interface.new_socket(name, in_out='INPUT', socket_type=f'NodeSocket{kind}').default_value = values.get(name, value)
    tree.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    t = Tree(tree)
    given = tree.nodes.new('NodeGroupInput').outputs
    size = tuple(b - a for a, b in zip(low, high))

    box = t.new('GeometryNodeVolumeCube')
    box.inputs['Min'].default_value, box.inputs['Max'].default_value = low, high
    spread = t.new('GeometryNodeDistributePointsInVolume')
    for name, value in (('Volume', box.outputs['Volume']), ('Density', given['Density']), ('Seed', given['Seed'])):
        t.join(value, spread.inputs[name])
    # each speck keeps its own number for the whole shot; size, angle and turning all hang on it
    numbered = t.new('GeometryNodeSetID')
    t.join(spread.outputs['Points'], numbered.inputs['Geometry'])
    t.join(t.new('GeometryNodeInputIndex').outputs[0], numbered.inputs['ID'])

    # movement: every speck follows slow, soft eddies that change by themselves, and all the air drifts a little
    clock, place = t.maths('MULTIPLY', t.new('GeometryNodeInputSceneTime').outputs['Seconds'], given['Speed']), t.new('GeometryNodeInputPosition').outputs['Position']
    eddies = t.new('ShaderNodeTexNoise', noise_dimensions='4D')
    eddies.inputs['Scale'].default_value, eddies.inputs['Detail'].default_value = NOISE_SCALE, 1.5
    if loop:                                               # walk a circle through the noise instead of a line: it ends where it began
        turn, r = t.maths('MULTIPLY', clock, 2 * pi / loop), TURNOVER * loop / 2 / pi
        t.join(t.maths('MULTIPLY', t.maths('COSINE', turn), r), eddies.inputs['W'])
        t.join(t.vector('ADD', place, t.new('ShaderNodeCombineXYZ', 0.0, 0.0, t.maths('MULTIPLY', t.maths('SINE', turn), r / NOISE_SCALE)).outputs[0]), eddies.inputs['Vector'])
    else:
        t.join(place, eddies.inputs['Vector'])
        t.join(t.maths('MULTIPLY', clock, TURNOVER), eddies.inputs['W'])
    stray = t.new('ShaderNodeVectorMath', t.vector('SUBTRACT', eddies.outputs['Color'], (.5, .5, .5)), given['Wander'], operation='SCALE').outputs[0]
    gone = (0, 0, 0) if loop else t.new('ShaderNodeVectorMath', given['Drift'], clock, operation='SCALE').outputs[0]
    # what drifts out on one side of the box comes in on the other
    air_ = t.vector('WRAP', t.vector('ADD', place, gone), high, low)
    fade = lambda value, a, b: t.new('ShaderNodeMapRange', value, a, b, 0.0, 1.0, interpolation_type='SMOOTHSTEP').outputs['Result']
    # how near the side it is, before it strays: at the moment it changes sides it has no width, so nobody sees the jump
    x, y, z = t.new('ShaderNodeSeparateXYZ', t.vector('MINIMUM', t.vector('SUBTRACT', air_, low), t.vector('SUBTRACT', high, air_))).outputs
    kept = t.new('GeometryNodeStoreNamedAttribute', data_type='FLOAT', domain='POINT')
    t.join(numbered.outputs['Geometry'], kept.inputs['Geometry'])
    t.join('inside', kept.inputs['Name'])
    t.join(fade(t.maths('MINIMUM', t.maths('MINIMUM', x, y), z), .02, min(.35, .2 * min(size))), next(i for i in kept.inputs if i.enabled and i.name == 'Value'))
    move = t.new('GeometryNodeSetPosition')
    t.join(kept.outputs['Geometry'], move.inputs['Geometry'])
    t.join(t.vector('ADD', stray, air_), move.inputs['Position'])

    # a speck shrinks to nothing before it comes too near the lens or reaches the side of the box, so none ever pops in or out
    lens = t.new('GeometryNodeObjectInfo', transform_space='RELATIVE')
    t.join(t.new('GeometryNodeInputActiveCamera').outputs[0], lens.inputs['Object'])
    here = t.new('GeometryNodeInputPosition').outputs['Position']
    clear = fade(t.vector('DISTANCE', here, lens.outputs['Location']), given['Near'], t.maths('MULTIPLY', given['Near'], 2.0))
    inside = t.new('GeometryNodeInputNamedAttribute', data_type='FLOAT')
    inside.inputs['Name'].default_value = 'inside'
    clear = t.maths('MULTIPLY', clear, next(o for o in inside.outputs if o.enabled and o.name == 'Attribute'))

    # many small ones, a few large, all measured on the picture: width in 1/1920 of it, at the distance the speck has from the camera
    wide = t.maths('ADD', given['Small'], t.maths('MULTIPLY', t.maths('POWER', t.random(0.0, 1.0, 6), MANY_SMALL), t.maths('SUBTRACT', given['Large'], given['Small'])))
    radius = t.maths('MULTIPLY', t.maths('MULTIPLY', wide, clear), t.maths('MULTIPLY', t.vector('DISTANCE', here, eye), unit / 2))
    # each turns at its own pace
    pace = t.random((-SPIN,) * 3, (SPIN,) * 3, 5)
    if loop:                                               # whole turns only
        step = 2 * pi / loop
        pace = t.vector('SNAP', t.vector('ADD', pace, (step / 2,) * 3), (step,) * 3)
    turn = t.vector('ADD', t.random((0, 0, 0), (2 * pi,) * 3, 4), t.new('ShaderNodeVectorMath', pace, clock, operation='SCALE').outputs[0])
    flake, thin = t.new('GeometryNodeMeshIcoSphere'), t.new('GeometryNodeTransform')
    flake.inputs['Radius'].default_value, flake.inputs['Subdivisions'].default_value = 1, 1
    t.join(flake.outputs['Mesh'], thin.inputs['Geometry'])
    thin.inputs['Scale'].default_value = (1, .7, .16)
    put, skin = t.new('GeometryNodeInstanceOnPoints'), t.new('GeometryNodeSetMaterial')
    for name, value in (('Points', move.outputs['Geometry']), ('Instance', thin.outputs['Geometry']), ('Rotation', t.new('FunctionNodeEulerToRotation', turn).outputs[0]), ('Scale', radius)):
        t.join(value, put.inputs[name])
    t.join(put.outputs['Instances'], skin.inputs['Geometry'])
    skin.inputs['Material'].default_value = flake_material()
    t.join(skin.outputs['Geometry'], tree.nodes.new('NodeGroupOutput').inputs[0])
    return tree


def add_dust(low, high, eye, unit, density, loop=0.0, **sliders):
    """The object "Dust". It is seen by the camera only: no shadows, nothing in mirrors, nothing scattered on to the walls."""
    ob = bpy.data.objects.new('Dust', bpy.data.meshes.new('Dust'))
    bpy.context.scene.collection.objects.link(ob)
    mod = ob.modifiers.new('Dust', 'NODES')
    mod.node_group = dust_tree(low, high, eye, unit, loop, Density=density, **sliders)
    ob.visible_shadow = ob.visible_diffuse = ob.visible_glossy = ob.visible_transmission = ob.visible_volume_scatter = False
    bpy.context.view_layer.update()
    return ob


def specks(ob):
    """Where each speck is now, and how wide, by its number: places (n, 3) and widths (n,) in metres."""
    places, wide = [], []
    for i in bpy.context.evaluated_depsgraph_get().object_instances:
        if i.is_instance and i.parent and i.parent.original == ob:
            m = i.matrix_world
            places.append(m.translation[:])
            wide.append(2 * m.col[0].xyz.length)
    return np.array(places).reshape(-1, 3), np.array(wide)


def link_state(collection, ob, state):
    if ob.name not in collection.objects:
        collection.objects.link(ob)
    k = list(collection.objects).index(ob)
    collection.collection_objects[k].light_linking.link_state = state


def light_only(ob, keys, bright=1.0):
    """The dust gets the light of the lamps in keys and of no other one: soft light would turn the specks in the dark half of the room into stars.
    bright: with anything but 1 the dust gets copies of these lamps, that many times as strong, which nothing else in the room receives."""
    scene = bpy.context.scene
    not_dust, only_dust, left_out = None, None, []
    for lamp in [o for o in scene.objects if o.type == 'LIGHT' or o.type == 'MESH' and glows(o)]:
        mine = lamp in keys
        old = lamp.light_linking.receiver_collection
        if mine and bright == 1:
            if old:
                link_state(old, ob, 'INCLUDE')
            continue
        if old:
            link_state(old, ob, 'EXCLUDE')
        else:
            if not_dust is None:
                not_dust = bpy.data.collections.new('Lights that leave the dust alone')
                link_state(not_dust, ob, 'EXCLUDE')
            lamp.light_linking.receiver_collection = not_dust
        left_out.append(lamp.name)
    if bright != 1:
        only_dust = bpy.data.collections.new('Lit by the dust lights')
        link_state(only_dust, ob, 'INCLUDE')
        for lamp in keys:
            twin = bpy.data.objects.new('Dust light', lamp.data.copy())
            scene.collection.objects.link(twin)
            twin.parent = lamp                             # it goes where the lamp goes
            twin.data.exposure = lamp.data.exposure + log2(bright)
            drive = twin.data.driver_add('energy').driver  # and does what the lamp does
            drive.type = 'AVERAGE'
            v = drive.variables.new()
            v.targets[0].id_type, v.targets[0].id, v.targets[0].data_path = 'LIGHT', lamp.data, 'energy'
            twin.light_linking.receiver_collection = only_dust
            twin.light_linking.blocker_collection = lamp.light_linking.blocker_collection
            twin.visible_camera = False
        CHANGED.append(f'{len(keys)} new lamp{"s" if len(keys) > 1 else ""} "Dust light", inside {", ".join(o.name for o in keys)}: they light nothing but the dust')
    if left_out:
        CHANGED.append(f'light linking: {len(left_out)} lamps and glowing things leave the dust alone, and light the room as before')


def glows(ob):
    for s in ob.material_slots:
        for n in (s.material.node_tree.nodes if s.material and s.material.node_tree else ()):
            if n.type == 'EMISSION' and (n.inputs['Strength'].is_linked or n.inputs['Strength'].default_value > 0):
                return True
            if n.type == 'BSDF_PRINCIPLED' and (n.inputs['Emission Strength'].is_linked or n.inputs['Emission Strength'].default_value > 0) and (
                    n.inputs['Emission Color'].is_linked or max(n.inputs['Emission Color'].default_value[:3]) > 0):
                return True
    return False


# ---------------------------------------------------------------- how much, how large, how bright

def plan(view, sample, light, behind, amount=1.0, bright=1.0):
    """How many specks each cubic metre needs, so that this picture shows the right number of them, and how much of the light the dust gets.
    Dust in the full light of the sun turns white, like snow; under a weak lamp it is not seen at all."""
    j, i = sample['cells'].T
    rows, cols = sample['grid']
    back = behind[(j + .5).astype(int) * behind.shape[0] // rows, (i + .5).astype(int) * behind.shape[1] // cols]
    # what a speck of one pixel adds: light x colour / pi, half of it lost by its angle, spread over the pixel it does not quite fill
    adds, lit = light * float(np.array(COLOUR) @ LUMA) / pi * .5 * .55, light > 0
    film = 2 ** bpy.context.scene.view_settings.exposure
    # dust made bright enough for the sky in the window would be snow everywhere else, so the sky does not count
    dull = lit & (back < SKY / film)
    dull = dull if sample['weight'][dull].sum() > .1 * sample['weight'][lit].sum() else lit
    # the brighter it is behind the speck, the less the film shows of what is added: that is what the cube is for. Not where everything is lit: it would be confetti
    beam = np.unique(j[lit] * cols + i[lit]).size < .8 * rows * cols
    b = min(at_share(back[dull], sample['weight'][dull], .5) * film, 1.0)
    bright = bright * (FLOOR + LIFT * b + beam * MORE * b ** 3) / film / at_share(adds[lit], sample['weight'][lit], .85)
    bright = 1.0 if .8 < bright < 1.25 else bright          # near enough: then the lamps themselves light the dust
    shows = lit & (adds * bright > SHOWS * back)
    cells = np.zeros((rows, cols))
    np.maximum.at(cells, (j, i), shows)
    share = float(cells.mean())
    calm = np.zeros((rows, cols))                          # where the dust can be judged: not in front of a window
    np.maximum.at(calm, (j, i), shows & dull)
    # for the number, the lit air in front of the sky counts too: the same dust hangs there
    filled = lit & (adds * bright > SHOWS * np.minimum(back, SKY / film))
    room, wide = float(sample['weight'][filled].sum()), np.unique(j[filled] * cols + i[filled]).size / rows / cols
    density = amount * PER_SHARE * min(wide, MOST) / room if room else 0.0
    return dict(density=density, share=share, wide=wide, air=room, bright=bright, shows=shows, cells=calm, lit=float(np.unique(j[lit] * cols + i[lit]).size / rows / cols))


def crop_of(plan_, view, wide=640, tall=360):
    """The part of the picture, 640 x 360 pixels, where most specks show: left, bottom, as shares."""
    cells = plan_['cells']
    rows, cols = cells.shape
    w, h = min(1, wide / view.wide), min(1, tall / view.tall)
    a, b = max(1, round(w * cols)), max(1, round(h * rows))
    total = np.pad(cells, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    sums = total[b:, a:] - total[:-b, a:] - total[b:, :-a] + total[:-b, :-a]
    j, i = np.unravel_index(int(np.argmax(sums)), sums.shape)
    return min(i / cols, 1 - w), min(j / rows, 1 - h)


def border(at=None, wide=640, tall=360):
    r = bpy.context.scene.render
    r.use_border = r.use_crop_to_border = at is not None
    if at is not None:
        full = r.resolution_x * r.resolution_percentage / 100, r.resolution_y * r.resolution_percentage / 100
        r.border_min_x, r.border_max_x = at[0], min(1, at[0] + wide / full[0])
        r.border_min_y, r.border_max_y = at[1], min(1, at[1] + tall / full[1])


# ---------------------------------------------------------------- checks

def lit_specks(ob, room, view, keys):
    """The specks that should show: lit, in the picture and with nothing in front. Their number, place in the picture and width in 1/1920 of it."""
    places, wide = specks(ob)
    uv, deep = view.where(places)
    k = np.flatnonzero((deep > 0) & (uv > 0).all(1) & (uv < 1).all(1) & (wide > 0))
    far = np.linalg.norm(places[k] - view.eye, axis=1)
    px = wide[k] / view.unit(far)
    k, far, px = k[px > .3], far[px > .3], px[px > .3]
    got = np.zeros(len(k))
    for lamp in keys:
        e, to, away = shine_on(lamp, places[k])
        got += reaches(room, lamp, places[k], e, to, away)
    free = got > 0
    for n in np.flatnonzero(free):
        hit = room.cast(view.eye, (places[k[n]] - view.eye) / far[n], far[n])
        free[n] = hit is None
    return k[free], uv[k[free]], px[free], got[free]


def stands_out(path, uv, view, at=None):
    """How much brighter, 0 to 255, each speck is in the finished picture than the picture round it. None for those outside the part that was rendered, or in
    front of the sky or a lit window."""
    grey = pixels(path) @ LUMA * 255
    tall, wide = grey.shape
    x, y = uv[:, 0] * view.wide, uv[:, 1] * view.tall
    if at is not None:
        x, y = x - round(at[0] * view.wide), y - round(at[1] * view.tall)
    x, y = np.floor(x).astype(int), np.floor(y).astype(int)
    inside = (x >= 6) & (y >= 6) & (x < wide - 6) & (y < tall - 6)
    out, top = np.full(len(uv), np.nan), np.full(len(uv), np.nan)
    for n in np.flatnonzero(inside):
        part = grey[y[n] - 6:y[n] + 7, x[n] - 6:x[n] + 7]
        ring = np.concatenate((part[0], part[-1], part[:, 0], part[:, -1]))
        top[n] = part[4:9, 4:9].max()
        out[n] = top[n] - np.median(ring) if np.median(ring) < SKY_SEEN else np.nan
    return out, top


def check_still(path, ob, room, view, keys, at=None, seen=None):
    k, uv, px, got = seen or lit_specks(ob, room, view, keys)
    out, top = stands_out(path, uv, view, at)
    there, lit = ~np.isnan(out), int((~np.isnan(top)).sum())
    n, shown, strong = int(there.sum()), int((out[there] > 8).sum()), int((out[there] > 40).sum())
    print(f'CHECK {n} lit specks in {"this part of " if at is not None else ""}the picture, those in front of the sky or a lit window left out: {shown} can be seen (8 of 255 brighter than what is round them), {strong} glint (40 or more)')
    if n < .1 * lit:
        print(f'LOOK OUT: {lit - n} of the {lit} lit specks stand in front of the sky, a lit window or a white wall, and nobody sees dust there. Turn the camera until the beam stands in front of something darker')
    if n:
        seen, white = shown / n, strong / n
        beside = np.array([stands_out(path, uv + np.array(d) / (view.wide, view.tall), view, at)[0] for d in ((14, 9), (-14, 9), (14, -9), (-14, -9))])
        false = float((beside[~np.isnan(beside)] > 8).mean()) if (~np.isnan(beside)).any() else 0
        if false > .15:                                    # stained glass, leaves or bricks are as uneven as dust: there it cannot be told apart
            calm = there & ~(np.nan_to_num(beside, nan=99) > 8).any(0)
            print(f'CHECK the background is patterned, {false:.0%} of the places beside the specks look like specks too. Judged: only the {calm.sum()} specks in front of something calm')
            if calm.sum() < 20:
                print('CHECK too few to judge: look at the picture at its full size, or name a calmer part of it with crop=')
                return dict(lit=n, shown=shown, strong=strong, out=out, px=px, got=got)
            seen, white = float((out[calm] > 8).mean()), float((out[calm] > 40).mean())
        print(f'CHECK {seen:.0%} can be seen and {white:.0%} glint: ' + ('TOO FAINT, 50 % or more should be seen: bright=2' if seen < .5 else 'LIKE SNOW, no more than 35 % should glint: bright=0.5' if white > .35 else 'good, 50 % or more and 35 % or less'))
    return dict(lit=n, shown=shown, strong=strong, out=out, px=px, got=got)


def check_moving(ob, frames):
    """Follows every speck over these frames, without rendering: does one jump, or pop in or out?"""
    scene, now, was, worst, pop = bpy.context.scene, bpy.context.scene.frame_current, None, 0.0, 0.0
    steps, count = [], set()
    for f in frames:
        scene.frame_set(f)
        view = Eye(scene)
        places, wide = specks(ob)
        uv, deep = view.where(places)
        px = wide / view.unit(np.linalg.norm(places - view.eye, axis=1))
        count.add(len(places))
        if was is not None and len(places) == len(was[0]):
            seen = (deep > 0) & (uv > 0).all(1) & (uv < 1).all(1) & (np.maximum(px, was[1]) > .3)
            step = np.linalg.norm((places - was[0])[seen], axis=1)
            steps.append(step)
            worst, pop = max(worst, float(step.max(initial=0))), max(pop, float(np.abs(px - was[1])[seen].max(initial=0)))
        was = places, px
    scene.frame_set(now)
    steps = np.concatenate(steps) if steps else np.zeros(1)
    fps = scene.render.fps / scene.render.fps_base
    print(f'MOVES half of the specks slower than {np.median(steps) * fps * 100:.1f} cm a second, the fastest {worst * fps * 100:.1f}; from one picture to the next a speck changes its width by {pop:.2f} pixels at most')
    print('CHECK no speck jumps, pops in or out: ' + ('good' if len(count) == 1 and worst * fps < .5 and pop < .5 else f'NOT TRUE, numbers {sorted(count)}'))
    return dict(speed=float(np.median(steps) * fps), fastest=worst * fps, pop=pop, count=sorted(count))


# ---------------------------------------------------------------- more cinematic

def trees_of(tree, done=None):
    done = done if done is not None else []
    if tree and tree not in done:
        done.append(tree)
        for n in tree.nodes:
            if n.type == 'GROUP':
                trees_of(n.node_tree, done)
    return done


def darken(room, view, keep=.5):
    """Large surfaces in the picture keep only this much of their colour, so that the specks stand against something dark."""
    share, across, down = {}, 48, 27
    for j in range(down):
        for i in range(across):
            hit = room.cast(view.eye, view.way((i + .5) / across, (j + .5) / down))
            if hit:
                slots = bpy.data.objects[hit[1]].material_slots
                if slots and slots[min(hit[2], len(slots) - 1)].material:
                    mat = slots[min(hit[2], len(slots) - 1)].material
                    share[mat] = share.get(mat, 0) + 1 / across / down
    done = []
    for mat in [m for m, s in share.items() if s > .05]:
        for tree in trees_of(mat.node_tree):
            for s in [n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED' and n.inputs['Emission Strength'].default_value * max(n.inputs['Emission Color'].default_value[:3]) == 0]:
                colour, t = s.inputs['Base Color'], Tree(tree)
                if colour.is_linked:
                    mix = tree.nodes.new('ShaderNodeMix')
                    mix.data_type, mix.blend_type = 'RGBA', 'MULTIPLY'
                    mix.inputs[0].default_value, mix.inputs[7].default_value = 1.0, (keep, keep, keep, 1)
                    tree.links.new(colour.links[0].from_socket, mix.inputs[6])
                    tree.links.new(mix.outputs[2], colour)
                else:
                    colour.default_value = (*(c * keep for c in colour.default_value[:3]), 1)
                done.append(mat.name)
    CHANGED.append(f'materials that keep {keep:g} of their colour: {", ".join(sorted(set(done)))}')


def has_fog():
    """True when something in this scene, or its world, fills the air with fog."""
    scene = bpy.context.scene
    mats = {s.material for o in scene.objects if not o.hide_render for s in o.material_slots if s.material and s.material.node_tree}
    trees = [m.node_tree for m in mats] + ([scene.world.node_tree] if scene.world and scene.world.node_tree else [])
    return any(n.type in ('OUTPUT_MATERIAL', 'OUTPUT_WORLD') and n.inputs['Volume'].is_linked for t in trees for n in t.nodes)


def haze(low, high, density=None):
    """One box of thin fog over all the air the camera sees."""
    low, high = np.asarray(low, float) - .5, np.asarray(high, float) + .5
    if density is None:
        density = min(.04, .25 / max(high - low))
    mat = bpy.data.materials.new('Haze')
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    t = Tree(mat.node_tree)
    air_ = t.new('ShaderNodeVolumeScatter')
    air_.inputs['Density'].default_value, air_.inputs['Anisotropy'].default_value = density, .4
    t.join(air_.outputs[0], t.new('ShaderNodeOutputMaterial').inputs['Volume'])
    box('Haze', low, high, mat).display_type = 'BOUNDS'
    CHANGED.append(f'a box of haze, density {density:.3f}')


def finish(glow=0.0, grade=False):
    """Glow round what is bright, then darker corners, in the compositor, behind whatever is there already; contrast in the view settings."""
    scene = bpy.context.scene
    tree = scene.compositing_node_group
    if tree is None:
        tree = scene.compositing_node_group = bpy.data.node_groups.new('Finish', 'CompositorNodeTree')
        tree.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        tree.links.new(tree.nodes.new('CompositorNodeRLayers').outputs['Image'], tree.nodes.new('NodeGroupOutput').inputs[0])
    out = next((n for n in tree.nodes if n.type == 'GROUP_OUTPUT' and n.inputs[0].is_linked), None)
    corners = grade
    if out is None:
        print('LOOK OUT: the compositor of this file has no output, so glow and corners are left out')
        glow, corners = 0, False
    else:
        last = out.inputs[0].links[0].from_socket
    if glow and any(n.type == 'GLARE' for n in tree.nodes):
        print('GLOW is in this file already, no second one added')
        glow = 0
    if glow:
        n = tree.nodes.new('CompositorNodeGlare')
        for k, v in (('Type', 'Fog Glow'), ('Quality', 'High'), ('Threshold', 1.0), ('Strength', glow), ('Size', .6)):
            n.inputs[k].default_value = v
        tree.links.new(last, n.inputs['Image'])
        last = n.outputs['Image']
    if corners:
        mask, soft, mix = tree.nodes.new('CompositorNodeEllipseMask'), tree.nodes.new('CompositorNodeBlur'), tree.nodes.new('ShaderNodeMix')
        mask.inputs['Size'].default_value = (.95, .95)
        soft.inputs['Size'].default_value = [.22 * scene.render.resolution_x * scene.render.resolution_percentage / 100] * 2
        mix.data_type, mix.blend_type = 'RGBA', 'MULTIPLY'
        mix.inputs[0].default_value = .55
        tree.links.new(mask.outputs[0], soft.inputs['Image'])
        tree.links.new(last, mix.inputs[6])
        tree.links.new(soft.outputs[0], mix.inputs[7])
        last = mix.outputs[2]
    if glow or corners:
        tree.links.new(last, out.inputs[0])
        scene.render.use_compositing = True
        CHANGED.append('compositor: ' + ' and '.join(w for w, on in ((f'glow {glow:g}', glow), ('darker corners', corners)) if on))
    if grade:
        scene.view_settings.view_transform = 'AgX'
        scene.view_settings.look = 'AgX - Medium High Contrast'
        CHANGED.append('view: AgX, Medium High Contrast')


# ---------------------------------------------------------------- the plain room, and the whole job

def box(name, low, high, mat):
    x, y, z = zip(low, high)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(a, b, c) for c in z for b in y for a in x], [], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (1, 3, 7, 5), (3, 2, 6, 7), (2, 0, 4, 6)])
    mesh.materials.append(mat)
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def paint(name, colour, rough=.85, light=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    s = mat.node_tree.nodes['Principled BSDF']
    s.inputs['Base Color'].default_value, s.inputs['Roughness'].default_value = (*colour, 1), rough
    s.inputs['Emission Color'].default_value, s.inputs['Emission Strength'].default_value = (*colour, 1), light
    return mat


def lamp(name, kind, at, to, watts, colour, **more):
    ob = bpy.data.objects.new(name, bpy.data.lights.new(name, kind))
    bpy.context.scene.collection.objects.link(ob)
    ob.location, ob.rotation_euler = at, (Vector(to) - Vector(at)).to_track_quat('-Z', 'Y').to_euler()
    ob.data.energy, ob.data.color = watts, colour
    for k, v in more.items():
        setattr(ob.data, k, v)
    return ob


def plain_room(light='window', shade=.12, fog=0.0, fill=1.0):
    """A plain room, 5 x 7 x 3.2 m, with one light: window, lamp (hanging), torch (in the hand, from the side) or spot."""
    scene = bpy.context.scene
    for o in list(scene.objects):
        scene.collection.objects.unlink(o) if o.name in scene.collection.objects else [c.objects.unlink(o) for c in list(o.users_collection)]
    wall, wood = paint('Wall', (shade, shade * .95, shade * .88)), paint('Wood', (shade * .8, shade * .5, shade * .3), .6)
    box('Floor', (-2.7, -.2, -.2), (2.7, 7.2, 0), paint('Floor', (shade * .8, shade * .7, shade * .6), .7))
    box('Roof', (-2.7, -.2, 3.2), (2.7, 7.2, 3.4), wall)
    box('Back wall', (-2.7, 7, 0), (2.7, 7.2, 3.2), wall)
    box('Front wall', (-2.7, -.2, 0), (2.7, 0, 3.2), wall)
    box('Right wall', (2.5, 0, 0), (2.7, 7, 3.2), wall)
    if light == 'window':                                  # a hole of 1.2 x 1.3 m with a cross in it
        for name, low, high in (('Wall under', (0, 0), (7, 1.5)), ('Wall over', (0, 2.8), (7, 3.2)), ('Wall before', (0, 1.5), (3.6, 2.8)), ('Wall behind', (4.8, 1.5), (7, 2.8))):
            box(name, (-2.7, low[0], low[1]), (-2.5, high[0], high[1]), wall)
        box('Bar up', (-2.62, 4.17, 1.5), (-2.58, 4.23, 2.8), wood)
        box('Bar across', (-2.62, 3.6, 2.12), (-2.58, 4.8, 2.18), wood)
        lamp('Sun', 'SUN', (-6, 3.2, 6), (-1.3, 4.35, 2.1 - 1.6), 60, (1, .82, .6), angle=radians(.5))
    else:
        box('Left wall', (-2.7, 0, 0), (-2.5, 7, 3.2), wall)
    if light == 'lamp':
        ring = [(r * cos(a / 24 * pi), r * sin(a / 24 * pi), z) for r, z in ((.26, 2.25), (.05, 2.45)) for a in range(48)]
        mesh = bpy.data.meshes.new('Lamp shade')
        mesh.from_pydata([(.1 + x, 4.3 + y, z) for x, y, z in ring], [], [(a, (a + 1) % 48, 48 + (a + 1) % 48, 48 + a) for a in range(48)])
        mesh.materials.append(paint('Shade', (.05, .06, .05), .4))
        scene.collection.objects.link(bpy.data.objects.new('Lamp shade', mesh))
        box('Cord', (.095, 4.295, 2.44), (.105, 4.305, 3.2), wood)
        lamp('Bulb', 'POINT', (.1, 4.3, 2.3), (.1, 4.3, 0), 120, (1, .68, .38), shadow_soft_size=.03)
    if light == 'torch':
        lamp('Torch', 'SPOT', (-1.7, 1.6, 1.3), (1.2, 6, 1.2), 900, (.9, .95, 1), spot_size=radians(26), spot_blend=.5, shadow_soft_size=.02)
    if light == 'spot':
        lamp('Spot', 'SPOT', (1.9, 5.2, 3.1), (-.5, 4.2, 0), 400, (1, .9, .75), spot_size=radians(34), spot_blend=.3, shadow_soft_size=.04)
    box('Table', (-.5, 3.9, .72), (.9, 4.8, .78), wood)
    for x in (-.45, .8):
        for y in (3.95, 4.7):
            box('Leg', (x, y, 0), (x + .05, y + .05, .72), wood)
    lamp('Soft fill', 'AREA', (0, 1.5, 3.1), (0, 4, 0), 40 * fill, (.45, .62, 1), size=3)
    scene.world = bpy.data.worlds.new('Dark')
    scene.world.color = (.002, .003, .005)
    cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
    scene.collection.objects.link(cam)
    cam.location, cam.rotation_euler, cam.data.lens, scene.camera = (.6, .5, 1.45), (radians(89), 0, radians(5)), 28, cam
    r = scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, 100
    scene.frame_start, scene.frame_end = 1, 120
    if fog:
        haze((-2, .7, .5), (2, 6.5, 2.7), fog)
    bpy.context.view_layer.update()


def render_settings(samples=512):
    scene = bpy.context.scene
    c = scene.cycles
    scene.render.engine, c.samples = 'CYCLES', samples
    c.use_denoising, c.denoiser, c.denoising_input_passes = True, 'OPENIMAGEDENOISE', 'RGB_ALBEDO_NORMAL'
    if __name__ == '__main__':
        CHANGED.append(f'render: Cycles, {samples} samples, OpenImageDenoise with albedo and normal')


def picture(path, at=None):
    r = bpy.context.scene.render
    border(at)
    r.image_settings.media_type = 'IMAGE'
    r.image_settings.file_format, r.filepath = 'PNG', str(path)
    bpy.ops.render.render(write_still=True)
    border()


def numbers(text):
    return tuple(float(v) for v in text.split(','))


def dust(given):
    """The whole job on the open scene. Returns what the checks need."""
    scene = bpy.context.scene
    get = lambda k, other: float(given[k]) if k in given else other
    # a speck of less than one real pixel is wiped by the denoiser, so a film smaller than 1920 gets larger ones
    small = get('small', SMALL * max(1.0, 1920 / max(scene.render.resolution_x, scene.render.resolution_y)))
    large, near, loop = get('large', max(LARGE, 2 * small)), get('near', NEAR), get('loop', 0.0)
    for ob in [o for o in scene.objects if o.name.split('.')[0] in ('Dust', 'Dust light') and not o.hide_render]:
        print('LOOK OUT:', ob.name, 'is in this scene already; it is hidden now and the new dust takes its place')
        ob.hide_render = ob.hide_viewport = True
    cinema = given.get('cinema') == 'yes'
    room, frames = Room(), moments(scene)
    view = Eye(scene)
    if 'walls' in given or cinema:
        darken(room, view, get('walls', .5))
    if cinema and 'haze' not in given and has_fog():
        print('HAZE: there is fog in this scene already, none added')
    elif 'haze' in given or cinema:
        a = air(room, view, .1, 24, 1)['spots']
        haze(np.minimum(a.min(0), view.eye), np.maximum(a.max(0), view.eye), None if given.get('haze', 'auto') == 'auto' else float(given['haze']))
        room = Room()
    now, plans, keys, first, comes = scene.frame_current, [], [], None, None
    for f in frames if len(frames) == 1 else frames[::2]:
        scene.frame_set(f)
        here, eye = (room if len(frames) == 1 else Room()), Eye(scene)
        sample = air(here, eye, near)
        only = given['light'].split(',') if 'light' in given else None
        found, _ = lamps_of(here, sample, only)
        panes = sorted(n for n, hits in here.glass.items() if hits > .01 * len(sample['spots']))
        if panes and given.get('glass') != 'keep':
            for n in panes:
                bpy.data.objects[n].visible_shadow = False
            CHANGED.append(f'{", ".join(panes)}: throws no shadow any more, so that the sun or lamp behind it shines in (glass=keep leaves it)')
            bpy.context.view_layer.update()
            here = room = Room()
            found, _ = lamps_of(here, sample, only)
        elif panes:
            print('LOOK OUT:', ', '.join(panes), 'stops the light of a lamp or the sun: Cycles lets no sharp light through glass')
        if not found:
            continue
        if comes is None:
            comes = let_through(here, eye, sample, [o for o, _ in found]) if here.panes or has_fog() else 1.0
        p = plan(eye, sample, comes * sum(e for _, e in found), small_picture(), get('amount', 1.0), get('bright', 1.0))
        spots = sample['spots'][p['shows']] if p['shows'].sum() > 20 else sample['spots'][sum(e for _, e in found) > 0]
        plans.append((p, spots, eye))
        first = first or sample
        keys += [o for o, _ in found if o not in keys]
    scene.frame_set(now)
    if not plans:
        sys.exit('STOP: no lamp and no sun reaches the air that the camera sees, so no speck can glint. Add a beam first: a sun through a window, a spot, a hanging lamp')
    p = plans[0][0]
    bright = float(np.median([q['bright'] for q, _, _ in plans]))
    low = np.min([s.min(0) for _, s, _ in plans], 0) - .4
    high = np.max([s.max(0) for _, s, _ in plans], 0) + .4
    density = float(np.median([q['density'] for q, _, _ in plans]))
    total = density * float(np.prod(high - low))
    if total > 400000:
        print(f'LOOK OUT: {total:.0f} specks would be needed; kept at 400000. A smaller part of the picture is lit than the air it covers')
        density *= 400000 / total
    eye = plans[0][2]
    print('LIGHT', ', '.join(o.name for o in keys), f'lights {p["lit"]:.0%} of the picture; the dust shows on {p["share"]:.0%}; ' + f'it gets {bright:.2g} times the light that the room gets')
    print(f'DUST {density:.1f} specks a cubic metre, {density * float(np.prod(high - low)):.0f} in a box of {" x ".join(f"{v:.1f}" for v in high - low)} m; widths {small:g} to {large:g} pixels of 1920, that is {1000 * small * eye.unit(3):.1f} to {1000 * large * eye.unit(3):.1f} mm at 3 m')
    if comes < .9:
        print(f'THROUGH coloured glass, leaves or fog comes {comes:.0%} of that light; this is counted in')
    if p['wide'] > .8:
        print(f'LOOK OUT: light on {p["wide"]:.0%} of the picture is no beam. Dust that is lit everywhere looks like confetti, so there is less of it here; dim this lamp and let one beam cross a dark part, or name another lamp with light=')
    if scene.render.resolution_percentage < 100:
        print(f'LOOK OUT: the scene renders at {scene.render.resolution_percentage}% of its size, so most specks are smaller than a pixel here and look fainter than in the film. Judge the dust at 100%, with crop=auto')
    ob = add_dust(tuple(map(float, low)), tuple(map(float, high)), tuple(map(float, eye.eye)), eye.unit(1.0), density, loop,
                  Small=small, Large=large, Speed=get('speed', 1.0), Drift=numbers(given['drift']) if 'drift' in given else DRIFT, Near=near, Seed=int(given.get('seed', 0)), Wander=get('wander', WANDER))
    light_only(ob, keys, bright)
    if 'focus' in given:
        cam = scene.camera.data
        hit = room.cast(view.eye, view.way(.5, .45))
        cam.dof.use_dof, cam.dof.focus_object, cam.dof.focus_distance, cam.dof.aperture_fstop = True, None, hit[0] if hit else 5.0, get('focus', 1.4)
        CHANGED.append(f'camera: in focus at {cam.dof.focus_distance:.1f} m, f/{cam.dof.aperture_fstop:g}')
    if 'glow' in given or 'finish' in given or cinema:
        finish(get('glow', .6 if cinema else 0.0), cinema or given.get('finish') == 'yes')
    return dict(ob=ob, room=room, view=Eye(scene), keys=keys, plan=p, density=density, bright=bright)


def check_again(given):
    """The checks on a file that has its dust already. Nothing is added, changed or saved; it renders with the settings of the file."""
    scene = bpy.context.scene
    ob = next((o for o in scene.objects if o.name.split('.')[0] == 'Dust' and not o.hide_render), None)
    if ob is None:
        sys.exit('STOP: there is no dust in this file to check')
    room, view = Room(), Eye(scene)
    keys = [o.parent for o in scene.objects if o.name.split('.')[0] == 'Dust light' and o.parent and not o.hide_render] or [o for o, _ in lamps_of(room, air(room, view))[0]]
    seen = lit_specks(ob, room, view, keys)
    print(f'EXPECT {len(seen[0])} specks in the light and in the picture')
    check_moving(ob, range(scene.frame_current, scene.frame_current + 9))
    path = os.path.abspath(given.get('picture', os.path.join(bpy.app.tempdir, 'dust_check.png')))
    at = numbers(given['crop']) if given.get('crop', 'auto') != 'auto' else None
    picture(path, at)
    check_still(path, ob, room, view, keys, at, seen)
    print('DONE', flush=True)


def main(words):
    out, given = words[0] if words and '=' not in words[0] else None, dict(w.split('=', 1) for w in words if '=' in w)
    scene = bpy.context.scene
    if not [o for o in scene.objects if o.type == 'MESH' and max(o.dimensions) > 2.5]:
        print('EMPTY file: a plain room is built first, room=window, lamp, torch or spot')
        plain_room(given.get('room', 'window'))
    if scene.camera is None:
        sys.exit('STOP: this scene has no camera')
    if given.get('check') == 'yes':
        check_again(given)
        return
    render_settings(int(given.get('samples', 512)))
    got = dust(given)
    seen = lit_specks(got['ob'], got['room'], got['view'], got['keys'])
    print(f'EXPECT {len(seen[0])} specks in the light and in the picture, {(seen[2] > 3).mean():.0%} of them wider than 3 pixels of 1920; with amount=1 a whole picture of lit air has about 7500')
    check_moving(got['ob'], range(scene.frame_current, scene.frame_current + 9))
    print('CHANGED ' + '\nCHANGED '.join(CHANGED))
    if out:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out), copy=False)
        print('SAVED', out)
    at = None
    if 'crop' in given:
        at = crop_of(got['plan'], got['view']) if given['crop'] == 'auto' else numbers(given['crop'])
        print(f'CROP left {at[0]:.3f}, bottom {at[1]:.3f}')
    if 'picture' in given:
        path = os.path.abspath(given['picture'])
        picture(path, at)
        check_still(path, got['ob'], got['room'], got['view'], got['keys'], at, seen)
        if 'moving' in given:
            row(path, got, at or crop_of(got['plan'], got['view']), int(given['moving']))
    print('DONE', flush=True)


def row(path, got, at, count=8):
    """Pictures in a row of one part, at full size, and how much each speck changes from one to the next."""
    scene, now = bpy.context.scene, bpy.context.scene.frame_current
    scene.cycles.use_animated_seed, outs = True, []
    for n in range(count):
        scene.frame_set(now + n)
        one = f'{os.path.splitext(path)[0]}-row{n + 1}.png'
        picture(one, at)
        view = Eye(scene)
        k, uv, px, _ = lit_specks(got['ob'], got['room'], view, got['keys'])
        out, _ = stands_out(one, uv, view, at)
        outs.append(dict(zip(k.tolist(), out.tolist())))
    scene.frame_set(now)
    both = [k for k in outs[0] if all(k in o and o[k] == o[k] for o in outs)]
    if both:
        v = np.array([[o[k] for o in outs] for k in both])
        v = v[v.mean(1) > 20]
        change = np.abs(np.diff(v, axis=1)).mean(1) / v.mean(1)
        back = (np.sign(np.diff(v, axis=1))[:, 1:] * np.sign(np.diff(v, axis=1))[:, :-1] < 0).mean()
        print(f'CHECK {len(v)} bright specks followed over {count} pictures: one changes by {np.median(change):.0%} from a picture to the next; {back:.0%} of the changes go back again (noise does so in 67 %)')


if __name__ == '__main__':
    main(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
