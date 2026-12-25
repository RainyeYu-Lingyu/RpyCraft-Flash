"""Layout definitions shared by the Qt preview, the Ren'Py writer and tests.

All measurements use a 1280 × 720 design space. Older projects without a
layout map deliberately keep their original positions and grid.
"""

STYLES = {
    "main": dict(
        leaf="左侧 / 藤蔓目录", sakura="下沿 / 花瓣横栏", star="右侧 / 星轨阶梯", sun="书页 / 四格印章"
    ),
    "say": dict(leaf="通栏 / 渐隐", sakura="信封 / 悬浮名签", star="终端 / 双栏", sun="侧页 / 长文"),
    "slots": dict(leaf="相册 / 卡片", sakura="手账 / 拍立得", star="终端 / 分栏", sun="年鉴 / 条目"),
}
VIEWS = dict(main="主菜单", say="对白框", slots="存读档")
GRIDS = dict(leaf=(3, 2), sakura=(4, 2), star=(2, 3), sun=(1, 4))


def style(o, view):
    # Explicit anchors from the advanced controls still take precedence.
    if view == "main" and o["menu"] != "theme":
        return None
    if view == "say" and o["dialog"] != "theme":
        return None
    return o.get("layouts", {}).get(view)


def apply(o, view, key):
    if key not in STYLES[view]:
        raise ValueError("无法识别该界面样式")
    o.setdefault("layouts", {})[view] = key
    if view == "main":
        o["menu"] = "theme"
    elif view == "say":
        o["dialog"] = "theme"
    else:
        o["cols"], o["rows"] = GRIDS[key]


def menu(o):
    variant = style(o, "main")
    if variant == "leaf":
        return [(84, 77, 442, 134)] + [(85, 234 + i * 82, 431, 70) for i in range(4)]
    if variant == "sakura":
        return [(205, 130, 870, 140)] + [(112 + i * 268, 528, 252, 84) for i in range(4)]
    if variant == "star":
        return [(58, 217, 574, 148)] + [(854 - i * 52, 148 + i * 103, 344, 78) for i in range(4)]
    if variant == "sun":
        return [(688, 85, 484, 125)] + [(717 + i % 2 * 219, 267 + i // 2 * 152, 202, 133) for i in range(4)]


def dialogue(o):
    quick = o["quick"]
    return {
        "leaf": (101, 485, 1078, 169 if quick else 199),
        "sakura": (118, 469, 1044, 176 if quick else 211),
        "star": (48, 464, 1184, 180 if quick else 214),
        "sun": (69, 75, 508, 542 if quick else 577),
    }.get(style(o, "say"))


def words(o, box):
    """Name and body rectangles, including the space reserved for a name badge."""
    x, y, w, h = box
    gap = o["margin"]
    variant = style(o, "say")
    if variant == "sakura":
        return (x + 71, y - 9, 354, 44), (x + gap + 14, y + 52, w - 2 * gap - 28, h - 65)
    if variant == "star":
        return (x + 31, y + 63, 199, 82), (x + 240 + gap, y + 27, w - 2 * gap - 240, h - 44)
    if variant == "sun":
        return (x + gap + 32, y + 28, w - 2 * gap - 40, 44), (x + gap + 5, y + 114, w - 2 * gap - 14, h - 149)
    return (x + gap + 32, y + 2, w - gap - 36, 42), (x + gap, y + 54, w - 2 * gap, h - 62)


def slots(o, w, h):
    variant = style(o, "slots")
    rect = dict(
        leaf=(96, 120, 1088, 456),
        sakura=(54, 126, 1172, 461),
        star=(178, 124, 1044, 539),
        sun=(95, 125, 1018, 533),
    ).get(variant)
    if rect is None:
        return
    x, y, width, height = rect
    cols, rows = o["cols"], o["rows"]
    scale = min(w / 1280, h / 720)
    gap = round(o["slot_gap"] * scale)
    b = (round(width * scale) - (cols - 1) * gap) // cols
    a = (round(height * scale) - (rows - 1) * gap) // rows
    return round(x * scale), round(y * scale), gap, b, a


def page(o, index):
    variant = style(o, "slots")
    n = o["pages"]
    if variant in ("star", "sun"):
        step = min(74, 544 // n)
        return (58 if variant == "star" else 1151, 394 - step * n // 2 + step * index, 76, step - 4)
    return (640 - n * 37 + index * 74, 624, 60, 52)


def details(o, width, height, scale):
    """Content anchors for a save slot, in output pixels."""
    w, h = width, height
    small = max(10, min(round(17 * scale), int(h * 0.146), int(w * 0.075)))
    variant = style(o, "slots")
    if variant in ("star", "sun") and w >= 322 * scale:
        number = round(56 * scale)
        photo = min(h - round(22 * scale), round(w * 0.23))
        pw = min(round(w * 0.41), round(photo * 16 / 9))
        ph = round(pw * 9 / 16)
        right = number + pw + round(24 * scale)
        center = (w + right) // 2
        return dict(
            side=True,
            size=small,
            shot=(number, (h - ph) // 2, pw, ph),
            num=(number // 2, h // 2),
            time=(center, h // 2 + small),
            empty=(center, h // 2),
            note=(center, h // 2 - small),
            note_width=w - right - round(14 * scale),
        )
    by = round(h - small * 1.29)
    upper = round(15 * scale) if variant == "sakura" else round(6 * scale)
    ph = min(by - small - upper, round((w - round(18 * scale)) * 9 / 16))
    pw = round(ph * 16 / 9)
    return dict(
        side=False,
        size=small,
        shot=((w - pw) // 2, upper, pw, ph),
        num=(round(w * 0.12), by),
        time=(round(w * 0.59), by),
        empty=(w // 2, round(h * 0.57)),
    )
