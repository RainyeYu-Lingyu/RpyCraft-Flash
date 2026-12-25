"""Original parametric screen family. No game files, image references or fixed project names."""

import json
import math
from functools import lru_cache

from PIL import Image, ImageDraw

import layouts as L
import placement as P

# skin / name / panel / light / paper / seal
PALETTES = {
    "leaf": ("青露 / 四叶草", "#113e41", "#96f1c7", "#edfff5", "#147756"),
    "sakura": ("樱信 / 花瓣", "#532c49", "#ffbabb", "#fff3ef", "#9c435d"),
    "star": ("流光 / 星轨", "#19244c", "#a5ddff", "#e9f3ff", "#3451a0"),
    "sun": ("秋笺 / 银杏", "#513321", "#ffda8b", "#fff7de", "#94502a"),
}
NAMES = {k: v[0] for k, v in PALETTES.items()}
MAP = dict(
    harbor="leaf",
    petal="sakura",
    rail="star",
    dune="sun",
    mist="leaf",
    case="sakura",
    echo="star",
    folio="sun",
)


def active(o):
    return o.get("ornament") in PALETTES


def select(o, k, color_only=False):
    if not color_only:
        for view in L.STYLES:
            L.apply(o, view, k)
    _, ink, glow, _, _ = PALETTES[k]
    o.update(
        ornament=k,
        panel=ink,
        accent=glow,
        text="#ffffff",
        colors=[glow, "#fff2d6"],
        menu_alpha=81,
        say_alpha=90,
    )


def rgb(c):
    return tuple(bytes.fromhex(c[1:7])) if isinstance(c, str) else c[:3]


def mix(a, b, t):
    return tuple(round(x * (1 - t) + y * t) for x, y in zip(rgb(a), rgb(b)))


def rgba(c, n=255):
    return (*rgb(c), int(max(0, min(n, 255))))


def geometry(t, o):
    if rects := L.menu(o):
        return rects
    x, y, w, h = t.menu_panel(o)
    if w > 800:
        return [(x + 32, y + 5, w - 64, 81)] + [
            (x + 25 + i * ((w - 50) // 4), y + 97, (w - 50) // 4 - 9, 69) for i in range(4)
        ]
    return [(x + 17, y + 4, w - 34, 134)] + [(x + 20, y + 161 + i * 82, w - 40, 70) for i in range(4)]


def dialog(t, o, role):
    return P.rect(o, "say", "panel", base_dialog(t, o, role))


def base_dialog(t, o, role):
    if rect := L.dialogue(o):
        return rect
    if t.talk_layout(o) == "adv":
        return (101, 485, 1078, 169 if o["quick"] else 199)
    return t._legacy_dialogue(o, role)


def plan(t, o, v, role=0):
    for _, item in P.adjusted(t, o, v, role):
        yield item


def base_plan(t, o, v, role=0):
    k = o["ornament"]
    _, _, _, paper, seal = PALETTES[k]
    ink = o["panel"]
    white = o["text"]
    sample = t.THEMES[o["key"]][7]

    def button(rect, label, kind, action, size=23, fg=None):
        return ("button", *rect, label, fg or white, kind, size, action)

    def tx(rect, label, size, color):
        return ("text", *rect, label, color, "", size, "")

    if v == "main":
        boxes = geometry(t, o)
        yield tx(boxes[0], o["title"] or t.THEMES[o["key"]][0], o["title_size"], white)
        for i, (label, task) in enumerate(
            [
                ("开始故事", "Start()"),
                ("读取存档", "ShowMenu('load')"),
                ("游戏设置", "ShowMenu('preferences')"),
                ("退出游戏", "Quit(confirm=True)"),
            ]
        ):
            yield button(boxes[i + 1], label, "main" + str(i), task, o["menu_size"])
        yield button((1037, 645, 192, 52), "剧情进程", "progress", "ShowMenu('rpc_progress')", 21)
    if v == "say":
        who, what = L.words(o, dialog(t, o, role))
        variant = L.style(o, "say")
        yield ("who", *who, o["names"][role], o["colors"][role], "", 25 if variant == "star" else 29, "")
        body = ink if variant == "sakura" and white.lower() == "#ffffff" else white
        yield ("what", *what, sample[role], body, "", o["size"], "")
        if o["quick"]:
            for i, (n, task) in enumerate(
                [
                    ("存档", "ShowMenu('save')"),
                    ("读档", "ShowMenu('load')"),
                    ("快存", "QuickSave()"),
                    ("快读", "QuickLoad()"),
                    ("自动", "Preference('auto-forward','toggle')"),
                    ("快进", "Skip()"),
                    ("历史", "ShowMenu('history')"),
                    ("设置", "ShowMenu('preferences')"),
                    ("隐藏", "HideInterface()"),
                ]
            ):
                yield button((117 + i * 117, 661, 114, 46), n, "quick" + str(i), task, 20)
    if v == "choice":
        x, y, b, h = t.choice_rect(o)
        for i in range(2):
            yield button(
                (x, y + (h + o["choice_gap"]) * i, b, h), sample[2 + i], "choice", "", o["choice_size"]
            )
    if v in ("slots", "prefs"):
        dark = v == "slots" and L.style(o, v) == "star"
        yield tx(
            (109, 39, 665, 60),
            "存档  /  SAVE" if v == "slots" else "设置  /  OPTIONS",
            35,
            white if dark else ink,
        )
        yield button((1034, 34, 170, 52), "返回", "back", "Return()", 22, seal)
    if v == "slots":
        n = o["pages"]
        for i in range(n):
            yield button(L.page(o, i), str(i + 1), "page", "FilePage(%d)" % (i + 1), 22, seal)
    if v == "prefs":
        yield tx((111, 151, 418, 48), "阅读与显示", 28, seal)
        yield tx((696, 151, 450, 48), "声音与节奏", 28, seal)
        for x, y, label, a in [
            (98, 234, "窗口模式", "Preference('display','window')"),
            (323, 234, "全屏模式", "Preference('display','fullscreen')"),
            (98, 317, "仅跳已读", "Preference('skip','seen')"),
            (323, 317, "全部快进", "Preference('skip','all')"),
            (98, 400, "转场动画", "Preference('transitions','toggle')"),
            (323, 400, "自动阅读", "Preference('auto-forward','toggle')"),
            (98, 513, "返回标题", "MainMenu(confirm=True)"),
            (323, 513, "退出游戏", "Quit(confirm=True)"),
        ]:
            yield button((x, y, 207, 60), label, "pill", a, 22, seal)
        for i, (label, task) in enumerate(
            [
                ("音乐音量", "music volume"),
                ("音效音量", "sound volume"),
                ("语音音量", "voice volume"),
                ("文字速度", "text speed"),
                ("自动间隔", "auto-forward time"),
            ]
        ):
            y = 231 + i * 73
            yield tx((690, y + 4, 146, 46), label, 22, ink)
            yield ("bar", 830, y + 6, 342, 34, "", seal, paper, 0, task)


def ramp(w, h, pairs, horiz=False):
    n = w if horiz else h
    line = Image.new("RGBA", (n, 1) if horiz else (1, n))
    data = []
    for i in range(n):
        u = i / max(1, n - 1)
        for (a, l), (b, r) in zip(pairs, pairs[1:]):
            if u <= b:
                data.append(tuple(round(x + (y - x) * (u - a) / (b - a)) for x, y in zip(l, r)))
                break
    line.putdata(data)
    return line.resize((w, h), Image.Resampling.NEAREST)


class Pen:
    def __init__(self, image, key, scale):
        self.im = image
        self.d = ImageDraw.Draw(image)
        self.k = key
        self.r = scale

    def points(self, pts):
        return [(round(x * self.r), round(y * self.r)) for x, y in pts]

    def line(self, pts, c, t=1):
        self.d.line(self.points(pts), fill=c, width=max(1, round(t * self.r)), joint="curve")

    def curve(self, p0, p1, p2, p3, c, t=1):
        q = [
            tuple(
                (1 - u) ** 3 * a + 3 * (1 - u) ** 2 * u * b + 3 * (1 - u) * u * u * d + u**3 * e
                for a, b, d, e in zip(p0, p1, p2, p3)
            )
            for u in [i / 40 for i in range(41)]
        ]
        self.line(q, c, t)

    def disc(self, x, y, r, c):
        self.d.ellipse(self.points([(x - r, y - r), (x + r, y + r)]), fill=c)

    def star(self, x, y, r, c):
        self.d.polygon(
            self.points(
                [
                    (
                        x + r * math.sin(i * math.pi / 4) * (1 if i % 2 == 0 else 0.28),
                        y + r * math.cos(i * math.pi / 4) * (1 if i % 2 == 0 else 0.28),
                    )
                    for i in range(8)
                ]
            ),
            fill=c,
        )

    def blade(self, x, y, r, a, c, edge):
        def pt(u, v):
            return (x + r * (u * math.cos(a) - v * math.sin(a)), y + r * (u * math.sin(a) + v * math.cos(a)))

        pts = []
        for j in range(33):
            t = j * math.pi / 16
            u = 0.5 - 0.5 * math.cos(t)
            v = 0.21 * math.sin(t) * (0.77 + 0.44 * u)
            if self.k == "sakura":
                u -= 0.16 * max(0, 1 - abs(t - math.pi) * 2)
                v *= 1.36
            if self.k == "sun":
                v *= u * 1.85
                u += math.sin(5 * t) * 0.04 * u
            pts.append(pt(u, v))
        self.d.polygon(self.points(pts), fill=c)
        self.line(pts, edge, 0.85)
        self.line([pt(0.05, 0), pt(0.71, -0.01)], edge, 0.75)

    def bloom(self, x, y, r, c, e, a=0):
        if self.k == "star":
            self.star(x, y, r, c)
            self.star(x, y, r * 0.58, e)
            self.star(x + r * 0.82, y - r * 0.74, r * 0.25, e)
            return
        n = 5 if self.k == "sakura" else 4
        for i in range(n):
            self.blade(
                x,
                y,
                r,
                a + math.pi * 0.25 + i * math.tau / n,
                rgba(c) if i % 2 == 0 else rgba(mix(c, e, 0.23)),
                e,
            )
        self.disc(x, y, r * 0.15, e)

    def spray(self, x, y, r, sign, c, e):
        def q(u, v):
            return (x + sign * u * r, y + v * r)

        self.curve(q(0, -1.1), q(0.12, -0.21), q(0.35, -0.2), q(1.35, 0), e, 1.25)
        self.curve(q(0, -0.85), q(0.19, -0.16), q(0.58, -0.03), q(1.03, -0.06), e, 0.75)
        if self.k != "star":
            for u, v, a, m in [
                (0.14, -0.55, -1.05, 0.22),
                (0.45, -0.22, -0.58, 0.23),
                (0.62, -0.14, -0.15, 0.16),
                (0.96, -0.07, -0.54, 0.18),
            ]:
                self.blade(*q(u, v), r * m, a if sign > 0 else math.pi - a, c, e)
        self.bloom(*q(0.28, -0.32), 0.275 * r, c, e, 0.06)
        for u, v, m in [
            (0.76, -0.37, 0.066),
            (0.45, -0.77, 0.042),
            (1.07, -0.2, 0.035),
            (0.08, -0.14, 0.04),
            (0.56, -0.5, 0.03),
            (0.57, -0.09, 0.04),
        ]:
            self.star(*q(u, v), r * m, e)

    def icon(self, i, x, y, c):
        paths = [
            [
                [(-10, -9), (6, -9), (10, -5), (10, 9), (-10, 9), (-10, -9)],
                [(-6, -8), (-6, -2), (4, -2), (4, -8)],
                [(-6, 9), (-6, 3), (6, 3), (6, 9)],
            ],
            [
                [(-10, 7), (-10, -8), (-2, -8), (1, -5), (9, -5), (9, -2)],
                [(-10, 7), (-6, -2), (12, -2), (8, 7), (-10, 7)],
            ],
            [[(-9, 2), (-9, 9), (9, 9), (9, 2)], [(0, -10), (0, 4)], [(-6, -2), (0, 4), (6, -2)]],
            [[(-9, 0), (-9, 8), (9, 8), (9, 0)], [(0, 3), (0, -10)], [(-6, -4), (0, -10), (6, -4)]],
            [[(-3, -5), (5, 0), (-3, 5), (-3, -5)]],
            [[(-10, -7), (0, 0), (-10, 7), (-10, -7)], [(1, -7), (11, 0), (1, 7), (1, -7)]],
            [[(-11, -8), (-11, -1), (-4, -1)], [(0, -5), (0, 1), (5, 4)]],
            [[(-10, -6), (10, -6)], [(-10, 0), (10, 0)], [(-10, 6), (10, 6)]],
            [[(-11, 0), (-6, -5), (0, -7), (6, -5), (11, 0), (6, 5), (0, 7), (-6, 5), (-11, 0)]],
        ]
        for path in paths[i]:
            self.line([(x + a, y + b) for a, b in path], c, 1.75)
        if i in (4, 6):
            self.d.arc(
                self.points([(x - 10, y - 10), (x + 10, y + 10)]),
                198 if i == 6 else 0,
                510 if i == 6 else 360,
                fill=c,
                width=max(1, round(self.r * 1.6)),
            )
        if i == 7:
            for dx, dy in [(-4, -6), (5, 0), (-2, 6)]:
                self.disc(x + dx, y + dy, 2.65, c)
        if i == 8:
            self.disc(x, y, 3.5, c)


def tile(o, kind, w, h, hot=False, scale=1):
    if kind.startswith("main"):
        view = "main"
    elif kind.startswith("quick"):
        view = "say"
    elif kind in ("slot", "page"):
        view = "slots"
    else:
        view = None
    return _tile(o["ornament"], o["panel"], o["accent"], kind, int(w), int(h), hot, L.style(o, view), scale)


@lru_cache(75)
def _tile(k, ink, c, kind, w, h, hot, variant, scale):
    _, _, _, paper, seal = PALETTES[k]
    a = 3 if w * h < 160000 else 2
    im = Image.new("RGBA", (w * a, h * a))
    p = Pen(im, k, a)
    gold = "#fff1c4"
    mid = h / 2

    def shape(x, y, b, t, r, col, edge=None, n=1):
        p.d.rounded_rectangle(
            p.points([(x, y), (b, t)]), r * a, fill=col, outline=edge, width=max(1, round(n * a))
        )

    def poly(points, fill, outline=None):
        p.d.polygon(p.points(points), fill=fill)
        if outline:
            p.line(points + [points[0]], outline, 1.4 * scale)

    if kind.startswith("main") and variant == "sakura":
        # Layered stationery tabs, folded at the two ends.
        outer = [
            (5, mid),
            (w * 0.085, 5),
            (w * 0.915, 5),
            (w - 5, mid),
            (w * 0.915, h - 6),
            (w * 0.085, h - 6),
        ]
        poly([(x, y + 4) for x, y in outer], rgba(ink, 65))
        poly(outer, rgba(seal if hot else ink, 248 if hot else 225), gold if hot else c)
        p.line([(w * 0.15, h - 12), (w * 0.85, h - 12)], rgba(c, 137))
        p.bloom(w * 0.122, mid, h * (0.165 if hot else 0.13), c, gold)
        p.star(w * 0.88, mid, h * 0.062, gold)
    elif kind.startswith("main") and variant == "star":
        notch = h * 0.37
        poly(
            [(0, h - 4), (notch, 4), (w - 4, 4), (w - notch, h - 4)],
            rgba(seal if hot else ink, 246 if hot else 212),
            c,
        )
        for j in range(3):
            q = notch + 8 + j * 7
            p.line([(q, mid + 8), (q + 7, mid - 8)], rgba(c, 235 if j <= int(kind[-1]) or hot else 70), 2)
        p.star(w * 0.81, mid, h * (0.155 if hot else 0.085), gold if hot else c)
        p.line([(w * 0.12, h - 9), (w * (0.83 if hot else 0.41), h - 9)], rgba(c, 180), 1.5)
    elif kind.startswith("main") and variant == "sun":
        shape(3, 6, w - 3, h - 2, 6, rgba(ink, 70))
        shape(3, 2, w - 3, h - 6, 6, rgba(seal if hot else ink, 248 if hot else 227), c)
        shape(10, 9, w - 10, h - 13, 4, None, rgba(gold, 190 if hot else 78))
        i = int(kind[-1])
        p.disc(w / 2, h * 0.31, h * 0.146, rgba(c, 45))
        if i == 3:
            p.line([(w / 2 - 7, h * 0.31 - 7), (w / 2 + 7, h * 0.31 + 7)], c, 2)
            p.line([(w / 2 + 7, h * 0.31 - 7), (w / 2 - 7, h * 0.31 + 7)], c, 2)
        else:
            p.icon([4, 1, 7][i], w / 2, h * 0.31, c)
        p.star(w * 0.13, h * 0.31, 4, gold)
        p.star(w * 0.87, h * 0.31, 4, gold)
    elif kind.startswith("main"):
        layer = ramp(
            w * a,
            h * a,
            [
                (0, rgba(ink, 0)),
                (0.21, rgba(seal if hot else ink, 212 if hot else 120)),
                (0.76, rgba(seal if hot else ink, 165 if hot else 72)),
                (1, rgba(ink, 0)),
            ],
            True,
        )
        im.alpha_composite(layer)
        p.line([(w * 0.12, h - 5), (w * 0.8, h - 5)], rgba(c, 210 if hot else 110))
        p.bloom(w * 0.146, mid, 16 if hot else 13, c, gold, int(kind[-1]) * 0.32)
        if hot:
            p.star(w * 0.82, mid, 7, gold)
    elif kind.startswith("quick"):
        if hot:
            shape(2, 2, w - 3, h - 3, 17, rgba(seal, 225), rgba(c, 135))
        p.icon(int(kind[-1]), 22 * scale, mid, rgba(c))
    elif kind in ("choice", "progress"):
        edge = rgba(c if not hot else gold, 238)
        shape(4, 5, w - 4, h - 2, (h - 9) // 2, rgba(ink, 98))
        shape(3, 2, w - 4, h - 6, (h - 9) // 2, rgba(seal if hot else ink, 248 if hot else 226), edge, 1.5)
        p.bloom(0.6 * h, mid - 2, h * 0.225, c, gold)
        p.star(w - 0.54 * h, mid - 2, h * 0.127, gold)
        if kind == "choice":
            for x, sign in [(h * 0.88, 1), (w - h * 0.83, -1)]:
                p.line([(x, mid - 2), (x + sign * min(49, w * 0.08), mid - 2)], rgba(c, 173))
    elif kind == "slot" and variant == "sakura":
        shape(5, 10, w - 2, h - 1, 3, rgba(ink, 51))
        shape(2, 7, w - 6, h - 5, 3, "#fffefa", seal if hot else mix(c, seal, 0.27), 2 if hot else 1)
        bottom = h - min(38 * scale, h * 0.27)
        shape(11, 14, w - 15, bottom, 2, mix(paper, c, 0.34 if hot else 0.14))
        p.bloom(w / 2, bottom * 0.43, min(w, h) * 0.128, c, seal)
        poly(
            [(w * 0.33, 1), (w * 0.67, 0), (w * 0.7, 13 * scale), (w * 0.35, 16 * scale)],
            rgba(mix(gold, c, 0.61), 230),
        )
    elif kind == "slot" and variant in ("star", "sun"):
        side = w >= 322 * scale
        if variant == "star":
            poly(
                [(3, 3), (w - 21, 3), (w - 4, 20), (w - 4, h - 4), (18, h - 4), (3, h - 19)],
                rgba(seal if hot else mix(ink, seal, 0.3), 242),
                c if hot else mix(c, ink, 0.53),
            )
            p.line([(10, 8), (w * 0.25, 8)], c, 2)
            p.star(w - 27, h - 18, 5, c)
        else:
            shape(
                1,
                2,
                w - 2,
                h - 4,
                3,
                rgba(mix(paper, c, 0.35) if hot else paper, 245),
                seal if hot else rgba(seal, 110),
            )
            p.line([(8, 4), (8, h - 6)], seal, 3)
        if side:
            shot = L.details({"layouts": {"slots": variant}}, w, h, scale)["shot"]
            x, y, b, g = shot
            edge = rgba(c, 140) if variant == "star" else rgba(seal, 110)
            shape(x - 2, y - 2, x + b + 2, y + g + 2, 3, rgba(ink, 136 if variant == "star" else 22), edge)
            p.bloom(x + b / 2, y + g / 2, min(b, g) * 0.24, c, gold if variant == "star" else seal)
            p.line([(x + b + 10 * scale, h * 0.17), (x + b + 10 * scale, h * 0.83)], edge)
        else:
            p.bloom(w * 0.5, h * 0.32, min(w, h) * 0.13, c, seal)
    elif kind == "slot":
        shape(3, 6, w - 3, h - 1, 15, rgba(ink, 53))
        shape(2, 2, w - 3, h - 6, 15, rgba(paper, 244), rgba(seal, 219 if hot else 100), 2 if hot else 1)
        p.bloom(w / 2, h * 0.36, min(w, h) * 0.138, mix(paper, seal, 0.3), rgba(seal, 140))
        for sign in (1, -1):
            p.star(w / 2 + sign * min(w, h) * 0.24, h * 0.36 + sign * 6, 4, rgba(seal, 156))
        p.line(
            [(18, h - min(38 * scale, h * 0.265)), (w - 18, h - min(38 * scale, h * 0.265))], rgba(seal, 70)
        )
    elif kind == "page" and variant == "star":
        poly([(3, 2), (w - 10, 2), (w - 2, mid), (w - 10, h - 2), (3, h - 2)], seal if hot else paper, c)
    elif kind == "page" and variant == "sun":
        poly([(4, 2), (w - 4, 2), (w - 15, mid), (w - 4, h - 2), (4, h - 2)], seal if hot else paper, seal)
    elif kind == "gate":
        shape(2, 2, w - 3, h - 3, 23, rgba(paper, 255), rgba(seal))
        shape(11, 11, w - 12, h - 12, 18, None, rgba(seal, 100))
        p.spray(14, h - 15, 95, 1, rgba(c), rgba(seal, 171))
        p.spray(w - 14, h - 15, 95, -1, rgba(c), rgba(seal, 171))
        p.bloom(w / 2, 39, 19, c, seal)
    elif kind in ("thumb", "track", "track0"):
        if kind == "thumb":
            p.disc(w * 0.5, mid, mid - 1, rgba(ink, 64))
            p.disc(w * 0.5, mid - 1, mid - 3, rgba(seal))
            p.disc(w * 0.5, mid - 1, mid - 5, rgba(c))
            p.star(w * 0.5, mid - 1, mid * 0.52, rgba("#ffffff"))
        else:
            shape(0, mid - 4, w - 1, mid + 4, 4, rgba(seal if kind == "track" else mix(paper, seal, 0.22)))
    else:
        r = 14 if kind == "page" else (h - 10) // 2
        shape(2, 4, w - 3, h - 3, r, rgba(ink, 51))
        shape(
            2,
            1,
            w - 3,
            h - 6,
            r,
            rgba(seal if hot else paper, 252 if hot else 227),
            rgba(seal, 205 if hot else 111),
            1.2,
        )
        if kind != "page":
            p.star(20, mid - 2, 5, rgba(c if hot else seal))
            p.star(w - 20, mid - 2, 5, rgba(c if hot else seal))
    return im.resize((w, h), Image.Resampling.LANCZOS)


def sheet(t, o, v, w, h, role=0):
    k = o["ornament"]
    ink = o["panel"]
    c = o["accent"]
    _, _, _, paper, seal = PALETTES[k]
    gold = "#fff3be"
    a = 2
    im = Image.new("RGBA", (1280 * a, 720 * a))
    p = Pen(im, k, a)

    def wash(x, y, b, g, stops, horizontal=False):
        im.alpha_composite(ramp(a * b, a * g, stops, horizontal), (a * x, a * y))

    variant = L.style(o, v)

    def frame(x, y, r, b, fill, border=None, radius=0, width=1):
        p.d.rounded_rectangle(
            p.points([(x, y), (r, b)]), radius * a, fill=fill, outline=border, width=width * a
        )

    if P.get(o, v, "surface").get("plain") and v != "say":
        return Image.new("RGBA", (w, h))
    alpha = o["menu_alpha"] * 2.55
    if v == "main" and variant == "sakura":
        wash(
            0,
            0,
            1280,
            720,
            [
                (0, rgba(ink, alpha * 0.23)),
                (0.29, rgba(ink, alpha * 0.77)),
                (0.55, rgba(ink, 0)),
                (0.84, rgba(ink, alpha * 0.29)),
                (1, rgba(ink, alpha * 0.72)),
            ],
        )
        for sign in [-1, 1]:
            at = lambda u: 640 + sign * u
            p.curve((at(19), 283), (at(144), 258), (at(242), 309), (at(354), 255), gold, 1.5)
            p.bloom(at(351), 254, 17, c, gold, 0.1)
            p.curve((at(518), 0), (at(349), 64), (at(498), 154), (at(413), 192), rgba(gold, 198), 1.4)
            for j in range(6):
                p.bloom(at(427 + 31 * math.sin(j * 2.1)), 36 + j * 31, 7 + j % 3 * 4, c, gold, j * 0.38)
            for i in range(7):
                p.star(at(21 + 47 * i), 282 + 7 * math.cos(i), i % 3 + 2, gold)
        p.bloom(640, 283, 18, c, gold)
        p.curve((0, 507), (368, 468), (952, 538), (1280, 484), rgba(paper, 223), 2)
        p.curve((0, 510), (306, 456), (945, 533), (1280, 494), rgba(c, 230), 1)
        for i in range(10):
            p.bloom(37 + i * 134, 503 + 8 * math.sin(i * 1.8), 5 + 4 * (i % 2), c, gold, 0.3 * i)
    elif v == "main" and variant == "star":
        wash(
            0,
            0,
            1280,
            720,
            [
                (0, rgba(ink, alpha * 0.85)),
                (0.4, rgba(ink, alpha * 0.33)),
                (0.55, rgba(ink, 0)),
                (1, rgba(ink, alpha)),
            ],
            True,
        )
        for i in range(3):
            p.d.arc(
                p.points([(-163 + i * 12, 106 + i * 9), (643 + i * 12, 490 + i * 9)]),
                306,
                490,
                fill=rgba(c, 165 - i * 55),
                width=2,
            )
        for i in range(26):
            x = 55 + (i * 127) % 566
            y = 123 + (i * 71) % 344
            if y < 219 or y > 365:
                p.star(x, y, 2 + i % 5, gold if i % 4 else c)
        p.line([(97, 381), (492, 381), (515, 361), (562, 361)], c, 1.4)
        p.star(98, 381, 7, gold)
        for i in range(2):
            p.line([(937 + i * 9, 0), (574 + i * 9, 720)], rgba(c, 169 - i * 82), 1.2)
        for i in range(4):
            x = 843 - 52 * i
            y = 187 + 103 * i
            p.disc(x, y, 14, rgba(ink, 190))
            p.star(x, y, 12, c)
            p.star(x, y, 6, gold)
    elif v == "main" and variant == "sun":
        wash(
            480,
            0,
            800,
            720,
            [(0, rgba(ink, 0)), (0.28, rgba(ink, alpha * 0.79)), (1, rgba(ink, alpha * 0.98))],
            True,
        )
        frame(668, 52, 1196, 584, rgba(ink, alpha * 0.52), rgba(c, 197), 9)
        frame(678, 62, 1186, 574, None, rgba(gold, 117), 5)
        for i in range(12):
            y = 86 + i * 42
            p.disc(680, y, 4, c)
            p.line([(659, y - 5), (680, y)], rgba(gold, 200), 3)
        for sign in [-1, 1]:
            p.line([(932 + sign * 26, 231), (932 + sign * 201, 231)], c)
            p.star(932 + sign * 201, 231, 5, c)
        p.bloom(932, 231, 18, c, gold, 0.37)
    elif v == "main":
        x, y, b, g = (65, 73, 470, 555) if variant == "leaf" else t.menu_panel(o)
        title = geometry(t, o)[0]
        horizontal = b > 800
        u = (y + g / 2) / 720 if horizontal else (x + b / 2) / 1280
        width = 0.36 if horizontal else 0.41
        stops = [
            (m / 32, rgba(ink, 2.55 * o["menu_alpha"] * max(0, 1 - (abs(m / 32 - u) / width) ** 1.6)))
            for m in range(33)
        ]
        wash(0, 0, 1280, 720, stops, not horizontal)
        l = title[0]
        r = l + title[2]
        y = title[1] + title[3] - 3
        p.curve((l, y), (l + (r - l) * 0.4, y - 22), (l + (r - l) * 0.65, y + 15), (r, y), rgba(c), 1.8)
        p.curve(
            (l + 18, y + 5),
            (l + (r - l) * 0.5, y - 16),
            (l + (r - l) * 0.5, y + 8),
            (r - 8, y - 5),
            rgba(gold, 174),
            0.75,
        )
        p.bloom(r - 12, y - 3, 16, c, gold, 0.2)
        for j in range(6):
            p.star(l + 13 + j * (r - l) / 7, y - 7 + 6 * math.cos(j), 3 + j % 3, rgba(gold))
        if not horizontal:
            p.spray(x + 19, y + 391, 95, 1, rgba(c), rgba(gold))
    elif v == "say":
        x, y, b, g = dialog(t, o, role)
        alpha = 2.55 * o["say_alpha"]
        if P.get(o, "say", "panel").get("idle") or P.get(o, "say", "surface").get("plain"):
            pass
        elif variant == "sakura":
            frame(x + 4, y + 22, x + b + 6, y + g + 5, rgba(ink, 91), None, 19)
            frame(x, y + 18, x + b, y + g, rgba(paper, alpha), rgba(seal, 172), 18)
            frame(x + 8, y + 25, x + b - 8, y + g - 9, None, rgba(seal, 85), 12)
            p.d.polygon(
                p.points(
                    [
                        (x + 23, y - 17),
                        (x + 444, y - 17),
                        (x + 416, y + 12),
                        (x + 444, y + 40),
                        (x + 23, y + 40),
                    ]
                ),
                fill=rgba(ink, 245),
            )
            p.line([(x + 28, y + 34), (x + 412, y + 34)], c)
            p.bloom(x + 47, y + 12, 13, c, gold)
            p.spray(x + b - 5, y + g - 8, 64, -1, c, seal)
        elif variant == "star":
            pts = [(x, y + 24), (x + 24, y), (x + b, y), (x + b, y + g - 25), (x + b - 25, y + g), (x, y + g)]
            p.d.polygon(p.points(pts), fill=rgba(ink, alpha))
            p.line(pts + pts[:1], c, 1.5)
            p.line([(x + 232, y + 2), (x + 232, y + g - 2)], rgba(c, 137))
            p.line([(x + 232, y + 4), (x + 432, y + 4)], c, 3)
            for i in range(21):
                t0 = 10 + 8 * math.sin(0.7 * i + 0.2)
                p.line([(x + 44 + 7 * i, y + 39 - t0 * 0.6), (x + 44 + 7 * i, y + 39 + t0 * 0.6)], c, 2.5)
            p.star(x + 232, y + g * 0.5, 9, c)
            p.star(x + b - 31, y + g - 28, 6, gold)
        elif variant == "sun":
            frame(x + 9, y + 8, x + b + 9, y + g + 8, rgba(ink, 85), rgba(c, 153), 6)
            frame(x, y, x + b, y + g, rgba(ink, alpha), c, 6)
            p.line([(x + 16, y + 4), (x + 16, y + g - 4)], rgba(gold, 134))
            p.line([(x + 39, y + 90), (x + b - 33, y + 90)], rgba(gold, 180))
            p.bloom(x + o["margin"] + 12, y + 49, 14, c, gold)
            p.spray(x + b - 12, y + g - 12, 97, -1, c, gold)
            for i in range(8):
                p.line([(x - 5, y + 41 + 65 * i), (x + 15, y + 45 + 65 * i)], c, 3)
        else:
            if t.talk_layout(o) == "adv" and not P.get(o, "say", "panel").get("rect"):
                wash(
                    0,
                    377,
                    1280,
                    343,
                    [
                        (0, rgba(ink, 0)),
                        (0.31, rgba(ink, alpha * 0.85)),
                        (0.64, rgba(ink, alpha)),
                        (0.84, rgba(mix(ink, seal, 0.55), alpha)),
                        (1, rgba(mix(c, ink, 0.36), alpha)),
                    ],
                )
                for sign in (1, -1):
                    p.spray(14 if sign == 1 else 1266, 662, 101, sign, rgba(c), rgba(gold))
            else:
                frame(x, y - 12, x + b, y + g, rgba(ink, alpha), rgba(c, 190), 22)
                p.bloom(x + b - 23, y + g - 17, 12, c, gold)
            p.bloom(x + o["margin"] + 6, y + 22, 14, c, gold)
            p.curve(
                (x + o["margin"], y + 44),
                (x + b * 0.26, y + 40),
                (x + b * 0.36, y + 46),
                (x + b * 0.51, y + 43),
                rgba(c, 157),
            )
        if (
            o["quick"]
            and not P.get(o, "say", "quick").get("idle")
            and not P.get(o, "say", "surface").get("plain")
        ):
            qx, qy, qw, qh = P.rect(o, "say", "quick", P.QUICK)
            p.d.rounded_rectangle(
                p.points([(qx, qy), (qx + qw, qy + qh)]),
                radius=27 * a,
                fill=rgba(ink, 218),
                outline=rgba(c, 145),
                width=2,
            )
    elif v == "slots" and variant == "star":
        wash(0, 0, 1280, 720, [(0, rgba(ink, 249)), (0.67, rgba(ink, 214)), (1, rgba(ink, 247))])
        for x in range(0, 1280, 40):
            p.line([(x, 0), (x, 720)], rgba(c, 19), 0.5)
        for y in range(0, 720, 40):
            p.line([(0, y), (1280, y)], rgba(c, 16), 0.5)
        p.line([(64, 100), (308, 100), (328, 88), (1212, 88)], c, 1.4)
        p.line([(153, 126), (153, 657)], c)
        p.star(75, 61, 18, c)
    elif v == "slots" and variant == "sun":
        wash(0, 0, 1280, 720, [(0, rgba(paper, 251)), (1, rgba(mix(paper, c, 0.2), 238))], True)
        frame(27, 14, 1134, 701, None, rgba(seal, 135), 9)
        p.line([(44, 25), (44, 695)], seal)
        for i in range(14):
            p.disc(47, 37 + 49 * i, 4, seal)
            p.line([(12, 36 + 49 * i), (47, 37 + 49 * i)], rgba(seal, 187), 3)
        p.line([(74, 105), (1102, 105)], seal)
        p.bloom(78, 61, 17, c, seal)
    elif v == "slots" and variant == "sakura":
        wash(0, 0, 1280, 720, [(0, rgba(paper, 246)), (1, rgba(mix(c, paper, 0.6), 227))])
        p.bloom(76, 61, 21, c, seal)
        p.curve((0, 94), (434, 164), (818, 64), (1280, 111), rgba(seal, 133), 1.7)
        for i in range(18):
            p.blade(35 + (i * 367) % 1230, 104 + 8 * math.cos(i), 14, i * 0.55, c, seal)
        p.spray(19, 708, 93, 1, c, seal)
        p.spray(1261, 708, 93, -1, c, seal)
    elif v in ("prefs", "slots", "history", "progress"):
        wash(
            0,
            0,
            1280,
            720,
            [(0, rgba(paper, 248)), (0.68, rgba(paper, 226)), (1, rgba(mix(paper, c, 0.41), 242))],
        )
        wash(0, 0, 1280, 720, [(0, rgba(c, 71)), (0.4, rgba(c, 0)), (1, rgba(c, 30))], True)
        p.bloom(78, 61, 23, c, seal)
        p.line([(61, 105), (1212, 105)], rgba(seal, 160), 1.3)
        p.star(61, 105, 6, seal)
        p.star(1212, 105, 6, seal)
        for sign in (1, -1):
            p.spray(20 if sign == 1 else 1260, 704, 118, sign, rgba(mix(c, seal, 0.28)), rgba(seal, 170))
        if v == "prefs":
            p.line([(612, 163), (612, 570)], rgba(seal, 92))
            p.bloom(612, 365, 16, c, seal)
            for x in [85, 671]:
                p.star(x, 170, 9, seal)
                p.line([(x, 206), (x + 465, 206)], rgba(seal, 95))
    return im.resize((w, h), Image.Resampling.LANCZOS)


def preview(t, o, v, w, h, role):
    im = sheet(t, o, v, w, h, role)
    for kind, x, y, b, g, label, fg, bg, size, action in plan(t, o, v, role):
        if kind == "button":
            im.alpha_composite(
                tile(o, bg, round(b * w / 1280), round(g * h / 720), v == "slots" and label == "1"),
                (round(x * w / 1280), round(y * h / 720)),
            )
        if kind == "bar":
            width = round(b * w / 1280)
            height = round(g * h / 720)
            left = round(x * w / 1280)
            top = round(y * h / 720)
            im.alpha_composite(tile(o, "track0", width, height), (left, top))
            im.alpha_composite(tile(o, "track", int(width * 0.6), height), (left, top))
            im.alpha_composite(tile(o, "thumb", height, height), (left + int(width * 0.6) - height // 2, top))
    if v == "slots":
        x, y, g, b, a = t.slot_rect(o, w, h)
        for i in range(o["rows"] * o["cols"]):
            im.alpha_composite(
                tile(o, "slot", b, a), (x + i % o["cols"] * (b + g), y + i // o["cols"] * (a + g))
            )
    return im


def screens(t, o, w, h, name="", game=None):
    lines = []
    files = set()
    k = o["ornament"]
    _, _, _, paper, seal = PALETTES[k]
    ink = o["panel"]
    accent = o["accent"]
    if game:
        (game / "gui" / "garden").mkdir(parents=True, exist_ok=True)

    def X(x):
        return round(x * w / 1280)

    def Y(y):
        return round(y * h / 720)

    def S(v):
        return max(1, round(v * min(w / 1280, h / 720)))

    def q(s):
        return json.dumps(s, ensure_ascii=False)

    def line(v, n=1):
        lines.append("    " * n + v)

    def start(n, tag=False):
        lines.extend(["", "screen " + n + ":"])
        if tag:
            line("tag menu")

    def save(fn, render):
        path = "gui/garden/" + fn + ".png"
        if game and path not in files:
            render().save(game / path)
            files.add(path)
        return q(path)

    def img(id, b, a, hot=False):
        return save(
            id + "_%dx%d" % (b, a) + ("_on" if hot else ""),
            lambda: tile(o, id, b, a, hot, min(w / 1280, h / 720)),
        )

    def surface(v, r=0, n=1):
        suffix = str(r) if v == "say" else ""
        line("add " + save(v + suffix, lambda: sheet(t, o, v, w, h, r)), n)

    def picture(path, b, a, fit="fill"):
        return f'Transform({q(path)}, xysize=({b}, {a}), fit="{fit}")'

    def custom_image(key, v, rect, n, fit="fill"):
        path = P.get(o, v, key).get("idle")
        if path:
            x, y, b, a = rect
            line(f"add {picture(path, X(b), Y(a), fit)} pos ({X(x)}, {Y(y)})", n)
        return bool(path)

    def btn(n, label, rect, id, action, fg, size, expr=False, selected="", sens="", spec=None):
        x, y, b, a = rect
        spec = spec or {}
        if spec.get("artonly") and spec.get("idle"):
            label = ""
        line("textbutton " + (label if expr else q(label)) + ":", n)
        line(f"pos ({x}, {y}) xysize ({b}, {a}) padding (0, 0)", n + 1)
        plain = picture(spec["idle"], b, a) if spec.get("idle") else img(id, b, a)
        hot = (
            picture(spec["hover"], b, a)
            if spec.get("hover")
            else plain
            if spec.get("idle")
            else img(id, b, a, True)
        )
        marked = picture(spec["selected"], b, a) if spec.get("selected") else hot
        dim = "#cfede494" if id.startswith(("main", "quick")) else seal + "91"
        line(
            f"background {plain} hover_background {hot} selected_background {marked} selected_hover_background {marked}",
            n + 1,
        )
        line(
            f'text_size {S(size)} text_color "{fg}" text_hover_color "#ffffff" text_selected_color "#ffffff" text_insensitive_color "{dim}" text_xalign 0.5 text_yalign 0.5',
            n + 1,
        )
        if id.startswith("main") and L.style(o, "main") == "sun":
            line(f"text_yoffset {S(21)}", n + 1)
        if id.startswith("quick"):
            line(f"text_xoffset {S(10)}", n + 1)
        if id == "progress":
            line(f"text_xoffset {S(6)}", n + 1)
        if id.startswith(("main", "quick")):
            line(f'text_outlines [({S(1)}, "{ink}90", 0, {S(1)})]', n + 1)
        if selected:
            line("selected " + selected, n + 1)
        if sens:
            line("sensitive " + sens, n + 1)
        line("action " + action, n + 1)

    def render(view, n=1, r=0):
        surface(view, r, n)
        if view == "say":
            custom_image("panel", "say", dialog(t, o, r), n)
            if o["quick"]:
                custom_image("quick", "say", P.rect(o, "say", "quick", P.QUICK), n)
        for key, item in P.adjusted(t, o, view, r):
            typ, x, y, b, g, label, fg, bg, size, act = item
            spec = P.get(o, view, key)
            if view == "main" and key == "title" and custom_image(key, view, (x, y, b, g), n, "contain"):
                continue
            xx, yy, bb, gg = X(x), Y(y), X(b), Y(g)
            rect = xx, yy, bb, gg
            if typ == "text":
                exp = q(label)
                if view == "main":
                    exp = q(o["title"]) if o["title"] else "config.name"
                    size = t.title_size(o, name)
                elif view == "slots":
                    exp = "title"
                effect = f' outlines [({S(2)}, "{ink}aa", 0, {S(2)})]' if view == "main" else ""
                if view in ("slots", "prefs") and any(
                    P.get(o, view, "surface").get(k) for k in ("idle", "load")
                ):
                    if "color" not in spec:
                        fg = "#ffffff"
                    effect = f' outlines [({S(1)}, "#13202ce6", 0, 0)]'
                pos = (
                    f"xcenter {xx + bb // 2} ycenter {yy + gg // 2} text_align 0.5"
                    if view == "main"
                    else f"pos ({xx}, {yy})"
                )
                line(f'text {exp} {pos} xmaximum {bb} size {S(size)} color "{fg}"' + effect, n)
            elif typ == "who":
                line("if who is not None:", n)
                line(
                    f'text who id "who" pos ({xx}, {yy}) xmaximum {bb} size {S(size)} outlines [({S(1)}, "{ink}bc", 0, {S(1)})]',
                    n + 1,
                )
            elif typ == "what":
                shadow = paper if L.style(o, "say") == "sakura" else ink
                line(
                    f'text what id "what" pos ({xx}, {yy}) xmaximum {bb} size {S(size)} color "{fg}" line_spacing {Y(o["line_gap"])} outlines [({S(1)}, "{shadow}ac", 0, {S(1)})]',
                    n,
                )
            elif typ == "button":
                btn(
                    n,
                    label,
                    rect,
                    bg,
                    act,
                    fg,
                    size,
                    sens="not main_menu" if act.startswith("MainMenu(") else "",
                    spec=spec,
                    selected=("FilePageName() == " + q(label)) if bg == "page" else "",
                )
            elif typ == "bar":
                line("bar:", n)
                line(f'value Preference("{act}") pos ({xx}, {yy}) xysize ({bb}, {gg})', n + 1)

                def part(attr, kind, b):
                    return picture(spec[attr], b, gg) if spec.get(attr) else img(kind, b, gg)

                line(
                    f"left_bar {part('filled', 'track', bb)} right_bar {part('idle', 'track0', bb)} thumb {part('thumb', 'thumb', gg)} thumb_offset {gg // 2} left_gutter {gg // 2} right_gutter {gg // 2}",
                    n + 1,
                )

    start("main_menu()", True)

    def menu_background(v):
        path = P.get(o, v, "surface").get("idle")
        line("add " + picture(path, w, h, "cover") if path else 'add "rpc_stage"')

    menu_background("main")
    render("main")
    start("say(who, what)")
    line("window:")
    line(f'id "window" background None padding (0, 0) xysize ({w}, {h})', 2)
    line("fixed:", 2)
    if t.talk_layout(o) == "message":
        line("if who and who in lite_right_names:", 3)
        render("say", 4, 1)
        line("else:", 3)
        render("say", 4, 0)
    else:
        render("say", 3)
    start("choice(items)")
    x, y, b, g = t.choice_rect(o)
    b = X(b)
    g = Y(g)
    line("vbox:")
    spec = P.get(o, "choice", "choice")
    top = spec.get("rect")
    center = Y(top[1] + top[3] / 2 if top else 360)
    gap = Y(o["choice_gap"])
    line(
        f"xpos {X(x)} ypos max(0, min({h} - (len(items)*{g + gap}-{gap}), {center} - (len(items)*{g + gap}-{gap})//2)) spacing {gap}",
        2,
    )
    line("for it in items:", 2)
    line("textbutton it.caption:", 3)
    line(f"xysize ({b}, {g}) padding ({S(60)}, 0) action it.action", 4)
    plain = picture(spec["idle"], b, g) if spec.get("idle") else img("choice", b, g)
    hot = (
        picture(spec["hover"], b, g)
        if spec.get("hover")
        else plain
        if spec.get("idle")
        else img("choice", b, g, True)
    )
    line(f"background {plain} hover_background {hot}", 4)
    line(
        f'text_size {S(o["choice_size"])} text_color "{spec.get("color", o["text"])}" text_hover_color "#ffffff" text_xalign 0.5 text_yalign 0.5 text_text_align 0.5',
        4,
    )
    cell = P.get(o, "slots", "grid")
    for screen in ("save", "load"):
        start(screen + "()", True)
        line(f"use file_slots({q(P.heading(o, screen == 'load'))}, {screen == 'load'})")
    start("file_slots(title, loading=False)")
    background = P.get(o, "slots", "surface")
    if background.get("load"):
        shared = picture(background["idle"], w, h, "cover") if background.get("idle") else '"rpc_stage"'
        line(f"add ({picture(background['load'], w, h, 'cover')} if loading else {shared})")
    else:
        menu_background("slots")
    render("slots")
    x, y, g, b, a = t.slot_rect(o, w, h)
    fields = L.details(o, b, a, min(w / 1280, h / 720))
    small = fields["size"]
    px, py, pw, ph = fields["shot"]
    variant = L.style(o, "slots")
    has_art = bool(cell.get("idle") or cell.get("empty") or cell.get("hover"))
    number_color = cell.get("color", "#ffffff" if has_art else accent if variant == "star" else seal)
    date_color = cell.get("color", "#ffffff" if has_art or variant == "star" else ink)

    def place(field):
        cx, cy = fields[field]
        edge = f' outlines [({S(1)}, "#13202ce6", 0, 0)]' if has_art else ""
        return f"xcenter {cx} ycenter {cy} size {small}" + edge

    line(f"grid {o['cols']} {o['rows']}:")
    line(f"pos ({x}, {y}) spacing {g}", 2)
    line(f"for i in range({o['rows'] * o['cols']}):", 2)
    line("$ slot = i+1", 3)
    line("button:", 3)
    line(f"xysize ({b}, {a}) padding (0, 0)", 4)
    cell = P.get(o, "slots", "grid")
    plain = picture(cell["idle"], b, a) if cell.get("idle") else img("slot", b, a)
    hot = (
        picture(cell["hover"], b, a)
        if cell.get("hover")
        else plain
        if cell.get("idle")
        else img("slot", b, a, True)
    )
    if cell.get("empty"):
        empty = picture(cell["empty"], b, a)
        if not cell.get("hover"):
            hot = f"({hot} if FileLoadable(slot) else {empty})"
        plain = f"({plain} if FileLoadable(slot) else {empty})"
    line(f"background {plain} hover_background {hot}", 4)
    if cell.get("prompt"):
        line('action (FileAction(slot) if loading else Show("lite_note", number=slot))', 4)
    else:
        line("action FileAction(slot)", 4)
    line('key "save_delete" action FileDelete(slot)', 4)
    line("fixed:", 4)
    shot = cell.get("showShot", True)
    note = cell.get("showNote", fields["side"])
    if shot or note or cell.get("showLatest", True):
        line("if FileLoadable(slot):", 5)
        if shot:
            line(f'add FileScreenshot(slot) pos ({px}, {py}) xysize ({pw}, {ph}) fit "contain"', 6)
        if note:
            chars = max(3, fields.get("note_width", pw) // small - 1)
            line('$ note = FileSaveName(slot) or ""', 6)
            at = (
                place("note")
                if fields["side"]
                else f"xcenter {b // 2} ycenter {py + ph - small if shot else a // 2} size {small}"
            )
            style = (
                f'color "{number_color}"'
                if fields["side"] or not shot
                else f'color "#ffffff" outlines [({S(2)}, "#111b", 0, 0)]'
            )
            line(
                f'text (note if len(note)<={chars} else note[:{chars - 1}]+"…") {at} substitute False {style}',
                6,
            )
        if cell.get("showLatest", True):
            line("if FileNewest(slot):", 6)
            line(
                f'text {q(cell.get("latestLabel") or "最新")} xanchor 1.0 xpos {px + pw - S(5)} ypos {py + S(2)} size {small} outlines [({S(2)}, "{ink}", 0, 0)] color "{accent}"',
                7,
            )
    if cell.get("showEmpty", True):
        line("if not FileLoadable(slot):", 5)
        line(
            "text "
            + q(cell.get("emptyLabel") or "空白存档")
            + " "
            + place("empty")
            + f' color "{number_color}"',
            6,
        )
    if cell.get("showIndex", True):
        line('text ("%02d" % slot) ' + place("num") + f' color "{number_color}"', 5)
    fmt = P.FORMATS.get(cell.get("date", "short"))
    if fmt:
        line(f'text FileTime(slot, format={q(fmt)}, empty="") ' + place("time") + f' color "{date_color}"', 5)
    if not (
        shot
        or note
        or cell.get("showLatest", True)
        or cell.get("showEmpty", True)
        or cell.get("showIndex", True)
        or fmt
    ):
        line("null", 5)
    if cell.get("prompt"):
        start("lite_note(number)")
        line("modal True")
        line("zorder 200")
        line("default memo = save_name")
        line(f'add Solid("{ink}ad")')
        line(f"add {img('gate', X(700), Y(330))} align (0.5,0.5)")
        line(f'text "存档备注" xcenter {X(640)} ycenter {Y(280)} size {S(26)} color "{seal}"')
        line(
            f'input value ScreenVariableInputValue("memo") length 22 exclude "{{}}[]" xcenter {X(640)} ycenter {Y(349)} xmaximum {X(585)} size {S(23)} color "{ink}"'
        )
        line('key "game_menu" action Hide("lite_note")')
        line(
            '$ save_actions = [Hide("lite_note"), SetVariable("save_name", memo), FileSave(number, confirm=False, action=SetVariable("save_name", save_name))]'
        )
        btn(1, "取消", (X(436), Y(410), X(188), Y(60)), "pill", 'Hide("lite_note")', seal, 23)
        btn(
            1,
            "保存",
            (X(656), Y(410), X(188), Y(60)),
            "pill",
            '(Confirm("覆盖已有存档吗？", save_actions, confirm_selected=True) if FileLoadable(number) else save_actions)',
            seal,
            23,
        )
    start("preferences()", True)
    menu_background("prefs")
    render("prefs")
    start("confirm(message, yes_action, no_action)")
    line("modal True")
    line("zorder 212")
    line(f'add Solid("{ink}9c")')
    line(f"add {img('gate', X(700), Y(330))} align (0.5, 0.5)")
    line(
        f'text message xcenter {X(640)} ycenter {Y(333)} xmaximum {X(590)} text_align 0.5 color "{ink}" size {S(26)}'
    )
    for j, (a, n) in enumerate([("no_action", "取消"), ("yes_action", "确定")]):
        btn(1, n, (X(436 + 220 * j), Y(410), X(188), Y(60)), "pill", a, seal, 23)
    line('key "game_menu" action no_action')
    start("history()", True)
    line('add "rpc_stage"')
    surface("history")
    line(f'text "历史  /  HISTORY" pos ({X(109)}, {Y(39)}) size {S(35)} color "{ink}"')
    btn(1, "返回", (X(1034), Y(34), X(170), Y(52)), "back", "Return()", seal, 22)
    line("viewport:")
    line(f"pos ({X(126)}, {Y(136)}) xysize ({X(1028)}, {Y(485)}) yinitial 1.0", 2)
    line('draggable True mousewheel True scrollbars "vertical"', 2)
    line("vbox:", 2)
    line(f"spacing {Y(21)}", 3)
    line("for entry in _history_list:", 3)
    line("hbox:", 4)
    line(f'text (entry.who or "旁白") xsize {X(200)} color "{seal}" size {S(24)} substitute False', 5)
    line(f'text entry.what xmaximum {X(778)} color "{ink}" size {S(24)} substitute False', 5)
    start("notify(message)")
    line("zorder 220")
    line(f'text message align (0.5, 0.09) size {S(22)} color "{paper}" outlines [({S(3)}, "{ink}", 0, 0)]')
    line('timer 2.3 action Hide("notify")')
    start("rpc_progress()", True)
    line('add "rpc_stage"')
    surface("progress")
    line(f'text "剧情进程  /  STORY" pos ({X(109)}, {Y(39)}) size {S(35)} color "{ink}"')
    btn(1, "返回", (X(1034), Y(34), X(170), Y(52)), "back", "Return()", seal, 22)
    line(f'text lite_author pos ({X(117)}, {Y(129)}) color "{seal}" size {S(21)}')
    line("viewport:")
    line(f"pos ({X(140)}, {Y(198)}) xysize ({X(996)}, {Y(402)})", 2)
    line('draggable True mousewheel True scrollbars "vertical"', 2)
    line("vbox:", 2)
    line(f"spacing {Y(24)}", 3)
    line("for chapter_id, chapter_title, chapter_hint in lite_chapter_list:", 3)
    line(
        f'text (chapter_title if getattr(persistent, chapter_id, False) else chapter_hint) size {S(27)} color "{ink}"',
        4,
    )
    return "\n".join(lines) + "\n"
