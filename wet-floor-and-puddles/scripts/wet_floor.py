"""A wet floor with puddles that mirror the light, for Blender 5.2.

In your own scene. It writes a new file and leaves yours alone:

    blender -b your_scene.blend -P wet_floor.py -- out.blend picture=out.png

It finds the floor through the camera, looks at what a mirror lying there would show, and puts the puddles where the bright things are mirrored.
Nothing has to be measured or named. All of these are optional:

    picture    a file to render to                          samples    512 when left out
    size       640x360: a small picture for checking; left out: the size the file has
    water      share of the floor in the picture under water, 0.35 (of the picture, not of the square metres)
    damp       share that is damp, 0.4; what is left of 1 stays dry
    puddle     how wide a puddle is, in metres; left out: a third of the picture's width where the main puddle lies, 3.2 m at most
    pattern    a number: another arrangement of puddles; left out: it tries 12 and takes the best
    at         x,y of the main puddle; left out: worked out from the mirror
    near       a second puddle in front of the camera. Left out: added when the ground there would stay nearly dry; yes: always; no: never; or x,y
    dark       how much of its colour the wet stone keeps, 0.45
    edge       softness of the water's edge, 0.025          ripple     0 to 1, movement on the water, 0; it breaks up a fine pattern, and flickers
    level      height of the floor; left out: found         floor      names of the ground's objects, a,b (street and pavement); left out: found
    dry        names of thin things on the ground that must stay dry, a,b: a rug; painted lines and covers get wet with the ground
    hide       names of lamps and glowing things the water must not show, a,b or Window*; they go on lighting the scene
    exposure   the scene's Exposure; auto: only if the picture comes out too dark, as much as it needs. Left out: never touched, the check says what to use
    fix        no: only says what spoils the result, and leaves it

More cinematic, only when asked for, because these change the picture around the floor. cinema=yes is all of them but haze, eye and tilt;
leave one out with walls=no, lamp=no, glow=no or finish=no when the scene has it already:

    walls      0 to 1: what the large surfaces around keep of their colour (0.5)
    lamp       auto, or watts: a warm light on the wall that the floor mirrors (cinema=yes adds it only where the water has nothing bright to mirror)
    haze       auto, or a density: thin fog                 glow       0 to 1: glow round what is bright (0.6)
    finish     yes: contrast and darker corners             eye        height of the camera above the floor, in metres; it keeps looking at the same place
    tilt       degrees to turn the camera down, for when the bright thing is mirrored below the picture; LOOK OUT says how many

LOOK OUT names what spoils a wet floor. With no picture to open it builds a plain hall first, so it also runs on an empty file:

    blender -b --factory-startup -P wet_floor.py -- out.blend picture=out.png

Later, after you have changed other things in the scene and rendered it yourself, measure that picture. This changes nothing:

    blender -b out.blend -P wet_floor.py -- check=your_picture.png

It can also be imported: every step is a function. Metres throughout.
"""
import base64
import json
import os
import sys
from contextlib import contextmanager
from fnmatch import fnmatchcase
from math import asin, degrees, pi, radians

import bpy
import numpy as np
import OpenImageIO
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree

WATER, DAMP, DARK, EDGE, SHINE, PUSH, RAGGED = .35, .40, .45, .025, .02, .06, .7
HOLLOW = .15                                               # how strongly the low places of uneven ground draw the water
PUDDLE = .33                                               # a puddle's width, as a share of the picture's width where it lies
WIDEST, LEAST = 3.2, .12                                   # but no wider than this many metres, unless that is under this share of the picture's width
NEAR = .15                                                 # the share of the ground in front of the camera that has to be under water
DIM, LIT = 45, 60                                          # a quarter of the picture is brighter than this, 0 to 255: below DIM it is too dark, LIT is where exposure= brings it
WIDTH_AT_1 = .6                                            # metres: how wide the patches of the noise are at Scale 1 (measured on the noise, with .35 of it under water)
UP = Vector((0, 0, 1))


@contextmanager
def kept(*settings):
    """Puts settings back afterwards. settings: (thing, 'names of its settings')."""
    old = [(thing, k, getattr(thing, k)) for thing, names in settings for k in names.split()]
    try:
        yield
    finally:
        for thing, k, v in old:
            try:
                setattr(thing, k, v)
            except TypeError:                              # a colour depth that belongs to another file type
                pass


# ---------------------------------------------------------------- looking at the scene

def fog(ob):
    """A box of fog, or anything else a ray should pass through."""
    if ob.hide_render or ob.display_type == 'BOUNDS':
        return True
    trees = [s.material.node_tree for s in ob.material_slots if s.material and s.material.node_tree]
    ends = [n for t in trees for n in t.nodes if n.type == 'OUTPUT_MATERIAL']
    return bool(ends) and all(n.inputs['Volume'].is_linked and not n.inputs['Surface'].is_linked for n in ends)


def things(eye):
    """Everything solid in the scene as search trees for rays, copies included. Blender's own scene.ray_cast finds the same places, but walks past every
    speck of dust with every ray, which took minutes with twelve thousand of them."""
    graph, trees, found = bpy.context.evaluated_depsgraph_get(), {}, []
    for i in graph.object_instances:
        ob = i.object
        if ob.type not in {'MESH', 'CURVE', 'SURFACE', 'FONT', 'META', 'CURVES'} or not i.show_self:
            continue
        m = np.array(i.matrix_world)
        key = ob.name, ob.data.as_pointer(), i.is_instance
        if key not in trees:
            trees[key] = [np.array(ob.bound_box), None, fog(ob)]
        box, _, clear = trees[key]
        corners = box @ m[:3, :3].T + m[:3, 3]
        low, high = corners.min(0), corners.max(0)
        if clear or abs(np.linalg.det(m[:3, :3])) < 1e-15:
            continue
        if trees[key][1] is None:
            mesh, own = (ob.data, False) if ob.type == 'MESH' else (ob.to_mesh(), True)
            slots = np.zeros(len(mesh.polygons) if mesh else 0, 'i')
            if len(slots):
                mesh.polygons.foreach_get('material_index', slots)
            if ob.type == 'MESH' and not i.is_instance:
                tree = BVHTree.FromObject(ob.original, graph)
            else:
                tree = BVHTree.FromPolygons([v.co[:] for v in mesh.vertices], [p.vertices[:] for p in mesh.polygons]) if len(slots) else None
            if own:
                ob.to_mesh_clear()
            trees[key][1] = tree, slots, max(0, len(ob.material_slots) - 1)
        if len(trees[key][1][1]):
            back = i.matrix_world.inverted()
            found.append((low - 1e-4, high + 1e-4, ob.name, *trees[key][1], i.matrix_world.copy(), back @ eye, back.to_3x3(), back.to_3x3().transposed()))
    return found


def look(wide=192):
    """What the camera sees, on a small grid: places, the way each faces, and which material it is. Row 0 is the bottom of the picture."""
    scene = bpy.context.scene
    cam, ratio = scene.camera, scene.render.resolution_y * scene.render.pixel_aspect_y / scene.render.resolution_x / scene.render.pixel_aspect_x
    wide, tall = (wide, max(8, round(wide * ratio))) if ratio <= 1 else (max(8, round(wide / ratio)), wide)
    m, eye = cam.matrix_world, cam.matrix_world.translation.copy()
    tr, _, bl, tl = [m @ c for c in cam.data.view_frame(scene=scene)]
    br = bl + tr - tl
    place, face, who, names = np.full((tall, wide, 3), np.nan), np.zeros((tall, wide)), np.full((tall, wide), -1), []
    right, up_ = (np.arange(wide) + .5)[None, :, None] / wide, (np.arange(tall) + .5)[:, None, None] / tall
    ways = np.array(bl) + np.array(br - bl) * right + np.array(tl - bl) * up_ - np.array(eye)
    ways /= np.linalg.norm(ways, axis=2, keepdims=True)
    solid = things(eye)
    if not solid:
        sys.exit('STOP: nothing solid in this scene')
    low, high = np.array([x[0] for x in solid]) - np.array(eye), np.array([x[1] for x in solid]) - np.array(eye)
    for j in range(tall):
        for i in range(wide):
            way, best, hit = Vector(ways[j, i]), 500.0, None
            with np.errstate(divide='ignore'):
                a, b = low / ways[j, i], high / ways[j, i]
            enter, leave = np.minimum(a, b).max(1), np.maximum(a, b).min(1)
            some = np.flatnonzero(leave >= np.maximum(enter, 0))
            for k in some[np.argsort(enter[some])]:            # the boxes on the way, nearest first
                if enter[k] > best:
                    break
                _, _, name, tree, slots, last, out, start, turn, tilt = solid[k]
                spot, up, index, _ = tree.ray_cast(start, turn @ way)
                if spot is not None and ((out @ spot) - eye).length < best:
                    spot = out @ spot
                    best, hit = (spot - eye).length, (spot, (tilt @ up).normalized(), (name, min(int(slots[index]), last)))
            if hit:
                spot, up, key = hit
                if key not in names:
                    names.append(key)
                place[j, i], face[j, i], who[j, i] = spot, up.z if up.dot(way) < 0 else -up.z, names.index(key)
    return dict(place=place, ways=ways, face=face, who=who, names=names, wide=wide, tall=tall, eye=np.array(eye))


def find_floor(seen, level=None, only=None, dry=()):
    """The lowest flat surface that fills a good part of the picture: a floor, a street, a yard. It may slope a little and be uneven.
    Returns the ground (its height, the plane it follows, how far it strays from that plane), a mask of the grid, and its (object, slot) pairs."""
    flat, z = seen['face'] > .9, seen['place'][..., 2]
    if only:
        flat &= np.isin(seen['who'], [i for i, (name, _) in enumerate(seen['names']) if name in only])
    if not flat.any():
        sys.exit('STOP: this camera sees no floor. Point it lower, or name the floor with floor=')
    if level is None:
        steps = np.round(z / .1) * .1
        values, counts = np.unique(steps[flat], return_counts=True)
        level = values[counts >= .25 * counts.sum()].min() if (counts >= .25 * counts.sum()).any() else values[counts.argmax()]
    near = flat & (np.abs(z - level) < .08) if not only else flat
    ids, counts = np.unique(seen['who'][near], return_counts=True)
    ids = [i for i, n in zip(ids, counts) if n >= .02 * near.sum()]
    on = near & np.isin(seen['who'], ids)
    for _ in range(4):                                     # follow a slope, leave out steps and table tops of the same object
        spots = seen['place'][on]
        plane = np.linalg.lstsq(np.c_[spots[:, :2], np.ones(len(spots))], spots[:, 2], rcond=None)[0]
        off = z - (seen['place'][..., 0] * plane[0] + seen['place'][..., 1] * plane[1] + plane[2])
        on = (seen['face'] > .7) & np.isin(seen['who'], ids) & (np.abs(off) < .3)
    for i in set(np.unique(seen['who'][flat & (np.abs(off) < .02)])) - set(ids):      # painted lines, covers: thin things that lie on the ground
        thin = (seen['who'] == i) & (np.abs(off) < .02)
        if thin.sum() >= 3 and thin.sum() > .7 * (seen['who'] == i).sum() and seen['names'][i][0] not in dry and not only:
            ids.append(i)
            on |= thin
    low, high = np.percentile(off[on], (3, 97))
    if high - low < .01 and np.hypot(*plane[:2]) < .003:
        plane = np.array((0, 0, np.median(z[on])))
    ground = dict(level=float(np.median(z[on])), plane=[float(v) for v in plane], reach=float(max(.06, 1.5 * np.abs(off[on]).max())), uneven=float(high - low),
                  slope=degrees(np.arctan(np.hypot(*plane[:2]))), hollow=float(min(6, HOLLOW / (high - low))) if high - low > .01 else 0.0)
    return ground, on, [seen['names'][i] for i in ids]


def same_layer(a, b):
    """Makes view layer b show what view layer a shows."""
    for p in a.bl_rna.properties:
        if not p.is_readonly and p.identifier != 'name' and not p.identifier.startswith('use_pass'):
            setattr(b, p.identifier, getattr(a, p.identifier))
    pairs = list(zip(a.layer_collection.children, b.layer_collection.children))
    while pairs:
        x, y = pairs.pop(0)
        y.exclude, y.holdout, y.indirect_only = x.exclude, x.holdout, x.indirect_only
        pairs += zip(x.children, y.children)


def small_pictures(seen, mats, ground, samples=48):
    """The scene as it is now, and how bright each place on the floor would be if it were a mirror. Two view layers of one render, so the card is needed once.
    Returns the light values of the first and the brightness of the second, at the size of the grid, row 0 at the bottom."""
    scene, plain = bpy.context.scene, bpy.context.view_layer
    r, c, kind = scene.render, scene.cycles, scene.render.image_settings
    path = os.path.join(bpy.app.tempdir, 'wet_floor_look.exr')
    with kept((r, 'engine resolution_x resolution_y resolution_percentage filepath use_compositing use_sequencer film_transparent use_border use_multiview use_single_layer'),
              (c, 'samples use_denoising'), (kind, 'media_type file_format color_mode color_depth'), *((layer, 'use') for layer in scene.view_layers)):
        mirror = scene.view_layers.new('Wet floor mirror')
        back = for_now(mats, ground)
        try:
            same_layer(plain, mirror)
            mirror['wet_floor_mirror'] = 1.0
            for layer in scene.view_layers:
                layer.use = layer in (plain, mirror)
            r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage = 'CYCLES', seen['wide'], seen['tall'], 100
            r.filepath, r.use_compositing, r.use_sequencer, r.film_transparent, r.use_border, r.use_multiview, r.use_single_layer = path, *[False] * 6
            c.samples, c.use_denoising = samples, True
            kind.media_type = 'MULTI_LAYER_IMAGE'
            kind.file_format, kind.color_depth = 'OPEN_EXR_MULTILAYER', '32'
            bpy.ops.render.render(write_still=True)
            shot, part, got = OpenImageIO.ImageInput.open(path), 0, {}
            while shot.seek_subimage(part, 0):
                names = list(shot.spec().channelnames)
                for layer in (plain, mirror):
                    want = [f'{layer.name}.Combined.{k}' for k in 'RGB']
                    if set(want) <= set(names):
                        got[layer.name] = shot.read_image(part, 0, 0, len(names), 'float')[::-1, :, [names.index(w) for w in want]].astype(float)
                part += 1
            shot.close()
            return got[plain.name], brightness(got[mirror.name])
        finally:
            back()
            scene.view_layers.remove(mirror)


def brightness(picture):
    return picture @ np.array((.2126, .7152, .0722))


def shine(sine, ior=1.45):
    """How much of the light a smooth wet surface throws back, by how steeply it is looked at (sine of the angle down)."""
    inside = np.sqrt(1 - (1 - sine ** 2) / ior ** 2)
    a, b = (sine - ior * inside) / (sine + ior * inside), (inside - ior * sine) / (inside + ior * sine)
    return (a * a + b * b) / 2


# ---------------------------------------------------------------- the material

class Tree:
    """Short names for making and joining nodes."""
    def __init__(self, tree):
        self.t = tree

    def new(self, kind, *inputs, **values):
        n = self.t.nodes.new(f'ShaderNode{kind}')
        for k, v in values.items():
            setattr(n, k, v)
        for i, v in enumerate(inputs):
            if v is not None:
                self.join(v, n.inputs[i])
        return n

    def join(self, a, b):
        if hasattr(a, 'links'):
            self.t.links.new(a, b)
        else:
            b.default_value = a

    def maths(self, how, a, b, clamp=True):
        return self.new('Math', a, b, operation=how, use_clamp=clamp).outputs[0]

    def ramp(self, value, low, high):
        """0 below low, 1 above high, soft in between."""
        return self.new('MapRange', value, low, high, 0.0, 1.0, interpolation_type='SMOOTHSTEP').outputs['Result']

    def blend(self, factor, a, b, how='MIX', kind='RGBA'):
        n = self.new('Mix', data_type=kind, blend_type=how) if kind == 'RGBA' else self.new('Mix', data_type=kind)
        live = [s for s in n.inputs if s.enabled]
        for v, s in zip((factor, a, b), live):
            self.join(v, s)
        return next(s for s in n.outputs if s.enabled)


SOCKETS = [('Color', 'Color', (.3, .3, .3, 1)), ('Roughness', 'Float', .7), ('Normal', 'Vector', (0, 0, 0)), ('Scale', 'Float', 1.0), ('Pattern', 'Float', 0.0),
           ('Water from', 'Float', .53), ('Water to', 'Float', .555), ('Damp from', 'Float', .43), ('Dark', 'Float', DARK), ('Damp shine', 'Float', .45),
           ('Water roughness', 'Float', SHINE), ('Ripple', 'Float', 0.0)]


def off_ground(t, place, ground):
    """How far a place lies above the plane of the ground."""
    a, b, c = ground['plane']
    return t.maths('SUBTRACT', t.new('VectorMath', place, (-a, -b, 1), operation='DOT_PRODUCT').outputs['Value'], c, False)


def on_ground(t, place, ground):
    return t.maths('LESS_THAN', t.new('Math', off_ground(t, place, ground), operation='ABSOLUTE').outputs[0], ground['reach'])


def wet_group(ground, mounds=()):
    """One node, "Wet floor": put it between the floor's maps and its Principled BSDF. Colour, Roughness and Normal go in dry and come out wet.
    mounds: (middle x, middle y, turn, half length, half width) of places that must hold water."""
    group = bpy.data.node_groups.new('Wet floor', 'ShaderNodeTree')
    for name, kind, value in SOCKETS:
        group.interface.new_socket(name, in_out='INPUT', socket_type=f'NodeSocket{kind}').default_value = value
    for name, kind in (('Color', 'Color'), ('Roughness', 'Float'), ('Normal', 'Vector'), ('Water', 'Float'), ('Damp', 'Float'), ('Dry', 'Float')):
        group.interface.new_socket(name, in_out='OUTPUT', socket_type=f'NodeSocket{kind}')
    t = Tree(group)
    given, out = group.nodes.new('NodeGroupInput').outputs, group.nodes.new('NodeGroupOutput').inputs
    here = t.new('NewGeometry').outputs                    # Position: the pattern is measured in metres, whatever the object's scale or UV map
    noise = t.new('TexNoise', here['Position'], noise_dimensions='4D')
    t.join(given['Pattern'], noise.inputs['W'])
    t.join(given['Scale'], noise.inputs['Scale'])
    noise.inputs['Detail'].default_value, noise.inputs['Roughness'].default_value = 5, RAGGED
    value = noise.outputs['Fac']
    if ground['hollow']:                                   # water runs to the low places
        value = t.maths('SUBTRACT', value, t.maths('MULTIPLY', off_ground(t, here['Position'], ground), ground['hollow'], False), False)
    for x, y, turn, long_, half in mounds:
        spot = t.new('Mapping', here['Position'], (x, y, ground['level']), (0, 0, turn), (long_, half, 1e4), vector_type='TEXTURE')
        away = t.new('VectorMath', spot.outputs[0], operation='LENGTH').outputs['Value']
        lift = t.maths('MULTIPLY', t.maths('SUBTRACT', 1.0, t.ramp(away, .35, 1.3)), PUSH)
        value = t.maths('ADD', value, lift, False)
    # only what lies flat at the floor's height, so a wall or a step with the same material stays dry
    lies = t.maths('MULTIPLY', on_ground(t, here['Position'], ground), t.maths('GREATER_THAN', t.new('SeparateXYZ', here['True Normal']).outputs['Z'], .7))
    water = t.maths('MULTIPLY', t.ramp(value, given['Water from'], given['Water to']), lies)
    damp = t.maths('MULTIPLY', t.ramp(value, given['Damp from'], given['Water from']), lies)
    # darker: damp stone keeps part of its colour, stone under water a little less
    wet = t.maths('ADD', damp, t.maths('MULTIPLY', water, .3), False)
    t.join(t.blend(1.0, given['Color'], t.new('CombineColor', *[t.maths('SUBTRACT', 1.0, t.maths('MULTIPLY', wet, t.maths('SUBTRACT', 1.0, given['Dark'])))] * 3).outputs[0], 'MULTIPLY'), out['Color'])
    # shinier: damp stone keeps its own pattern of shine, water is even
    rough = t.maths('MULTIPLY', given['Roughness'], t.blend(damp, 1.0, given['Damp shine'], kind='FLOAT'))
    t.join(t.blend(water, rough, given['Water roughness'], kind='FLOAT'), out['Roughness'])
    # flat: under water the stone's relief gives way to level water
    wave = t.new('TexNoise', here['Position'], None, 14.0, 2.0)
    level_ = t.new('Bump', 1.0, .0015)
    t.join(wave.outputs['Fac'], level_.inputs['Height'])
    t.join(t.maths('MULTIPLY', given['Ripple'], 1.0), level_.inputs['Strength'])
    t.join(t.new('CombineXYZ', 0.0, 0.0, 1.0).outputs[0], level_.inputs['Normal'])
    t.join(t.new('VectorMath', t.blend(water, given['Normal'], level_.outputs[0], kind='VECTOR'), operation='NORMALIZE').outputs[0], out['Normal'])
    t.join(water, out['Water'])
    t.join(damp, out['Damp'])
    t.join(t.maths('SUBTRACT', 1.0, water), out['Dry'])
    return group


def trees_of(tree, done=None):
    """A material's node tree and every group inside it."""
    done = [] if done is None else done
    if tree and tree not in done:
        done.append(tree)
        for n in tree.nodes:
            if n.type == 'GROUP':
                trees_of(n.node_tree, done)
    return done


def end_of(tree):
    return next((n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None)


def floor_materials(parts):
    """The materials of the floor. A floor with none gets a plain grey one."""
    mats = []
    for name, slot in parts:
        ob = bpy.data.objects[name]
        if not ob.material_slots or ob.material_slots[slot].material is None:
            mat = bpy.data.materials.new('Floor')
            mat.use_nodes = True
            mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.18, .17, .16, 1)
            if ob.material_slots:
                ob.material_slots[slot].material = mat
            else:
                ob.data.materials.append(mat)
        mat = ob.material_slots[slot].material
        if mat not in mats:
            mats.append(mat)
    return mats


def make_wet(mat, group, values, fix=True):
    """Puts the group in front of every Principled BSDF of the material, also inside its groups. A material without one gets the water laid over it.
    Returns the group nodes."""
    made, shaders = [], [(tree, n) for tree in trees_of(mat.node_tree) for n in tree.nodes if n.type == 'BSDF_PRINCIPLED']

    def add(tree):
        n = tree.nodes.new('ShaderNodeGroup')
        n.node_tree, n.name, n.width = group, 'Wet floor', 200
        for k, v in values.items():
            n.inputs[k].default_value = v
        made.append(n)
        return n
    for tree, s in shaders:
        n = add(tree)
        n.location = s.location.x - 260, s.location.y
        for a, b in (('Color', 'Base Color'), ('Roughness', 'Roughness'), ('Normal', 'Normal')):
            if s.inputs[b].is_linked:
                tree.links.new(s.inputs[b].links[0].from_socket, n.inputs[a])
            elif a == 'Normal':
                tree.links.new(tree.nodes.new('ShaderNodeNewGeometry').outputs['Normal'], n.inputs[a])
            else:
                n.inputs[a].default_value = s.inputs[b].default_value
            tree.links.new(n.outputs[a], s.inputs[b])
        gloss = s.inputs['Specular IOR Level']
        if gloss.is_linked or gloss.default_value < .4 or s.inputs['IOR'].default_value < 1.3:
            print(f'LOOK OUT: {mat.name} has its reflections turned down' + (', set back to normal' if fix else ''))
            if fix:
                for link in list(gloss.links):
                    tree.links.remove(link)
                gloss.default_value, s.inputs['IOR'].default_value = .5, 1.45
    end = end_of(mat.node_tree)
    t = Tree(mat.node_tree)
    if not shaders and end:
        n = add(mat.node_tree)
        old = end.inputs['Surface'].links[0].from_socket
        t.join(t.new('NewGeometry').outputs['Normal'], n.inputs['Normal'])
        t.join(.7, n.inputs['Roughness'])
        black = t.new('BsdfDiffuse')
        black.inputs['Color'].default_value = (0, 0, 0, 1)
        dull = t.new('MixShader', t.maths('MULTIPLY', n.outputs['Damp'], 1 - values.get('Dark', DARK)), old, black.outputs[0])
        coat = t.new('BsdfGlossy', None, n.outputs['Roughness'])
        t.join(n.outputs['Normal'], coat.inputs['Normal'])
        edge = t.new('Fresnel', 1.45, n.outputs['Normal'])
        t.join(t.new('MixShader', t.maths('MULTIPLY', edge.outputs[0], n.outputs['Damp']), dull.outputs[0], coat.outputs[0]).outputs[0], end.inputs['Surface'])
        print(f'FLOOR {mat.name} has no Principled BSDF: the water is laid over it')
    if end and made and end.inputs['Displacement'].is_linked:      # real relief also has to lie flat under water
        n = made[0] if made[0].id_data == mat.node_tree else add(mat.node_tree)
        flat = t.new('VectorMath', end.inputs['Displacement'].links[0].from_socket, operation='SCALE')
        t.join(n.outputs['Dry'], flat.inputs['Scale'])
        t.join(flat.outputs[0], end.inputs['Displacement'])
    return made


def for_now(mats, ground):
    """Makes the floor a perfect mirror, only in the view layer that has the number wet_floor_mirror. Returns a function that puts everything back."""
    undo = []
    for mat in mats:
        tree, end = mat.node_tree, end_of(mat.node_tree)
        before, was = set(tree.nodes), end.inputs['Surface'].links[0].from_socket if end.inputs['Surface'].is_linked else None
        t = Tree(tree)
        glass = t.new('BsdfGlossy', (1, 1, 1, 1), 0.0)
        t.join(t.new('CombineXYZ', 0.0, 0.0, 1.0).outputs[0], glass.inputs['Normal'])
        here = t.maths('MULTIPLY', on_ground(t, t.new('NewGeometry').outputs['Position'], ground), t.new('Attribute', attribute_type='VIEW_LAYER', attribute_name='wet_floor_mirror').outputs['Fac'])
        t.join(t.new('MixShader', here, was, glass.outputs[0]).outputs[0], end.inputs['Surface'])
        undo.append((tree, end, before, was))

    def back():
        for tree, end, before, was in undo:
            for n in [n for n in tree.nodes if n not in before]:
                tree.nodes.remove(n)
            if was:
                tree.links.new(was, end.inputs['Surface'])
    return back


# ---------------------------------------------------------------- where the puddles lie

def noise_at(spots, scale, patterns):
    """The value of the noise at these places, one row for each pattern. Geometry nodes have the same noise as the material, so nothing is rendered."""
    mesh = bpy.data.meshes.new('Noise')
    mesh.vertices.add(len(spots))
    mesh.vertices.foreach_set('co', np.asarray(spots, 'f').ravel())
    ob, tree = bpy.data.objects.new('Noise', mesh), bpy.data.node_groups.new('Noise', 'GeometryNodeTree')
    bpy.context.scene.collection.objects.link(ob)
    for side in ('INPUT', 'OUTPUT'):
        tree.interface.new_socket('Geometry', in_out=side, socket_type='NodeSocketGeometry')
    t, last, here = Tree(tree), tree.nodes.new('NodeGroupInput').outputs[0], tree.nodes.new('GeometryNodeInputPosition').outputs[0]
    for i, w in enumerate(patterns):
        n = tree.nodes.new('GeometryNodeStoreNamedAttribute')
        n.data_type, n.domain, n.inputs['Name'].default_value = 'FLOAT', 'POINT', f'noise{i}'
        t.join(last, n.inputs['Geometry'])
        t.join(t.new('TexNoise', here, float(w), scale, 5.0, RAGGED, noise_dimensions='4D').outputs[0], n.inputs['Value'])
        last = n.outputs[0]
    t.join(last, tree.nodes.new('NodeGroupOutput').inputs[0])
    ob.modifiers.new('Noise', 'NODES').node_group = tree
    got, values = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.attributes, np.empty((len(patterns), len(spots)), 'f')
    for i, row in enumerate(values):
        got[f'noise{i}'].data.foreach_get('value', row)
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(mesh)
    bpy.data.node_groups.remove(tree)
    return values.astype(float)


def clusters(mask):
    """Groups of neighbouring cells, largest first."""
    left, groups = mask.copy(), []
    while left.any():
        todo, got = [tuple(np.argwhere(left)[0])], []
        left[todo[0]] = False
        while todo:
            j, i = todo.pop()
            got.append((j, i))
            for a, b in ((j + 1, i), (j - 1, i), (j, i + 1), (j, i - 1)):
                if 0 <= a < mask.shape[0] and 0 <= b < mask.shape[1] and left[a, b]:
                    left[a, b] = False
                    todo.append((a, b))
        groups.append(tuple(np.array(got).T))
    return sorted(groups, key=lambda g: -len(g[0]))


def bright_places(seen, on, mirror, most=3):
    """Where the floor would mirror something bright: a mask of the grid, and up to three mounds that cover it."""
    eye, spots = seen['eye'], seen['place']
    down = (eye[2] - spots[..., 2]) / np.linalg.norm(spots - eye, axis=2)
    light = np.where(on, mirror * shine(np.clip(np.nan_to_num(down, nan=1), .01, 1)), 0)
    top, middle = np.percentile(light[on], 99), np.median(light[on])
    bright, mounds = on & (light > max(.25 * top, 2.5 * middle)), []
    groups = [g for g in clusters(bright) if len(g[0]) >= .003 * on.sum()]
    groups.sort(key=lambda g: -light[g].sum())
    for g in groups[:most]:
        if mounds and light[g].sum() < .15 * light[groups[0]].sum():
            break
        xy, weight = spots[g][:, :2], light[g]
        mid = np.average(xy, axis=0, weights=weight)
        way = mid - eye[:2]
        way /= np.linalg.norm(way)
        along, across = (xy - eye[:2]) @ way, (xy - eye[:2]) @ np.array((-way[1], way[0]))
        (a, b), (c, d) = np.percentile(along, (4, 96)), np.percentile(across, (4, 96))
        centre = eye[:2] + way * (a + b) / 2 + np.array((-way[1], way[0])) * (c + d) / 2
        mounds.append((*centre, np.arctan2(way[1], way[0]), max(.3, .65 * (b - a)), max(.3, .65 * (d - c))))
    return light, bright, mounds


def lift(seen, mounds, ground):
    """What the mounds and the hollows add to the noise, the same sum as in the node group."""
    (a, b, c), spots = ground['plane'], seen['place']
    total = -ground['hollow'] * (spots[..., 2] - spots[..., 0] * a - spots[..., 1] * b - c)
    for x, y, turn, long_, half in mounds:
        dx, dy = seen['place'][..., 0] - x, seen['place'][..., 1] - y
        r = np.hypot((dx * np.cos(turn) + dy * np.sin(turn)) / long_, (dy * np.cos(turn) - dx * np.sin(turn)) / half)
        k = np.clip((r - .35) / .95, 0, 1)
        total += PUSH * (1 - k * k * (3 - 2 * k))
    return total


def picture_width(far):
    """How many metres the picture is wide at this distance from the camera."""
    return far * 2 * np.tan(bpy.context.scene.camera.data.angle_x / 2)


def best_near(seen, near, light, wide):
    """The place in front of the camera where a puddle of this width shows the most light in the picture."""
    spots, worth = seen['place'][near][:, :2], np.sqrt(light[near])
    tries = spots[::max(1, len(spots) // 300)]
    return tries[np.argmax([worth[np.hypot(*(spots - s).T) < wide / 2].sum() for s in tries])]


def plan(seen, on, ground, mirror, water=WATER, damp=DAMP, size=None, pattern=None, at=None, edge=EDGE, near=None):
    """Decides everything the group needs. Prints what it chose. Returns the group's values, the mounds, and masks for the checks."""
    light, bright, mounds = bright_places(seen, on, mirror)
    eye, level = seen['eye'], ground['level']
    if at:
        mounds = [(at[0], at[1], 0, .6, .6)]
    centre = np.array(mounds[0][:2]) if mounds else np.nanmedian(seen['place'][on][:, :2], axis=0)
    far = float(np.linalg.norm(np.array((*centre, level)) - eye))
    across, note = picture_width(far), ''
    if not size:
        size = min(PUDDLE * across, max(WIDEST, LEAST * across))
        if size < PUDDLE * across:
            note = f' (a third of the picture would be {PUDDLE * across:.1f} m there, too wide for a puddle)'
    scale = WIDTH_AT_1 / size
    mounds = [(x, y, turn, max(a, .5 * size), max(b, .5 * size)) for x, y, turn, a, b in mounds]      # never just a spot round a small lamp
    away = np.where(on, np.linalg.norm(np.nan_to_num(seen['place']) - eye, axis=2), np.inf)
    front = away < np.quantile(away[on], .35)              # the third of the ground that lies nearest, as the picture shows it
    tries = [pattern] if pattern is not None else [i * 3.7 for i in range(12)]
    noises = np.zeros((len(tries), *on.shape))
    noises[:, on] = noise_at(seen['place'][on], scale, tries)

    def choose(mounds, front_too):
        best = None
        for w, noise in zip(tries, noises):
            value = noise + lift(seen, mounds, ground)
            edge_at = float(np.quantile(value[on], 1 - water))
            wet = on & (value > edge_at)
            catch = light[wet & bright].sum() / max(1e-9, light[bright].sum())
            score = -abs(catch - .75) - (2 * max(0, NEAR - wet[front].mean()) if front_too else 0)
            if best is None or score > best[0]:
                best = score, w, value, edge_at, wet, catch
        return best
    best = choose(mounds, False)
    dry = best[4][front].mean() < NEAR
    if near not in (None, 'no', 'yes') or near == 'yes' or near is None and dry and not at:
        wide = min(size, PUDDLE * picture_width(float(np.median(away[front]))))
        x, y = best_near(seen, front, light, wide) if near in (None, 'yes') else near
        mounds = mounds + [(float(x), float(y), 0, .5 * wide, .5 * wide)]
        best = choose(mounds, True)
        print(f'NEAR a second puddle in front of the camera at x {x:.2f}, y {y:.2f}' + ('; the ground there would have stayed nearly dry (near=no leaves it dry)' if near is None else ''))
    _, w, value, edge_at, wet, catch = best
    low = float(np.quantile(value[on], max(0, 1 - water - damp)))
    angle = degrees(asin(min(1, (eye[2] - level) / far)))
    print(f'PUDDLES {size:.2f} m wide{note}, noise Scale {scale:.2f}, pattern {w:g}; the main one lies {far:.1f} m from the camera at x {centre[0]:.2f}, y {centre[1]:.2f}, seen at {angle:.0f} degrees')
    print(f'WATER on {water:.0%} of the floor in the picture (noise above {edge_at:.3f}), damp on {damp:.0%} (above {low:.3f}); it catches {catch:.0%} of the bright reflection, '
          f'and lies on {wet[front].mean():.0%} of the ground in front of the camera')
    values = {'Scale': scale, 'Pattern': w, 'Water from': edge_at - edge / 2, 'Water to': edge_at + edge / 2, 'Damp from': min(low, edge_at - edge)}
    return values, mounds, dict(light=light, bright=bright, wet=wet, damp=on & (value > low) & ~wet, angle=angle, centre=centre, far=far, catch=catch, front=front)


# ---------------------------------------------------------------- what spoils it

def mirrored_at(eye, spot, level):
    """The place on level ground where this eye sees this spot mirrored."""
    return eye.lerp(Vector((spot.x, spot.y, 2 * level - spot.z)), (eye.z - level) / (eye.z + spot.z - 2 * level))


def glow_of(mat):
    """How bright a material shines by itself."""
    most = 0.0
    for n in [n for tree in trees_of(mat.node_tree if mat else None) for n in tree.nodes if not n.mute]:
        if n.type == 'BSDF_PRINCIPLED':
            colour, strength = n.inputs['Emission Color'], n.inputs['Emission Strength']
        elif n.type == 'EMISSION' and n.outputs[0].is_linked:
            colour, strength = n.inputs['Color'], n.inputs['Strength']
        else:
            continue
        most = max(most, (1.0 if strength.is_linked else strength.default_value) * (1.0 if colour.is_linked else max(colour.default_value[:3])))
    return most


def lets_through(ob):
    """Fog, glass and the like: something you see a lamp through."""
    nodes = [n for s in ob.material_slots if s.material for tree in trees_of(s.material.node_tree) for n in tree.nodes]
    return fog(ob) or any(n.type in ('BSDF_TRANSPARENT', 'BSDF_GLASS') or n.type == 'BSDF_PRINCIPLED' and n.inputs['Transmission Weight'].default_value > .5 for n in nodes)


def glowing(graph):
    """Everything in the scene that glows and is mirrored: its name, how bright, and up to 60 points on its glowing faces."""
    known, shapes, found = {}, {}, []
    for i in graph.object_instances:
        ob = i.object
        if ob.type not in {'MESH', 'CURVE', 'SURFACE', 'FONT', 'META'} or not i.show_self or not ob.visible_glossy or fog(ob):
            continue
        for s in ob.material_slots:
            if s.material and s.material.name not in known:
                known[s.material.name] = glow_of(s.material)
        glows = [known[s.material.name] if s.material else 0.0 for s in ob.material_slots]
        if max(glows, default=0) <= 0:
            continue
        key = ob.name, ob.data.as_pointer()
        if key not in shapes:
            mesh = ob.data if ob.type == 'MESH' else ob.to_mesh()
            faces = [p for p in mesh.polygons if glows[min(p.material_index, len(glows) - 1)] > 0] if mesh else []
            shapes[key] = [q for p in faces[::max(1, len(faces) // 12)][:12] for q in (p.center.copy(), *(mesh.vertices[v].co.lerp(p.center, .15) for v in p.vertices[:4]))]
        found.append((ob.name, max(glows), [i.matrix_world @ q for q in shapes[key]]))
    return found


def unseen_glow(seen, wet, level, least):
    """Names real lamps, signs and lit things that stand in the water of the picture and are not in the picture themselves, such as a lamp behind a lintel."""
    scene, cam, graph, eye = bpy.context.scene, bpy.context.scene.camera, bpy.context.evaluated_depsgraph_get(), Vector(seen['eye'])
    water, clear = np.pad(wet, 1), {}
    water = np.any([np.roll(water, k, (0, 1)) for k in [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1)]], axis=0)[1:-1, 1:-1]

    def reaches(start, end):
        """Nothing stands between the two but fog and glass."""
        way = (end - start).normalized()
        for _ in range(60):
            ok, hit, _, _, ob, _ = scene.ray_cast(graph, start + way * .002, way, distance=max(.001, (end - start).length - .01))
            if not ok or (hit - end).length < .03:
                return True
            if ob.name not in clear:
                clear[ob.name] = lets_through(ob)
            if not clear[ob.name]:
                return False
            start = hit
        return False

    def in_picture(spot):
        x, y, far = world_to_camera_view(scene, cam, spot)
        return (int(y * seen['tall']), int(x * seen['wide'])) if far > 0 and 0 <= x < 1 and 0 <= y < 1 else None

    names = {}
    for name, glow, points in glowing(graph):
        shown = []
        for q in points:
            if q.z > level + .02:
                floor = mirrored_at(eye, q, level)
                cell = in_picture(floor)
                light = glow * shine((eye.z - level) / (floor - eye).length)
                if cell and water[cell] and light > least:
                    shown.append((light, floor + UP * .005, q))
        if shown and not any(in_picture(q) and reaches(eye, q) for q in points) and any(reaches(floor, q) for _, floor, q in shown):
            names.setdefault(name, (max(light for light, _, _ in shown), points[0]))
    if names:
        order = sorted(names, key=lambda n: -names[n][0])
        few = [n for n in order if names[n][0] >= .25 * names[order[0]][0]][:6]
        rest = len(order) - len(few)
        print('LOOK OUT: the water shows ' + ', '.join('%s (x %.1f, y %.1f, z %.1f)' % (n, *names[n][1]) for n in few) + (f' and {rest} fainter or further ones' if rest else '') +
              ', which the camera does not see, so its light has no lamp in the picture. Move the lamp or the camera until both are in the picture, or keep it out of the water: '
              f'"hide={",".join(few)}". It goes on lighting the scene')
    return list(names)


def false_lamps(seen, level, fix=True):
    """Lamps the camera does not see but the water would mirror, as white balls and squares."""
    scene, cam, graph = bpy.context.scene, bpy.context.scene.camera, bpy.context.evaluated_depsgraph_get()
    eye = Vector(seen['eye'])
    for ob in scene.objects:
        if ob.type != 'LIGHT' or ob.hide_render or ob.data.type == 'SUN' or not ob.visible_glossy or ob.visible_camera and ob.data.type == 'AREA':
            continue
        spot = ob.matrix_world.translation
        if spot.z <= level:
            continue
        on_floor = mirrored_at(eye, spot, level)
        x, y, far = world_to_camera_view(scene, cam, on_floor)
        if far > 0 and -.05 < x < 1.05 and -.05 < y < 1.05 and not scene.ray_cast(graph, on_floor + UP * .01, spot - on_floor, distance=max(.01, (spot - on_floor).length - .15))[0]:
            print(f'LOOK OUT: the water would mirror the lamp {ob.name} as a bright shape, and the lamp itself cannot be seen' + (', now hidden from reflections' if fix else ''))
            if fix:
                ob.visible_glossy = False


def too_low(seen, on, now, level):
    """How many degrees the camera has to turn down before the brightest thing it sees is mirrored inside the picture. 0 when it is already."""
    cam, light = bpy.context.scene.camera, brightness(now)
    strong = ~on & (light > .4 * np.percentile(light[~on], 99.5))
    there = np.where(np.isnan(seen['place']), seen['eye'] + 500 * seen['ways'], seen['place'])[strong]
    there[:, 2] = 2 * level - there[:, 2]
    turned = (there - seen['eye']) @ np.array(cam.matrix_world.to_quaternion().to_matrix())      # in the camera's own directions: x right, y up, -z ahead
    corner = cam.data.view_frame(scene=bpy.context.scene)[2]
    miss = degrees(np.arctan2(corner.y, -corner.z) - np.median(np.arctan2(turned[:, 1], -turned[:, 2])))
    return int(np.ceil(miss)) + 3 if miss > 0 else 0


def warn(seen, on, info, now, level):
    """Says when the mirror has nothing to show, and what to do about it."""
    show, ground = np.percentile(info['light'][on], 98), np.median(brightness(now)[on])
    times = show / max(1e-6, ground * DARK)
    print(f'MIRROR the brightest reflection is {times:.1f} times as bright as the wet floor beside it')
    if times < 3:
        down = too_low(seen, on, now, level)
        if down:
            print(f'LOOK OUT: the brightest thing in the picture is mirrored below its lower edge, so the water has nothing to show. Turn the camera down: tilt={down}; or move it back')
        else:
            print('LOOK OUT: nothing bright stands behind the reflection, so the water will look black or not show at all. lamp=auto puts a warm light on the wall it mirrors; '
                  'or make the window or lamp in the picture brighter')
    if info['angle'] > 30:
        print(f'LOOK OUT: the camera looks down on the puddle at {info["angle"]:.0f} degrees; water mirrors little above 30. Lower the camera: eye={.35 * info["far"]:.1f}')
    return times


def remember(seen, info, level):
    """Keeps the places of the water, the reflection and the damp ground in the file, so that check= can measure any later picture of it."""
    pack = lambda m: base64.b64encode(np.packbits(m).tobytes()).decode()
    scene = bpy.context.scene
    scene['wet_floor_check'] = json.dumps(dict(wide=seen['wide'], tall=seen['tall'], view=[v for row in scene.camera.matrix_world for v in row], level=level, least=info['least'], walls=info['walls'],
                                               **{k: pack(info[k]) for k in ('wet', 'bright', 'damp')}))


def recall():
    scene = bpy.context.scene
    if 'wet_floor_check' not in scene:
        sys.exit('STOP: check= needs a file that this script has made wet')
    notes = json.loads(scene['wet_floor_check'])
    if not np.allclose(notes['view'], [v for row in scene.camera.matrix_world for v in row], atol=1e-3):
        print('LOOK OUT: the camera has moved since the floor was made wet. The puddles were placed for the old view: make the dry file wet again from the new one')
    size = notes['tall'], notes['wide']
    read = lambda text: np.unpackbits(np.frombuffer(base64.b64decode(text), 'u1'), count=size[0] * size[1]).reshape(size).astype(bool)
    return dict(wide=size[1], tall=size[0], eye=np.array(scene.camera.matrix_world.translation)), dict(notes, **{k: read(notes[k]) for k in ('wet', 'bright', 'damp')})


def exposure_for(now, wanted=LIT):
    """The Exposure that turns this brightness of the finished picture, 0 to 255, into the wanted one. Sends a row of greys through the scene's own view settings; nothing is rendered."""
    scene, steps = bpy.context.scene, np.linspace(-14, 8, 512)
    kind, path = scene.render.image_settings, os.path.join(bpy.app.tempdir, 'wet_floor_greys.png')
    greys = bpy.data.images.new('Greys', len(steps), 1, float_buffer=True)
    greys.pixels.foreach_set(np.c_[np.repeat(2.0 ** steps[:, None], 3, 1), np.ones(len(steps))].astype('f').ravel())
    with kept((kind, 'media_type file_format color_mode color_depth')):
        kind.media_type = 'IMAGE'
        kind.file_format, kind.color_mode, kind.color_depth = 'PNG', 'RGB', '16'
        greys.save_render(path, scene=scene)
    shot = bpy.data.images.load(path, check_existing=False)
    shot.colorspace_settings.name = 'Non-Color'
    shown = np.array(shot.pixels).reshape(len(steps), -1)[:, 0] * 255
    for image in (greys, shot):
        bpy.data.images.remove(image)
    shown = np.maximum.accumulate(shown) + np.arange(len(steps)) * 1e-6
    return scene.view_settings.exposure + float(np.interp(wanted, shown, steps) - np.interp(max(now, 1), shown, steps))


def measure(path, seen, info):
    """Brightness, 0 to 255, in the finished picture: the water where it mirrors the bright thing, the damp ground, the other water."""
    shot = bpy.data.images.load(path, check_existing=False)
    shot.colorspace_settings.name = 'Non-Color'
    values = np.empty(len(shot.pixels), 'f')
    shot.pixels.foreach_get(values)
    (wide, tall), n = shot.size, seen['wide']
    grey = brightness(values.reshape(tall, wide, -1)[..., :3]) * 255
    small = grey[((np.arange(seen['tall']) + .5) * tall / seen['tall']).astype(int)][:, ((np.arange(n) + .5) * wide / n).astype(int)]
    mid = lambda m: round(float(np.median(small[m]))) if m.any() else None
    shows = info['wet'] & info['bright']
    got = mid(shows), mid(info['damp'] & ~info['bright']), mid(info['wet'] & ~info['bright']), round(float(small.mean())), round(float(np.percentile(small, 75)))
    print('BRIGHT, 0 to 255 in the finished picture: reflection', got[0], '| damp ground', got[1], '| other water', got[2], '| whole picture', got[3])
    if got[0] is not None and got[1]:
        times = got[0] / got[1]
        print(f'CHECK the reflection is {times:.1f} times as bright as the damp ground: ' + ('good, 2 or more' if times >= 2 else 'TOO WEAK, it should be 2 or more'))
    if got[1] and got[2] is not None:
        print('CHECK water away from the reflection is', 'darker than the damp ground: good' if got[2] < got[1] else 'NOT darker than the damp ground. Fine where it mirrors a wall lit by a lamp; otherwise the walls are too pale: walls=0.5')
    if got[4] >= DIM:
        print(f'CHECK a quarter of the picture is brighter than {got[4]}: good, {DIM} or more')
    else:
        old = bpy.context.scene.view_settings.exposure
        need = exposure_for(got[4])
        print(f'CHECK a quarter of the picture is brighter than {got[4]}: TOO DARK, it should be {DIM} or more. The Exposure of this scene is {old:.1f}; exposure={need:.1f} brings the {got[4]} to about {LIT}' +
              ('. That is more than 2 steps, and what is bright turns white: put more light in the scene first' if need - old > 2 else '') +
              (f'. The walls were darkened as well: walls=1 leaves them as they were' if info.get('walls', 1) < 1 else ''))
    return got


# ---------------------------------------------------------------- more cinematic

def darken(seen, mats, keep=.5):
    """Large surfaces in the picture other than the floor keep only this much of their colour."""
    ids, counts = np.unique(seen['who'][seen['who'] >= 0], return_counts=True)
    share = {}
    for i, n in zip(ids, counts):
        name, slot = seen['names'][i]
        slots = bpy.data.objects[name].material_slots
        if slots and slots[slot].material and slots[slot].material not in mats:
            share[slots[slot].material] = share.get(slots[slot].material, 0) + n / seen['who'].size
    done = []
    for mat in [m for m, s in share.items() if s > .05]:
        for tree in trees_of(mat.node_tree):
            for s in [n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED' and n.inputs['Emission Strength'].default_value * max(n.inputs['Emission Color'].default_value[:3]) == 0]:
                colour, t = s.inputs['Base Color'], Tree(tree)
                if colour.is_linked:
                    t.join(t.blend(1.0, colour.links[0].from_socket, (keep, keep, keep, 1), 'MULTIPLY'), colour)
                else:
                    colour.default_value = (*(c * keep for c in colour.default_value[:3]), 1)
                done.append(mat.name)
    print('DARKER', sorted(set(done)))


def warm_lamp(seen, level, info, watts=None):
    """A warm light from above on the wall that the main puddle mirrors. The lamp itself is never seen, only the pool of light it makes."""
    scene, graph, eye = bpy.context.scene, bpy.context.evaluated_depsgraph_get(), Vector(seen['eye'])
    floor = Vector((*info['centre'], level))
    way = (floor - eye).normalized()
    way.z = -way.z
    ok, spot, face, _, ob, _ = scene.ray_cast(graph, floor + UP * .01, way)
    if not ok:
        print('LOOK OUT: the water mirrors the open sky here, a lamp has no wall to light')
        return None
    face = Vector((face.x, face.y, 0)).normalized() if abs(face.z) < .7 else Vector((-way.x, -way.y, 0)).normalized()
    top = spot + face * 1.1
    roof = scene.ray_cast(graph, top, UP)
    top.z = min(spot.z + 2.0, roof[1].z - .15 if roof[0] else 1e9)
    lamp = bpy.data.objects.new('Warm light', bpy.data.lights.new('Warm light', 'SPOT'))
    scene.collection.objects.link(lamp)
    lamp.location, lamp.rotation_euler = top, (spot - UP * .6 - top).to_track_quat('-Z', 'Y').to_euler()
    lamp.data.energy, lamp.data.color, lamp.data.spot_size, lamp.data.spot_blend, lamp.data.shadow_soft_size = watts or 240 * (spot - eye).length, (1, .5, .2), radians(125), 1, .15
    lamp.visible_glossy = lamp.visible_volume_scatter = False
    print(f'LAMP a warm light of {lamp.data.energy:.0f} W on {ob.name}, which the main puddle mirrors')
    return lamp


def haze(seen, density=None):
    """One box of thin fog over everything the camera sees."""
    spots = seen['place'][~np.isnan(seen['place'][..., 0])]
    low, high = np.minimum(spots.min(0), seen['eye']) - .5, np.maximum(spots.max(0), seen['eye']) + .5
    if density is None:
        density = min(.04, .25 / max(high - low))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(low + high) / 2)
    box = bpy.context.object
    box.name, box.scale, box.display_type = 'Haze', high - low, 'BOUNDS'
    mat = bpy.data.materials.new('Haze')
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    t = Tree(mat.node_tree)
    air = t.new('VolumeScatter', None, density)
    air.inputs['Anisotropy'].default_value = .4
    t.join(air.outputs[0], t.new('OutputMaterial').inputs['Volume'])
    box.data.materials.append(mat)
    print(f'HAZE density {density:.3f}')


def finish(glow=0.0, grade=False):
    """Glow round what is bright, then darker corners, in the compositor, behind whatever is there already; contrast in the view settings."""
    scene = bpy.context.scene
    tree = scene.compositing_node_group
    if tree is None:
        tree = scene.compositing_node_group = bpy.data.node_groups.new('Finish', 'CompositorNodeTree')
        tree.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        tree.links.new(tree.nodes.new('CompositorNodeRLayers').outputs['Image'], tree.nodes.new('NodeGroupOutput').inputs[0])
    out = next((n for n in tree.nodes if n.type == 'GROUP_OUTPUT' and n.inputs[0].is_linked), None)
    if out is None:
        print('LOOK OUT: the compositor of this file has no output, so glow and corners are left out')
        glow, grade_nodes = 0, False
    else:
        last, grade_nodes = out.inputs[0].links[0].from_socket, grade
    if glow and any(n.type == 'GLARE' for n in tree.nodes):
        print('GLOW is in this file already, no second one added')
        glow = 0
    if glow:
        n = tree.nodes.new('CompositorNodeGlare')
        for k, v in (('Type', 'Fog Glow'), ('Quality', 'High'), ('Threshold', 1.0), ('Strength', glow), ('Size', .6)):
            n.inputs[k].default_value = v
        tree.links.new(last, n.inputs['Image'])
        last = n.outputs['Image']
    if grade_nodes:
        mask, soft, mix = tree.nodes.new('CompositorNodeEllipseMask'), tree.nodes.new('CompositorNodeBlur'), tree.nodes.new('ShaderNodeMix')
        mask.inputs['Size'].default_value = (.95, .95)
        soft.inputs['Size'].default_value = [.22 * scene.render.resolution_x * scene.render.resolution_percentage / 100] * 2
        mix.data_type, mix.blend_type = 'RGBA', 'MULTIPLY'
        mix.inputs[0].default_value = .55
        tree.links.new(mask.outputs[0], soft.inputs['Image'])
        tree.links.new(last, mix.inputs[6])
        tree.links.new(soft.outputs[0], mix.inputs[7])
        last = mix.outputs[2]
    if glow or grade_nodes:
        tree.links.new(last, out.inputs[0])
        scene.render.use_compositing = True
    if grade:
        scene.view_settings.view_transform = 'AgX'
        scene.view_settings.look = 'AgX - Medium High Contrast'


# ---------------------------------------------------------------- the plain hall, and the whole job

def box(name, low, high, mat):
    x, y, z = zip(low, high)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(a, b, c) for c in z for b in y for a in x], [], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (1, 3, 7, 5), (3, 2, 6, 7), (2, 0, 4, 6)])
    mesh.materials.append(mat)
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def paint(name, colour, rough=.8, light=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    s = mat.node_tree.nodes['Principled BSDF']
    s.inputs['Base Color'].default_value, s.inputs['Roughness'].default_value = (*colour, 1), rough
    s.inputs['Emission Color'].default_value, s.inputs['Emission Strength'].default_value = (*colour, 1), light
    return mat


def stone(name, colour, slab=.9, joint=.012, rough=.75, upright=False):
    """Stone slabs from nothing but nodes: joints, a shade for each slab, grain."""
    mat = paint(name, colour, rough)
    t, s = Tree(mat.node_tree), mat.node_tree.nodes['Principled BSDF']
    here = t.new('NewGeometry').outputs['Position']
    if upright:                                            # for walls: along the wall and up
        x, y, z = t.new('SeparateXYZ', here).outputs
        here = t.new('CombineXYZ', t.maths('ADD', x, y, False), z, 0.0).outputs[0]
    slabs = t.new('TexBrick', here, (*colour, 1), (*(c * .72 for c in colour), 1), (*(c * .25 for c in colour), 1), 1.0, joint, .3, 0.0, slab * 1.6, slab)
    grain = t.new('TexNoise', here, None, 5.0, 12.0, .62).outputs['Fac']
    level = t.new('MapRange', grain, .3, .7, .55, 1.15).outputs[0]
    t.join(t.blend(1.0, slabs.outputs['Color'], t.new('CombineColor', level, level, level).outputs[0], 'MULTIPLY'), s.inputs['Base Color'])
    height = t.maths('SUBTRACT', t.maths('MULTIPLY', grain, .5), slabs.outputs['Fac'], False)
    bump = t.new('Bump', .8, .012)
    t.join(height, bump.inputs['Height'])
    t.join(bump.outputs[0], s.inputs['Normal'])
    return mat


def test_hall(length=11.0, width=5.0, height=3.8, floor=None, window=True, eye=1.1, lens=24):
    """A bare hall with one tall window at its far end and a warm lamp on the left wall."""
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    scene, h, t = bpy.context.scene, width / 2, .3
    wall, frame = stone('Wall', (.30, .27, .24), .45, upright=True), paint('Frame', (.03, .03, .03), .5)
    box('Floor', (-h - t, -t, -t), (h + t, length + t, 0), floor or stone('Floor', (.33, .30, .27)))
    box('Ceiling', (-h - t, -t, height), (h + t, length + t, height + t), paint('Plaster', (.20, .18, .16), .9))
    box('Left wall', (-h - t, -t, 0), (-h, length + t, height), wall)
    box('Right wall', (h, -t, 0), (h + t, length + t, height), wall)
    box('Wall behind', (-h, -t, 0), (h, 0, height), wall)
    if window:
        w, low, top = .16 * width, .9, height - .6         # half its width, its sill, its top
        for name, a, b in (('Under', (-h, 0), (h, low)), ('Over', (-h, top), (h, height)), ('Beside', (-h, low), (-w, top)), ('Beside', (w, low), (h, top))):
            box(f'{name} the window', (a[0], length, a[1]), (b[0], length + t, b[1]), wall)
        for x in (-w / 3, w / 3):
            box('Bar', (x - .03, length + .1, low), (x + .03, length + .16, top), frame)
        for z in (low + (top - low) / 3, low + (top - low) * 2 / 3):
            box('Bar', (-w, length + .1, z - .025), (w, length + .16, z + .025), frame)
    else:
        box('Far wall', (-h, length, 0), (h, length + t, height), wall)
    y = min(6.0, .55 * length)
    box('Wall lamp', (-h, y, 1.7), (-h + .09, y + .16, 2.15), paint('Lamp glass', (1, .5, .18), .5, 18))
    lamp = bpy.data.objects.new('Wall lamp light', bpy.data.lights.new('Wall lamp light', 'POINT'))
    lamp.location, lamp.data.energy, lamp.data.color, lamp.data.shadow_soft_size = (-h + .35, y + .08, 1.95), 45, (1, .5, .18), .08
    scene.collection.objects.link(lamp)
    scene.world = scene.world or bpy.data.worlds.new('World')
    scene.world.use_nodes = True
    sky = scene.world.node_tree.nodes['Background']
    sky.inputs['Color'].default_value, sky.inputs['Strength'].default_value = (.45, .62, 1, 1), 12
    cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
    scene.collection.objects.link(cam)
    cam.location, cam.data.lens = (.5, .5, eye), lens
    cam.rotation_euler = (Vector((-.1, length, eye * .4 + .55)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam
    scene.view_settings.view_transform = 'AgX'
    return cam


def render_settings(samples=512):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples, scene.cycles.use_denoising, scene.cycles.volume_biased = samples, True, True


def wet(given):
    """The whole job on the open scene. given: the words of the command line, as a dict of texts."""
    number = lambda name, other: float(given[name]) if name in given and given[name] not in ('auto', 'yes') else other
    scene, fix, all_ = bpy.context.scene, given.get('fix') != 'no', given.get('cinema') == 'yes'
    wants = lambda name: given.get(name, 'yes' if all_ else 'no') != 'no'
    cam = scene.camera
    if not cam or cam.data.type != 'PERSP':
        sys.exit('STOP: the scene needs an ordinary (perspective) camera: puddles are placed for what it sees')
    bpy.context.view_layer.update()
    if 'eye' in given or 'tilt' in given:
        cam.rotation_mode = 'XYZ'
    if 'eye' in given:
        level = find_floor(look(64))[0]['level']
        aim = cam.matrix_world.translation + cam.matrix_world.to_quaternion() @ Vector((0, 0, -8))
        cam.location.z = level + number('eye', .6)
        cam.rotation_euler = (aim - cam.location).to_track_quat('-Z', 'Y').to_euler()
        bpy.context.view_layer.update()
    if 'tilt' in given:
        cam.rotation_euler = (cam.matrix_world.to_quaternion() @ Quaternion((1, 0, 0), -radians(number('tilt', 0)))).to_euler()
        bpy.context.view_layer.update()
    if ('eye' in given or 'tilt' in given) and (cam.animation_data or cam.parent or cam.constraints):
        print('LOOK OUT: the camera is moved by keys, a parent or a constraint, which can undo eye= and tilt=; change it there')
    seen = look()
    ground, on, parts = find_floor(seen, number('level', None), given['floor'].split(',') if 'floor' in given else None, given.get('dry', '').split(','))
    mats, level = floor_materials(parts), ground['level']
    print(f'FLOOR at height {level:.2f} m, {on.mean():.0%} of the picture:', ', '.join(sorted({n for n, _ in parts})[:8]), '| materials', ', '.join(m.name for m in mats))
    if ground['hollow']:
        print(f'UNEVEN by {ground["uneven"] * 100:.0f} cm: the water is drawn to the low places')
    if ground['slope'] > 3:
        print(f'LOOK OUT: the ground slopes {ground["slope"]:.0f} degrees; water runs off above 3, so take less of it: water=0.12')
    beside = {n for i, (n, _) in enumerate(seen['names']) if n not in [p[0] for p in parts] and ((seen['face'] > .9) & (seen['who'] == i) & (np.abs(seen['place'][..., 2] - level) < .3)).mean() > .02}
    if beside:
        print('ALSO FLAT and left dry:', ', '.join(sorted(beside)), '(to wet them too, name every piece of ground with floor=)')
    if on.mean() < .12:
        print('LOOK OUT: the floor fills little of the picture; tilt the camera down until it fills a third')
    for name in [n for n in given.get('hide', '').split(',') if n]:
        these = [ob for ob in scene.objects if fnmatchcase(ob.name, name)]
        for ob in these:
            ob.visible_glossy = False
        print(f'HIDDEN from the water: {name}, {len(these)} objects' if these else f'LOOK OUT: hide={name} fits no object in this scene')
    if given.get('exposure', 'auto') != 'auto':
        print(f'EXPOSURE of the scene set from {scene.view_settings.exposure:.1f} to {number("exposure", 0):.1f}')
        scene.view_settings.exposure = number('exposure', 0)
    walls = number('walls', .5) if wants('walls') else 1.0
    if walls != 1:
        darken(seen, mats, walls)
    false_lamps(seen, level, fix)
    job = dict(water=number('water', WATER), damp=number('damp', DAMP), size=number('puddle', None), pattern=number('pattern', None),
               at=[float(v) for v in given['at'].split(',')] if 'at' in given else None, edge=number('edge', EDGE),
               near=[float(v) for v in given['near'].split(',')] if ',' in given.get('near', '') else given.get('near'))
    ask, (now, mirror) = given.get('lamp', 'no'), small_pictures(seen, mats, ground)
    if ask == 'no' and all_ and 'lamp' not in given:
        light = bright_places(seen, on, mirror)[0]
        ask = 'auto' if np.percentile(light[on], 98) < 10 * DARK * np.median(brightness(now)[on]) else 'no'
    if ask != 'no':
        rows = np.argwhere(on)                            # the middle of the floor, a little beyond half way
        middle = rows[np.abs(rows - np.array((np.quantile(rows[:, 0], .6), seen['wide'] / 2))).sum(1).argmin()]
        warm_lamp(seen, level, dict(centre=seen['place'][tuple(middle)][:2]), number('lamp', None))
        bpy.context.view_layer.update()
        now, mirror = small_pictures(seen, mats, ground)
    values, mounds, info = plan(seen, on, ground, mirror, **job)
    info |= dict(walls=walls, least=2 * DARK * float(np.median(brightness(now)[on])))
    times = warn(seen, on, info, now, level)
    info['unseen'] = unseen_glow(seen, info['wet'], level, info['least'])
    info['level'] = level
    group = wet_group(ground, mounds)
    values |= {'Dark': number('dark', DARK), 'Ripple': number('ripple', 0.0)}
    for mat in mats:
        make_wet(mat, group, values, fix)
    if given.get('haze', 'no') != 'no':
        haze(seen, number('haze', None))
    if wants('glow') or wants('finish'):
        finish(number('glow', .6) if wants('glow') else 0, wants('finish'))
    return seen, info, times


def main(words):
    given = dict(w.split('=', 1) for w in words if '=' in w)
    if 'check' in given:
        seen, info = recall()
        measure(os.path.abspath(given['check']), seen, info)
        if 'level' in info:
            unseen_glow(seen, info['wet'], info['level'], info['least'])
        return
    if given.get('exposure') == 'auto' and 'picture' not in given:
        sys.exit('STOP: exposure=auto measures the finished picture, so it needs picture=out.png')
    out = next(w for w in words if '=' not in w)
    if 'wet_floor_check' in bpy.context.scene:
        sys.exit('STOP: this floor is wet already. Start again from the dry file; to measure a picture of this one: check=picture.png')
    if not bpy.data.filepath and not bpy.data.materials.get('Floor'):
        test_hall()
    seen, info, _ = wet(given)
    remember(seen, info, info['level'])
    render_settings(int(given.get('samples', 512)))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out))
    if 'picture' in given:
        scene = bpy.context.scene
        with kept((scene.render, 'resolution_x resolution_y resolution_percentage filepath'), (scene.render.image_settings, 'media_type file_format color_mode color_depth')):
            if 'size' in given:                            # the file keeps its own size
                scene.render.resolution_x, scene.render.resolution_y = (int(v) for v in given['size'].split('x'))
                scene.render.resolution_percentage = 100
            scene.render.image_settings.media_type = 'IMAGE'
            scene.render.image_settings.file_format, scene.render.filepath = 'PNG', os.path.abspath(given['picture'])
            bpy.ops.render.render(write_still=True)
            quarter = measure(scene.render.filepath, seen, info)[4]
            lift_it = given.get('exposure') == 'auto' and quarter < DIM
            if lift_it:                                    # the same render, saved again; the card is not needed
                scene.view_settings.exposure = round(exposure_for(quarter), 1)
                print(f'EXPOSURE set to {scene.view_settings.exposure:.1f}, picture saved again')
                bpy.data.images['Render Result'].save_render(scene.render.filepath, scene=scene)
                measure(scene.render.filepath, seen, info)
        if lift_it:
            bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out))


if __name__ == '__main__':
    main(sys.argv[sys.argv.index('--') + 1:])
