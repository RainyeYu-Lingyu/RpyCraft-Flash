"""Character library, portable OC packs and scene cues."""

from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QGridLayout,
    QToolButton,
    QWidget,
)

import motion
import oc
import storyplay as play
import studio as s
from canvas import crop, readImage, sprite
from widgets import box, btn, combo, field, label, rowtag, stack


def seconds(value, fn, low=0):
    w = QDoubleSpinBox()
    w.setRange(low, 8)
    w.setSingleStep(0.1)
    w.setValue(value)
    w.setSuffix(" 秒")
    w.valueChanged.connect(fn)
    return w


def character_icon(root, ref):
    if not ref:
        return QIcon()
    return QIcon(QPixmap.fromImage(sprite(s.media(root, ref), ref, 1.0)))


class TransitionPreview(QWidget):
    """Scrub two scene plates without starting a game."""

    def __init__(self, first, last, key, seconds):
        super().__init__()
        self.setFixedSize(640, 360)
        self.plates = []
        for path in (first, last):
            pix = QPixmap(640, 360)
            pix.fill(Qt.black)
            if path:
                p = QPainter(pix)
                crop(p, readImage(path), QRectF(0, 0, 640, 360))
                p.end()
            self.plates.append(pix)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.time = QElapsedTimer()
        self.key = key
        self.ms = max(1, round(1000 * seconds))
        self.replay()

    def replay(self):
        self.time.start()
        self.timer.start(16)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        a, b = self.plates
        t = min(1, self.time.elapsed() / self.ms)
        k = self.key
        w, h = self.width(), self.height()
        p.drawPixmap(0, 0, a)
        if t >= 1 or k == "none":
            self.timer.stop()
            p.drawPixmap(0, 0, b)
        elif k == "dissolve":
            p.setOpacity(t)
            p.drawPixmap(0, 0, b)
        elif k in ("fade", "white"):
            p.fillRect(self.rect(), Qt.black if k == "fade" else Qt.white)
            p.setOpacity(abs(2 * t - 1))
            p.drawPixmap(0, 0, a if t < 0.5 else b)
        elif k == "pixellate":
            f = 1 << round((1 - abs(2 * t - 1)) * 5)
            p.drawPixmap(self.rect(), (a if t < 0.5 else b).scaled(w // f, h // f))
        elif k.startswith("iris"):
            if k == "irisout":
                p.drawPixmap(0, 0, b)
                b = a
                t = 1 - t
            p.setClipRect(QRectF(w * (1 - t) / 2, h * (1 - t) / 2, w * t, h * t))
            p.drawPixmap(0, 0, b)
        else:
            dx, dy = next(
                v
                for name, v in [("left", (-w, 0)), ("right", (w, 0)), ("up", (0, -h)), ("down", (0, h))]
                if k.endswith(name)
            )
            x, y = round(t * dx), round(t * dy)
            if k.startswith("wipe"):
                p.setClipRect(x - dx, y - dy, w, h)
                p.drawPixmap(0, 0, b)
            elif k.startswith("slideaway"):
                p.drawPixmap(0, 0, b)
                p.drawPixmap(x, y, a)
            else:
                if k.startswith("push"):
                    p.drawPixmap(x, y, a)
                p.drawPixmap(x - dx, y - dy, b)
        p.end()


class Casting:
    def library(self, replace=None):
        dlg = QDialog(self)
        dlg.setWindowTitle("内置人物")
        grid = QGridLayout()

        def pick(ref):
            if replace is not None:
                replace["pic"] = ref
                if self.row()["who"] == replace["id"]:
                    self.row()["pose"] = ""
                self.update_cast(replace)
            else:
                a = s.person(*play.PEOPLE[ref])
                a.update(pic=ref, height=98, y=101)
                self.insert_actor(a)
            dlg.accept()

        for i, (key, (name, _)) in enumerate(play.PEOPLE.items()):
            b = QToolButton()
            b.setToolButtonStyle(Qt.ToolButtonIconOnly)
            b.setIcon(character_icon(self.file.parent, key))
            b.setIconSize(QSize(150, 210))
            b.setFixedSize(182, 226)
            b.setText(name)
            b.setStyleSheet(
                "QToolButton{background:#202737;border-radius:10px;border:1px solid #353f58;} QToolButton:hover{background:#244339;border-color:#72d6ba}"
            )
            b.clicked.connect(lambda _, ref=key: pick(ref))
            caption = label(name)
            caption.setAlignment(Qt.AlignCenter)
            grid.addLayout(stack(b, caption, gap=3), i // 3, i % 3)
        dlg.setLayout(
            stack(
                label("替换立绘  /  " + replace["name"] if replace is not None else "添加角色", "h2"),
                grid,
                pad=15,
            )
        )
        dlg.exec()

    def insert_actor(self, a):
        names = {p["name"] for p in self.d["cast"]}
        base = a["name"]
        i = 2
        while a["name"] in names:
            a["name"] = base[: 12 - len(str(i))] + str(i)
            i += 1
        self.d["cast"].append(a)
        if not self.row()["who"] and not self.row()["text"].strip():
            self.row()["who"] = a["id"]
        self.update_cast(a)

    def load_folder(self, a):
        root = QFileDialog.getExistingDirectory(
            self, "立绘文件夹", self.settings.value("import_dir", str(self.home))
        )
        if not root:
            return
        files = sorted(
            [p for p in Path(root).iterdir() if p.is_file() and p.suffix.lower() in s.MEDIA["pic"]],
            key=lambda p: p.stem.lower() not in {"默认", "default", "base", "normal", "普通", "正常"},
        )
        if not files:
            return self.error("此文件夹没有可用立绘。")
        if len(files) > 256:
            return self.error("最多导入 256 张，请分文件夹整理。")
        self.add_images(a, [str(p) for p in files])

    def update_cast(self, a):
        self.changed(True)
        self.refresh_line()
        for i in range(self.lines.count()):
            self.lines.item(i).setText(self.caption(i))
        self.ai = self.d["cast"].index(a)
        self.panel("cast")
        self.view("say")

    def pack(self, a=None, replace=None):
        try:
            home = self.settings.value("import_dir", str(self.home))
            if a:
                path, _ = QFileDialog.getSaveFileName(
                    self, "导出角色包", str(Path(home) / "OC.rpyoc"), "角色包 (*.rpyoc)"
                )
                if path:
                    oc.save(a, self.file.parent, path)
                    self.message.setText("角色包已导出  /  " + path)
            else:
                path, _ = QFileDialog.getOpenFileName(self, "导入角色包", home, "角色包 (*.rpyoc)")
                if path:
                    incoming = oc.load(self.file.parent, path)
                    if replace is None:
                        self.insert_actor(incoming)
                    elif oc.recast(self.d, replace, incoming, self.confirm):
                        self.update_cast(replace)
        except Exception as exc:
            self.error("角色包处理失败\n" + str(exc))

    def add_images(self, a, files=None):
        if files is None:
            files, _ = QFileDialog.getOpenFileNames(
                self,
                "导入表情",
                self.settings.value("import_dir", str(self.home)),
                "立绘 (*.png *.webp *.jpg *.jpeg)",
            )
        if not files:
            return
        if len(files) + len(a["poses"]) > 256:
            return self.error("每人最多 256 张表情。")
        pairs = []
        seen = {ref for _, ref in a["poses"]}
        names = {n for n, _ in a["poses"]}
        for file in files:
            ref = self.choose("pic", file)
            if not ref or ref in seen:
                continue
            name = Path(file).stem[:16]
            if name in names:
                for i in range(2, 10000):
                    name = Path(file).stem[:11] + str(i)
                    if name not in names:
                        break
            seen.add(ref)
            names.add(name)
            pairs.append([name, ref])
        if not pairs:
            return
        a["poses"].extend(pairs)
        if not a["pic"]:
            a["pic"] = pairs[0][1]
        self.update_cast(a)

    def pose_row(self, a, item, delete):
        def use():
            if self.row()["who"] != a["id"]:
                self.speak(a["id"])
            self.set_pose(item[1])
            self.refresh_line()

        def swap():
            ref = self.choose("pic")
            if not ref or ref == item[1]:
                return
            if any(ref == p[1] for p in a["poses"]):
                return self.error("这张表情已经存在。")
            for c in self.d["chapters"]:
                for row in c["lines"]:
                    if row["who"] == a["id"] and row["pose"] == item[1]:
                        row["pose"] = ref
                    if isinstance(row.get("stage"), dict):
                        for loc in row["stage"]["actors"]:
                            if loc["id"] == a["id"] and loc["pose"] == item[1]:
                                loc["pose"] = ref
            item[1] = ref
            self.update_cast(a)

        def rename(txt):
            if txt.strip():
                item[0] = txt.strip()
                self.changed()
            if self.row()["who"] == a["id"]:
                self.pose.setItemText(a["poses"].index(item) + 1, item[0])

        face = btn("", use, "mini", "用于本句")
        face.setIcon(character_icon(self.file.parent, item[1]))
        face.setIconSize(QSize(34, 50))
        self.put(
            box(
                face,
                field(item[0], rename, "表情名", 16),
                btn("换图", swap, "mini"),
                btn("×", lambda: delete(item), "mini"),
            )
        )

    def cue(self, row=None):
        ch = self.sc()
        target = ch if row is None else row
        opts = list(motion.TRANS.items())
        if row is not None:
            opts = [("", "跟随章节")] + opts

        def update(k):
            if k:
                target.update(trans=k, seconds=motion.duration(k))
            else:
                target.pop("trans", None)
                target.pop("seconds", None)
            self.changed(True)
            self.panel(self.tab)

        def preview():
            k, t = motion.resolve(ch, row)
            src = None
            dest = ch["bg"] or self.d.get("background") or self.d["theme"]
            if row is not None:
                src = play.bg(self.d, ch, self.li - 1)
                dest = play.bg(self.d, ch, self.li)
            elif self.ci:
                prev = self.d["chapters"][self.ci - 1]
                src = play.bg(self.d, prev, len(prev["lines"]) - 1)
            path = lambda ref: s.media(self.file.parent, ref) if ref else None
            dlg = QDialog(self)
            dlg.setWindowTitle(motion.TRANS[k])
            vis = TransitionPreview(path(src), path(dest), k, t)
            dlg.setLayout(
                stack(
                    vis,
                    box(label(f"{t:.2f} 秒", "tag"), None, btn("重播", vis.replay), btn("关闭", dlg.accept)),
                    pad=12,
                )
            )
            dlg.exec()

        k, t = motion.resolve(ch, row)
        self.put(rowtag("转场", combo(opts, target.get("trans", ""), update)))
        if k != "none":
            spin = seconds(t, lambda v: self.prop(target, "seconds", v), 0.05)
            spin.setEnabled(bool(target.get("trans")))
            self.put(box(label("时长", "quiet"), spin, btn("▶ 预演", preview, "mini")))
