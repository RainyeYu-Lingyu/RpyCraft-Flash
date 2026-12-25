"""Data-only story rules and inherited stage state shared with preview and export."""

import operator
import re
from copy import deepcopy
from dataclasses import dataclass

from PIL import Image

OPS = {
    ">=": operator.ge,
    "<=": operator.le,
    "==": operator.eq,
    "!=": operator.ne,
    ">": operator.gt,
    "<": operator.lt,
}
EFFECTS = {"": "无", "hpunch": "左右震动", "vpunch": "上下震动", "flash": "闪白", "fade": "淡黑"}
CURVES = {"ease": "平滑", "linear": "匀速", "easein": "渐慢", "easeout": "渐快"}
PORTRAITS = {"letter_reader": (0, 0, 627, 1254), "letter_writer": (627, 0, 627, 1254)}
PORTRAITS.update(
    amber=(0, 0, 417, 887), silver=(417, 0, 489, 887), violet=(906, 0, 419, 887), cedar=(1325, 0, 449, 887)
)
PEOPLE = {
    "amber": ("铃音", "#ffcd84"),
    "silver": ("白川", "#bddbff"),
    "violet": ("紫苑", "#e1c2ff"),
    "cedar": ("林森", "#94dbcf"),
    "letter_reader": ("小汐", "#fff6b4"),
    "letter_writer": ("舟", "#b9eafa"),
}
POSITIONS = {1: (50,), 2: (28, 72), 3: (18, 50, 82)}


@dataclass(frozen=True)
class Checkpoint:
    """Chapter-entry scores before executing any of its lines."""

    chapter: str
    values: dict[str, int]


def rules(ch):
    return ch.get("rules") or [{} for _ in ch["choices"]]


def variables(d):
    return {a["id"]: a["initial"] for a in d.get("stats", [])}


def explain(d, r):
    names = {v["id"]: v["name"] for v in d.get("stats", [])}
    parts = []
    if r.get("if"):
        k, op, n = r["if"]
        parts.append(f"{names[k]} {op} {n}")
    if r.get("add"):
        k, n = r["add"]
        parts.append(f"{names[k]} {n:+d}")
    return "  /  ".join(parts)


def enabled(r, values):
    if not r.get("if"):
        return True
    k, op, n = r["if"]
    return OPS[op](values[k], n)


def apply(r, values):
    if r.get("add"):
        k, n = r["add"]
        values[k] += n


def destinations(ch, values):
    options = []
    for (caption, to), r in zip(ch["choices"], rules(ch)):
        if enabled(r, values):
            after = values.copy()
            apply(r, after)
            options.append((caption, to, after))
    if options:
        return options
    branch = ch.get("branch")
    if branch and enabled(branch, values):
        return [("条件成立", branch["to"], values.copy())]
    return [("全部隐藏，走备用路线" if ch["choices"] else "继续", ch["next"], values.copy())]


def edges(ch):
    choices = [t for _, t in ch["choices"]]
    if not choices or all(r.get("if") for r in rules(ch)):
        choices.append(ch["next"])
        if ch.get("branch"):
            choices.append(ch["branch"]["to"])
    return choices


def refs(d):
    for c in d["chapters"]:
        if c.get("branch"):
            yield c["branch"]
        yield from rules(c)
        for l in c["lines"]:
            if l.get("add"):
                yield l


def using(d, key):
    return any(any(r.get(k) and r[k][0] == key for k in ("if", "add")) for r in refs(d))


def template(people):
    return dict(
        time=0.45,
        curve="ease",
        dim=True,
        actors=[
            dict(id=p["id"], x=x, y=p["y"], height=p["height"], pose="")
            for p, x in zip(people, POSITIONS[len(people)])
        ],
    )


def playable(row):
    # Preserve the old treatment of unfinished drafts unless a scene was explicitly inserted.
    return bool(row["text"].strip() or (row.get("scene_cue") and (row.get("backdrop") or row.get("cutaway"))))


def hold(row):
    """Hold silent shots separately from a pause after spoken dialogue."""
    return row.get("hold", row["wait"] or 1.0)


def inherited(c, index, key):
    rows = c["lines"]
    for i in range(index, -1, -1):
        if rows[i].get(key) and (i == index or playable(rows[i])):
            return rows[i][key]
    return None


def edit_frame(c, index):
    row = c["lines"][index]
    frame = inherited(c, index, "stage")
    if not isinstance(frame, dict):
        return None
    if not row.get("stage"):
        row["stage"] = deepcopy(frame)
    return row["stage"]


def bg(d, ch, index):
    ref = (ch["lines"][index].get("cutaway") if index >= 0 else None) or inherited(ch, index, "backdrop")
    return ref if ref and ref != "chapter" else ch["bg"] or d.get("background") or d["theme"]


def arrangement(d, row, frame):
    """Ordered tuples of (character, transform, resolved image, brightness)."""
    cast = {a["id"]: a for a in d["cast"]}
    if not isinstance(frame, dict):
        a = cast.get(row["who"])
        if a:
            yield a, a, row["pose"] or a["pic"], 1.0
        return
    focus = frame["dim"] and any(v["id"] == row["who"] for v in frame["actors"])
    for pos in frame["actors"]:
        a = cast[pos["id"]]
        speaking = row["who"] == a["id"]
        picture = (row["pose"] if speaking else "") or pos["pose"] or a["pic"]
        yield a, pos, picture, 0.76 if focus and not speaking else 1.0


def validate(d):
    def ok(test, msg):
        if not test:
            raise ValueError(msg)

    stats = d.get("stats", [])
    ok(isinstance(stats, list) and len(stats) <= 32, "最多使用 32 个数值。")
    names = set()
    keys = set()

    def number(n):
        return type(n) == int and -9999 <= n <= 9999

    for v in stats:
        ok(
            isinstance(v, dict)
            and set(v) == {"id", "name", "initial"}
            and re.fullmatch("[a-f0-9]{12}", v["id"])
            and number(v["initial"])
            and isinstance(v["name"], str)
            and 0 < len(v["name"].strip()) <= 20
            and v["name"] not in names
            and v["id"] not in keys,
            "数值名称、编号或初始值无效。",
        )
        keys.add(v["id"])
        names.add(v["name"])
    ids = [c["id"] for c in d["chapters"]]
    cast = {p["id"]: p for p in d["cast"]}

    def rule(r):
        ok(isinstance(r, dict), "无法读取分支规则。")
        if "if" in r:
            t = r["if"]
            ok(
                type(t) == list and len(t) == 3 and t[0] in keys and t[1] in OPS and number(t[2]),
                "分支条件无效。",
            )
        if "add" in r:
            t = r["add"]
            ok(type(t) == list and len(t) == 2 and t[0] in keys and number(t[1]), "数值变化无效。")

    for c in d["chapters"]:
        ok(
            "rules" not in c or isinstance(c["rules"], list) and len(c["rules"]) == len(c["choices"]),
            "选项规则与数量不匹配。",
        )
        for r in rules(c):
            rule(r)
        if "branch" in c:
            r = c["branch"]
            rule(r)
            ok("if" in r and r["to"] in ids + [""], "自动分线目标丢失。")
        for row in c["lines"]:
            rule(row)
            ok(row.get("effect", "") in EFFECTS, "屏幕效果无效。")
            f = row.get("stage", "auto")
            if f == "auto":
                continue
            ok(
                isinstance(f, dict)
                and f.get("curve") in CURVES
                and type(f.get("dim")) == bool
                and type(f.get("time")) in (int, float)
                and 0 <= f["time"] <= 8
                and isinstance(f.get("actors"), list)
                and len(f["actors"]) <= 3,
                "舞台参数无效。",
            )
            seen = set()
            for loc in f["actors"]:
                k = loc["id"]
                ok(
                    k in cast
                    and k not in seen
                    and loc["pose"] in [""] + [e[1] for e in cast[k]["poses"]]
                    and all(
                        type(loc[z]) == int and lo <= loc[z] <= hi
                        for z, lo, hi in [("x", 0, 100), ("y", 20, 180), ("height", 20, 230)]
                    ),
                    "舞台人物、表情或站位无效。",
                )
                seen.add(k)


def condition(r):
    k, op, n = r["if"]
    return f"lite_stat_{k} {op} {n}"


def changes(r, indent="    "):
    if not r.get("add"):
        return []
    k, n = r["add"]
    return [f"{indent}$ lite_stat_{k} += {n}"]


def endings(ch, quote):
    def jump(t):
        return "jump scene_" + t if t else "return"

    lines = []
    if ch["choices"]:
        gated = all(r.get("if") for r in rules(ch))
        pad = "    "
        if gated:
            lines.append("    if " + " or ".join("(" + condition(r) + ")" for r in rules(ch)) + ":")
            pad += "    "
        lines.append(pad + "menu:")
        for (caption, to), r in zip(ch["choices"], rules(ch)):
            gate = " if " + condition(r) if r.get("if") else ""
            lines.append(pad + "    " + quote(caption) + gate + ":")
            lines.extend(changes(r, pad + "        "))
            lines.append(pad + "        " + jump(to))
        if not gated:
            return lines
    if ch.get("branch"):
        r = ch["branch"]
        lines.extend(["    if " + condition(r) + ":", "        " + jump(r["to"])])
    lines.append("    " + jump(ch["next"]))
    return lines


class ActorTrack:
    """Keep tags stable across speech, expressions and changes of position."""

    def __init__(self, game, use, w, h):
        self.game, self.use, self.w, self.h = game, use, w, h
        self.heights = {}
        self.last = {}

    def render(self, d, row, frame):
        actors = {}
        custom = isinstance(frame, dict)
        for idx, (p, slot, ref, alpha) in enumerate(arrangement(d, row, frame)):
            if not ref:
                continue
            path = self.use(ref)
            if path not in self.heights:
                with Image.open(self.game / path) as image:
                    self.heights[path] = image.height
            zoom = round(self.h * slot["height"] / 100 / self.heights[path], 6)
            tag = "lite_" + p["id"] if custom else "lite_actor"
            actors[tag] = (
                round(self.w * slot["x"] / 100),
                round(self.h * slot["y"] / 100),
                zoom,
                alpha,
                (path, ref),
                idx,
                p["id"],
            )
        lines = []
        for tag in self.last:
            if tag not in actors:
                lines.append("    hide " + tag)
        if lines and not actors:
            lines += ["    with Dissolve(0.18)"]
        for tag, state in actors.items():
            x, y, zoom, alpha, path, idx, key = state
            old = self.last.get(tag)
            override = row["move"] if key == row["who"] else ""
            if state == old and not override:
                continue
            actor = next(p for p in d["cast"] if p["id"] == key)
            move = override or actor["move"]
            seconds = float(frame["time"]) if custom else float(actor.get("entry", 0.42))
            curve = frame["curve"] if custom else "easeout"
            picture, ref_id = path
            source = f'Crop({PORTRAITS[ref_id]}, "{picture}")' if ref_id in PORTRAITS else f'"{picture}"'
            lines += [
                f"    show expression {source} as {tag} zorder {idx}:",
                "        subpixel True",
                "        anchor (0.5, 1.0)",
                "        offset (0, 0)",
                "        xzoom " + ("-1.0" if actor.get("mirror") else "1.0"),
            ]

            def lighting(level):
                return (
                    'matrixcolor TintMatrix("#c2c2c2")'
                    if level < 1.0
                    else 'matrixcolor TintMatrix("#ffffff")'
                )

            target = f"pos ({x}, {y}) zoom {zoom} alpha 1.0 {lighting(alpha)}"
            if old and old[-1] == key and not override and seconds:
                ox, oy, oz, oa = old[:4]
                lines += [
                    f"        pos ({ox}, {oy}) zoom {oz} alpha 1.0 {lighting(oa)}",
                    f"        {curve} {seconds} " + target,
                ]
            elif move in ("bounce", "shake", "nod", "drift") and seconds:
                steps = {
                    "bounce": [(0, -36), (0, 0), (0, -9), (0, 0)],
                    "shake": [(-13, 0), (12, 0), (-6, 0), (0, 0)],
                    "nod": [(0, 16), (0, 0)],
                    "drift": [(0, -12), (0, 0)],
                }[move]
                lines.append("        " + target)
                for dx, dy in steps:
                    lines.append(
                        f"        ease {seconds / len(steps)} offset ({round(dx * self.w / 1280)}, {round(dy * self.h / 720)})"
                    )
            elif move != "none" and seconds:
                dx = round({"left": -96, "right": 96}.get(move, 0) * self.w / 1280)
                dy = round({"up": 34, "down": -68}.get(move, 0) * self.h / 720)
                start_zoom = round(zoom * {"zoom": 0.78, "pull": 1.18}.get(move, 1), 6)
                lines += [
                    f"        pos ({x}, {y}) zoom {start_zoom} offset ({dx}, {dy}) alpha 0.0 {lighting(alpha)}",
                    f"        {curve} {seconds} zoom {zoom} alpha 1.0 offset (0, 0)",
                ]
                if move == "near":
                    lines.append(f"        ease 2.4 zoom {round(zoom * 1.09, 6)}")
            else:
                lines.append("        " + target)
        self.last = actors
        return lines
