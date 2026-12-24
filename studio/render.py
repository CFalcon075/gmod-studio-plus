"""Draws the preview into a PNG picture without a window, so that an AI agent can look at its work."""

import math

from . import maths, mdl, png, scene as scene_module

NEAR = 1.0
BACKGROUND = (58, 64, 72)
# 5 x 7 letters: five columns for each character from space to ~, lowest bit on top. A widely used display font, the same table as in
# SparkFun's Nokia 5110 example (github.com/sparkfun/GraphicLCD_Nokia_5110, MIT licence, Copyright (c) 2016 SparkFun Electronics).
FONT = bytes.fromhex(
    "0000000000" "00005f0000" "0007000700" "147f147f14" "242a7f2a12" "2313086462" "3649552250" "0005030000" "001c224100" "0041221c00" "14083e0814"
    "08083e0808" "0050300000" "0808080808" "0060600000" "2010080402" "3e5149453e" "00427f4000" "4261514946" "2141454b31" "1814127f10" "2745454539"
    "3c4a494930" "0171090503" "3649494936" "064949291e" "0036360000" "0056360000" "0814224100" "1414141414" "0041221408" "0201510906" "324979413e"
    "7e1111117e" "7f49494936" "3e41414122" "7f4141221c" "7f49494941" "7f09090901" "3e4149497a" "7f0808087f" "00417f4100" "2040413f01" "7f08142241"
    "7f40404040" "7f020c027f" "7f0408107f" "3e4141413e" "7f09090906" "3e4151215e" "7f09192946" "4649494931" "01017f0101" "3f4040403f" "1f2040201f"
    "3f4038403f" "6314081463" "0708700807" "6151494543" "007f414100" "0204081020" "0041417f00" "0402010204" "4040404040" "0001020400" "2054545478"
    "7f48444438" "3844444420" "384444487f" "3854545418" "087e090102" "0c5252523e" "7f08040478" "00447d4000" "2040443d00" "7f10284400" "00417f4000"
    "7c04180478" "7c08040478" "3844444438" "7c14141408" "081414187c" "7c08040408" "4854545420" "043f444020" "3c4040207c" "1c2040201c" "3c4030403c"
    "4428102844" "0c5050503c" "4464544c44" "0008364100" "00007f0000" "0041360800" "0201020402")


class Picture:
    def __init__(self, width, height):
        self.w, self.h = width, height
        self.rgb = bytearray(bytes(BACKGROUND) * (width * height))
        self.near = [0.0] * (width * height)  # 1 / distance; bigger is closer

    def triangle(self, corners, paint):
        """corners: three (x, y, 1/depth, u/depth, v/depth, light/depth)."""
        (x0, y0, *_), (x1, y1, *_), (x2, y2, *_) = corners
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-6 or ((area > 0) != paint.mirrored and not paint.two_sides):  # seen from behind
            return
        w, h, rgb, near = self.w, self.h, self.rgb, self.near
        top, bottom = max(0, math.ceil(min(y0, y1, y2) - 0.5)), min(h - 1, math.floor(max(y0, y1, y2) - 0.5))
        if top > bottom or max(x0, x1, x2) < 0 or min(x0, x1, x2) > w:
            return
        # Every value changes evenly over the triangle: value = a + x * dx + y * dy
        planes = []
        for k in range(2, 6):
            v0, v1, v2 = corners[0][k], corners[1][k], corners[2][k]
            dx = ((v1 - v0) * (y2 - y0) - (v2 - v0) * (y1 - y0)) / area
            dy = ((v2 - v0) * (x1 - x0) - (v1 - v0) * (x2 - x0)) / area
            planes.append((v0 - x0 * dx - y0 * dy, dx, dy))
        (za, zx, zy), (ua, ux, uy), (va, vx, vy), (la, lx, ly) = planes
        edges = (((x0, y0), (x1, y1)), ((x1, y1), (x2, y2)), ((x2, y2), (x0, y0)))
        tw, th, texture = paint.w, paint.h, paint.pixels
        cr, cg, cb, ca = paint.color
        solid, add, test = paint.solid, paint.additive, paint.alpha_test
        for y in range(top, bottom + 1):
            fy = y + 0.5
            left, right = math.inf, -math.inf
            for (ax, ay), (bx, by) in edges:
                if (ay <= fy) != (by <= fy):
                    x = ax + (fy - ay) * (bx - ax) / (by - ay)
                    left, right = min(left, x), max(right, x)
            if left > right:
                continue
            first, last = max(0, math.ceil(left - 0.5)), min(w - 1, math.floor(right - 0.5))
            row = y * w
            for x in range(first, last + 1):
                fx = x + 0.5
                z = za + fx * zx + fy * zy
                i = row + x
                if z <= near[i]:
                    continue
                light = (la + fx * lx + fy * ly) / z
                r, g, b, a = cr, cg, cb, ca
                if texture:
                    t = (int((va + fx * vx + fy * vy) / z * th) % th * tw + int((ua + fx * ux + fy * uy) / z * tw) % tw) * 4
                    r, g, b = r * texture[t], g * texture[t + 1], b * texture[t + 2]
                    if not solid or test:
                        a *= texture[t + 3] / 255
                        if test and a < 0.5:
                            continue
                else:
                    r, g, b = r * 200, g * 200, b * 200
                p = i * 3
                if solid:
                    near[i] = z
                    rgb[p], rgb[p + 1], rgb[p + 2] = min(255, int(r * light)), min(255, int(g * light)), min(255, int(b * light))
                else:
                    keep = 1.0 if add else 1.0 - a
                    rgb[p] = min(255, int(rgb[p] * keep + r * light * a))
                    rgb[p + 1] = min(255, int(rgb[p + 1] * keep + g * light * a))
                    rgb[p + 2] = min(255, int(rgb[p + 2] * keep + b * light * a))


class Paint:
    def __init__(self, texture=None, color=(255, 255, 255, 255), material=None, blend=False):
        self.w, self.h, self.pixels = texture or (1, 1, None)
        m = material or {}
        self.color = (color[0] / 255, color[1] / 255, color[2] / 255, color[3] / 255)
        self.additive = m.get("additive", False)
        self.alpha_test = m.get("alpha_test", False)
        self.solid = not (blend or self.additive or m.get("translucent") or color[3] < 255)
        self.two_sides = m.get("two_sides", False) or blend
        self.mirrored = False


class Camera:
    """Looks along x of its matrix. Points come out as (right, down, depth)."""

    def __init__(self, matrix, fov_up_down, picture):
        self.inverse, self.picture = maths.invert(matrix), picture
        self.matrix = matrix
        self.zoom = picture.h / 2 / math.tan(math.radians(fov_up_down) / 2)

    def draw(self, matrix, points, paint):
        """points: triangles as a flat list of (position, u, v, light)."""
        m = maths.multiply(self.inverse, matrix)
        seen = []
        for (x, y, z), u, v, light in points:
            seen.append((m[0] * x + m[1] * y + m[2] * z + m[3], -(m[4] * x + m[5] * y + m[6] * z + m[7]), -(m[8] * x + m[9] * y + m[10] * z + m[11]), u, v, light))
        for i in range(0, len(seen) - 2, 3):
            corners = seen[i:i + 3]
            if all(c[0] < NEAR for c in corners):
                continue
            if any(c[0] < NEAR for c in corners):
                corners = self._cut(corners)
            screen = [self._screen(c) for c in corners]
            for k in range(1, len(screen) - 1):
                self.picture.triangle((screen[0], screen[k], screen[k + 1]), paint)

    @staticmethod
    def _cut(corners):
        """Cut off the part of a triangle that is behind the eye."""
        out = []
        for a, b in zip(corners, corners[1:] + corners[:1]):
            if a[0] >= NEAR:
                out.append(a)
            if (a[0] >= NEAR) != (b[0] >= NEAR):
                t = (NEAR - a[0]) / (b[0] - a[0])
                out.append(tuple(p + (q - p) * t for p, q in zip(a, b)))
        return out

    def _screen(self, c):
        depth = 1 / c[0]
        return (self.picture.w / 2 + c[1] * depth * self.zoom, self.picture.h / 2 + c[2] * depth * self.zoom, depth, c[3] * depth, c[4] * depth, c[5] * depth)


def _model_points(content, thing):
    """[(Paint, triangles)] and the outline points of one model."""
    m, groups = content.mesh(thing["model"], thing["pose"], thing["bodygroups"])
    materials = content.model_materials(m, thing["skin"])
    override = content.material(thing["material"]) if thing["material"] else None
    out = []
    for number, (points, normals, places, index) in groups.items():
        material = override or (materials[number] if number < len(materials) else {})
        texture = content.texture(material["texture"], 256) if material.get("texture") else None
        bright = thing["bright"] or material.get("unlit") or material.get("glow")
        corners = [((points[3 * n], points[3 * n + 1], points[3 * n + 2]), places[2 * n], places[2 * n + 1],
                    (normals[3 * n], normals[3 * n + 1], normals[3 * n + 2])) for n in range(len(points) // 3)]
        out.append((Paint(texture, thing["color"], material), [corners[n] for n in index], bright))
    return out


def _light(turned, normal, bright):
    if bright:
        return 1.0
    x, y, z = (turned[0] * normal[0] + turned[1] * normal[1] + turned[2] * normal[2],
               turned[4] * normal[0] + turned[5] * normal[1] + turned[6] * normal[2],
               turned[8] * normal[0] + turned[9] * normal[1] + turned[10] * normal[2])
    side = -0.45 * x + 0.35 * y + 0.82 * z  # light from above, slightly from behind the camera
    return 0.62 + 0.5 * side


def _box(low, high):
    x, y, z = zip(low, high)
    faces = [((0, 0, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1)), ((1, 0, 0), (1, 0, 1), (1, 1, 1), (1, 1, 0)), ((0, 0, 0), (0, 0, 1), (1, 0, 1), (1, 0, 0)),
             ((0, 1, 0), (1, 1, 0), (1, 1, 1), (0, 1, 1)), ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)), ((0, 0, 1), (0, 1, 1), (1, 1, 1), (1, 0, 1))]
    return [((x[a], y[b], z[c]), 0, 0, 0.9) for f in faces for a, b, c in (f[0], f[1], f[2], f[0], f[2], f[3])]


def text_blocks(text):
    """Little squares that form the text, 48 points high like in the game, centred on (0, 0). Yields (left, top, size)."""
    dot = 48 / 9
    width = len(text) * 6 * dot
    for n, letter in enumerate(text):
        code = ord(letter) - 32
        columns = FONT[code * 5:code * 5 + 5] if 0 <= code < 95 else b"\x7f\x41\x41\x41\x7f"
        for c, bits in enumerate(columns):
            for row in range(7):
                if bits >> row & 1:
                    yield (n * 6 + c) * dot - width / 2, row * dot - 3.5 * dot, dot


def draw(content, scene, width=640, height=480, yaw=None, pitch=15.0, distance=1.0, arrows=None):
    """PNG bytes. arrows: the thing that gets arrows for forward, right and up. yaw, pitch and distance only matter outside the first-person view. distance 1 = everything fits."""
    picture = Picture(width, height)
    ready, outline = [], []
    for thing in scene["things"]:
        if thing.get("hidden"):
            continue
        if thing["type"] == "model":
            matrix = maths.scale(thing["matrix"], thing["size"])
            if thing.get("missing"):
                pieces = [(Paint(color=(220, 60, 60, 255), material={"two_sides": True}), _box((-4, -4, -4), (4, 4, 4)), None)]
            else:
                try:
                    pieces = _model_points(content, thing)
                except mdl.ModelError as e:
                    scene["notes"].append(f"{thing['key']}: {e}")
                    continue
            for paint, corners, bright in pieces:
                paint.mirrored = thing.get("mirrored", False)
                if bright is not None:
                    corners = [(p, u, v, _light(thing["matrix"], n, bright)) for p, u, v, n in corners]
                ready.append((thing, matrix, corners, paint))
                if not thing.get("background"):
                    outline += [maths.transform(matrix, c[0]) for c in corners[::7]]
        else:
            m = thing["matrix"]
            outline.append((m[3], m[7], m[11]))

    if scene["view"] == "first":
        camera = Camera(maths.IDENTITY, scene_module.vertical_fov(scene["fov"]), picture)
    else:
        outline = outline or [(0.0, 0.0, 0.0)]
        low, high = [min(p[i] for p in outline) for i in range(3)], [max(p[i] for p in outline) for i in range(3)]
        centre = [(a + b) / 2 for a, b in zip(low, high)]
        reach = max(6.0, math.dist(low, high) / 2) * (1.5 if scene["view"] == "entity" else 2.2) * distance
        turn = maths.from_angles(pitch, (yaw if yaw is not None else {"third": 127.0, "entity": 215.0}[scene["view"]]), 0)
        far = reach / math.tan(math.radians(20))
        eye = tuple(c - turn[4 * i] * far for i, c in enumerate(centre))
        camera = Camera((*turn[:3], eye[0], *turn[4:7], eye[1], *turn[8:11], eye[2]), 40, picture)

    see_through = []
    for thing, matrix, corners, paint in ready:
        if paint.solid:
            camera.draw(matrix, corners, paint)
        else:
            see_through.append((matrix, corners, paint))
    for matrix, corners, paint in see_through:
        camera.draw(matrix, corners, paint)
    for thing in scene["things"]:
        if thing.get("hidden") or thing["type"] == "model":
            continue
        m = thing["matrix"]
        if thing["type"] == "sprite":
            material = content.material(thing["material"])
            texture = content.texture(material["texture"], 128) if material["texture"] else None
            w, h = thing["size"][0] / 2, thing["size"][1] / 2
            c = camera.matrix  # a sprite always faces the camera
            face = (c[0], c[1], c[2], m[3], c[4], c[5], c[6], m[7], c[8], c[9], c[10], m[11])
            corner = [((0, w, h), 0, 0, 1), ((0, -w, h), 1, 0, 1), ((0, -w, -h), 1, 1, 1), ((0, w, -h), 0, 1, 1)]
            camera.draw(face, [corner[i] for i in (0, 1, 2, 0, 2, 3)], Paint(texture, thing["color"], material, blend=True))
        else:  # letters lie on the forward/right side of the part, like cam.Start3D2D
            s, points = thing["size"], []
            for x, y, d in text_blocks(thing["text"]):
                corner = [((a * s, -b * s, 0), 0, 0, 1.25) for a, b in ((x, y), (x + d, y), (x + d, y + d), (x, y + d))]
                points += [corner[i] for i in (0, 1, 2, 0, 2, 3)]
            camera.draw(m, points, Paint(color=thing["color"], blend=True))
    if arrows:
        _arrows(camera, arrows)
    return png.encode(width, height, picture.rgb, 3)


def _arrows(camera, thing):
    """Red = forward, green = right, blue = up, along the directions that the position numbers of this thing use. Always in front."""
    m, f = thing["matrix"], thing["frame"]
    at = (m[3], m[7], m[11])
    depth = maths.transform(camera.inverse, at)[0]
    if depth < NEAR:
        return
    camera.picture.near = [0.0] * len(camera.picture.near)
    dot = depth / camera.zoom  # as large as one point of the picture
    long, thin = camera.picture.h * 0.2 * dot, 1.3 * dot
    frame, c = (*f[:3], at[0], *f[4:7], at[1], *f[8:11], at[2]), camera.matrix
    for letter, color, tip in (("F", (255, 60, 50, 255), (1, 0, 0)), ("R", (70, 230, 70, 255), (0, -1, 0)), ("U", (90, 140, 255, 255), (0, 0, 1))):
        end = [long * t for t in tip]
        paint = Paint(color=color, material={"two_sides": True})
        camera.draw(frame, _box([min(0, e) - thin for e in end], [max(0, e) + thin for e in end]), paint)
        x, y, z = maths.transform(frame, [e * 1.15 for e in end])
        s, points = 16 * dot / 48, []
        for a, b, d in text_blocks(letter):
            corner = [((0, -i * s, -j * s), 0, 0, 1.25) for i, j in ((a, b), (a + d, b), (a + d, b + d), (a, b + d))]
            points += [corner[i] for i in (0, 1, 2, 0, 2, 3)]
        camera.draw((*c[:3], x, *c[4:7], y, *c[8:11], z), points, paint)
