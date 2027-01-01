"""Film finish: glow, lens fringe, contrast, colour, corners and grain, worked out from the untouched picture.

    blender -b your_scene.blend -P film_finish.py -- finished.blend picture=after.png before=before.png
    blender -b -P film_finish.py -- measure=any_finished.png against=the_same_untouched.png

The scene is rendered once, untouched, and measured. One group node, "Film finish", then goes in front of the scene's compositing output, in a new
file. No lamp, material or camera is touched. Without a scene (blender -b -P film_finish.py -- ...) it builds a small room to try it in.

  picture      file for the finished picture, at the scene's own size and samples; without it a quick small render is measured
  before       file for the same picture without the finish
  image        an OpenEXR picture that is rendered already: nothing is rendered again
  frames       frames=1,60,120 measures these pictures of a film and takes the most careful values for all of them
  view         view=AgX changes the view transform (the script never does that by itself)
  cinema       cinema=yes makes it more like a film: halation, soft, warmer light and darker corners, each only where it suits this picture; it prints
               what it took, what it left out, and why. Bars are never added by themselves
  measure      any saved picture (PNG or JPG), from this script or not: its numbers. No scene and no other option is needed, nothing is changed
  against      with measure: the same picture without its finish. Then every check is printed as OK or MISS, with what to change

Each part has a value of its own; what is not given is worked out. The neutral value, which switches a part off, is in brackets.

  glow         light spread round the bright parts (0)
  above        how bright a part has to be to glow, 1 = a white wall in full light
  reach        how far the glow goes, 0 to 1
  fringe       red and blue apart at the edge of the picture (0)
  contrast     (1)
  shadows      stops added to the darkest parts only (0)
  warm         light parts warmer, dark parts cooler (0)
  colour       saturation (1)
  corners      stops of light lost in the very corner (0)
  grain        grain, in stops (0)
  grainsize    in pixels of a picture 1080 high
  soft         share of a soft copy of the picture, 0 to 1 (0)
  halation     red ring round the lamps (0)
  bars         black bars for this shape, 2.39 = cinema (0)

Blender 5.0 or newer.
"""
import math
import os
import sys

import bpy
import numpy as np

NAME = 'Film finish'
LUM = np.array([.2126, .7152, .0722], np.float32)
#         socket         neutral  smallest  largest
PARTS = [('Glow',          0.0, 0, 10),    # how much light is spread round the bright parts
         ('Glow from',     1.0, 0, 1e6),   # scene light above which a part glows
         ('Glow size',      .5, 0, 1),     # share of the picture the glow reaches
         ('Halation',      0.0, 0, 10),    # the same in red, close to the bright parts
         ('Soft',          0.0, 0, 1),     # share of a soft copy of the whole picture
         ('Lens fringe',   0.0, 0, 1),     # red and blue slide apart towards the edge
         ('Contrast',      1.0, .3, 3),    # 1 = as it was
         ('Middle',        .18, 1e-6, 1e6),  # scene light that the contrast leaves alone
         ('Shadows',       0.0, -3, 3),    # stops added to the darkest parts only
         ('Warm and cool', 0.0, -.5, .5),  # light parts warmer, dark parts cooler
         ('Colour',        1.0, 0, 3),     # saturation, 1 = as it was
         ('Corners',       0.0, 0, 2),     # stops of light lost in the very corner
         ('Grain',         0.0, 0, 1),     # size of the grain's steps, in stops
         ('Grain size',    1.6, .2, 20),   # pixels, for a picture 1080 high
         ('Bars',          0.0, 0, 10)]    # width : height of the picture between black bars, 0 = none
WORDS = {'glow': 'Glow', 'above': 'Glow from', 'reach': 'Glow size', 'halation': 'Halation', 'soft': 'Soft', 'fringe': 'Lens fringe', 'contrast': 'Contrast',
         'shadows': 'Shadows', 'warm': 'Warm and cool', 'colour': 'Colour', 'corners': 'Corners', 'grain': 'Grain', 'grainsize': 'Grain size', 'bars': 'Bars'}


def look_out(text):
    print('LOOK OUT:', text)


# ---------------------------------------------------------------- the group

def build():
    """The node group. Order: glow, fringe, contrast, shadows, colour, corners, grain."""
    t = bpy.data.node_groups.new(NAME, 'CompositorNodeTree')
    face = t.interface
    face.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    face.new_socket('Image', in_out='INPUT', socket_type='NodeSocketColor')
    for name, start, low, high in PARTS:
        k = face.new_socket(name, in_out='INPUT', socket_type='NodeSocketFloat')
        k.default_value, k.min_value, k.max_value = start, low, high
    place = [0]

    def new(kind, label='', op=None):
        n = t.nodes.new(kind)
        n.label, n.location = label, (place[0] % 24 * 190, -(place[0] // 24) * 320)
        place[0] += 1
        if op:
            n.operation = op
        return n

    def put(socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            t.links.new(value, socket)
        else:
            socket.default_value = value

    def math_(op, a, b=0.0, label=''):
        n = new('ShaderNodeMath', label, op)
        put(n.inputs[0], a)
        put(n.inputs[1], b)
        return n.outputs[0]

    def vec(op, a, b=None, label=''):
        n = new('ShaderNodeVectorMath', label, op)
        put(n.inputs[0], a)
        if b is not None:
            put(n.inputs[3 if op == 'SCALE' else 1], b)
        return n.outputs[1 if op in ('LENGTH', 'DOT_PRODUCT') else 0]

    def xyz(x, y, z):
        n = new('ShaderNodeCombineXYZ')
        for s, v in zip(n.inputs, (x, y, z)):
            put(s, v)
        return n.outputs[0]

    def new_y(node, socket='Pixel', times=1.0, axis=1):
        n = new('ShaderNodeSeparateXYZ')
        put(n.inputs[0], node.outputs[socket])
        return math_('MULTIPLY', n.outputs[axis], times)

    g = new('NodeGroupInput').outputs

    # 1 glow: first, because it needs the full light of the lamps
    def glare(label, **given):
        n = new('CompositorNodeGlare', label)
        for key, value in dict({'Type': 'Fog Glow', 'Quality': 'High', 'Smoothness': .5}, **given).items():
            put(n.inputs[key], value)
        return n.outputs
    x = glare('1 glow', Image=g['Image'], Threshold=g['Glow from'], Strength=g['Glow'], Size=g['Glow size'])['Image']
    x = vec('ADD', x, glare('halation', Image=g['Image'], Threshold=g['Glow from'], Strength=g['Halation'], Size=.25, Tint=(1, .22, .06, 1))['Glare'])
    mist = glare('soft copy', Image=x, Threshold=0.0, Smoothness=0.0, Strength=1.0, Size=.5)['Glare']
    x = vec('ADD', vec('SCALE', x, math_('SUBTRACT', 1.0, g['Soft'])), vec('SCALE', mist, g['Soft']))
    # 2 fringe: the lens sees the glow too
    lens = new('CompositorNodeLensdist', '2 lens fringe')
    put(lens.inputs['Image'], x)
    put(lens.inputs['Dispersion'], g['Lens fringe'])
    # 3 contrast round the middle tone, half as much above it, so lamps do not burn out; red gets more of it and blue less
    x = vec('MAXIMUM', lens.outputs['Image'], (0, 0, 0))
    ratio = vec('DIVIDE', x, g['Middle'])
    def bend_by(k):
        return xyz(math_('ADD', k, g['Warm and cool']), k, math_('SUBTRACT', k, g['Warm and cool']))
    under = vec('POWER', vec('MINIMUM', ratio, (1, 1, 1)), bend_by(g['Contrast']), '3 contrast, dark parts')
    over = vec('POWER', vec('MAXIMUM', ratio, (1, 1, 1)), bend_by(math_('DIVIDE', math_('ADD', g['Contrast'], 1.0), 2.0)), '3 contrast, light parts')
    x = vec('SCALE', vec('MULTIPLY', under, over), g['Middle'])
    weights = tuple(float(v) for v in LUM)
    deep = math_('ADD', math_('DIVIDE', vec('DOT_PRODUCT', x, weights), math_('MULTIPLY', g['Middle'], .1)), 1.0)
    x = vec('SCALE', x, math_('POWER', 2.0, math_('DIVIDE', g['Shadows'], deep)), '3 shadows')
    # 4 colour
    grey = vec('DOT_PRODUCT', x, weights)
    x = vec('ADD', vec('SCALE', vec('SUBTRACT', x, grey), g['Colour'], '4 colour'), grey)
    # 5 corners: the natural fall-off of a lens, 0 in the middle and all of it in the corner
    pixel = new('CompositorNodeImageCoordinates')
    put(pixel.inputs[0], g['Image'])
    info = new('CompositorNodeImageInfo')
    put(info.inputs[0], g['Image'])
    half = vec('SCALE', info.outputs['Dimensions'], .5)
    r = math_('DIVIDE', vec('LENGTH', vec('SUBTRACT', pixel.outputs['Pixel'], half)), vec('LENGTH', half))
    bend = math_('SUBTRACT', math_('POWER', 2.0, math_('DIVIDE', g['Corners'], 2.0)), 1.0)
    fall = math_('ADD', math_('MULTIPLY', bend, math_('MULTIPLY', r, r)), 1.0)
    x = vec('SCALE', x, math_('DIVIDE', 1.0, math_('MULTIPLY', fall, fall)), '5 corners')
    # 6 grain: last, new for every picture of a film
    step = math_('DIVIDE', math_('MULTIPLY', g['Grain size'], new_y(info, 'Dimensions')), 1080.0)
    at = vec('DIVIDE', pixel.outputs['Pixel'], step)
    clock = new('CompositorNodeSceneTime')
    noise = new('ShaderNodeTexNoise', '6 grain')
    put(noise.inputs['Vector'], vec('ADD', at, xyz(.37, .71, math_('MULTIPLY', clock.outputs['Frame'], 7.37))))
    put(noise.inputs['Scale'], 1.0)
    put(noise.inputs['Detail'], 1.0)
    steps = vec('SCALE', vec('SUBTRACT', noise.outputs['Color'], (.5, .5, .5)), math_('MULTIPLY', g['Grain'], 8.0))
    flat = vec('DOT_PRODUCT', steps, (.3333, .3333, .3333))
    steps = vec('ADD', vec('SCALE', vec('SUBTRACT', steps, flat), .35), flat)
    x = vec('MULTIPLY', x, vec('POWER', (2.0, 2.0, 2.0), steps))
    # black bars, when a shape is given
    away = math_('ABSOLUTE', math_('SUBTRACT', new_y(pixel), new_y(info, 'Dimensions', .5)))
    inside = math_('LESS_THAN', away, math_('DIVIDE', new_y(info, 'Dimensions', .5, 0), g['Bars']))
    x = vec('SCALE', x, math_('MAXIMUM', inside, math_('LESS_THAN', g['Bars'], .01)), 'bars')
    # the picture's own see-through part comes back
    own = new('CompositorNodeSeparateColor')
    put(own.inputs[0], g['Image'])
    alpha = new('CompositorNodeSetAlpha')
    put(alpha.inputs['Image'], x)
    put(alpha.inputs['Alpha'], own.outputs['Alpha'])
    alpha.inputs['Type'].default_value = 'Replace Alpha'
    end = new('NodeGroupOutput')
    t.links.new(alpha.outputs[0], end.inputs[0])
    return t


# ---------------------------------------------------------------- a small stage where the picture is tried, away from the scene

def light_of(image):
    a = np.empty(image.size[0] * image.size[1] * 4, np.float32)
    image.pixels.foreach_get(a)
    return np.nan_to_num(a.reshape(image.size[1], image.size[0], 4), posinf=1e4, neginf=0)


def picture(name, a):
    im = bpy.data.images.new(name, a.shape[1], a.shape[0], alpha=True, float_buffer=True)
    im.pixels.foreach_set(np.ascontiguousarray(a, np.float32).ravel())
    im.update()
    return im


def smaller(a, wide):
    n = max(1, round(a.shape[1] / wide))
    h, w = a.shape[0] // n * n, a.shape[1] // n * n
    return a[:h, :w].reshape(h // n, n, w // n, n, 4).mean((1, 3))


def as_shown(path):
    """What a viewer sees: the saved picture's own numbers, 0 to 255."""
    im = bpy.data.images.load(path)
    im.colorspace_settings.name = 'Non-Color'
    a = light_of(im) * 255
    bpy.data.images.remove(im)
    return a


def copy_view(a, b):
    b.display_settings.display_device = a.display_settings.display_device
    for key in ('view_transform', 'look', 'exposure', 'gamma', 'use_white_balance', 'white_balance_temperature', 'white_balance_tint'):
        if hasattr(a.view_settings, key):
            setattr(b.view_settings, key, getattr(a.view_settings, key))


class Stage:
    """A scene of its own: picture -> Film finish -> file, with the view settings of the real scene. Nothing is rendered in it."""

    def __init__(self, scene, group, folder):
        self.s = s = bpy.data.scenes.new('Film finish stage')
        self.file = os.path.join(folder, 'film-finish-try.png')
        copy_view(scene, s)
        s.render.image_settings.file_format, s.render.image_settings.color_mode = 'PNG', 'RGB'
        s.render.compositor_device, s.render.compositor_precision = 'CPU', 'FULL'
        s.render.resolution_percentage = 100
        self.tree = t = bpy.data.node_groups.new('Film finish stage', 'CompositorNodeTree')
        t.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        s.compositing_node_group = t
        self.source, self.node, end = t.nodes.new('CompositorNodeImage'), t.nodes.new('CompositorNodeGroup'), t.nodes.new('NodeGroupOutput')
        self.node.node_tree = group
        t.links.new(self.source.outputs['Image'], self.node.inputs['Image'])
        t.links.new(self.node.outputs[0], end.inputs[0])

    def show(self, image):
        self.source.image = image
        self.s.render.resolution_x, self.s.render.resolution_y = image.size

    def make(self, parts, path=None, frame=1):
        for name, start, _, _ in PARTS:
            self.node.inputs[name].default_value = parts.get(name, start)
        self.s.frame_set(frame)
        self.s.render.filepath = path or self.file
        bpy.ops.render.render(write_still=True, scene=self.s.name)
        return None if path else smaller(as_shown(self.file), WIDE)[..., :3]

    def light(self, parts):
        """The picture's light after these parts, small."""
        how, path = self.s.render.image_settings, self.file.replace('.png', '.exr')
        how.file_format, how.color_depth = 'OPEN_EXR', '32'
        self.make(parts, path)
        how.file_format, how.color_depth = 'PNG', '8'
        im = bpy.data.images.load(path)
        a = smaller(light_of(im), WIDE)
        bpy.data.images.remove(im)
        return a

    def close(self):
        bpy.data.scenes.remove(self.s)
        bpy.data.node_groups.remove(self.tree)


# ---------------------------------------------------------------- measuring and working out

WIDE = 640                 # the pictures are measured about this wide
HALO, HAZE = 18, 2.5       # what the glow may add close to the bright parts and in the dark quarter, of 255
WHITE = .15, .3            # how much more of the picture may come to 240 or above, in %: by the glow, and by the contrast
DONE = 17, .2              # a picture with its dark parts at 17 or below and this many % near white is finished already
PALE = 40                  # cinema=yes: above this the picture has no depth that a soft copy could help
DARK, BLACK = 10, 14       # where the darkest 5% of the picture should be, of 255; how much of it may be black, in %


def spread(mask, reach):
    """The mask, made larger by reach pixels each way."""
    size = 2 * reach + 1
    a = np.pad(mask.astype(np.float32), ((reach + 1, reach), (reach + 1, reach))).cumsum(0).cumsum(1)
    return a[size:, size:] - a[:-size, size:] - a[size:, :-size] + a[:-size, :-size] > .5


def measure(shown):
    """The numbers the finish is worked out from, all as the viewer sees them (0 to 255)."""
    y = shown @ LUM
    h, w = y.shape
    v, u = np.mgrid[-1:1:h * 1j, -1:1:w * 1j]
    r = np.hypot(u * w, v * h) / math.hypot(w, h)
    warm = (shown[..., 0] - shown[..., 2]) / (shown.sum(2) + 1)
    lo, hi = np.percentile(y, [30, 90])
    low = (y <= lo) & (y > 4)
    return {'mean': y.mean(), 'dark': np.percentile(y, 5), 'middle': np.percentile(y, 50), 'p99': np.percentile(y, 99),
            'black': (y < 5).mean() * 100, 'white': (y >= 240).mean() * 100, 'burnt': (shown.min(2) >= 250).mean() * 100,
            'colour': ((shown.max(2) - shown.min(2)) / (shown.max(2) + 8)).mean(),
            'cast': warm.mean(), 'split': warm[y >= hi].mean() - warm[low].mean() if low.any() else 0.0,
            'corner': y[r > .85].mean() / max(y[r < .5].mean(), 1)}


def told(m):
    return (f'mean {m["mean"]:.0f}, dark parts {m["dark"]:.0f}, middle {m["middle"]:.0f}, bright parts {m["p99"]:.0f} of 255 | black {m["black"]:.1f}% | '
            f'near white {m["white"]:.2f}%, burnt out {m["burnt"]:.2f}% | colour {m["colour"]:.2f} | cast {m["cast"]:+.2f} | light parts warmer by {m["split"]:+.2f} | corners {m["corner"]:.2f} of the middle')


def between(f, low, high, turns):
    """The largest value for which f(value) is still true. f is true at low."""
    if f(high):
        return high
    for _ in range(turns):
        mid = math.sqrt(low * high)
        if f(mid):
            low = mid
        else:
            high = mid
    return low


def work_out(stage, full, times, asked):
    """All values for one picture. full: its light, times: 2 to the power of the view's exposure."""
    image = picture('Film finish full', full)          # the glow is tried at full size: on a smaller picture it reaches less far
    stage.show(image)
    light = smaller(full, WIDE)[..., :3] @ LUM * times
    before = stage.make({})
    m = measure(before)
    y0 = before @ LUM
    print('MEASURED ', told(m))
    done = m['dark'] <= DONE[0] and m['white'] >= DONE[1]
    if done:
        look_out(f'this picture measures like a finished one (dark parts {m["dark"]:.0f}, {m["white"]:.2f}% near white): contrast and colour stay as they are, and the glow is half of what fits.')
    p = {name: start for name, start, _, _ in PARTS}
    film = {}                  # what cinema=yes takes and leaves out, with the reason

    # Glow: only from what is brighter than a white wall in full light (1.0 on the viewer's scale) and twice as bright as the lit surfaces.
    # Of what is left, only the brightest 1% of the picture, or all that has a third of the brightest light.
    whole = full[..., :3] @ LUM * times
    top, walls = float(np.percentile(whole, 99.95)), float(np.percentile(whole, 90))
    p['Glow from'], p['Glow size'] = asked.get('Glow from', max(1.0, 2 * walls, min(float(np.percentile(whole, 99)), top / 3)) / times), asked.get('Glow size', .6)
    start = p['Glow from'] * times
    bright = light > start
    print(f'BRIGHT    glow starts at {start:.2f} (1 = a white wall in full light), {(whole > start).mean() * 100:.2f}% of the picture is above it, the brightest parts are at {top:.1f}')
    lamp = top >= 1.5 * start and bright.any()
    if 'Glow' in asked:
        p['Glow'] = asked['Glow']
    elif not lamp:
        look_out(f'nothing in the picture is clearly brighter than its lit surfaces ({top:.2f} against {start:.2f}), so there is no glow. glow=1 forces it.')
    else:
        ring = spread(bright, round(light.shape[1] * .025)) & ~spread(bright, round(light.shape[1] * .006)) & (y0 < 200)
        dark = y0 <= np.percentile(y0, 25)
        got = {}

        def gentle(v):
            y = stage.make(dict(p, Glow=v)) @ LUM
            got[v] = (y - y0)[ring].mean(), (y - y0)[dark].mean()
            return got[v][0] <= HALO and got[v][1] <= HAZE and (y >= 240).mean() * 100 <= m['white'] + WHITE[0]
        p['Glow'] = between(gentle, .05, 3, 6)
        whole_glow = p['Glow']
        if done:
            p['Glow'] /= 2
            gentle(p['Glow'])
        if p['Glow'] in got:
            print(f'GLOW      {p["Glow"]:.2f}: close to the bright parts it adds {got[p["Glow"]][0]:.1f} of 255, in the dark quarter {got[p["Glow"]][1]:.1f}'
                  + (f'. If this picture has no glow of its own yet, glow={whole_glow:.2g} gives all of it' if done else ''))
    if asked.get('cinema'):
        film['Halation'] = (.8, 'there is a lamp or a bright window') if lamp and p['Glow'] else (0.0, 'nothing in the picture glows')
        film['Soft'] = (.25, f'dark parts {m["dark"]:.0f}, so there is depth to keep') if m['dark'] <= PALE else (0.0, f'the picture is pale (dark parts {m["dark"]:.0f}, limit {PALE}), so it would only get less sharp')
        p.update({k: v[0] for k, v in film.items()})
    p.update({k: asked[k] for k in ('Halation', 'Soft') if k in asked})      # on top of the glow, which was found without them
    p['Lens fringe'] = asked.get('Lens fringe', .003)
    lens = ('Glow', 'Halation', 'Soft', 'Lens fringe')

    # Contrast: the dark parts go down to DARK, or come up when too much of the picture is black. The mean stays where it is.
    glowed = picture('Film finish glowed', stage.light(p))
    glow, p = {k: p[k] for k in lens}, dict(p, **{k: 0.0 for k in lens})
    stage.show(glowed)
    g = measure(stage.make(p))

    def settle(k):
        """Contrast k with the Middle that keeps the mean."""
        q = dict(p, Contrast=k)
        low, high = .002 / times, 2 / times
        for _ in range(7):
            q['Middle'] = math.sqrt(low * high)
            n = measure(stage.make(q))
            if (n['mean'] > g['mean']) == (k > 1):
                low = q['Middle']
            else:
                high = q['Middle']
        return q, n
    p['Middle'] = asked.get('Middle', .18 / times)
    if 'Contrast' in asked:
        p = settle(asked['Contrast'])[0] if 'Middle' not in asked and asked['Contrast'] != 1 else dict(p, Contrast=asked['Contrast'])
    elif g['dark'] > DARK and not done:
        low, high = 1.0, 1.25
        for _ in range(4):
            k = (low + high) / 2
            q, n = settle(k)
            good = n['dark'] >= DARK and n['black'] <= max(BLACK / 3, g['black']) and n['white'] <= g['white'] + WHITE[1]
            low, high = (k, high) if good else (low, k)
        p = q

    # Shadows: when too much is black, only the darkest parts come up; the rest keeps its contrast.
    p['Shadows'] = asked.get('Shadows', 0.0)
    if 'Shadows' not in asked and g['black'] > BLACK:
        low, high = 0.0, 1.0
        for _ in range(4):
            mid = (low + high) / 2
            low, high = (mid, high) if measure(stage.make(dict(p, Shadows=mid)))['black'] > BLACK else (low, mid)
        p['Shadows'] = high

    # Colour: the contrast must not make it louder. A little warm and cool, unless the picture has that already.
    warm = .03 if -.08 < m['split'] < .15 and not done else 0.0
    corners = .6 if m['corner'] > .5 else .3 if m['corner'] > .3 else 0.0
    if asked.get('cinema'):
        film['Warm and cool'] = (.08, 'light and dark parts have nearly the same colour') if warm else (0.0, 'the picture has its colours already')
        film['Corners'] = (corners + .2, f'the corners have {m["corner"]:.2f} of the light in the middle') if corners else (0.0, f'the corners are dark already ({m["corner"]:.2f} of the middle)')
        warm, corners = film['Warm and cool'][0], film['Corners'][0]
        words = {v: k for k, v in WORDS.items()}
        for name, (value, why) in film.items():
            print(f'CINEMA    {"your own value for" if name in asked else "took" if value else "left out"} {words[name]}' + (f'={asked[name]:g}' if name in asked else f'={value:g}: {why}' if value else f': {why}'))
        if 'Bars' not in asked:
            print('CINEMA    left out bars: they cut off the top and the bottom of the picture. bars=2.39 adds them, when nothing you need is there')
    p['Warm and cool'] = asked.get('Warm and cool', warm)
    n = measure(stage.make(p))
    p['Colour'] = asked.get('Colour', min(1.0, max(.75, g['colour'] / max(n['colour'], .01))))
    p['Corners'] = asked.get('Corners', corners)
    p['Grain'], p['Grain size'] = asked.get('Grain', .05), asked.get('Grain size', 1.6)
    p.update(glow)
    stage.show(image)
    print('FINISHED ', told(measure(stage.make(p))))
    p['Bars'] = asked.get('Bars', 0.0)
    bpy.data.images.remove(image)
    bpy.data.images.remove(glowed)
    return {name: float(v) for name, v in p.items()}


def judge(path, other=None):
    """Measures any saved picture; with the untouched one beside it, says for every check OK or MISS and what to change."""
    def load(name):
        if not os.path.isfile(name):
            sys.exit(f'No such picture: {name}')
        if name.lower().endswith(('.exr', '.hdr')):
            sys.exit(f'{name} holds the raw light, not what a viewer sees. Save it as a PNG with the view of the scene, and measure that.')
        return as_shown(name)

    def edge(a):
        """Rows that are black from side to side, at the top and at the bottom: the smaller number of the two."""
        lit = np.flatnonzero(a[..., :3].max((1, 2)) >= 4)
        return min(lit[0], len(a) - 1 - lit[-1]) if len(lit) else 0
    full, old = load(path), load(other) if other else None
    if other and full.shape != old.shape:
        sys.exit(f'The two pictures differ in size: {full.shape[1]} x {full.shape[0]} and {old.shape[1]} x {old.shape[0]}. Measure two of the same size.')
    bars = edge(full)
    if bars > len(full) * .02 and (old is None or edge(old) < bars / 2):
        print(f'BARS      {bars} black rows at the top and at the bottom are left out')
        full = full[bars:-bars]
        old = old[bars:-bars] if other else None
    a = smaller(full, WIDE)[..., :3]
    m = measure(a)
    print('MEASURED ', told(m))
    if not other:
        if m['dark'] <= DONE[0] and m['white'] >= DONE[1]:
            print(f'NEEDS     less or nothing: dark parts {m["dark"]:.0f} (finished is {DONE[0]} or below) and {m["white"]:.2f}% near white (finished is {DONE[1]} or more)')
        else:
            print(f'NEEDS     a finish can help: dark parts {m["dark"]:.0f} (finished is {DONE[0]} or below), {m["white"]:.2f}% near white (finished is {DONE[1]} or more)')
        print(f'{"OK  " if m["black"] <= 15 else "MISS"}      black {m["black"]:.1f}% (at most 15)')
        print('NOT KNOWN glow, haze, contrast, colour, corners and grain can only be judged beside the untouched picture: against=')
        return
    b = smaller(old, WIDE)[..., :3]
    n, y, y0 = measure(b), a @ LUM, b @ LUM
    print('UNTOUCHED', told(n))
    more, wide = y - y0, y.shape[1]
    bright = y0 >= max(np.percentile(y0, 99.7), 1)
    ring = spread(bright, round(wide * .025)) & ~spread(bright, round(wide * .006)) & (y0 < 200)
    ring = more[ring].mean() if ring.any() else 0.0
    # grain: how much rougher the flattest blocks of the untouched picture have become
    k = max(8, len(full) // 34)
    h, w = full.shape[0] // k * k, full.shape[1] // k * k
    new, was = ((p[:h, :w, :3] @ LUM).reshape(h // k, k, w // k, k) for p in (full, old))
    rough, tone = was.std((1, 3)), was.mean((1, 3))
    use = (tone > 20) & (tone < 200)
    dirt = (new.std((1, 3)) - rough)[use & (rough <= np.percentile(rough[use], 5))].mean() if use.any() else 0.0
    colour, corner = m['colour'] / max(n['colour'], .01), m['corner'] / max(n['corner'], .01)
    checks = [(m['black'] <= max(15, n['black']), f'black {m["black"]:.1f}% (at most 15, or what it was: {n["black"]:.1f})', 'less contrast=, less corners=, or raise shadows='),
              (m['white'] - n['white'] <= .5, f'near white {m["white"] - n["white"]:+.2f} points (at most +0.5)', 'less glow= or less contrast='),
              (abs(m['mean'] - n['mean']) <= 10, f'mean brightness {m["mean"] - n["mean"]:+.0f} (at most 10 either way)', 'brighter: less glow=, higher above=, less shadows=. Darker: less corners= or contrast='),
              (more[y0 <= np.percentile(y0, 25)].mean() <= 4, f'darkest quarter {more[y0 <= np.percentile(y0, 25)].mean():+.1f} (at most +4)', 'haze: less glow=, higher above=, less soft= or shadows='),
              (ring <= 25, f'round the brightest parts {ring:+.1f} (at most +25)', 'less glow='),
              (colour <= 1.15, f'colour x{colour:.2f} (at most x1.15)', 'less warm= or colour='),
              (corner >= .6, f'corners x{corner:.2f} (at least x0.6)', 'less corners='),
              (dirt <= 1, f'grain in the smooth parts {dirt:+.2f} (at most +1)', 'less grain=')]
    for good, text, mend in checks:
        print(f'OK        {text}' if good else f'MISS      {text}. Change: {mend}')
    bad = sum(not c[0] for c in checks)
    print(f'RESULT    {len(checks) - bad} of {len(checks)} checks are good. Now look at the picture itself: the order of the parts and the taste are not measured.')


# ---------------------------------------------------------------- the scene

def all_nodes(tree, seen=None):
    seen = seen if seen is not None else set()
    if tree is None or tree in seen:
        return
    seen.add(tree)
    for n in tree.nodes:
        if n.mute:
            continue
        yield n
        if n.type == 'GROUP':
            yield from all_nodes(n.node_tree, seen)


def ours(tree):
    return [n for n in tree.nodes if n.type == 'GROUP' and n.node_tree and n.node_tree.name.startswith(NAME)] if tree else []


class Untouched:
    """While this is open the scene renders its picture as it was, with full range of light. Everything is put back at the end."""

    def __init__(self, s, quick):
        r, tree = s.render, s.compositing_node_group
        how, self.kept, self.muted = r.image_settings, [], []
        self.times = max(1, round(r.resolution_x * r.resolution_percentage / 100 / 960)) if quick else 1

        def keep(thing, name, value):
            if hasattr(thing, name):
                self.kept.append((thing, name, getattr(thing, name)))
                setattr(thing, name, value)
        for name in ('color_depth', 'color_mode', 'file_format', 'media_type'):      # kept in this order, put back in the other
            if hasattr(how, name):
                self.kept.append((how, name, getattr(how, name)))
        if hasattr(how, 'media_type'):
            how.media_type = 'IMAGE'
        how.file_format = 'OPEN_EXR'
        how.color_mode, how.color_depth = 'RGBA', '32'
        for thing, name, value in ((r, 'filepath', r.filepath), (r, 'use_sequencer', False), (r, 'use_overwrite', True), (r, 'use_file_extension', True),
                                   (r, 'resolution_percentage', r.resolution_percentage / self.times)):
            keep(thing, name, int(value) if name == 'resolution_percentage' else value)
        if quick and r.engine == 'CYCLES':
            keep(s.cycles, 'samples', min(s.cycles.samples, 128))
            keep(s.cycles, 'use_denoising', True)
        for n in (tree.nodes if tree else []):
            if not n.mute and (n in ours(tree) or n.type == 'OUTPUT_FILE'):
                n.mute = True
                self.muted.append(n)
        self.s, self.frame = s, s.frame_current

    def take(self, path, frame):
        self.s.frame_set(frame)
        self.s.render.filepath = path
        bpy.ops.render.render(write_still=True, scene=self.s.name)
        im = bpy.data.images.load(path)
        a = light_of(im)
        bpy.data.images.remove(im)
        return a.repeat(self.times, 0).repeat(self.times, 1) if self.times > 1 else a

    def close(self):
        for thing, name, value in reversed(self.kept):
            setattr(thing, name, value)
        for n in self.muted:
            n.mute = False
        self.s.frame_set(self.frame)


def install(s, group, p, image=None):
    """Puts the group in the last link before the scene's compositing output. Returns what was changed, in words."""
    done, tree = [], s.compositing_node_group
    if tree is None:
        tree = bpy.data.node_groups.new('Compositing', 'CompositorNodeTree')
        s.compositing_node_group = tree
        done.append('compositing nodes made: the rendered picture goes through the finish to the output')
    elif tree.users > 1 or tree.library:
        s.compositing_node_group = tree = tree.copy()
        done.append('this scene got its own copy of its compositing nodes, because another scene uses them too')
    end = next((n for n in tree.nodes if n.type == 'GROUP_OUTPUT' and n.is_active_output), None) or tree.nodes.new('NodeGroupOutput')
    if not [k for k in end.inputs if k.enabled and k.type == 'RGBA']:
        tree.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    last = next(k for k in end.inputs if k.type == 'RGBA')
    old = ours(tree)
    if old:
        node = old[0]
        done.append('the Film finish that was there has new values')
        source = None if node.inputs[0].links else 'none'
    else:
        node = tree.nodes.new('CompositorNodeGroup')
        node.name = node.label = NAME
        node.location, node.width = (end.location.x, end.location.y - 40), 220
        end.location.x += 300
        source = last.links[0].from_socket if last.links else 'none'
        done.append('one node added in front of the compositing output: "Film finish"')
    node.node_tree = group
    node.mute = False
    if source == 'none':
        layers = next((n for n in tree.nodes if n.type == ('IMAGE' if image else 'R_LAYERS')), None) or tree.nodes.new('CompositorNodeImage' if image else 'CompositorNodeRLayers')
        layers.location = (node.location.x - 400, node.location.y)
        if image:
            layers.image = image
        else:
            layers.scene = s
        source = layers.outputs['Image']
    if source:
        tree.links.new(source, node.inputs[0])
    tree.links.new(node.outputs[0], last)
    for name, value in p.items():
        node.inputs[name].default_value = value
    if not s.render.use_compositing:
        s.render.use_compositing = True
        done.append('Compositing switched on (Output > Post Processing)')
    return done


def careful(found):
    """One set of values for a whole shot: of each part the most careful one that a picture asked for."""
    p = dict(found[0])
    for name in p:
        v = [f[name] for f in found]
        p[name] = max(v) if name in ('Glow from', 'Colour') else math.exp(sum(map(math.log, v)) / len(v)) if name == 'Middle' else min(v)
    return p


def try_room(s):
    """For an empty file: a plain room with a bulb, a white wall and a dark corner."""
    for ob in list(s.collection.all_objects):
        bpy.data.objects.remove(ob)

    def stuff(name, colour, rough=.6, light=0.0):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        b.inputs['Base Color'].default_value, b.inputs['Roughness'].default_value = (*colour, 1), rough
        b.inputs['Emission Color'].default_value, b.inputs['Emission Strength'].default_value = (*colour, 1), light
        return m

    def box(name, at, size, m):
        bpy.ops.mesh.primitive_cube_add(size=1, location=at)
        ob = bpy.context.object
        ob.name, ob.scale = name, size
        ob.data.materials.append(m)
    wall, wood, dark = stuff('wall', (.7, .67, .62)), stuff('wood', (.23, .12, .06), .4), stuff('dark', (.05, .06, .08), .5)
    box('floor', (0, 0, -.05), (5, 6, .1), wood)
    box('ceiling', (0, 0, 2.75), (5, 6, .1), wall)
    box('back wall', (0, 3.05, 1.35), (5, .1, 2.7), wall)
    box('left wall', (-2.55, 0, 1.35), (.1, 6, 2.7), wall)
    box('right wall', (2.55, 0, 1.35), (.1, 6, 2.7), dark)
    box('table', (-.6, 1.6, .7), (1.5, .8, .06), wood)
    for x in (-1.25, .05):
        box('table leg', (x, 1.6, .335), (.06, .7, .67), wood)
    box('cupboard', (1.9, 2.2, .9), (.9, 1.2, 1.8), dark)
    box('cable', (-.6, 1.6, 2.2), (.01, .01, 1.0), dark)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.06, location=(-.6, 1.6, 1.68))
    bpy.context.object.name = 'bulb'
    bpy.context.object.data.materials.append(stuff('bulb', (1, .72, .42), light=130))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.13, location=(-.85, 1.55, .86))
    bpy.context.object.data.materials.append(stuff('ball', (.6, .1, .07), .25))
    cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
    s.collection.objects.link(cam)
    s.camera, cam.location, cam.rotation_euler, cam.data.lens = cam, (.5, -2.7, 1.5), (math.radians(87), 0, math.radians(4)), 28
    s.world.color = (0, 0, 0)
    s.render.engine, s.cycles.samples, s.cycles.use_denoising = 'CYCLES', 128, True
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 1920, 1080, 50
    s.view_settings.view_transform, s.view_settings.exposure = 'AgX', 1
    print('EMPTY     a small room with one bulb was built to try the finish in')


def warn(s, o, asked, rendered):
    """What the owner should know; parts the picture has already are left out."""
    v, tree = s.view_settings, s.compositing_node_group
    if v.view_transform in ('Standard', 'Raw'):
        look_out(f'the view transform is {v.view_transform}: it cuts off all light above 1, so a lamp stays a flat patch. view=AgX mends that, and changes the look of the whole picture.')
    elif v.view_transform == 'False Color':
        look_out('the view transform is False Color, which is for measuring. view=AgX gives a picture.')
    if rendered and s.render.film_transparent:
        look_out('the background is see-through: glow that falls outside the objects is lost. Put the background in before the finish.')
    if rendered and s.render.engine == 'CYCLES' and not s.cycles.use_denoising:
        look_out('denoising is off: single bright dots will glow, and grain comes on top of the noise. Switch Denoise on.')
    if s.render.use_sequencer and s.sequence_editor and len(s.sequence_editor.strips):
        look_out('the video sequencer has strips, so Blender shows those and not this scene. Switch Output > Post Processing > Sequencer off to see the finish.')
    skip = {n for g in ours(tree) for n in all_nodes(g.node_tree)}
    for n in all_nodes(tree):
        if n in skip:
            continue
        if n.type == 'GLARE' and 'Glow' not in asked:
            look_out(f'the scene has a Glare node of its own ("{n.name}"), so no second glow is added. glow=1 adds one.')
            asked['Glow'] = 0.0
        elif n.type == 'LENSDIST' and 'Lens fringe' not in asked:
            look_out(f'the scene has a Lens Distortion node of its own ("{n.name}"), so no fringe is added.')
            asked['Lens fringe'] = 0.0
        elif n.type == 'GROUP' and n.node_tree and 'grain' in n.node_tree.name.lower() and 'Grain' not in asked:
            look_out(f'the scene has grain of its own ("{n.node_tree.name}"), so none is added.')
            asked['Grain'] = 0.0


def main():
    words = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    if any(w.startswith('measure=') for w in words):
        o = dict(w.split('=', 1) for w in words if '=' in w)
        if set(o) - {'measure', 'against'} or len(o) < len(words):
            sys.exit('With measure= only against= can be given.')
        return judge(os.path.abspath(o['measure']), os.path.abspath(o['against']) if 'against' in o else None)
    if not words or '=' in words[0] or not words[0].endswith('.blend'):
        sys.exit(__doc__)
    o = dict(w.split('=', 1) for w in words[1:] if '=' in w)
    wrong = [w for w in words[1:] if w.split('=')[0] not in {'picture', 'before', 'image', 'frames', 'view', 'cinema', *WORDS} or '=' not in w]
    if wrong:
        sys.exit(f'Not known: {" ".join(wrong)}\n{__doc__}')
    if bpy.app.version < (5, 0, 0):
        sys.exit('Blender 5.0 or newer is needed: older ones have no compositing node group.')
    out = os.path.abspath(words[0])
    if bpy.data.filepath and os.path.normcase(out) == os.path.normcase(os.path.abspath(bpy.data.filepath)):
        sys.exit('Give the finished file a new name: your own file is not overwritten.')
    files = {k: os.path.abspath(o[k]) for k in ('picture', 'before', 'image') if k in o}
    for path in (out, files.get('picture', out), files.get('before', out)):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    s, empty = bpy.context.scene, not bpy.data.filepath
    folder = os.path.dirname(out)

    given = None
    if 'image' in files:
        given = bpy.data.images.load(files['image'])
        if not given.is_float:
            look_out('this picture has no light above white, so lamps and white paper are the same to it: no glow. Use an OpenEXR file.')
        if empty:
            s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = *given.size, 100
            s.view_settings.view_transform = 'AgX' if given.is_float else 'Standard'
    elif empty:
        try_room(s)
    if not s.camera and not given:
        sys.exit('This scene has no camera, so there is no picture to finish.')
    if 'view' in o:
        s.view_settings.look = 'None'
        s.view_settings.view_transform = o['view']
        print(f'VIEW      {o["view"]}, look None')
    asked = {'cinema': True} if o.get('cinema') == 'yes' else {}
    times = 2 ** s.view_settings.exposure
    asked.update({WORDS[k]: float(v) for k, v in o.items() if k in WORDS})
    if 'Glow from' in asked:
        asked['Glow from'] /= times
    warn(s, o, asked, not given)

    # The untouched pictures
    frames = [int(f) for f in o['frames'].split(',')] if 'frames' in o else [s.frame_current]
    if 'frames' not in o and not given and s.frame_end > s.frame_start and any(a.users for a in bpy.data.actions):
        look_out(f'this file moves (frames {s.frame_start} to {s.frame_end}) and only frame {frames[0]} is measured. For a film give frames=first,brightest,darkest,last.')
    pictures = []
    if given:
        pictures.append(light_of(given))
    else:
        for i, f in enumerate(frames):
            sight = Untouched(s, quick='picture' not in files or i > 0)
            path = out[:-6] + (f'-untouched-{f}.exr' if len(frames) > 1 else '-untouched.exr')
            print(f'RENDER    frame {f}, untouched, to {path}', flush=True)
            try:
                pictures.append(sight.take(path, f))
            finally:
                sight.close()

    # The values
    group = build()
    stage = Stage(s, group, folder)
    found = [work_out(stage, a, times, dict(asked)) for a in pictures]
    if len(found) > 1:
        top = max(f['Glow from'] for f in found)
        if any(f['Glow from'] < top * .99 for f in found):
            print(f'SHOT      one threshold for all pictures: {top * times:.2f}')
            found = [work_out(stage, a, times, {**asked, 'Glow from': top}) for a in pictures]
    p = careful(found)
    back = {v: k for k, v in WORDS.items()}
    print('CHOSE     ' + ' '.join(f'{back[k]}={v * times if k == "Glow from" else v:.3g}' for k, v in p.items() if k in back) + f' | middle tone {p["Middle"] * times:.3g}')
    if files.get('picture') or files.get('before'):
        full = given or picture('Film finish picture', pictures[0])
        stage.show(full)
        for key, parts in (('before', {}), ('picture', p)):
            if key in files:
                stage.make(parts, files[key], frames[0])
                print('PICTURE  ', files[key])
        if not given:
            bpy.data.images.remove(full)
    stage.close()

    for line in install(s, group, p, given if empty else None):
        print('CHANGED  ', line)
    if given and not empty:
        bpy.data.images.remove(given)
    bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
    print('SAVED    ', out)
    print('OFF       in the Compositor select the node "Film finish" and press M. Each part has its own value on that node.')


if __name__ == '__main__':
    main()
