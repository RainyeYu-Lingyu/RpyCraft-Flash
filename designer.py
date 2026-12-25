"""Drag-and-drop screen editing. Changes stay in a draft until Apply."""

from copy import deepcopy

from PySide6.QtCore import QRectF, QSignalBlocker, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QColorDialog,
    QDialog,
    QGridLayout,
    QScrollArea,
    QSpinBox,
)

import placement as P
import studio as s
from canvas import Stage
from widgets import box, btn, check, combo, field, label, refill, stack, wrap


class Surface(Stage):
    def __init__(self, editor):
        super().__init__(editor)
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.hot = ""
        self.setToolTip("拖动定位 · 双击换图 · 右键选择贴图")

    def point(self, e):
        rect = self.rect_stage()
        return (e.position() - rect.topLeft()) * (1280 / rect.width())

    def paintEvent(self, e):
        super().paintEvent(e)
        if not self.host.key or self.host.clean.isChecked():
            return
        p = QPainter(self)
        r = self.rect_stage()
        p.translate(r.topLeft())
        p.scale(r.width() / 1280, r.width() / 1280)
        p.setPen(QPen(QColor("#71ffdb"), 2, Qt.DashLine))
        rect = QRectF(*self.host.bounds())
        p.fillRect(rect, QColor(93, 255, 213, 26))
        p.drawRect(rect)
        if self.host.resizable():
            p.fillRect(QRectF(rect.right() - 8, rect.bottom() - 8, 16, 16), QColor("#78f3ce"))
        p.end()

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton or self.host.clean.isChecked():
            return
        pt = self.point(e)
        cur = QRectF(*self.host.bounds())
        resize = self.host.resizable() and (cur.bottomRight() - pt).manhattanLength() < 25
        if not resize:
            k = self.component(e.position())
            if k not in self.host.items():
                return
            self.host.select(k)
        self.setFocus()
        self.drag = (pt, self.host.bounds(), resize)
        self.setCursor(Qt.SizeFDiagCursor if resize else Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if not self.drag:
            return
        origin, (x, y, w, h), resize = self.drag
        d = self.point(e) - origin
        dx, dy = round(d.x()), round(d.y())
        if resize:
            self.host.position(x, y, w + dx, h + dy)
        else:
            self.host.position(x + dx, y + dy, w, h)

    def mouseReleaseEvent(self, e):
        if self.drag:
            self.host.record()
        self.drag = None
        self.unsetCursor()

    def wheelEvent(self, e):
        e.ignore()

    def keyPressEvent(self, e):
        directions = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, -1), Qt.Key_Down: (0, 1)}
        if e.key() not in directions:
            return super().keyPressEvent(e)
        x, y, w, h = self.host.bounds()
        dx, dy = directions[e.key()]
        n = 10 if e.modifiers() & Qt.ShiftModifier else 1
        self.host.position(x + dx * n, y + dy * n, w, h)
        self.host.record()


from skin_tools import SkinTools, supported


class LayoutEditor(SkinTools, QDialog):
    def __init__(self, host):
        super().__init__(host)
        self.editor = host
        self.d = deepcopy(host.d)
        self.d.setdefault("ui", {})
        if not s.art.garden.active(self.d["style"]):
            s.restyle(self.d, "leaf")
        self.sdk, self.file = host.sdk, host.file
        self.ci, self.li = host.ci, host.li
        if not self.sc()["choices"]:
            self.sc()["choices"] = [["第一个选项", ""], ["第二个选项", ""]]
        if not self.row()["text"].strip():
            self.row()["text"] = "下一段故事，会从哪里开始呢？"
        if not self.row()["who"] and self.d["cast"]:
            self.row()["who"] = self.d["cast"][0]["id"]
        self.setWindowTitle("布局与贴图")
        rect = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1320, rect.width() - 40), min(780, rect.height() - 50))
        self.key = ""
        self.stage = Surface(self)
        self.clean = check("隐藏选框", False, lambda _: self.stage.update())
        self.hot = check("预览悬停", False, lambda _: self.refresh())
        self.pages = {}
        for v, name in P.VIEWS.items():
            b = btn(name, lambda v=v: self.view(v), "seg")
            b.setCheckable(True)
            self.pages[v] = b
        self.pick = combo([], None, self.select)
        self.form = QScrollArea()
        self.form.setWidgetResizable(True)
        self.form.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.form.setFixedWidth(282)
        self.strip = self.file_strip()
        self.history = []
        self.i = -1
        self.undo = btn("撤销", lambda: self.step(-1), "mini")
        self.redo = btn("重做", lambda: self.step(1), "mini")
        QShortcut("Ctrl+Z", self, activated=self.undo.click)
        QShortcut("Ctrl+Y", self, activated=self.redo.click)
        self.setLayout(
            stack(
                box(*self.pages.values(), None, self.clean, self.undo, self.redo),
                self.strip,
                box(self.stage, stack(self.pick, self.form)),
                box(
                    label("1280 × 720    /    方向键 1 px     Shift 10 px", "quiet"),
                    None,
                    btn("本页复位", self.reset_view, "ghost"),
                    btn("取消", self.reject),
                    btn("应用布局", self.accept, "main"),
                ),
                pad=15,
            )
        )
        self.stage.loading = getattr(host.stage, "loading", False)
        self.switch.setCurrentIndex(int(self.stage.loading))
        self.view(host.stage.view)
        self.record()

    def sc(self):
        return self.d["chapters"][self.ci]

    def row(self):
        return self.sc()["lines"][self.li]

    def items(self):
        a = s.getcast(self.d, self.row())
        role = self.d["cast"].index(a) % 2 if a else 0
        return P.elements(s.art, s.opts(self.d), self.stage.view, role, len(self.sc()["choices"]))

    def bounds(self):
        return self.items()[self.key][1]

    def resizable(self):
        return self.key != "quick"

    def page(self):
        return self.d["ui"].setdefault(self.stage.view, {})

    def record(self):
        value = (self.d["ui"], self.d["style"])
        if self.i < 0 or value != self.history[self.i]:
            self.history = self.history[: self.i + 1] + [deepcopy(value)]
            self.history = self.history[-80:]
            self.i = len(self.history) - 1
        self.undo.setEnabled(self.i > 0)
        self.redo.setEnabled(self.i < len(self.history) - 1)

    def step(self, direction):
        self.i += direction
        self.d["ui"], self.d["style"] = deepcopy(self.history[self.i])
        self.sync_strip()
        self.record()
        self.select(self.key if self.key in self.items() else next(iter(self.items())))

    def view(self, v):
        self.stage.view = v
        self.strip.setVisible(v == "slots")
        for k, b in self.pages.items():
            b.setChecked(k == v)
        self.select(next(iter(self.items())))

    def refresh(self):
        self.stage.hot = self.key if self.hot.isChecked() else ""
        self.stage.update()

    def reset_view(self):
        self.page().clear()
        self.record()
        self.select(self.key)

    def position(self, x, y, w, h):
        minw, minh = P.minimum(self.key)
        if self.key == "choice":
            h = min(h, (720 - 4 * self.d["style"]["choice_gap"]) // 5)
        w = max(minw, min(1280, w))
        h = max(minh, min(720, h))
        x = max(0, min(1280 - w, x))
        y = max(0, min(720 - h, y))
        if self.key == "choice":
            offset = round((len(self.sc()["choices"]) - 1) * (h + self.d["style"]["choice_gap"]) / 2)
            y = min(720 - h - 2 * offset, y) + offset
        self.page().setdefault(self.key, {})["rect"] = [x, y, w, h]
        self.sync()
        self.refresh()

    def sync(self):
        for w, n in zip(self.boxes, self.bounds()):
            with QSignalBlocker(w):
                w.setValue(n)

    def select(self, key):
        self.key = key
        items = self.items()
        if self.stage.view == "slots" and key.startswith("element") and items[key][2] == "button":
            self.stage.marked = key
        refill(self.pick, [(k, a[0]) for k, a in items.items()], key)
        old = self.form.takeWidget()
        if old:
            self.hot.setParent(self)
            old.deleteLater()
        self.hot.setChecked(False)
        v = self.stage.view
        name, rect, typ = items[key]
        options = self.page().get(key, {})

        def put(k, value, component=key, redraw=True):
            a = self.page().setdefault(component, {})
            if value or isinstance(value, bool):
                a[k] = value
            else:
                a.pop(k, None)
            self.record()
            if redraw:
                self.select(key)
            else:
                self.refresh()

        def reset():
            self.page().pop(key, None)
            self.record()
            self.select(key)

        image_button = self.image_button

        grid = QGridLayout()
        self.boxes = []
        for i, title in enumerate(("X", "Y", "宽", "高")):
            spin = QSpinBox()
            spin.setRange(0, 1280 if i % 2 == 0 else 720)
            spin.setKeyboardTracking(False)
            spin.setEnabled(i < 2 or self.resizable())
            spin.valueChanged.connect(lambda _: self.apply_numbers())
            self.boxes.append(spin)
            grid.addLayout(box(label(title, "quiet"), spin), i // 2, i % 2)
        self.sync()

        def center(index):
            x, y, w, h = self.bounds()
            if key == "choice":
                h = (
                    len(self.sc()["choices"]) * (h + self.d["style"]["choice_gap"])
                    - self.d["style"]["choice_gap"]
                )
            self.position(
                (1280 - w) // 2 if index == 0 else x, (720 - h) // 2 if index == 1 else y, w, self.bounds()[3]
            )
            self.record()

        parts = [
            box(label("位置与尺寸", "tag"), None, btn("复位", reset, "mini")),
            grid,
            box(btn("水平居中", lambda: center(0), "mini"), btn("垂直居中", lambda: center(1), "mini")),
        ]
        button = typ == "button"
        if button and v not in ("choice",) and not key.startswith("element") and not key.startswith("quick"):
            inp = field(
                options.get("label", ""), lambda txt: put("label", txt.strip(), redraw=False), name, 18
            )
            from PySide6.QtGui import QRegularExpressionValidator

            inp.setValidator(QRegularExpressionValidator(r"[^\[\]{}\\\n\r]*"))
            parts.append(inp)
        if typ not in ("bar", "image", "group", "who") and not (
            key == "title" and v == "main" and options.get("idle")
        ):

            def pick_color():
                color = QColorDialog.getColor(QColor(options.get("color", "#ffffff")), self)
                if color.isValid():
                    put("color", color.name())

            parts.append(btn("文字色  " + options.get("color", "默认"), pick_color))
        choices = supported(key, typ, v)
        if choices:
            parts.append(label("贴图", "tag"))
            parts.extend(image_button(key, attr, name) for attr, name in choices)
        if button or typ == "grid":
            self.hot.show()
            parts.append(self.hot)
            if button and key != "choice" and options.get("idle"):
                parts.append(
                    check(
                        "纯图片按钮", options.get("artonly", False), lambda b: put("artonly", b, redraw=False)
                    )
                )
        else:
            self.hot.hide()
        if typ == "grid":
            self.grid_options(options, put, parts)
        if v == "slots" and key != "grid":
            parts.append(btn("编辑存档卡", lambda: self.select("grid")))
        if v == "slots" and key.startswith("element"):

            def apply_all():
                for k in self.items():
                    if k.startswith("element"):
                        page_spec = self.page().setdefault(k, {})
                        for attr in ("idle", "hover", "selected", "artonly", "color"):
                            if attr in options:
                                page_spec[attr] = options[attr]
                            else:
                                page_spec.pop(attr, None)
                self.record()
                self.refresh()

            parts.append(btn("应用到所有页码", apply_all, "mini"))
        if v != "choice":
            parts.extend([12, label("页面", "tag")])
            if v != "say":
                parts.append(image_button("surface", "idle", "共用背景" if v == "slots" else "页面背景"))
                if v == "slots":
                    parts.append(image_button("surface", "load", "读档背景"))
            parts.append(
                check(
                    "隐藏预设装饰",
                    self.page().get("surface", {}).get("plain", False),
                    lambda b: put("plain", b, "surface"),
                )
            )
        scroll = self.form.verticalScrollBar().value() if getattr(self, "last_form", None) == (v, key) else 0
        self.last_form = (v, key)
        self.form.setWidget(wrap(stack(*parts, None, gap=9, pad=8), "panel"))
        self.form.verticalScrollBar().setValue(scroll)
        self.refresh()

    def apply_numbers(self):
        self.position(*(w.value() for w in self.boxes))
        self.record()


def design(host, key=None, path=None, context=False):
    if not host.commit():
        return
    if not s.art.garden.active(host.d["style"]):
        if not host.confirm("经典版使用固定排版。切换到青露后调整布局？"):
            return

    dlg = LayoutEditor(host)
    if key in dlg.items():
        dlg.select(key)
    if path or context or key == "grid_empty":
        from PySide6.QtCore import QTimer

        QTimer.singleShot(0, lambda: dlg.texture_at(key, path=path, menu=context))
    if dlg.exec():
        ui = {
            v: {k: item for k, item in config.items() if item}
            for v, config in dlg.d["ui"].items()
            if any(config.values())
        }
        try:
            P.validate(ui)
        except ValueError as exc:
            return host.error(exc)
        host.d["style"] = deepcopy(dlg.d["style"])
        if not s.art.garden.active(host.d["style"]):
            return
        host.d["ui"] = ui
        host.modified()
        host.stage.loading = dlg.stage.loading
        host.view(dlg.stage.view)
