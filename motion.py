"""Named scene transitions, shared by the editor and Ren'Py export."""

TRANS = {
    "none": "直切",
    "dissolve": "叠化",
    "fade": "淡黑",
    "white": "淡白",
    "pixellate": "像素化",
    "irisin": "开幕",
    "irisout": "闭幕",
}
for prefix, verb in (("wipe", "擦除"), ("slide", "覆盖"), ("push", "推移"), ("slideaway", "滑出")):
    for suffix, direction in (("left", "向左"), ("right", "向右"), ("up", "向上"), ("down", "向下")):
        TRANS[prefix + suffix] = direction + verb


def duration(k):
    return {"none": 0.0, "dissolve": 0.5, "fade": 1.0, "white": 0.6}.get(k, 1.0)


def resolve(ch, row=None):
    target = row if row and row.get("trans") else ch
    k = target["trans"]
    return k, float(target.get("seconds", duration(k)))


def expression(k, t):
    if k not in TRANS or type(t) not in (int, float) or not 0.0 <= t <= 8:
        raise ValueError("转场或时长无效。")
    if k == "none" or t == 0:
        return ""
    if k == "dissolve":
        return f"Dissolve({t})"
    if k in ("fade", "white"):
        color = "#ffffff" if k == "white" else "#000000"
        return f'Fade({t / 2}, 0.0, {t / 2}, color="{color}")'
    if k == "pixellate":
        return f"Pixellate({t}, 5)"
    name = "PushMove" if k.startswith("push") else "CropMove"
    return f'{name}({t}, "{k}")'


def transition(ch, row=None):
    expr = expression(*resolve(ch, row))
    return ["    with " + expr] if expr else []
