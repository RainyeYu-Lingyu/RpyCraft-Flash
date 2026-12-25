"""RpyCraft-Flash. Data only projects, deterministic screen and script generator."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
import zipfile
from pathlib import Path

from PIL import Image

import layouts
import motion
import placement
import rpc_templates as art
import storyplay as play

HERE = Path(__file__).resolve().parent
APP = Path(sys.executable).parent if getattr(sys, "frozen", False) else HERE
BUNDLED = (
    APP / "engine" if getattr(sys, "frozen", False) else Path(os.environ.get("RPYCRAFT_SDK", HERE / "engine"))
)
MEDIA = {
    "pic": (".jpg", ".jpeg", ".webp", ".png"),
    "sound": (".mp3", ".ogg", ".wav", ".opus"),
    "font": (".ttf", ".otf"),
}
MOVES = {
    "none": "静止",
    "fade": "淡入",
    "left": "从左走入",
    "right": "从右走入",
    "up": "轻轻上浮",
    "near": "缓慢推近",
    "down": "从上落下",
    "zoom": "拉近淡入",
    "pull": "拉远淡入",
    "bounce": "轻跳",
    "shake": "摇头",
    "nod": "点头",
    "drift": "微风浮动",
}
TRANS = motion.TRANS
KEYS = list(art.THEMES)
LABEL = ["海边", "校园", "山水", "车站", "书信", "悬疑", "通讯", "日落"]
TAGS = dict(zip(KEYS, LABEL))


def uid():
    return uuid.uuid4().hex[:12]


def require(b, msg):
    if not b:
        raise ValueError(msg)


def person(name, color):
    return dict(id=uid(), name=name, color=color, pic="", x=50, y=100, height=92, move="fade", poses=[])


def line(who="", text=""):
    return dict(who=who, text=text, voice="", sfx="", pose="", move="", wait=0)


def scene(name, bg=""):
    return dict(id=uid(), name=name, bg=bg, music="", trans="dissolve", lines=[line()], choices=[], next="")


def interactive(key, title=""):
    d = new(key, title or "留给明天的信")
    for a, ref, move in zip(d["cast"], ("letter_reader", "letter_writer"), ("left", "right")):
        a.update(pic=ref, move=move, height=104, y=105)
    x, y = (a["id"] for a in d["cast"])
    score = uid()
    d["stats"] = [dict(id=score, name="信任", initial=0)]
    opening, meeting, secrets, letter, promise, alone = [
        scene(t) for t in ("一封旧信", "约定的地方", "寄信人", "最后一页", "两个人的明天", "空白的落款")
    ]
    d["chapters"] = [opening, meeting, secrets, letter, promise, alone]
    opening["lines"] = [
        line("", "一封写着明天日期的信，夹在我们借过的那本书里。"),
        line(x, "信封上写着你的名字。"),
        line(y, "你也看见里面那张照片了？"),
    ]
    opening["lines"][1]["stage"] = play.template(d["cast"])
    opening.update(
        choices=[["把信交给对方", meeting["id"]], ["先藏起照片", meeting["id"]]],
        rules=[{"add": [score, 1]}, {}],
    )
    meeting["lines"] = [line(y, "信是我写的。去年的今天，我不知道该怎么向你道别。"), line(x, "后来呢？")]
    meeting["lines"][0].update(effect="fade", stage=play.template(d["cast"]))
    meeting["lines"][1]["stage"] = play.template(d["cast"])
    meeting["lines"][1]["stage"]["actors"][0].update(x=39, height=113, y=112)
    meeting["lines"][1]["stage"]["time"] = 0.8
    meeting.update(
        choices=[["一起去照片里的地方", secrets["id"]], ["听对方读完这封信", letter["id"]]],
        rules=[{"if": [score, ">=", 1]}, {}],
    )
    secrets["lines"] = [
        line("", "我们翻过照片。在那一行褪色的字下面，还有一行新的铅笔字。"),
        line(y, "明天，你还愿意跟我一起出发吗？"),
    ]
    secrets["lines"][0].update(backdrop="dune", add=[score, 1])
    secrets["next"] = letter["id"]
    letter["lines"] = [line(x, "等一下。这一页，能让我来写吗？")]
    letter.update(branch={"if": [score, ">=", 2], "to": promise["id"]}, next=alone["id"])
    promise.update(
        bg="harbor",
        lines=[
            line("", "清晨的第一班渡轮上，我们在同一张船票背面写下了名字。"),
            line(x, "这次换我约你，明天见。"),
        ],
    )
    alone.update(bg="rail", lines=[line("", "列车开走了。我在落款处空出一行，把信寄给了明天的自己。")])
    return d


def postcard(key="rail", title=""):
    d = new(key, title or "知夏的明信片", blank=True)
    a = person("知夏", "#ffd59d")
    b = person("迟野", "#c9ddff")
    a.update(pic="amber", x=32, y=103, height=100, move="left", mirror=True)
    b.update(pic="silver", x=70, y=104, height=102, move="right")
    d["cast"] = [a, b]
    first = d["chapters"][0]
    walk = scene("没有邮筒的街道", "petal")
    post = scene("寄往明天", "dune")
    first.update(
        name="末班车前",
        trans="dissolve",
        seconds=0.65,
        lines=[
            line("", "明信片的地址栏里，只写了两个字。"),
            line(a["id"], "「明天」。这让我怎么寄呀？"),
            line(b["id"], "我想了两个办法。一个得多走三站路，另一个要麻烦你保管一年。"),
            line(a["id"], "那就……"),
        ],
        choices=[["陪你多走三站路", walk["id"]], ["替你保管一年", post["id"]]],
    )
    frame = play.template([a, b])
    if art.talk_layout(d["style"]) == "left":
        for pos, x in zip(frame["actors"], (58, 84)):
            pos["x"] = x
    first["lines"][1]["stage"] = frame
    approach = play.edit_frame(first, 3)
    approach["actors"][0]["x"] += 8
    approach["time"] = 0.72
    walk.update(
        trans="pushleft",
        seconds=0.7,
        lines=[
            line("", "一路上没有一个邮筒。走到第三站，我们反倒找到了那家照相馆。"),
            line(b["id"], "上次拍这张照片，我们两个都没看镜头。"),
            line(a["id"], "因为你先笑了。"),
            line("", "这一次，快门响起之前，我也笑了。"),
        ],
    )
    walk["lines"][1].update(stage=play.template([a, b]))
    walk["lines"][2]["move"] = "bounce"
    post.update(
        trans="white",
        seconds=0.85,
        lines=[
            line("", "一年后的今天，我翻开夹着明信片的书。背面多了一张车票。"),
            line(a["id"], "你就知道我会记得？"),
            line(b["id"], "不知道。所以这一年里，我每天都带着另一张。"),
            line("", "从车窗里望出去，去年没看完的海，终于到了。"),
        ],
    )
    post["lines"][2].update(stage=play.template([a, b]))
    post["lines"][3].update(backdrop="harbor", trans="wiperight", seconds=1.1, stage="auto")
    d["chapters"].extend([walk, post])
    return d


def new(key, title="", blank=False):
    o = art.preset(key)
    art.garden.select(o, art.garden.MAP[key])
    title = title or art.THEMES[key][0]
    cast = [] if blank else [person(n, c) for n, c in zip(o["names"], o["colors"])]
    if art.talk_layout(o) in ("left", "right"):
        for p in cast:
            p["x"] = 74 if art.talk_layout(o) == "left" else 26
    a, b, c, d, e, f = art.THEMES[key][7]
    s = scene("序章")
    chapters = [s]
    if not blank:
        l, r = scene(c), scene(d)
        from stories import STORIES

        intro, left, right = STORIES[key]

        def build(items):
            return [line(cast[i]["id"] if i >= 0 else "", v) for i, v in items]

        s["lines"] = build([intro[0], (0, a), intro[1], (1, b)])
        l["lines"] = build([(0, e)] + left)
        r["lines"] = build([(1, f)] + right)
        s["choices"] = [[c, l["id"]], [d, r["id"]]]
        chapters += [l, r]
    return dict(
        # Keep the on-disk identifier and generated save names stable for existing projects.
        format="rpycraft-lite",
        version=1,
        id=uid(),
        title=title,
        author="",
        theme=key,
        style=o,
        cover="",
        font="",
        music="",
        width=1280,
        cast=cast,
        chapters=chapters,
    )


# Share only visual settings. A saved recipe never captures the story, paths or cast.
RECIPE_KEYS = frozenset(art.RANGES) | {
    "colors",
    "ornament",
    "panel",
    "accent",
    "text",
    "quick",
    "menu",
    "dialog",
    "choice",
    "layouts",
}


def recipe(o):
    return {k: v for k, v in o.items() if k in RECIPE_KEYS}


def use_recipe(d, values):
    if not isinstance(values, dict) or set(values) - RECIPE_KEYS:
        raise ValueError("搭配数据无效。")
    old = d["style"]
    o = art.preset(d["theme"])
    o.update(json.loads(json.dumps(values)))
    art.check(o)
    parts = o.get("layouts", {})
    require(
        isinstance(parts, dict)
        and all(k in layouts.STYLES and v in layouts.STYLES[k] for k, v in parts.items()),
        "无法读取界面样式。",
    )
    for i, a in enumerate(d["cast"][:2]):
        if a["color"] == old["colors"][i]:
            a["color"] = o["colors"][i]
    d["style"] = o


def restyle(d, k, color_only=False):
    o = d["style"]
    old = list(o["colors"])
    if k == "theme":
        classic = art.preset(d["theme"])
        o.pop("layouts", None)
        for name in (
            "ornament",
            "colors",
            "accent",
            "panel",
            "text",
            "say_alpha",
            "menu_alpha",
            "menu",
            "dialog",
            "rows",
            "cols",
        ):
            o[name] = classic[name]
    else:
        art.garden.select(o, k, color_only)
    for i, a in enumerate(d["cast"][:2]):
        if a["color"] == old[i]:
            a["color"] = o["colors"][i]


def theme(d, key):
    o = art.preset(key)
    art.garden.select(o, art.garden.MAP[key])
    for i, p in enumerate(d["cast"][:2]):
        if p["color"] == d["style"]["colors"][i]:
            p["color"] = o["colors"][i]
    d.update(theme=key, style=o)


def opts(d):
    o = dict(d["style"])
    if d.get("ui") and art.garden.active(o):
        o["ui"] = d["ui"]
    o["title"] = d["title"]
    o["names"] = [p["name"] for p in d["cast"][:2]] + ["占位甲", "占位乙"]
    o["names"] = o["names"][:2]
    o["colors"] = ([p["color"] for p in d["cast"][:2]] + ["#FFFFFF"] * 2)[:2]
    return o


def media(root, ref, kind="pic"):
    if kind == "pic" and ref in play.PORTRAITS:
        return HERE / "illustrations" / ("letter.png" if ref.startswith("letter_") else "cast.png")
    if kind == "pic" and ref in KEYS:
        return HERE / "illustrations" / (ref + ".png")
    require(isinstance(ref, str) and re.fullmatch(r"media/[0-9a-f]{32}\.[a-z0-9]+", ref), "素材路径不合法。")
    f = root / ref
    require(
        f.suffix in MEDIA[kind] and f.resolve().is_relative_to(root.resolve()) and f.is_file(),
        "找不到素材，请重新选择。\n" + ref,
    )
    return f


def add_file(root, path, kind):
    p = Path(path)
    require(p.is_file() and p.suffix.lower() in MEDIA[kind], "请选择 " + " / ".join(MEDIA[kind]))
    if kind == "pic":
        with Image.open(p) as im:
            require(
                im.width * im.height <= 32000000 and im.format in ("JPEG", "PNG", "WEBP"),
                "请使用 3200 万像素以内的 PNG、WebP 或 JPG。",
            )
            im.verify()
    if kind == "font":
        with p.open("rb") as f:
            require(f.read(4) in (b"OTTO", b"\x00\x01\x00\x00", b"true"), "请使用 TTF / OTF 字体。")
    dest = root / "media"
    dest.mkdir(exist_ok=True)
    require(dest.resolve().parent == root.resolve(), "素材文件夹不能指向外部位置。")
    h = hashlib.sha256()
    with p.open("rb") as f:
        for data in iter(lambda: f.read(1024**2), b""):
            h.update(data)
    name = h.hexdigest()[:32] + p.suffix.lower()
    final = dest / name
    if not final.exists():
        tmp = dest / (uid() + ".part")
        shutil.copyfile(p, tmp)
        os.replace(tmp, final)
    return "media/" + name


def serialize(d):
    return json.dumps(d, ensure_ascii=False, indent=1, allow_nan=False).encode("utf-8")


def save(file, d, prev=None):
    data = serialize(d)
    if file.exists():
        last = file.read_bytes()
        if last == data:
            return data
        require(prev is not None and prev == last, "磁盘上的工程已改变。请用「另存副本」保留当前编辑。")
        backup = file.with_suffix(".rpylite.bak")
        tmp = file.with_name(uid() + ".part")
        tmp.write_bytes(last)
        os.replace(tmp, backup)
    tmp = file.with_name(uid() + ".part")
    tmp.write_bytes(data)
    if prev is None:
        tmp.rename(file)
    else:
        os.replace(tmp, file)
    return data


def fresh(parent, name):
    name = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", name).strip("_")[:38] or "Story"
    if name.upper() in ("CON", "PRN", "AUX", "NUL") or re.match(r"^(LPT|COM)\d$", name, re.I):
        name = "Story_" + name
    for i in range(1, 10000):
        p = parent / (name if i == 1 else name + "-" + str(i))
        if not p.exists():
            return p
    raise ValueError("同名目录过多。")


def create(parent, d, source=None):
    dest = fresh(parent, d["title"])
    dest.mkdir(parents=True)
    if source:
        for ref, kind in refs(d):
            if ref and ref not in KEYS and ref not in play.PORTRAITS:
                p = media(source, ref, kind)
                (dest / "media").mkdir(exist_ok=True)
                if not (dest / ref).exists():
                    shutil.copyfile(p, dest / ref)
    out = dest / "故事.rpylite"
    save(out, d)
    return out


def refs(d):
    for config in d.get("ui", {}).values():
        for item in config.values():
            for k in placement.TEXTURES:
                if item.get(k):
                    yield item[k], "pic"
    yield d["cover"], "pic"
    yield d.get("background", ""), "pic"
    yield d["music"], "sound"
    yield d["font"], "font"
    for p in d["cast"]:
        yield p["pic"], "pic"
        for e in p["poses"]:
            yield e[1], "pic"
    for s in d["chapters"]:
        yield s["bg"], "pic"
        yield s["music"], "sound"
        for row in s["lines"]:
            yield row["voice"], "sound"
            yield row["sfx"], "sound"
            for field in ("backdrop", "cutaway"):
                if row.get(field) not in (None, "", "chapter"):
                    yield row[field], "pic"
            if row.get("bgm") not in (None, "", "stop", "chapter"):
                yield row["bgm"], "sound"


def valid_id(v):
    return type(v) == str and re.fullmatch("[a-f0-9]{12}", v)


def trial(d):
    """Allow work in progress to be tried without publishing placeholder chapters."""
    from copy import deepcopy

    draft = deepcopy(d)
    for n, ch in enumerate(draft["chapters"], 1):
        if not ch["name"].strip():
            ch["name"] = f"第 {n} 章"
        if not any(play.playable(row) for row in ch["lines"]):
            ch.update(lines=[line("", "这一章还没有写入台词，试玩到这里结束。")], choices=[], next="")
            ch.pop("rules", None)
            ch.pop("branch", None)
        for i, opt in enumerate(ch["choices"], 1):
            if not opt[0].strip():
                opt[0] = f"未命名选项 {i}"
    return draft


def validate(d, root, strict=True):
    require(
        d["format"] == "rpycraft-lite" and d["version"] == 1 and valid_id(d["id"]),
        "请选择兼容的 .rpylite 工程文件。",
    )
    require(
        d["theme"] in KEYS and d["theme"] == d["style"]["key"] and d["width"] in (1280, 1920),
        "未知主题或画幅。",
    )
    o = d["style"]
    parts = o.get("layouts", {})
    require(
        isinstance(parts, dict)
        and all(
            k in layouts.STYLES and isinstance(v, str) and v in layouts.STYLES[k] for k, v in parts.items()
        ),
        "未知界面搭配。",
    )
    require(
        set(o) - {"layouts"} == set(art.preset(d["theme"]))
        and o["images"] == ["", ""]
        and not o["background"]
        and not o["font"]
        and not o["tree"],
        "外观数据异常。",
    )
    require(
        isinstance(o["key"], str) and isinstance(d["cast"], list) and isinstance(d["chapters"], list),
        "工程结构无效。",
    )
    if strict:
        require(d["title"].strip() and len(d["title"]) <= 24, "请输入 1–24 字的标题。")
        art.check(opts(d))
    else:
        art.check(o)
    require(type(d["author"]) == str and type(d["title"]) == str, "标题或署名无效。")
    require(d["chapters"], "请保留一个章节。")
    ids = [s["id"] for s in d["chapters"]]
    actors = [p["id"] for p in d["cast"]]
    require(
        all(valid_id(v) for v in ids + actors) and len(set(ids + actors)) == len(ids + actors),
        "章节或人物编号重复。",
    )
    for p in d["cast"]:
        if strict:
            require(
                p["name"].strip() and len(p["name"]) <= 12 and not any(c in p["name"] for c in "[]{}\\\n\r"),
                "角色名限 1–12 字，请勿使用脚本标记。",
            )
        require(
            re.fullmatch("#[0-9a-fA-F]{6}", p["color"])
            and p["move"] in MOVES
            and type(p.get("entry", 0.42)) in (float, int)
            and 0 <= p.get("entry", 0.42) <= 8
            and type(p.get("mirror", False)) is bool
            and all(
                type(p[k]) == int and lo <= p[k] <= hi
                for k, lo, hi in [("x", 0, 100), ("y", 20, 180), ("height", 20, 230)]
            ),
            "角色参数无效。",
        )
        require(
            all(type(e) == list and len(e) == 2 and isinstance(e[0], str) and e[1] for e in p["poses"]),
            "差分无效。",
        )
    for i, s in enumerate(d["chapters"]):
        msg = "第 %d 章 · %s\n" % (i + 1, s["name"])
        require(s["trans"] in TRANS and s["lines"] and len(s["choices"]) <= 5, msg + "场景或选项数据不完整。")
        if strict:
            require(s["name"].strip(), msg + "请填写章节名称。")
            require(any(play.playable(l) for l in s["lines"]), msg + "请写入台词或插入换景。")
        for cue in [s, *s["lines"]]:
            require(
                cue.get("trans", "none") in TRANS
                and type(cue.get("seconds", 1)) in (int, float)
                and 0 <= cue.get("seconds", 1) <= 8,
                msg + "转场参数无效。",
            )
        for j, l in enumerate(s["lines"]):
            require(
                isinstance(l["text"], str)
                and type(l.get("scene_cue", False)) is bool
                and type(l.get("empty_shot", False)) is bool
                and l["who"] in actors + [""]
                and l["move"] in list(MOVES) + [""]
                and type(l["wait"]) in (float, int)
                and 0 <= l["wait"] <= 30
                and type(l.get("hold", 1)) in (float, int)
                and 0.05 <= l.get("hold", 1) <= 30,
                msg + "第 %d 句的角色或演出参数无效。" % (j + 1),
            )
            if l["pose"]:
                require(
                    l["who"] and l["pose"] in [e[1] for e in d["cast"][actors.index(l["who"])]["poses"]],
                    msg + "差分不存在。",
                )
        for title, to in s["choices"]:
            require(type(title) == str and to in ids + [""], msg + "选项指向的章节不存在。")
            if strict:
                require(title.strip() and len(title) <= 30, msg + "选项请填写 1–30 字。")
        require(s["next"] in ids + [""], msg + "章节去向不存在。")
    placement.validate(d.get("ui", {}))
    play.validate(d)
    for ref, kind in set(refs(d)):
        if ref:
            media(root, ref, kind)


def read(file):
    require(file.stat().st_size < 32 * 1024**2, "工程文件过大。")
    d = json.loads(file.read_text("utf-8-sig"))
    validate(d, file.parent, False)
    return d


def disconnected(d):
    seen = set()
    todo = [d["chapters"][0]["id"]]
    edges = {s["id"]: play.edges(s) for s in d["chapters"]}
    while todo:
        k = todo.pop()
        if k and k not in seen:
            seen.add(k)
            todo.extend(edges[k])
    return [s["name"] for s in d["chapters"] if s["id"] not in seen]


def text(v):
    return json.dumps(v.strip().replace("[", "[[").replace("{", "{{"), ensure_ascii=False)


def getcast(d, row):
    return next((p for p in d["cast"] if p["id"] == row["who"]), None)


def pack_text(v, wide):
    # Wrap very long passages as separate interactions without cutting ASCII words where possible.
    pages = []
    page = ""
    units = 0
    for ch in v.strip():
        count = 1 if ord(ch) > 127 else 0.64
        if ch == "\n" or units + count > wide:
            if page.strip():
                pages.append(page.strip())
            page = ""
            units = 0
        if ch != "\n":
            page += ch
            units += count
    if page.strip():
        pages.append(page.strip())
    return pages


def pages(o, l):
    x, y, w, h = art.dialogue(o, 0)
    if art.garden.active(o):
        _, body = layouts.words(o, (x, y, w, h))
        _, _, b, h = placement.rect(o, "say", "what", body)
        return pack_text(
            l["text"],
            max(6, int(b / (o["size"] * 1.1)) * max(1, int(h / (o["size"] * 1.42 + o["line_gap"])))),
        )
    return pack_text(
        l["text"],
        max(
            6,
            int((w - 2 * o["margin"]) / (o["size"] * 1.1))
            * max(1, int((h - 72) / (o["size"] * 1.4 + o["line_gap"]))),
        ),
    )


def valid_sdk(sdk):
    return all(
        (sdk / p).is_file()
        for p in (
            "renpy.py",
            "lib/py3-windows-x86_64/python.exe",
            "sdk-fonts/SourceHanSansLite.ttf",
            "launcher/game/distribute.rpy",
            "LICENSE.txt",
        )
    )


def generate(d, src, out, sdk=BUNDLED, current=""):
    validate(d, src)
    require(valid_sdk(sdk), "引擎不完整，请在工具菜单中选择 Windows 版 Ren’Py SDK。")
    o = opts(d)
    w = d["width"]
    h = w * 9 // 16
    game = out / "game"
    game.mkdir(parents=True, exist_ok=False)
    (game / "gui").mkdir()

    def write(name, value):
        (game / name).write_text(value.rstrip() + "\n", encoding="utf-8")

    def use(ref, kind="pic"):
        f = media(src, ref, kind)
        dest = "media/" + f.name
        (game / "media").mkdir(exist_ok=True)
        if not (game / dest).exists():
            shutil.copyfile(f, game / dest)
        return dest

    def sound(ref):
        return json.dumps(use(ref, "sound"))

    def fixed(ref):
        return 'Transform("' + use(ref) + '", xysize=(%d, %d), fit="cover")' % (w, h)

    font = use(d["font"], "font") if d["font"] else "SourceHanSansLite.ttf"
    if not d["font"]:
        shutil.copyfile(sdk / "sdk-fonts" / font, game / font)
    shutil.copyfile(sdk / "LICENSE.txt", game / "renpy_license.txt")
    code = d["id"]
    name = text(d["title"])
    music = d["music"]
    cn = sdk / "launcher/game/tl/schinese/common.rpy"
    if cn.exists():
        (game / "tl/schinese").mkdir(parents=True)
        shutil.copyfile(cn, game / "tl/schinese/common.rpy")
    write(
        "options.rpy",
        f"""define config.name = {name}
define config.check_conflicting_properties = True
define config.old_substitutions = False
define config.default_language = {"'schinese'" if cn.exists() else "None"}
define config.version = "1.0"
define config.save_directory = "Lite_{code}"
define build.name = "Story_{code[:6]}"
define build.executable_name = "Game"
define config.thumbnail_width = {w // 4}
define config.thumbnail_height = {h // 4}
define config.main_menu_music = {sound(music) if music else "None"}
define config.developer = False
define _game_menu_screen = "preferences"
define config.window = "auto"
init python:
    build.classify("game/**.rpy", None)
    build.classify("game/**.bak", None)
    build.classify("game/**.rpylite", None)
""",
    )
    write(
        "gui.rpy",
        f'''init python:
    gui.init({w}, {h})
style default:
    font "{font}"
    size {round(o["size"] * w / 1280)}
    color "#ffffff"
style say_label is default
style say_dialogue is default
style button_text is default
image rpc_stage = {fixed(d["cover"] or d.get("background") or d["theme"])}
''',
    )
    who = ["define lite_right_names = [" + ", ".join(text(p["name"]) for p in d["cast"][1::2]) + "]"]
    for p in d["cast"]:
        who.append('define a_%s = Character(%s, who_color="%s")' % (p["id"], text(p["name"]), p["color"]))
    write("characters.rpy", "\n".join(who))
    for cfg in o.get("ui", {}).values():
        for spec in cfg.values():
            for k in placement.TEXTURES:
                if spec.get(k):
                    use(spec[k])
    screens = art.screens(o, w, h, d["title"], game)
    if art.garden.active(o):
        chapters = ", ".join(
            '("read_%s", %s, %s)'
            % (v["id"], text("%02d   %s" % (i + 1, v["name"])), text("%02d   ..." % (i + 1)))
            for i, v in enumerate(d["chapters"])
        )
        screens += (
            "define lite_author = " + text(d["author"]) + "\ndefine lite_chapter_list = [" + chapters + "]\n"
        )
    else:
        screens += extra(d, w, h)
    write("screens.rpy", screens)
    scenes = d["chapters"]
    first_line = 0
    scores = play.variables(d)
    if isinstance(current, play.Checkpoint):
        require(
            current.values.keys() == scores.keys() and all(type(v) is int for v in current.values.values()),
            "试算进度不匹配，请重新试算。",
        )
        scores = current.values
        current = current.chapter
    if isinstance(current, tuple):
        current, first_line = current
    dest = current or scenes[0]["id"]
    require(dest in [s["id"] for s in scenes], "找不到起始章。")
    lines = [f"default lite_stat_{key} = {n}" for key, n in scores.items()]
    lines += ["define lite_flash = Fade(0.12, 0.05, 0.32, color='#ffffff')", "", "label start:"]
    lines.append("    jump scene_" + dest + ("_preview" if first_line else ""))
    if current:
        lines.extend(
            [
                "",
                "label main_menu:",
                '    if not renpy.session.get("lite_started", False):',
                '        $ renpy.session["lite_started"] = True',
                "        return",
                "    jump main_menu_screen",
            ]
        )
    for i, s in enumerate(scenes):
        bg = s["bg"] or d.get("background") or d["theme"]
        lines += [
            "",
            "image view_" + s["id"] + " = " + fixed(bg),
            "label scene_" + s["id"] + ":",
            "    $ save_name = " + text(s["name"]),
            "    $ persistent.read_" + s["id"] + " = True",
            "    scene view_" + s["id"] + " as lite_scene zorder -100",
        ]
        if s["music"]:
            lines.append("    play music " + sound(s["music"]) + " fadein 0.8 if_changed")
        else:
            lines.append("    stop music fadeout 0.5")
        lines += motion.transition(s)
        track = play.ActorTrack(game, use, w, h)
        frame = None
        previous_insert = None
        for index, l in enumerate(s["lines"]):
            if not play.playable(l):
                continue
            if l.get("stage"):
                frame = l["stage"]
            if first_line and s["id"] == dest and index == first_line:
                lines.append("label lite_line_preview:")
            # A single, low-z tag lets a new backdrop replace just the set, preserving the cast.
            cue = l if l.get("backdrop") or l.get("cutaway") else previous_insert
            if cue:
                picture = play.bg(d, s, index)
                lines += ["    show expression " + fixed(picture) + " as lite_scene zorder -100"]
                lines += motion.transition(s, cue)
            previous_insert = l if l.get("cutaway") else None
            if l.get("bgm"):
                ref = s["music"] if l["bgm"] == "chapter" else l["bgm"]
                lines.append(
                    "    stop music fadeout 0.5"
                    if ref in ("stop", "")
                    else "    play music " + sound(ref) + " fadein 0.6 if_changed"
                )

            lines.extend(play.changes(l))
            p = getcast(d, l)
            if first_line and s["id"] == dest and index == first_line:
                track.last.clear()
            shot = l.get("empty_shot") and not l["text"].strip()
            lines += track.render(d, l, dict(actors=[], dim=False, time=0, curve="ease") if shot else frame)
            if l.get("effect"):
                lines.append("    with " + ("lite_flash" if l["effect"] == "flash" else l["effect"]))
            if l["sfx"]:
                lines.append("    play sound " + sound(l["sfx"]))
            if l["voice"]:
                lines.append("    voice " + sound(l["voice"]))
            parts = pages(o, l)
            for n, part in enumerate(parts):
                if n and l["voice"]:
                    lines.append("    $ voice_sustain()")
                lines.append("    " + ("a_" + p["id"] + " " if p else "") + text(part))
            if l["wait"] or not parts:
                lines.append("    pause " + str(float(l["wait"] if parts else play.hold(l))))

        lines += play.endings(s, text)
    if first_line:
        # A separate start label leaves normal chapter visits, loops and saves untouched.
        c = next(c for c in scenes if c["id"] == dest)
        require(
            first_line < len(c["lines"]) and play.playable(c["lines"][first_line]), "请先写下台词或选择场景。"
        )
        lines += [
            "",
            "label scene_" + dest + "_preview:",
            "    $ save_name = " + text(c["name"]),
            "    $ persistent.read_" + dest + " = True",
            "    scene expression "
            + fixed(
                play.bg(
                    d, c, next((i for i in range(first_line - 1, -1, -1) if play.playable(c["lines"][i])), -1)
                )
            )
            + " as lite_scene zorder -100",
        ]
        bgm = play.inherited(c, first_line, "bgm")
        if bgm in (None, "chapter"):
            bgm = c["music"]
        lines.append(
            "    play music " + sound(bgm) + " fadein 0.4" if bgm and bgm != "stop" else "    stop music"
        )
        for prior in c["lines"][:first_line]:
            if play.playable(prior):
                lines.extend(play.changes(prior))

        lines += ["    jump lite_line_preview"]
    write("script.rpy", "\n".join(lines))
    return game


def extra(d, w, h):
    o = opts(d)

    def s(n):
        return round(n * w / 1280)

    ink, _, deep, accent = art.palette(o)
    chapters = "\n".join(
        '            text (%s if persistent.read_%s else %s) size %d color "%s"'
        % (text("%02d   %s" % (i + 1, v["name"])), v["id"], text("%02d   ..." % (i + 1)), s(28), accent)
        for i, v in enumerate(d["chapters"])
    )
    author = text(d["author"])
    return f'''
screen rpc_progress():
    tag menu
    add "rpc_stage"
    add Solid("{ink}ed")
    text "剧情进程" pos ({s(140)}, {s(68)}) size {s(44)}
    text {author} pos ({s(142)}, {s(136)}) color "{accent}" size {s(22)}
    viewport:
        pos ({s(140)}, {s(206)}) xysize ({s(990)}, {s(435)})
        mousewheel True draggable True scrollbars "vertical"
        vbox:
            spacing {s(22)}
{chapters}
    textbutton "返回" pos ({s(1020)}, {s(70)}) text_size {s(27)} action Return()
screen confirm(message, yes_action, no_action):
    modal True
    zorder 210
    add Solid("#070f1aa8")
    frame:
        align (0.5, 0.5)
        background Solid("{ink}fa")
        padding ({s(54)}, {s(36)})
        vbox:
            spacing {s(36)}
            text message xmaximum {s(690)} size {s(28)} text_align 0.5 xalign 0.5
            hbox:
                xalign 0.5 spacing {s(68)}
                textbutton "取消" action no_action text_hover_color "{accent}"
                textbutton "确定" action yes_action text_hover_color "{accent}"
    key "game_menu" action no_action
screen notify(message):
    zorder 200
    text message align (0.5, 0.11) outlines [(2, "#142037", 0, 1)] size {s(26)}
    timer 2.2 action Hide("notify")
'''


def run(sdk, args, cwd, timeout=120, env=None):
    env = dict(
        os.environ,
        RENPY_DISABLE_UPDATE_CHECK="1",
        RENPY_DISABLE_JOYSTICK="1",
        PYTHONIOENCODING="utf-8",
        **(env or {}),
    )
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    for k in (
        "PYTHONPATH",
        "PYTHONHOME",
        "RENPY_BASE",
        "RENPY_GAME",
        "RENPY_SDK",
        "RENPY_HOME",
        "QT_PLUGIN_PATH",
    ):
        env.pop(k, None)
    cmd = [sdk / "lib/py3-windows-x86_64/python.exe", sdk / "renpy.py", *args]
    pr = subprocess.run(
        cmd, cwd=cwd, env=env, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=timeout
    )
    if pr.returncode:
        error = (pr.stdout + pr.stderr).decode("utf8", "replace")
        for n in ("errors.txt", "traceback.txt"):
            if (cwd / n).is_file():
                error = (cwd / n).read_text("utf-8-sig", errors="replace")
                break
        raise ValueError("引擎返回错误。" + error[-1800:])
    return pr.stdout.decode("utf-8-sig", "replace")


def produce(d, src, sdk, kind, parent=None, current="", progress=lambda s: None, env=None):
    progress("正在生成场景和界面…")
    with tempfile.TemporaryDirectory(prefix="RpyCraft-Flash-", dir=parent) as tmp:
        tmp = Path(tmp)
        folder = tmp / "Story"
        generate(d, src, folder, sdk, current)
        progress("引擎正在检查脚本…")
        report = run(sdk, [folder, "lint"], folder, env=env)
        if " is not loadable" in report or "not defined" in report or "does not exist" in report:
            raise ValueError(report[:1400])
        if kind == "play":
            progress("游戏试玩中，退出游戏后可再次启动")
            play_env = dict(env or {})
            play_env["RENPY_PATH_TO_SAVES"] = str(src / ".playtest")
            run(sdk, [folder], folder, timeout=None, env=play_env)
            return None
        if kind == "source":
            dest = fresh(parent, d["title"] + "-RenPy")
            game = folder / "game"
            dest.mkdir()
            shutil.copytree(
                game, dest / "game", ignore=shutil.ignore_patterns("cache", "saves", "*.rpyc", "*.rpyb")
            )
            return dest
        progress("打包 Windows 游戏，首次打包可能需要半分钟…")
        dest = tmp / "dist"
        run(
            sdk,
            [sdk / "launcher", "distribute", folder, "--package", "win", "--destination", dest],
            folder,
            timeout=300,
            env=env,
        )
        z = next(dest.glob("*.zip"), None)
        require(z, "引擎未生成 Windows 文件，请检查 SDK。")
        with zipfile.ZipFile(z) as f:
            require(
                not f.testzip() and any(n.endswith("/Game.exe") for n in f.namelist()), "成品完整性检查失败。"
            )
        target = fresh(parent, d["title"] + "-Windows")
        target.mkdir()
        z.rename(target / "游戏.zip")
        return target / "游戏.zip"
