"""Draw scalable backplates for the eight original visual novel skins.

All geometry is authored in the button's own coordinates. Text, actions and
the hit rectangle are left to Ren'Py so the artwork can be replaced freely.
"""

import math

from PIL import Image, ImageChops, ImageDraw


def rgb(s):
    return tuple(bytes.fromhex(s[1:])[:3])


def mix(a, b, t):
    return tuple(round(i + (j - i) * t) for i, j in zip(a, b))


def bez(a, b, c, d, n=34):
    return [
        (
            u * u * u * a[0] + 3 * u * u * t * b[0] + 3 * u * t * t * c[0] + t * t * t * d[0],
            u * u * u * a[1] + 3 * u * u * t * b[1] + 3 * u * t * t * c[1] + t * t * t * d[1],
        )
        for i in range(n + 1)
        for t in [i / n]
        for u in [1 - t]
    ]


def paint(opt, palette, kind, width, height, bg, hot=False):
    w, h = max(1, int(width)), max(1, int(height))
    key = opt.get("ornament", "theme")
    if key == "theme":
        key = opt["key"]
    ink, mid, deep, gold = map(rgb, palette)
    light = mix(gold, (255, 255, 255), 0.61)
    base = rgb(bg)
    alpha = int(bg[7:], 16) if len(bg) > 7 else 255
    if hot:
        base = mix(ink, mid, 0.55)
        alpha = 252
    inverse = base == gold
    pen = ink if inverse else gold
    high = deep if inverse else light
    scale = 3 if w * h < 150000 and h < 320 else 2 if w * h < 600000 else 1
    W, H = w * scale, h * scale
    im = Image.new("RGBA", (W, H))

    def coords(points):
        return [(round(x * scale), round(y * scale)) for x, y in points]

    def color(c, a):
        return c + (int(a),)

    def line(points, c=pen, a=255, b=1):
        draw.line(coords(points), fill=color(c, a), width=max(1, round(scale * b)), joint="curve")

    def poly(points, c=pen, a=255):
        draw.polygon(coords(points), fill=color(c, a))

    def dot(x, y, r, c=pen, a=255, outline=False):
        box = coords([(x - r, y - r), (x + r, y + r)])
        if outline:
            draw.ellipse(box, outline=color(c, a), width=max(1, int(scale * r * 0.13)))
        else:
            draw.ellipse(box, fill=color(c, a))

    def leaf(x, y, r, angle, c=pen, a=255):
        def pt(f, g):
            return (
                x + r * (math.cos(angle) * f - math.sin(angle) * g),
                y + r * (math.sin(angle) * f + math.cos(angle) * g),
            )

        poly(
            bez(pt(0, 0), pt(0.8, -0.46), pt(1.1, -0.17), pt(1.65, 0.12), 12)
            + bez(pt(1.65, 0.12), pt(1, 0.1), pt(0.75, 0.7), pt(0, 0), 12),
            c,
            a,
        )

    def spark(x, y, r, c=high, a=255):
        poly(
            [
                (x + dx * r, y + dy * r)
                for dx, dy in [
                    (0, -1),
                    (0.16, -0.18),
                    (0.78, 0),
                    (0.16, 0.18),
                    (0, 1),
                    (-0.16, 0.18),
                    (-0.78, 0),
                    (-0.16, -0.18),
                ]
            ],
            c,
            a,
        )

    def crest(x, y, r):
        def pt(dx, dy):
            return x + r * dx, y + r * dy

        def path(*parts):
            return [pt(*v) for v in parts]

        stroke = max(0.8, 0.084 * r)
        if key == "harbor":
            poly(
                bez(*path((0.02, -1.15), (-0.1, -0.42), (-0.59, 0.03), (-0.83, 0.21)))
                + bez(*path((-0.83, 0.21), (-0.56, 0.10), (-0.32, 0.08), (0.02, 0.24))),
                high,
            )
            poly(bez(*path((0.19, -0.85), (0.64, -0.58), (0.68, -0.14), (0.8, 0.26))) + [pt(0.19, 0.07)])
            poly(path((-1, 0.34), (0.07, 0.48), (0.98, 0.33), (0.55, 0.71), (-0.66, 0.63)), pen)
            line(bez(*path((-1.15, 0.93), (-0.2, 0.55), (0.41, 1.25), (1.23, 0.66))), high, 212, stroke)
        elif key == "petal":
            for i in range(5):
                a = i * math.tau / 5 - 0.5
                leaf(x, y, r * 0.69, a, pen if i % 2 else high)
            dot(x, y, r * 0.18, mid)
            spark(*pt(0.98, -0.83), r * 0.31)
        elif key == "mist":
            line(
                path(
                    (-1.35, 0.52),
                    (-0.72, -0.13),
                    (-0.48, 0.12),
                    (0.11, -0.92),
                    (0.4, -0.35),
                    (0.57, -0.5),
                    (1.32, 0.52),
                ),
                pen,
                255,
                stroke,
            )
            poly(
                path((-0.39, 0.52), (0.11, -0.92), (0.13, -0.17), (0.46, 0.26), (0.26, 0.14), (0.66, 0.52)),
                high,
                220,
            )
            dot(*pt(-0.77, -0.51), r * 0.23, (238, 121, 86))
            line(path((-1, 0.79), (0.71, 0.79)), high, 200, stroke * 0.65)
        elif key == "folio":
            line(bez(*path((-0.93, 1), (-0.5, 0.34), (0.14, 0.61), (0.74, -1))), pen, 235, stroke)
            for i, j, a in [
                (-0.49, 0.61, -1.86),
                (-0.49, 0.61, 0.28),
                (0.01, 0.27, -1.83),
                (0.03, 0.23, -0.08),
                (0.34, -0.14, -0.92),
            ]:
                leaf(*pt(i, j), r * 0.65, a)
        elif key == "echo":
            for i, f in enumerate([0.25, 0.65, 0.41, 1, 0.6, 0.78, 0.32]):
                line(path(((i - 3) * 0.3, -f), ((i - 3) * 0.3, f)), high, 245, stroke * 1.75)
        elif key == "case":
            dot(*pt(-0.18, -0.2), 0.64 * r, pen, 255, True)
            line(path((0.23, 0.26), (0.86, 0.96)), high, 255, stroke * 2.35)
            line(path((-0.5, -0.14), (-0.12, -0.34), (0.1, -0.15)), pen, 190, stroke)
        elif key == "rail":
            line(path((-0.84, 0.87), (-0.16, -0.75)), pen, 255, stroke)
            line(path((0.84, 0.87), (0.16, -0.75)), pen, 255, stroke)
            for j in range(4):
                f = 0.36 + 0.21 * j
                line(path((-f, j * 0.42 - 0.52), (f, j * 0.42 - 0.52)), high, 230, stroke)
            spark(*pt(0.84, -0.68), 0.42 * r)
        else:
            dot(x, y, r * 0.5)
            for i in range(12):
                a = math.tau * i / 12
                line(
                    [pt(math.sin(a) * k, math.cos(a) * k) for k in (0.71, 1.18 if i % 3 == 0 else 0.96)],
                    pen,
                    238,
                    stroke,
                )

    def finish():
        im.alpha_composite(lines)
        return im if scale == 1 else im.resize((w, h), Image.Resampling.LANCZOS)

    lines = Image.new("RGBA", (W, H))
    draw = ImageDraw.Draw(lines)

    def shade(shape=None, fade=False, vertical=False):
        # Smooth glaze, strongest below text. Native Pillow gradients stay fast at 4K.
        g = Image.new("RGBA", (1, 64) if vertical else (64, 1))
        colors = []
        for i in range(64):
            u = i / 63
            k = math.sin(u * math.pi)
            if fade:
                f = min(1, max(0, k * 2.15)) ** 0.86
                if kind == "say":
                    f = 0.76 + 0.24 * f
            else:
                f = 1
            c = mix(base, light if inverse else mid, (0.08 + 0.13 * (1 - u)) if not fade else 0.18 * (1 - k))
            colors.append(c + (round(alpha * f),))
        g.putdata(colors)
        g = g.resize((W, H), Image.Resampling.BILINEAR)
        if shape:
            mask = Image.new("L", (W, H))
            ImageDraw.Draw(mask).polygon(coords(shape), fill=255)
            g.putalpha(ImageChops.multiply(g.getchannel("A"), mask))
        im.alpha_composite(g)

    if kind == "name":
        u = h / 60
        ribbon = (
            bez((0, 6 * u), (w * 0.32, 0), (w * 0.7, 10 * u), (w, 3 * u))
            + bez((w, 3 * u), (w * 0.8, 9 * u), (w * 0.93, 53 * u), (w * 0.65, 54 * u))
            + [(0, 55 * u)]
        )
        poly(ribbon, mix(deep, ink, 0.43), 235)
        line(bez((0, 55 * u), (w * 0.77, 57 * u), (w * 0.93, 60 * u), (w, 11 * u)), pen, 210, u * 1.15)
        crest(w * 0.82, 28 * u, 13 * u)
        return finish()
    if kind in ("menu", "say", "prefs", "slots", "tree"):
        if kind == "menu" and alpha == 0:
            return finish()
        wide = w > h * 1.6
        u = min(h / 195 if wide else h / 528, w / 520 if not wide else w / 965)
        u = max(0.25, u)

        def sweep(x, y, span, amp, c, a=190, b=1.35):
            points = [
                (x + span * f, y + math.sin(2 * math.pi * f - 0.6) * amp) for f in (i / 82 for i in range(83))
            ]
            line(points, c, a, u * b)

        if kind in ("slots", "tree"):
            shade(vertical=True)
            u = min(w / 1280, h / 720)
            sweep(0.01 * w, 0.127 * h, w * 0.98, 4 * u, gold, 185)
            sweep(0.02 * w, 0.94 * h, 0.96 * w, 7 * u, gold, 130)
            for i in range(8):
                spark(
                    w * (0.51 + i * 0.059), (0.095 + 0.022 * math.sin(i * 3)) * h, (3 + i % 3) * u, light, 175
                )
            crest(0.046 * w, 0.075 * h, 18 * u)
            return finish()
        if kind == "menu":
            # A title halo and a distinct divider, without enclosing the whole menu.
            shade(fade=True, vertical=wide)
            fade = Image.new("L", (1, 80))
            fade.putdata([round(255 * min(1, math.sin(i * math.pi / 79) * 2.9)) for i in range(80)])
            if wide:
                fade = fade.transpose(Image.Transpose.ROTATE_90)
            im.putalpha(
                ImageChops.multiply(im.getchannel("A"), fade.resize((W, H), Image.Resampling.BILINEAR))
            )
            y = h * (0.437 if wide else 0.251)
            end = w * (0.44 if wide else 0.9)
            sweep(w * 0.06, y, end - w * 0.06, 5 * u, pen, 230, 1.3)
            sweep(w * 0.11, y + 5 * u, end - w * 0.14, 4 * u, light, 160, 1)
            crest(end, y - 13 * u, 19 * u)
            if key in ("petal", "folio"):
                for i in range(5):
                    leaf(end - u * (i % 3) * 16, y - 36 * u - i * 12 * u, u * (6 + i), i * 1.78, light, 220)
            if key in ("harbor", "dune", "echo"):
                for i in range(4):
                    spark(
                        end - u * 24 * i, y - 40 * u + 10 * u * math.sin(i * 1.7), u * (4 + i % 3 * 2), light
                    )
            return finish()
        # The name ribbon joins the top edge of the dialogue surface.
        y = 9 * u
        edge = bez((0, y), (w * 0.16, 0), (w * 0.61, 21 * u), (w, y))
        if key in ("rail", "case", "echo"):
            edge = [
                (0, 20 * u),
                (20 * u, y),
                (w * 0.33, y),
                (w * 0.33 + 12 * u, 16 * u),
                (w - 20 * u, 16 * u),
                (w, 27 * u),
            ]
        if key in ("mist", "folio"):
            edge = [
                (w * i / 65, y + u * (2 * math.sin(i * 0.9) + 3 * math.sin(i * 2.65) + 2 * math.cos(i * 4)))
                for i in range(66)
            ]
        lower = bez((w, h - 10 * u), (w * 0.76, h - 29 * u), (w * 0.19, h + 9 * u), (0, h - 11 * u))
        shade(edge + lower, fade=wide and kind == "say", vertical=False)
        line(edge[1:-1] or edge, pen, 195, u * 1.4)
        line(lower[2:-1], light, 140, u * 1.1)
        if kind == "prefs":
            crest(w * 0.89, h * 0.135, 28 * u)
            sweep(w * 0.07, h * 0.24, w * 0.84, 3 * u, gold, 145)
        if key == "harbor":
            sweep(w * 0.56, h - 22 * u, w * 0.42, 9 * u, light, 195)
            sweep(w * 0.64, h - 17 * u, w * 0.34, 13 * u, mid, 253, 2.2)
            for i in range(9):
                dot(
                    w - (i * 15 + 20) * u,
                    h - u * (21 + math.sin(i * 1.17) * 11),
                    u * (1 + i % 3),
                    light,
                    202,
                    i % 2,
                )
        elif key in ("folio", "petal"):
            for i in range(9):
                leaf(
                    w - u * (22 + (i % 3) * 13), h - u * (13 + i * 9), u * (6 + i * 0.45), 1.92 * i, pen, 182
                )
            if key == "petal":
                crest(w - 53 * u, h - 41 * u, 19 * u)
        elif key == "mist":
            for i in range(4):
                poly(
                    [
                        (w - u * (i * 52 + 158), h - 14 * u),
                        (w - u * (i * 52 + 76), h - u * (45 + 20 * math.sin(i * 2))),
                        (w - u * (i * 52), h - 14 * u),
                    ],
                    mid,
                    64,
                )
        else:
            for i in range(6):
                spark(w - u * (18 + i * 17), h - u * (28 + 8 * math.sin(i)), u * (2 + i % 3 * 2))
        return finish()
    if kind == "slot":
        r = min(w, h) * 0.085
        shape = [(0, r), (r, 0), (w - 2 * r, 0), (w, r * 2), (w, h - r), (w - r, h), (0, h)]
        shade(shape, vertical=True)
        line(shape + [shape[0]], pen, 235 if hot else 143, r * 0.12)
        poly([(w - 2 * r, 0), (w, r * 2), (w - r * 2, r * 2)], pen, 234)
        line([(r, h - r), (r * 3, h - r)], light, 186, r * 0.14)
        crest(w - r * 1.75, h - r * 1.65, r * 0.78)
        return finish()
    # Buttons use purpose-specific silhouettes, matching normal and hover art.
    r = min(h, w * 0.44)
    if kind == "page":
        points = [
            (w / 2 + 0.455 * r * math.cos(i * math.tau / 56), h / 2 + 0.455 * r * math.sin(i * math.tau / 56))
            for i in range(57)
        ]
        shade(points, vertical=True)
        line(points, pen, 224 if inverse or hot else 130, r * 0.026)
        if inverse or hot:
            spark(w * 0.82, h * 0.22, r * 0.145)
        return finish()
    small = kind in ("quick", "back", "node")
    if key in ("case", "rail", "echo"):
        z = min(0.31 * r, w * 0.09)
        shape = [
            (0, h * 0.65),
            (z, h * 0.06),
            (w - z * 0.46, h * 0.06),
            (w, h * 0.39),
            (w - z, h * 0.94),
            (z * 0.43, h * 0.94),
        ]
        if key == "case":
            shape = [(0, h * 0.14), (w - z, h * 0.07), (w, h * 0.72), (w - z, h * 0.92), (z, h * 0.97)]
        shade(shape, vertical=True)
        line(shape[1:3], pen, 179, r * 0.024)
        line(shape[4:], pen, 229, r * 0.036)
        if not small:
            line([(z * 0.41, h * 0.72), (z * 1.32, h * 0.17)], high, 232, r * 0.06)
    elif key == "mist":
        shape = [
            (w * i / 74, h * (0.15 + 0.04 * math.sin(i * 5.2) + 0.03 * math.sin(i * 3.23))) for i in range(75)
        ]
        shape.extend(
            (w * i / 74, h * (0.88 + 0.044 * math.sin(i * 6.7) + 0.035 * math.sin(i * 3.2)))
            for i in range(74, -1, -1)
        )
        shade(shape, fade=True)
        line(shape[80:-9], pen, 210, r * 0.015)
    else:
        shape = bez((0, h * 0.6), (0.14 * w, -h * 0.18), (0.68 * w, 0.23 * h), (w, 0.05 * h))
        shape += bez((w, 0.05 * h), (0.89 * w, h * 1.22), (0.43 * w, 0.8 * h), (0, h * 0.97))
        if key == "petal":
            shape = bez((0, h * 0.51), (0.09 * w, -h * 0.24), (0.63 * w, 0.29 * h), (w, 0.06 * h))
            shape += bez((w, h * 0.06), (w * 0.95, h * 0.46), (w, h * 1.19), (w * 0.72, h * 0.88))
            shape += bez((w * 0.72, h * 0.88), (w * 0.49, h * 0.73), (w * 0.06, h * 1.32), (0, h * 0.51))
        if key == "folio":
            shape = bez((0, h * 0.88), (0.12 * w, -h * 0.13), (0.71 * w, h * 0.06), (w, h * 0.13))
            shape += bez((w, h * 0.13), (0.84 * w, h * 1.03), (0.54 * w, h), (0, h * 0.88))
        shade(shape, vertical=True)
        line(shape[2:29], high, 160, r * 0.019)
        line(shape[-31:-2], pen, 225, r * 0.024)
    if not small:
        x, y, d = min(w * 0.155, r * 0.93), h * 0.5, r * 0.212
        b = max(0.8, d * 0.115)
        if kind == "load":
            for sign in (-1, 1):
                line(
                    [
                        (x, y - 0.48 * d),
                        (x + sign * d * 0.36, y - d * 0.64),
                        (x + sign * d * 0.9, y - d * 0.64),
                        (x + sign * d * 0.9, y + d * 0.54),
                        (x + sign * d * 0.36, y + d * 0.54),
                        (x, y + d * 0.69),
                        (x, y - 0.48 * d),
                    ],
                    pen,
                    255,
                    b,
                )
            poly(
                [
                    (x + 0.33 * d, y - d * 0.62),
                    (x + 0.33 * d, y + d * 0.21),
                    (x + 0.47 * d, y + 0.06 * d),
                    (x + 0.58 * d, y + 0.21 * d),
                    (x + 0.58 * d, y - d * 0.62),
                ]
            )
        elif kind == "settings":
            for i in range(3):
                a = y + d * 0.51 * (i - 1)
                line([(x - 0.83 * d, a), (x + 0.83 * d, a)], pen, 246, b)
                dot(x + d * (-0.41, 0.39, -0.15)[i], a, d * 0.196, high)
        elif kind == "exit":
            line(
                [
                    (x + 0.05 * d, y - 0.82 * d),
                    (x - 0.79 * d, y - 0.82 * d),
                    (x - 0.79 * d, y + 0.82 * d),
                    (x + 0.05 * d, y + 0.82 * d),
                ],
                pen,
                255,
                b,
            )
            line([(x - 0.31 * d, y), (x + 0.92 * d, y)], high, 255, b)
            line(
                [(x + 0.44 * d, y - 0.43 * d), (x + 0.92 * d, y), (x + 0.44 * d, y + 0.43 * d)], high, 255, b
            )
        else:
            crest(x, y, d)
        spark(w - min(w * 0.13, r * 0.85), h * 0.43, r * (0.15 if hot else 0.083), high, 242)
        if hot:
            spark(w - min(w * 0.21, r * 1.26), h * 0.65, r * 0.074)
            line([(w * 0.33, h * 0.86), (w * 0.67, h * 0.86)], high, 220, r * 0.021)
    return finish()
