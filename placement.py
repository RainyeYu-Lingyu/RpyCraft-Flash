"""Per-project screen overrides in 1280 x 720 design coordinates."""

import re
from collections import OrderedDict

VIEWS = {"main": "标题", "say": "对白", "choice": "选项", "slots": "存读档", "prefs": "设置"}
TEXTURES = ("idle", "hover", "empty", "load", "filled", "thumb", "selected")
CAPTIONS = ("label", "saveTitle", "loadTitle", "emptyLabel", "latestLabel")
FLAGS = ("plain", "artonly", "showShot", "showIndex", "showNote", "showLatest", "showEmpty", "prompt")
DATES = {
    "short": "月/日  时:分",
    "long": "年/月/日  时:分",
    "day": "年/月/日",
    "time": "时:分:秒",
    "off": "隐藏",
}
FORMATS = {"short": "%m/%d  %H:%M", "long": "%Y/%m/%d  %H:%M", "day": "%Y/%m/%d", "time": "%H:%M:%S"}


def heading(o, loading):
    a = get(o, "slots", "grid")
    return (a.get("loadTitle") or "读档  /  LOAD") if loading else (a.get("saveTitle") or "存档  /  SAVE")


QUICK = (107, 657, 1067, 54)


def get(o, v, k):
    return o.get("ui", {}).get(v, {}).get(k, {})


def rect(o, v, k, default):
    return tuple(get(o, v, k).get("rect", default))


def key(v, i, item):
    typ, *_ = item
    if v == "choice":
        return "choice"
    if typ in ("who", "what"):
        return typ
    if typ == "text" and i == 0:
        return "title"
    if typ == "button" and item[7] not in ("pill", "page"):
        return item[7]
    return "element" + str(i)


def validate(data):
    def ok(valid):
        if not valid:
            raise ValueError("界面自定义参数无效。")

    ok(isinstance(data, dict) and set(data) <= set(VIEWS))
    for v, entries in data.items():
        ok(isinstance(entries, dict) and len(entries) <= 50)
        for k, a in entries.items():
            ok(
                re.fullmatch("[a-zA-Z0-9]{1,25}", k)
                and isinstance(a, dict)
                and set(a) <= set(TEXTURES + CAPTIONS + FLAGS + ("rect", "color", "date"))
            )
            ok(a.get("date", "short") in DATES)
            for attr in TEXTURES:
                if a.get(attr):
                    ok(
                        isinstance(a[attr], str)
                        and re.fullmatch(r"media/[a-f0-9]{32}\.(png|jpg|jpeg|webp)", a[attr])
                    )
            for attr in CAPTIONS:
                if attr in a:
                    ok(
                        isinstance(a[attr], str)
                        and len(a[attr]) <= 18
                        and not any(c in a[attr] for c in "\r\n[]{}\\")
                    )
            if "color" in a:
                ok(re.fullmatch("#[a-fA-F0-9]{6}", a["color"]))
            for attr in FLAGS:
                if attr in a:
                    ok(type(a[attr]) is bool)
            if "rect" in a:
                r = a["rect"]
                ok(type(r) == list and len(r) == 4 and all(type(n) is int for n in r))
                x, y, w, h = r
                lo, hi = minimum(k)
                ok(0 <= x <= 1280 - w and 0 <= y <= 720 - h and w >= lo and h >= hi)


def minimum(k):
    return {
        "panel": (420, 144),
        "grid": (760, 385),
        "choice": (220, 54),
        "quick": (1067, 54),
        "what": (120, 44),
    }.get(k, (42, 26))


def adjusted(t, o, v, r=0):
    for i, item in enumerate(t.garden.base_plan(t, o, v, r)):
        k = key(v, i, item)
        typ, x, y, b, h, label, fg, bg, size, act = item
        a = get(o, v, k)
        if bg.startswith("quick"):
            left, top, _, _ = rect(o, "say", "quick", QUICK)
            x += left - QUICK[0]
            y += top - QUICK[1]
        if v != "choice":
            x, y, b, h = rect(o, v, k, (x, y, b, h))
        if typ == "button":
            label = a.get("label") or label
        fg = a.get("color", fg)
        yield k, (typ, x, y, b, h, label, fg, bg, size, act)


def grid(o, default, w, h):
    if not get(o, "slots", "grid").get("rect"):
        return default
    x, y, b, a = rect(o, "slots", "grid", ())
    gap = default[2]
    c, r = o["cols"], o["rows"]
    return (
        round(x * w / 1280),
        round(y * h / 720),
        gap,
        (round(b * w / 1280) - (c - 1) * gap) // c,
        (round(a * h / 720) - (r - 1) * gap) // r,
    )


def choice(o, count, base):
    x, _, w, h = base
    height = h * count + o["choice_gap"] * (count - 1)
    top = get(o, "choice", "choice").get("rect")
    center = top[1] + top[3] / 2 if top else 360
    return x, round(max(0, min(720 - height, center - height / 2))), w, h


def elements(t, o, v, role=0, count=2):
    items = OrderedDict()
    if v == "choice":
        x, y, w, h = choice(o, count, t.choice_rect(o))
        items["choice"] = ("选项组", (x, y, w, h), "button")
        return items
    if v == "say":
        items["panel"] = ("对白底图", t.dialogue(o, role), "image")
        if o["quick"]:
            items["quick"] = ("快捷栏", rect(o, "say", "quick", QUICK), "group")
    if v == "slots":
        x, y, g, b, h = t.slot_rect(o, 1280, 720)
        items["grid"] = ("存档区", (x, y, (b + g) * o["cols"] - g, (h + g) * o["rows"] - g), "grid")
    for k, item in adjusted(t, o, v, role):
        typ, x, y, w, h, label, fg, bg, size, action = item
        title = {"who": "姓名", "what": "正文", "title": "标题"}.get(k, label)
        if typ == "bar":
            title = items[next(reversed(items))][0] + "条"
        if bg == "page":
            title = "页码 " + title
        items[k] = (title, (x, y, w, h), typ)
    return items


def hit(t, o, v, role, count, point):
    x, y = point
    for k, (_, bounds, _) in reversed(elements(t, o, v, role, count).items()):
        left, top, width, height = bounds
        if k == "choice":
            height = count * (height + o["choice_gap"]) - o["choice_gap"]
        if left <= x <= left + width and top <= y <= top + height:
            return k
    return "surface" if v in ("main", "prefs", "slots") else "panel" if v == "say" else "choice"


def texture_target(o, v, key):
    if key == "surface":
        return "surface"
    if key in ("who", "what"):
        return "panel"
    if key == "title" and v != "main":
        return "surface"
    return key
