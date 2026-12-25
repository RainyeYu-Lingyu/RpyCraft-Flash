"""Scene cuts are attached to a line or inserted as independent beats."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QDialog, QDoubleSpinBox, QGridLayout, QLabel, QSizePolicy

import motion
import storyplay as play
import studio as s
from widgets import box, btn, combo, field, label, rowtag, stack

SCOPES = [("here", "从本句起"), ("once", "仅本句"), ("before", "前插空镜"), ("chapter", "章节底图")]


def apply_cut(d, ci, li, ref, scope, transition=None, seconds=None, wait=1.0):
    ch = d["chapters"][ci]
    row = ch["lines"][li]
    if scope == "chapter":
        ch["bg"] = ref
        cue = ch
    elif scope == "before":
        cue = s.line()
        cue.update(backdrop=ref, scene_cue=True, hold=wait, empty_shot=True)
        ch["lines"].insert(li, cue)
    else:
        cue = row
        if scope == "once":
            row["cutaway"] = ref
        else:
            row.pop("cutaway", None)
            if ref:
                row["backdrop"] = ref
            else:
                row.pop("backdrop", None)
        if row.get("cutaway") or row.get("backdrop"):
            row["scene_cue"] = True
        else:
            row.pop("hold", None)
            for k in ("scene_cue", "empty_shot", "seconds", "trans"):
                row.pop(k, None)
        if not row["text"].strip() and ref:
            row["hold"] = wait
    if transition:
        cue.update(trans=transition, seconds=seconds if seconds is not None else motion.duration(transition))
    elif transition == "" and scope != "chapter":
        cue.pop("trans", None)
        cue.pop("seconds", None)


def scene_grid(host, choice, selected, cols=3, refs=None):
    grid = QGridLayout()
    grid.setSpacing(5)
    for i, key in enumerate(refs or s.KEYS):
        caption = s.art.THEMES[key][0] if key in s.KEYS else "工程图片"

        def pick(k=key):
            for j in range(grid.count()):
                tile = grid.itemAt(j).widget()
                tile.setChecked(tile.property("scene") == k)
            choice(k)

        b = btn("", pick, "mini", caption)
        b.setProperty("scene", key)
        b.setCheckable(True)
        b.setChecked(key == selected)
        b.setAccessibleName(caption)
        b.setIcon(QIcon(str(s.media(host.file.parent, key))))
        large = cols == 4
        b.setIconSize(QSize(171, 97) if large else QSize(96, 54))
        b.setMinimumWidth(50)
        b.setFixedHeight(99 if large else 55)
        b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        b.setStyleSheet(
            "QPushButton{padding:0;border:2px solid #252c39;} QPushButton:checked{border-color:#87ebce;} QPushButton:hover{border-color:white}"
        )
        grid.addWidget(b, i // cols, i % cols)
    return grid


class Scenes:
    def change_scene(self, ref, scope="here", transition=None, seconds=None, wait=None):
        if not self.commit():
            return
        if wait is None:
            wait = play.hold(self.row())
        apply_cut(self.d, self.ci, self.li, ref, scope, transition, seconds, wait)
        self.scene_scope = "chapter" if scope == "chapter" else None
        self.view("say")
        self.tab = "scene"
        self.modified()

    def scene_dialog(self, path=None, scope=None):
        ch = self.sc()
        row = self.row()
        chosen = self.choose("pic", path) if path else play.bg(self.d, ch, self.li)
        if not chosen:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("换景")
        dlg.resize(746, 540)
        preview = QLabel()
        preview.setAlignment(Qt.AlignCenter)
        preview.setFixedSize(282, 158)
        preview.setStyleSheet("background:#10141b;border-radius:8px")
        wait = QDoubleSpinBox()
        wait.setRange(0.05, 30)
        wait.setSingleStep(0.25)
        wait.setValue(play.hold(row))
        wait.setSuffix(" 秒")
        duration = QDoubleSpinBox()
        duration.setRange(0, 8)
        duration.setSingleStep(0.1)
        duration.setSuffix(" 秒")

        def choose(key):
            nonlocal chosen
            if key:
                chosen = key
                preview.setPixmap(
                    QPixmap(str(s.media(self.file.parent, key))).scaled(
                        preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
                    )
                )

        def sync(k):
            duration.setValue(motion.duration(k) if k else motion.resolve(ch)[1])
            duration.setEnabled(k not in ("none", ""))

        def mode_change(v):
            target = ch if v == "chapter" else {} if v == "before" else row
            transition.setCurrentIndex(transition.findData(target.get("trans", "")))
            sync(transition.currentData())
            duration.setValue(target.get("seconds", duration.value()))
            wait.setEnabled(v == "before" or (v != "chapter" and not row["text"].strip()))

        transition = combo([("", "跟随章节"), *motion.TRANS.items()], "", sync)
        mode = combo(SCOPES, scope or ("once" if row.get("cutaway") else "here"), mode_change)
        choose(chosen)
        mode_change(mode.currentData())
        recent = list(
            dict.fromkeys(
                [
                    l[k]
                    for c in self.d["chapters"]
                    for l in [c, *c["lines"]]
                    for k in ("bg", "backdrop", "cutaway")
                    if l.get(k, "").startswith("media/")
                ]
            )
        )[-4:]
        dlg.setLayout(
            stack(
                box(
                    label(f"换景   /   第 {self.li + 1} 句", "h2"),
                    None,
                    btn("本地图片…", lambda: choose(self.choose("pic", parent=dlg))),
                ),
                box(
                    preview,
                    stack(
                        rowtag("范围", mode),
                        rowtag("转场", transition),
                        rowtag("时长", duration),
                        rowtag("停留", wait),
                    ),
                ),
                scene_grid(self, choose, chosen, 4, [*s.KEYS, *recent]),
                box(
                    btn("沿用上一句", lambda: dlg.done(2), "ghost", "移除本句换景"),
                    btn("回到章节底图", lambda: dlg.done(3), "ghost"),
                    None,
                    btn("取消", dlg.reject),
                    btn("应用换景", dlg.accept, "main"),
                ),
                gap=12,
                pad=18,
            )
        )
        result = dlg.exec()
        if result == 2:
            self.change_scene("")
        if result == 3:
            self.change_scene("chapter")
        if result == 1:
            self.change_scene(
                chosen, mode.currentData(), transition.currentData(), duration.value(), wait.value()
            )

    def panel_scene(self):
        ch = self.sc()
        row = self.row()

        def rename(v):
            ch["name"] = v
            self.chapters.setItemText(self.ci, self.chapter_names()[self.ci][1])
            self.changed()

        self.put(rowtag("章节", field(ch["name"], rename, "章节名称", 30)))
        active = play.bg(self.d, ch, self.li)
        scope = "once" if row.get("cutaway") else "here"
        self.put(
            box(
                label("第 %d 句" % (self.li + 1), "tag"),
                None,
                btn("前插空镜", lambda: self.scene_dialog(scope="before"), "mini"),
            )
        )

        def set_scope(k):
            self.scene_scope = k
            self.panel("scene")

        scope = getattr(self, "scene_scope", None) or scope

        def select(k):
            self.scene_scope = None
            self.change_scene(k, scope)

        self.put(
            box(
                combo([SCOPES[i] for i in (0, 1, 3)], scope, set_scope),
                btn("本地图片…", lambda: select(v) if (v := self.choose("pic")) else None),
            ),
            scene_grid(
                self,
                select,
                (ch["bg"] or self.d.get("background") or self.d["theme"]) if scope == "chapter" else active,
            ),
        )
        if scope == "chapter":
            self.put(btn("恢复工程底图", lambda: select(""), "mini"))
            if active != (ch["bg"] or self.d.get("background") or self.d["theme"]):
                self.put(label("本句已有独立换景", "quiet"))
            self.cue()
        else:
            self.put(
                box(
                    btn("沿用上一句", lambda: self.change_scene(""), "mini"),
                    btn("回到章节底图", lambda: self.change_scene("chapter"), "mini"),
                )
            )
            ref = row.get("cutaway") or row.get("backdrop")
            if ref:
                self.put(label("仅本句" if row.get("cutaway") else "从本句起", "tag"))
                self.cue(row)
                if not row["text"].strip():
                    wait = QDoubleSpinBox()
                    wait.setRange(0.05, 30)
                    wait.setValue(play.hold(row))
                    wait.setSuffix(" 秒")
                    wait.valueChanged.connect(lambda v: self.prop(row, "hold", v, "say"))
                    self.put(rowtag("停留", wait))
            else:
                self.cue()
        self.put(self.asset(ch, "music", "sound", "章节音乐"), btn("多人演出", lambda: self.panel("stage")))
