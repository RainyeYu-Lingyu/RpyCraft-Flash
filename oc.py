"""Portable OC packages. Only the selected character and their images travel."""

import json
import os
import re
import tempfile
import zipfile
from copy import deepcopy
from pathlib import Path

import storyplay as play
import studio as s


def pictures(a):
    return {ref for ref in [a["pic"], *(pose[1] for pose in a["poses"])] if ref and ref not in play.PORTRAITS}


def check(a):
    base = s.person("", "#ffffff")
    s.require(
        isinstance(a, dict)
        and set(base) <= set(a) <= set(base) | {"mirror", "entry"}
        and isinstance(a["poses"], list)
        and len(a["poses"]) <= 256
        and all(
            isinstance(p, list)
            and len(p) == 2
            and isinstance(p[0], str)
            and 0 < len(p[0].strip()) <= 32
            and isinstance(p[1], str)
            for p in a["poses"]
        ),
        "角色包格式不正确。",
    )
    for ref in pictures(a):
        s.require(re.fullmatch(r"media/[a-f0-9]{32}\.(jpg|jpeg|png|webp)", ref), "图片路径无效。")


def save(a, root, destination):
    check(a)
    target = Path(destination)
    s.require(target.suffix.lower() == ".rpyoc", "请使用 .rpyoc 扩展名。")
    tmp = target.with_name(s.uid() + ".part")
    try:
        with zipfile.ZipFile(tmp, "x", zipfile.ZIP_DEFLATED) as z:
            z.writestr("oc.json", json.dumps({"version": 1, "person": a}, ensure_ascii=False))
            for ref in pictures(a):
                z.write(s.media(root, ref), ref)
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)


def load(root, path):
    with zipfile.ZipFile(path) as z, tempfile.TemporaryDirectory() as tmp:
        items = z.infolist()
        s.require(
            len(items) < 260
            and sum(x.file_size for x in items) <= 512 * 1024**2
            and z.getinfo("oc.json").file_size <= 100000,
            "角色包过大。",
        )
        data = json.loads(z.read("oc.json"))
        s.require(data["version"] == 1, "请使用新版 Flash 打开这个角色包。")
        a = deepcopy(data["person"])
        check(a)
        refs = pictures(a)
        s.require(
            len(items) == len(refs) + 1 and set(z.namelist()) == refs | {"oc.json"},
            "角色包缺图或有多余文件。",
        )
        a["id"] = s.uid()
        project = s.new("harbor", blank=True)
        project["cast"] = [a]
        project["chapters"][0]["lines"][0]["text"] = "OC"
        for ref in refs:
            p = Path(tmp) / ref
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(z.read(ref))
            s.require(s.add_file(Path(tmp), p, "pic") == ref, "图像校验失败。")
        s.validate(project, Path(tmp))
        for ref in refs:
            s.add_file(root, Path(tmp) / ref, "pic")
        return a


def recast(d, old, new, confirm):
    """Keep the cast ID, dialogue, timing, per-line blocking and route rules."""
    names = {path: name for name, path in old["poses"]}
    poses = dict(new["poses"])
    updates = []
    missing = set()
    for ch in d["chapters"]:
        for line in ch["lines"]:
            stage = line.get("stage")
            locations = stage["actors"] if isinstance(stage, dict) else []
            for item in [line, *locations]:
                if item.get("who", item.get("id")) != old["id"] or not item.get("pose"):
                    continue
                name = names[item["pose"]]
                if name not in poses:
                    missing.add(name)
                updates.append((item, poses.get(name, "")))
    msg = f"用「{new['name']}」替换「{old['name']}」？"
    if missing:
        msg += "\n以下表情将使用默认立绘\n" + "、".join(sorted(missing))
    if not confirm(msg):
        return False
    for item, ref in updates:
        item["pose"] = ref
    replacement = dict(new, id=old["id"])
    old.clear()
    old.update(replacement)
    return True
