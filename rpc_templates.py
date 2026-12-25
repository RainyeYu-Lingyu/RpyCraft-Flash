"""RpyC project templates. No GUI dependency and no evaluation of user scripts."""

import json
import re
import sys
from pathlib import Path

from PIL import Image

import layouts
import placement
import rpc_garden as garden
import rpc_ornaments as skin

# Title / pattern / menu geometry / dialogue geometry / save columns, rows, pages /
# background, horizon, foreground, accent / suggested cast / demo text.
THEMES = {
    "harbor": (
        "夏潮未满",
        "海岸 · 留白标题 / 竖排导航 / 双结局",
        (72, 74, 462, 554),
        (36, 490, 1208, 198),
        (3, 2, 8),
        ("#123a52", "#63bcca", "#15374a", "#ffe1a8"),
        ("小汐", "舟"),
        (
            "信号灯亮了。",
            "这次，你想坐哪一班船？",
            "登上渡轮",
            "沿岸散步",
            "船尾的浪花把岸边送行的身影轻轻推远。",
            "走到堤岸尽头，灯塔里亮起了灯。",
        ),
    ),
    "petal": (
        "花信风",
        "校园 · 樱花树下 / 书签式导航 / 双结局",
        (798, 76, 414, 554),
        (50, 478, 1180, 212),
        (3, 2, 8),
        ("#563349", "#ffc9cf", "#533348", "#ffdfdc"),
        ("椿", "和叶"),
        (
            "今天是交画稿的最后一天。",
            "教室里还留着你那盒颜料。",
            "回到画室",
            "留在树下",
            "画布上有了春天的第一笔颜色。",
            "一朵花落进书里，刚好是画着你的那页。",
        ),
    ),
    "mist": (
        "烟雨归舟",
        "古风 · 水墨山景 / 横排导航 / 侧栏叙事",
        (74, 462, 1132, 188),
        (64, 74, 540, 560),
        (2, 2, 10),
        ("#203b3d", "#b4c5b5", "#243d3d", "#f6d3a4"),
        ("如许", "船家"),
        (
            "等雨停了再渡江吧。",
            "错过这一趟，须等来年。",
            "渡江",
            "等雨停",
            "小舟出了芦苇荡，才听得对岸一声长笛。",
            "雨停时，山路上的茶铺也开门了。",
        ),
    ),
    "rail": (
        "末班列车",
        "经典 ADV · 左侧导航 / 底栏对白 / 双结局",
        (70, 85, 390, 540),
        (50, 478, 1180, 212),
        (3, 2, 9),
        ("#14223f", "#7b88ba", "#192841", "#ffcc7e"),
        ("晚星", "阿澈"),
        (
            "最后一趟车，还有两分钟。",
            "你把那张车票翻过来看看。",
            "去站台",
            "留在候车室",
            "背面是我们第一次见面的日期。",
            "列车远去，广播里传来一首熟悉的歌。",
        ),
    ),
    "folio": (
        "松间来信",
        "书页式 · 右侧目录 / 左侧长文 / 线索回收",
        (800, 68, 410, 586),
        (58, 66, 548, 580),
        (2, 2, 6),
        ("#123933", "#78a995", "#16362f", "#f3d9a2"),
        ("文枝", "信使"),
        (
            "信封上写的，竟是明天的日期。",
            "有些信得先读落款。",
            "查验邮戳",
            "直接拆信",
            "戳记来自山顶那间早已歇业的邮局。",
            "里面只有一片松针。",
        ),
    ),
    "case": (
        "零点档案",
        "推理式 · 横向菜单 / 右侧案卷 / 循环调查",
        (70, 470, 1140, 190),
        (698, 92, 530, 518),
        (4, 2, 10),
        ("#191526", "#97545d", "#241726", "#ff9279"),
        ("记录员", "探长"),
        (
            "监控里，钟声比画面早了一秒。",
            "把两条线索都查一遍。",
            "核对时钟",
            "检查录音",
            "时钟走慢了一秒。",
            "录音里混着一声快门。",
        ),
    ),
    "echo": (
        "远端回声",
        "通讯式 · 居中入口 / 双向消息 / 回复分流",
        (430, 74, 420, 568),
        (295, 145, 602, 226),
        (3, 3, 8),
        ("#211944", "#956ab8", "#291f49", "#7cf5dc"),
        ("小满", "北辰"),
        (
            "在吗？我收到一条明天发来的消息。",
            "先别关掉频道。",
            "发一段语音",
            "发送坐标",
            "对面传来了自己的声音。",
            "星图上多了一颗闪烁的点。",
        ),
    ),
    "dune": (
        "日落观测站",
        "电影式 · 通栏导航 / 上方字幕 / 条件结局",
        (68, 48, 1144, 188),
        (96, 92, 1088, 200),
        (4, 3, 12),
        ("#352239", "#e79964", "#552c3f", "#ffe29e"),
        ("小南", "岚"),
        (
            "太阳沉下去以前，只够再记录一次。",
            "相机和笔记本，你带了哪个？",
            "带相机",
            "带笔记本",
            "镜头捕捉到了最后一束绿光。",
            "纸上留下了晚风的方向。",
        ),
    ),
}
ORNAMENT = dict(
    theme="随主题",
    harbor="潮汐与帆",
    petal="樱花与丝带",
    mist="远峦与飞鸟",
    rail="轨道与车票",
    folio="叶脉与信笺",
    case="档案与印章",
    echo="声波与讯号",
    dune="日晷与星轨",
)
ORNAMENT.update(garden.NAMES)
MENU = {
    "theme": "随模板",
    "left": "靠左",
    "right": "靠右",
    "center": "居中",
    "top": "顶部横排",
    "bottom": "底部横排",
}
DIALOG = {
    "theme": "随模板",
    "adv": "底栏对白",
    "left": "左侧长文",
    "right": "右侧长文",
    "caption": "上方字幕",
    "message": "双向消息",
}
CHOICE = {"center": "居中", "left": "靠左", "right": "靠右"}
RANGES = {
    "cols": (1, 5),
    "rows": (1, 4),
    "pages": (1, 12),
    "size": (18, 40),
    "slot_gap": (4, 28),
    "title_size": (24, 68),
    "menu_size": (18, 34),
    "menu_alpha": (0, 100),
    "say_alpha": (20, 100),
    "margin": (16, 64),
    "line_gap": (0, 14),
    "choice_width": (320, 800),
    "choice_size": (18, 36),
    "choice_gap": (4, 32),
}
PALETTES = {
    "harbor": ("#123a52", "#63bcca", "#15374a", "#ffe1a8"),
    "petal": ("#563349", "#de8295", "#533348", "#ffdfdc"),
    "mist": ("#203b3d", "#688e83", "#243d3d", "#f6d3a4"),
}


def preset(key):
    title, desc, _, _, grid, pal, cast, _ = THEMES[key]
    return dict(
        key=key,
        mode="story",
        spoiler=True,
        tree=None,
        cols=grid[0],
        rows=grid[1],
        pages=grid[2],
        size=30,
        font="",
        names=list(cast),
        colors=[pal[3], "#ebefff"],
        images=["", ""],
        menu="theme",
        dialog="theme",
        choice="center",
        title="",
        title_size=52,
        menu_size=25,
        ornament="theme",
        menu_alpha={"harbor": 35, "petal": 66, "mist": 64}.get(key, 67),
        say_alpha=84,
        margin=32,
        line_gap=4,
        quick=True,
        slot_gap=16,
        choice_width=580,
        choice_size=28,
        choice_gap=14,
        markers=False,
        background="",
        accent=pal[3],
        panel=pal[0],
        text="#ffffff",
    )


def palette(opt):
    _, haze, deep, _ = PALETTES.get(opt["key"], THEMES[opt["key"]][5])
    return opt["panel"], haze, deep, opt["accent"]


def translucent(c, percent):
    return c + format(round(255 * percent / 100), "02x")


def talk_layout(opt):
    if garden.active(opt) and (cut := layouts.style(opt, "say")):
        return "left" if cut == "sun" else "adv"
    if opt["dialog"] != "theme":
        return opt["dialog"]
    return {"echo": "message", "dune": "caption", "mist": "left", "folio": "left", "case": "right"}.get(
        opt["key"], "adv"
    )


def check(opt):
    if not isinstance(opt, dict) or not isinstance(opt.get("key"), str) or opt["key"] not in THEMES:
        raise ValueError("未知工程模板")
    for field, (low, high) in RANGES.items():
        if type(opt[field]) is not int or not low <= opt[field] <= high:
            raise ValueError("参数超出范围: " + field)
    if (
        opt["dialog"] not in DIALOG
        or opt["menu"] not in MENU
        or opt["choice"] not in CHOICE
        or opt.get("ornament", "theme") not in ORNAMENT
    ):
        raise ValueError("无法识别的排版方式。")
    if any(type(opt[k]) is not bool for k in ("spoiler", "quick", "markers")):
        raise ValueError("开关状态无效。")
    if any(not re.fullmatch(r"#[0-9a-fA-F]{6}", opt[k]) for k in ("accent", "panel", "text")):
        raise ValueError("颜色需要 #RRGGBB 格式。")
    if (
        not isinstance(opt["title"], str)
        or len(opt["title"]) > 32
        or any(c in opt["title"] for c in "\r\n[]{}\\")
    ):
        raise ValueError("菜单标题最多 32 字，不使用括号标记或反斜线。")
    if any(not isinstance(opt[k], list) or len(opt[k]) != 2 for k in ("images", "names", "colors")):
        raise ValueError("需填写两个角色")
    for n, c in zip(opt["names"], opt["colors"]):
        if not isinstance(n, str) or not n.strip() or len(n) > 12 or any(x in n for x in "\r\n[]{}\\"):
            raise ValueError("角色名需为 1–12 字，不使用括号标记或反斜线。")
        if not isinstance(c, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", c):
            raise ValueError("姓名色格式为 #RRGGBB")
    if talk_layout(opt) == "message" and opt["names"][0].strip() == opt["names"][1].strip():
        raise ValueError("区分消息方向需要两个不同的角色名。")
    for i, s in enumerate([opt["font"]] + opt["images"] + [opt["background"]]):
        if not s:
            continue
        p = Path(s)
        if not p.is_file():
            raise ValueError("资源不存在: " + str(p))
        if not i:
            with p.open("rb") as stream:
                if p.suffix.lower() not in (".ttf", ".otf") or stream.read(4) not in (
                    b"OTTO",
                    b"\x00\x01\x00\x00",
                    b"true",
                ):
                    raise ValueError("请选择有效的 TTF / OTF 字体")
        else:
            with Image.open(p) as im:
                if im.format not in ("JPEG", "PNG", "WEBP") or im.width * im.height > 32000000:
                    raise ValueError("图片需为 PNG / JPEG / WebP，最多 3200 万像素")
                im.verify()


def dialogue(opt, role=0):
    if garden.active(opt):
        return garden.dialog(sys.modules[__name__], opt, role)
    return _legacy_dialogue(opt, role)


def _legacy_dialogue(opt, role=0):
    k = opt["key"]
    layout = talk_layout(opt)
    if layout == "message":
        return (295, 145, 602, 226) if role == 0 else (383, 313, 602, 226)
    if opt["dialog"] == "theme":
        return THEMES[k][3]
    return {
        "adv": (50, 478, 1180, 212),
        "caption": (96, 92, 1088, 200),
        "left": (58, 84, 548, 570),
        "right": (674, 84, 548, 570),
    }[layout]


def slot_color(key):
    ink, haze, deep, accent = THEMES[key][5]
    return (
        "#" + bytes((a * 3 + b) // 4 for a, b in zip(bytes.fromhex(deep[1:]), bytes.fromhex(haze[1:]))).hex()
    )


def slot_rect(opt, w, h):
    return placement.grid(opt, base_slots(opt, w, h), w, h)


def base_slots(opt, w, h):
    if garden.active(opt) and (rect := layouts.slots(opt, w, h)):
        return rect
    c, r = opt["cols"], opt["rows"]
    sx, sy, gap = round(w * 0.075), round(h * 0.16), max(2, round(min(w / 1280, h / 720) * opt["slot_gap"]))
    return sx, sy, gap, (w - 2 * sx - (c - 1) * gap) // c, (round(h * 0.64) - (r - 1) * gap) // r


def menu_panel(opt):
    return {
        "left": (70, 76, 420, 554),
        "right": (790, 76, 420, 554),
        "center": (430, 76, 420, 554),
        "top": (70, 56, 1140, 188),
        "bottom": (70, 448, 1140, 188),
    }.get(opt["menu"], THEMES[opt["key"]][2])


def menu(opt):
    if garden.active(opt):
        return garden.geometry(sys.modules[__name__], opt)
    return _legacy_menu(opt)


def _legacy_menu(opt):
    x, y, w, h = menu_panel(opt)
    if w > 800:
        cell = (w - 64) // 4
        return [(x + 32, y + 12, w - 64, 82)] + [(x + 32 + i * cell, y + 98, cell - 10, 62) for i in range(4)]
    return [(x + 30, y + 24, w - 60, 128)] + [(x + 30, y + 172 + i * 81, w - 60, 62) for i in range(4)]


def choice_rect(opt):
    width = opt["choice_width"]
    x = {"center": (1280 - width) // 2, "left": 94, "right": 1186 - width}[opt["choice"]]
    spec = placement.get(opt, "choice", "choice")
    x, _, width, h = spec.get("rect", (x, 0, width, 76))
    return x, round((720 - h * 2 - opt["choice_gap"]) / 2), width, h


def title_size(opt, name):
    """Limit overlong project names to the space reserved above the buttons."""
    title = opt["title"] or name
    _, _, width, height = placement.rect(opt, "main", "title", menu(opt)[0])
    units = max(1, sum(0.67 if ch.isascii() else 1 for ch in title))
    rows = 1 if height < 100 else 2
    fit = max(min(width / units * i, height / (1.37 * i)) for i in range(1, rows + 1))
    return max(14, min(opt["title_size"], int(fit)))


def plan(opt, view, role=0):
    if garden.active(opt):
        return garden.plan(sys.modules[__name__], opt, view, role)
    return _legacy_plan(opt, view, role)


def _legacy_plan(opt, view, role=0):
    """Items: type, left, top, width, height, text, fg, bg, size, action.
    The preview and screen writer share this design-space geometry."""
    title, desc, _, _, _, _, _, sample = THEMES[opt["key"]]
    ink, haze, deep, accent = palette(opt)
    panel = ink + "ee"
    white = opt["text"]
    main = menu_panel(opt)

    def block(rect, bg):
        return ("box", *rect, "", white, bg, 0, "")

    def text(rect, message, color, size):
        return ("text", *rect, message, color, "", size, "")

    def button(rect, message, action, primary=False):
        return (
            "button",
            *rect,
            message,
            ink if primary else white,
            accent if primary else deep + "ed",
            25,
            action,
        )

    if view == "main":
        x, y, w, h = main
        yield block(main, translucent(ink, opt["menu_alpha"]))
        layout = menu(opt)
        yield text(layout[0], opt["title"] or title, white, opt["title_size"])
        for i, (s, a) in enumerate(
            zip(
                ("开始故事", "读取存档", "偏好设置", "退出游戏"),
                ("Start()", "ShowMenu('load')", "ShowMenu('preferences')", "Quit(confirm=True)"),
            )
        ):
            yield (
                "button",
                *layout[i + 1],
                s,
                ink if not i else white,
                accent if not i else deep + "d8",
                opt["menu_size"],
                a,
            )
        yield button((1048, 664, 190, 48), "剧情进程", "ShowMenu('rpc_progress')")
    if view == "say":
        x, y, w, h = dialogue(opt, role)
        margin = opt["margin"]
        yield block((x, y, w, h), translucent(ink, opt["say_alpha"]))
        yield (
            "name",
            x,
            y,
            min(w, max(324, round((max(map(len, opt["names"])) * 31 + margin + 22) / 0.73))),
            60,
            "",
            white,
            ink,
            0,
            "",
        )
        yield (
            "who",
            x + margin,
            y + 14,
            w - margin * 2,
            48,
            opt["names"][role],
            opt["colors"][role],
            "",
            31,
            "",
        )
        yield ("what", x + margin, y + 65, w - margin * 2, h - 71, sample[role], white, "", opt["size"], "")
        if not opt["quick"]:
            return
        by = 638 if talk_layout(opt) in ("caption", "message") else 10
        yield button((748, by, 136, 50), "进程树", "ShowMenu('rpc_progress')")
        for i, (s, a) in enumerate(
            (("存档", "ShowMenu('save')"), ("读档", "ShowMenu('load')"), ("设置", "ShowMenu('preferences')"))
        ):
            yield button((894 + 119 * i, by, 110, 50), s, a)
    if view == "choice":
        x, y, b, h = choice_rect(opt)
        for i, s in enumerate(sample[2:4]):
            yield (
                "button",
                x,
                y + i * (h + opt["choice_gap"]),
                b,
                h,
                s,
                white,
                ink + "ef",
                opt["choice_size"],
                "",
            )
    if view == "slots":
        yield block((0, 0, 1280, 720), ink + "bf")
        yield text((96, 28, 840, 58), "存档 / 读档", white, 38)
        yield button((1034, 26, 150, 60), "返回", "Return()")
        pages = opt["pages"]
        for n in range(pages):
            yield button((640 - pages * 40 + n * 80, 610, 69, 56), str(n + 1), f"FilePage({n + 1})")
    if view == "prefs":
        yield block((244, 64, 792, 592), panel)
        yield text((294, 114, 540, 68), "偏好设置", accent, 42)
        for i, (s, a) in enumerate(
            (
                ("窗口模式", "Preference('display','window')"),
                ("全屏模式", "Preference('display','fullscreen')"),
                ("音乐开关", "Preference('music mute','toggle')"),
                ("音效开关", "Preference('sound mute','toggle')"),
            )
        ):
            yield button((294 + (i % 2) * 350, 220 + (i // 2) * 92, 328, 72), s, a)
        yield text((294, 428, 210, 52), "文字速度", white, 27)
        yield button((294, 482, 326, 42), "回到标题", "MainMenu(confirm=True)")
        yield button((640, 482, 332, 42), "跳过未读", "Preference('skip','toggle')")
        yield ("bar", 520, 438, 446, 32, "", accent, haze, 0, "")
        yield button((294, 540, 678, 66), "返回", "Return()", True)


def q(value):
    return json.dumps(str(value), ensure_ascii=False)


def plate(view, kind, label):
    if kind == "name":
        return "name"
    if kind == "box":
        return "menu" if view == "main" else view
    if label.isdigit():
        return "page"
    if view == "main" and label != "剧情进程":
        return {"开始故事": "start", "读取存档": "load", "偏好设置": "settings", "退出游戏": "exit"}[label]
    if view == "choice":
        return "choice"
    if view == "say":
        return "quick"
    if view == "prefs" and label in ("回到标题", "跳过未读"):
        return "quick"
    return "back" if label in ("返回", "剧情进程") else "control"


def render_ui(opt, view, w, h, role=0):
    if garden.active(opt):
        return garden.preview(sys.modules[__name__], opt, view, w, h, role)
    return _legacy_render_ui(opt, view, w, h, role)


def _legacy_render_ui(opt, view, w, h, role=0):
    """Composite the same text-free surfaces the engine will display."""
    layer = Image.new("RGBA", (w, h))
    textures = {}

    def put(kind, bg, x, y, b, t):
        key = (kind, bg, b, t)
        if key not in textures:
            textures[key] = skin.paint(opt, palette(opt), kind, b, t, bg)
        layer.alpha_composite(textures[key], dest=(x, y))

    for kind, x, y, b, t, label, fg, bg, size, action in plan(opt, view, role):
        if kind in ("box", "button", "name"):
            if view == "slots" and label == "1":
                bg = opt["accent"]
            put(
                plate(view, kind, label),
                bg,
                round(x * w / 1280),
                round(y * h / 720),
                round(b * w / 1280),
                round(t * h / 720),
            )
    if view == "slots":
        x, y, g, cw, ch = slot_rect(opt, w, h)
        for j in range(opt["rows"]):
            for i in range(opt["cols"]):
                put("slot", slot_color(opt["key"]), x + i * (cw + g), y + j * (ch + g), cw, ch)
    return layer


def screens(opt, w, h, name="", game=None):
    if garden.active(opt):
        return garden.screens(sys.modules[__name__], opt, w, h, name, game)
    return _legacy_screens(opt, w, h, name, game)


def _legacy_screens(opt, w, h, name="", game=None):
    # Concrete positions and explicit slot grid keep the editor's UI tree and slot tools usable.
    key = opt["key"]
    ink, haze, deep, accent = palette(opt)

    def X(t):
        return round(t * w / 1280)

    def Y(t):
        return round(t * h / 720)

    def S(t):
        return max(9, round(t * min(w / 1280, h / 720)))

    lines = []
    art = {}
    if game:
        (game / "gui" / "rpc_skin").mkdir(exist_ok=True)

    def asset(kind, b, t, bg, state=""):
        filename = "gui/rpc_skin/" + kind + state + ".png"
        spec = (b, t, bg, state)
        if filename in art and art[filename] != spec:
            filename = "gui/rpc_skin/" + kind + "_" + str(b) + "x" + str(t) + state + ".png"
        if game and filename not in art:
            skin.paint(opt, palette(opt), kind, b, t, bg, state == "_hover").save(game / filename)
            art[filename] = spec
        return q(filename)

    def pair(kind, b, t, bg):
        return f"background {asset(kind, b, t, bg)} hover_background {asset(kind, b, t, bg, '_hover')}"

    def line(s="", n=1):
        lines.append("    " * n + s)

    def start(name):
        lines.extend(["", "screen " + name + ":"])

    def render(view, role=0, n=1):
        for kind, x, y, b, t, label, fg, bg, size, action in plan(opt, view, role):
            rect = f"pos ({X(x)}, {Y(y)}) xysize ({X(b)}, {Y(t)})"
            if kind == "name":
                line("if who is not None:", n)
                line(f"add {asset('name', X(b), Y(t), bg)} {rect}", n + 1)
            if kind == "box":
                line(f"add {asset(plate(view, kind, label), X(b), Y(t), bg)} {rect}", n)
            if kind == "text":
                expr = (
                    "config.name"
                    if view == "main" and not opt["title"]
                    else ("title" if view == "slots" else q(label))
                )
                if view == "main":
                    size = title_size(opt, name)
                effect = ' outlines [(2, "#101d3085", 1, 2)]' if view == "main" else ""
                line(
                    f'text {expr} pos ({X(x)}, {Y(y)}) xmaximum {X(b)} size {S(size)} color "{fg}"' + effect,
                    n,
                )
            if kind == "button":
                line(f"textbutton {q(label)}:", n)
                line(rect, n + 1)
                line(pair(plate(view, kind, label), X(b), Y(t), bg) + " padding (0, 0)", n + 1)
                line(
                    f'text_color "{fg}" text_hover_color "#ffffff" text_size {S(size)} text_xalign 0.5 text_yalign 0.5',
                    n + 1,
                )
                if view == "slots" and label.isdigit():
                    line(
                        f'selected_background {asset("page", X(b), Y(t), accent, "_selected")} text_selected_color "{ink}"',
                        n + 1,
                    )
                if label == "回到标题":
                    line("sensitive not main_menu", n + 1)
                if label == "跳过未读":
                    line(
                        f'selected_background {asset("quick", X(b), Y(t), accent, "_selected")} selected _preferences.skip_unseen text_selected_color "{ink}"',
                        n + 1,
                    )
                line("action " + action, n + 1)
            if kind == "bar":
                line(f'bar value Preference("text speed") {rect}', n)
            if kind == "who":
                line("if who is not None:", n)
                line(f'text who id "who" pos ({X(x)}, {Y(y)}) size {S(size)} xmaximum {X(b)}', n + 1)
            if kind == "what":
                gap = round(opt["line_gap"] * min(w / 1280, h / 720))
                line(
                    f'text what id "what" pos ({X(x)}, {Y(y)}) size {S(size)} xmaximum {X(b)} color "{fg}" line_spacing {gap}',
                    n,
                )

    start("main_menu()")
    line("tag menu")
    line('add "rpc_stage"')
    render("main")
    start("say(who, what)")
    line("window:")
    line('id "window"', 2)
    line(f"background None padding (0, 0) xysize ({w}, {h})", 2)
    line("fixed:", 2)
    if talk_layout(opt) == "message":
        line("if who and who in lite_right_names:", 3)
        render("say", 1, 4)
        line("else:", 3)
        render("say", 0, 4)
    else:
        render("say", 0, 3)
    start("choice(items)")
    x, y, b, t = choice_rect(opt)
    line("vbox:")
    line(f"xpos {X(x)} yalign 0.5 spacing {Y(opt['choice_gap'])}", 2)
    line("for entry in items:", 2)
    line("textbutton entry.caption:", 3)
    line("action entry.action", 4)
    line(f"xysize ({X(b)}, {Y(t)}) padding (0, 0)", 4)
    line(pair("choice", X(b), Y(t), ink + "ef"), 4)
    line(f'text_size {S(opt["choice_size"])} text_color "{opt["text"]}" text_xalign 0.5 text_yalign 0.5', 4)
    for name, caption in (("save", "保存进度"), ("load", "读取进度")):
        start(name + "()")
        line("tag menu")
        line(f'use file_slots("{caption}")')
    start("file_slots(title)")
    line('add "rpc_stage"')
    render("slots")
    c, r = opt["cols"], opt["rows"]
    x, y, g, cw, ch = slot_rect(opt, w, h)
    gap = max(2, S(9) // 2)
    label = max(9, min(S(20), int(ch * 0.21), int(cw / 13)))
    sh = ch - label * 2 - gap * 2
    sw = min(cw - gap * 2, round(sh * w / h))
    sh = min(sh, round(sw * h / w))
    line(f"grid {c} {r}:")
    line(f"pos ({x}, {y})", 2)
    line(f"spacing {g}", 2)
    line(f"for i in range({c * r}):", 2)
    line("$ slot = i + 1", 3)
    line("button:", 3)
    line(f"xysize ({cw}, {ch})", 4)
    line("padding (0, 0)", 4)
    line(pair("slot", cw, ch, slot_color(key)), 4)
    line("action FileAction(slot)", 4)
    line('key "save_delete" action FileDelete(slot)', 4)
    line("fixed:", 4)
    line(f"add FileScreenshot(slot) pos ({(cw - sw) // 2}, {gap}) xysize ({sw}, {sh})", 5)
    line(
        f'text FileTime(slot, format="%m/%d %H:%M", empty="空存档") xalign 0.5 ypos {ch - label * 2} size {label} color "#ffffff"',
        5,
    )
    line(f'text str(slot) pos ({max(gap, round(min(cw, ch) * 0.1))}, {gap}) size {label} color "{accent}"', 5)
    start("preferences()")
    line("tag menu")
    line('add "rpc_stage"')
    render("prefs")
    return "\n".join(lines) + "\n"
