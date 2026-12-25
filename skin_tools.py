"""Shared controls for file slots and texture selection."""

from PySide6.QtCore import QSignalBlocker, QSize, Qt
from PySide6.QtGui import QIcon, QImageReader, QPixmap, QRegularExpressionValidator
from PySide6.QtWidgets import QFileDialog, QMenu, QSizePolicy, QSpinBox

import layouts
import placement as P
import studio as s
from widgets import box, btn, check, combo, field, label, rowtag, wrap


def caption_field(value, placeholder, fn):
    inp = field(value, fn, placeholder, 18)
    inp.setValidator(QRegularExpressionValidator(r"[^\[\]{}\\\n\r]*"))
    return inp


def supported(k, typ, v):
    if k == "surface":
        return [("idle", "页面背景")] + ([("load", "读档背景")] if v == "slots" else [])
    if typ == "bar":
        return [("idle", "滑轨底图"), ("filled", "滑轨填充"), ("thumb", "滑块按钮")]
    if typ == "grid":
        return [("idle", "存档底图"), ("empty", "空槽图"), ("hover", "悬停图")]
    if typ == "button":
        options = [("idle", "按钮图"), ("hover", "悬停图")]
        if v in ("slots", "prefs", "say"):
            options.append(("selected", "选中图"))
        return options
    if typ in ("image", "group"):
        return [("idle", "底图")]
    if v == "main" and k == "title":
        return [("idle", "标题 Logo")]
    return []


class SkinTools:
    def file_strip(self):
        o = self.d["style"]
        self.layout_pick = combo(layouts.STYLES["slots"], layouts.style(o, "slots"), self.change_grid)
        self.layout_pick.setMinimumWidth(135)
        self.switch = combo([("save", "存档"), ("load", "读档")], "save", self.set_mode)
        self.switch.setMinimumWidth(88)
        self.fields = {}
        parts = [self.switch, self.layout_pick]
        for k, caption in (("cols", "列"), ("rows", "行"), ("pages", "页数"), ("slot_gap", "间距")):
            spin = QSpinBox()
            spin.setRange(*s.art.RANGES[k])
            spin.setValue(o[k])
            spin.setKeyboardTracking(False)
            spin.setFixedWidth(66)
            spin.valueChanged.connect(lambda x, key=k: self.grid_setting(key, x))
            self.fields[k] = spin
            parts.extend([label(caption, "quiet"), spin])
        parts.extend(
            [
                None,
                btn(
                    "更换背景…",
                    lambda: self.choose_image(
                        "surface", "load" if getattr(self.stage, "loading", False) else "idle"
                    ),
                    "mini",
                ),
                btn("存档卡", lambda: self.select("grid"), "mini"),
            ]
        )
        return wrap(box(*parts, gap=6, pad=6), "panel")

    def sync_strip(self):
        o = self.d["style"]
        for k, w in self.fields.items():
            with QSignalBlocker(w):
                w.setValue(o[k])
        with QSignalBlocker(self.layout_pick):
            self.layout_pick.setCurrentIndex(self.layout_pick.findData(layouts.style(o, "slots")))

    def set_mode(self, k):
        self.stage.loading = k == "load"
        self.select("grid")

    def change_grid(self, k):
        layouts.apply(self.d["style"], "slots", k)
        for name, opts in self.page().items():
            if name == "grid" or name.startswith("element"):
                opts.pop("rect", None)
        self.sync_strip()
        self.record()
        self.select("grid")

    def grid_setting(self, k, x):
        self.d["style"][k] = x
        self.record()
        self.select("grid")

    def grid_options(self, options, put, parts):
        def flag(k, t, default=True):
            return check(t, options.get(k, default), lambda b: put(k, b, redraw=False))

        side = layouts.style(self.d["style"], "slots") in ("star", "sun")
        show_note = flag("showNote", "章节 / 备注", side)

        def prompt(enabled):
            if enabled and not show_note.isChecked():
                with QSignalBlocker(show_note):
                    show_note.setChecked(True)
                self.page().setdefault("grid", {})["showNote"] = True
            put("prompt", enabled, redraw=False)

        parts.extend(
            [
                label("存档内容", "tag"),
                box(flag("showIndex", "编号"), flag("showShot", "截图"), flag("showLatest", "最新")),
                box(show_note, flag("showEmpty", "空槽文字")),
                check("保存前填写备注", options.get("prompt", False), prompt),
                rowtag(
                    "日期",
                    combo(P.DATES, options.get("date", "short"), lambda v: put("date", v, redraw=False)),
                ),
            ]
        )
        for k, t, placeholder in [
            ("emptyLabel", "空槽", "空白存档"),
            ("latestLabel", "标识", "最新"),
            ("saveTitle", "存档", "存档  /  SAVE"),
            ("loadTitle", "读档", "读档  /  LOAD"),
        ]:
            parts.append(
                rowtag(
                    t,
                    caption_field(
                        options.get(k, ""), placeholder, lambda v, key=k: put(key, v, redraw=False)
                    ),
                )
            )

    def choose_image(self, component, attr):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "替换贴图",
            self.editor.settings.value("import_dir", str(self.editor.home)),
            "图片 (*.png *.webp *.jpg *.jpeg)",
        )
        if path:
            self.assign_texture(component, attr, path)

    def assign_texture(self, component, attr, path):
        ref = self.editor.choose("pic", path)
        if not ref:
            return
        a = self.page().setdefault(component, {})
        a[attr] = ref
        if component == "surface":
            a.setdefault("plain", True)
            if self.stage.view == "slots":
                self.stage.loading = attr == "load"
                self.switch.setCurrentIndex(int(self.stage.loading))
        if attr == "empty" and "showEmpty" not in a:
            a["showEmpty"] = False
        if attr == "selected" and self.stage.view == "slots":
            self.stage.marked = component
        self.record()
        self.select(component if component in self.items() else self.key)
        if attr == "hover":
            self.hot.setChecked(True)

    def image_button(self, component, attr, name):
        used = self.page().get(component, {}).get(attr)
        pick = btn(name + "…", lambda: self.choose_image(component, attr), "mini")
        pick.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        pick.setFixedHeight(42)
        pick.setToolTip("点击选择图片，或拖入图片")
        if used:
            reader = QImageReader(str(s.media(self.file.parent, used)))
            reader.setScaledSize(reader.size().scaled(58, 34, Qt.KeepAspectRatio))
            pick.setIcon(QIcon(QPixmap.fromImage(reader.read())))
            pick.setIconSize(QSize(58, 34))

        def clear():
            spec = self.page()[component]
            spec.pop(attr, None)
            if component == "surface" and not spec.get("idle") and not spec.get("load"):
                spec.pop("plain", None)
            if attr == "empty":
                spec.pop("showEmpty", None)
            self.record()
            self.select(self.key)

        def drop(e):
            if e.mimeData().hasUrls():
                self.assign_texture(component, attr, e.mimeData().urls()[0].toLocalFile())
                e.acceptProposedAction()

        pick.setAcceptDrops(True)
        pick.dragEnterEvent = lambda e: e.acceptProposedAction() if e.mimeData().hasUrls() else e.ignore()
        pick.dropEvent = drop
        return box(pick, btn("×", clear, "mini") if used else 0)

    def texture_at(self, key, path=None, menu=False):
        v = self.stage.view
        empty = key == "grid_empty"
        if empty:
            key = "grid"
        if key in self.items() and key != self.key:
            self.select(key)
        typ = self.items()[key][2] if key in self.items() else ""
        targets = [(key, attr, name) for attr, name in supported(key, typ, v)]
        if key == "surface" and v == "slots" and getattr(self.stage, "loading", False):
            targets.reverse()
        if empty:
            targets.sort(key=lambda t: t[1] != "empty")
        if not menu and self.stage.hot == key:
            targets.sort(key=lambda t: t[1] != "hover")
        base = "panel" if v == "say" else "surface"
        if key != base and v != "choice":
            targets.append(
                (
                    base,
                    "load" if v == "slots" and getattr(self.stage, "loading", False) else "idle",
                    "对白底图" if v == "say" else "页面背景",
                )
            )
        if not targets:
            return
        if menu:
            m = QMenu(self)
            actions = [m.addAction(name) for _, _, name in targets]
            from PySide6.QtGui import QCursor

            which = m.exec(QCursor.pos())
            if which not in actions:
                return
            target, attr, _ = targets[actions.index(which)]
        else:
            target, attr, _ = targets[0]
        if path:
            self.assign_texture(target, attr, path)
        else:
            self.choose_image(target, attr)

    def edit_at(self, key, point, context=False):
        self.texture_at(key, menu=context)

    def drop(self, path, key):
        self.texture_at(key, path=path)
