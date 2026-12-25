from pathlib import Path

from PySide6.QtCore import QStandardPaths, Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLayout,
    QLineEdit,
    QMenu,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

import layouts
import studio as s
from canvas import Book, Stage
from version import PRODUCT, VERSION

CSS = """
QWidget {font-family:"Microsoft YaHei UI"; font-size:14px; color:#e8e9ef;}
QWidget#base,QDialog,QMainWindow,QMenu,QComboBox QAbstractItemView {background:#11151f;}
QWidget#panel,QFrame#panel {background:#1b202d;border-radius:12px;}
QWidget#inset {background:#10141e;border-radius:12px;}
QLabel {background:transparent;border:none;}
QLabel#quiet{color:#9daac1;font-size:12px;}
QLabel#h1 {font-size:27px;font-weight:700;color:#fcfeff;}
QLabel#h2 {font-size:16px;font-weight:600;}
QLabel#tag {color:#88e5d1;font-size:12px;font-weight:bold;}
QPushButton,QToolButton {background:#292f40;border:1px solid transparent;color:#dfe5f0;padding:6px 11px;min-height:20px;border-radius:7px;}
QPushButton:hover,QToolButton:hover{background:#39435a;color:#ffffff;}
QPushButton:focus,QToolButton:focus {border-color:#68cdbf;}
QPushButton:pressed {background:#182d38;}
QPushButton#main {background:#83e4cc;color:#102b2a;font-weight:bold;padding:7px 17px;}
QPushButton#main:hover {background:#a6f6df;}
QPushButton#ghost {background:transparent;color:#b2bfd4;}
QPushButton#ghost:hover {background:#31394e;color:white;}
QPushButton#mini {padding:3px 8px;min-height:19px;font-size:13px;}
QPushButton#seg {padding:4px 10px;background:transparent;color:#9daac1;}
QPushButton#seg:checked {background:#254840;color:#9cefd9;font-weight:bold;}
QPushButton#seg:hover {background:#334158;color:white;}
QPushButton:disabled,QPushButton#main:disabled,QToolButton:disabled {background:#262b35;color:#717988;}
QLineEdit,QPlainTextEdit,QComboBox,QSpinBox,QDoubleSpinBox {background:#111621;color:#f3f5fa;border:1px solid #323b51;padding:6px 8px;min-height:20px;border-radius:6px;selection-background-color:#236c62;}
QLineEdit:focus,QPlainTextEdit:focus,QComboBox:focus {border-color:#65ccba;}
QPlainTextEdit#script {font-size:17px;padding:9px;}
QListWidget,QListView {background:transparent;border:none;outline:none;}
QListWidget::item {padding:9px 7px;border-radius:7px;margin-bottom:3px;color:#cdd3e0;}
QListWidget::item:hover {background:#2d364a;}
QListWidget::item:selected {color:#a2f3db;background:#214239;}
QComboBox QAbstractItemView {background:#242c3d;selection-background-color:#335455;border:1px solid #37415b;outline:none;}
QScrollArea,QScrollArea>QWidget>QWidget {background:transparent;border:0;}
QScrollBar:vertical{width:8px;background:transparent;}
QScrollBar::handle:vertical {background:#45506a;min-height:34px;border-radius:4px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical{background:transparent;}
QMenu {border:1px solid #3b455e;padding:5px;}
QMenu::item{padding:7px 26px 7px 12px;}
QMenu::item:selected {background:#255046;border-radius:5px;}
QMenu::separator{height:1px;background:#333b50;margin:6px;}
QSlider::groove:horizontal {background:#364054;height:4px;border-radius:2px;}
QSlider::sub-page:horizontal {background:#7cd9c2;border-radius:2px;}
QSlider::handle:horizontal {background:#90ead4;border:2px solid #24534a;width:12px;height:12px;margin:-6px 0;border-radius:8px;}
QCheckBox {spacing:8px;}
QSplitter::handle {background:transparent;}
QToolTip {background:#202d42;border:1px solid #42516d;padding:5px;color:white;}
"""


def box(*items, v=False, gap=7, pad=0):
    l = QVBoxLayout() if v else QHBoxLayout()
    l.setContentsMargins(pad, pad, pad, pad)
    l.setSpacing(gap)
    for i in items:
        if i is None:
            l.addStretch()
        elif isinstance(i, int):
            l.addSpacing(i)
        elif isinstance(i, QLayout):
            l.addLayout(i)
        else:
            l.addWidget(i)
    return l


def stack(*args, **kw):
    return box(*args, v=True, **kw)


def wrap(layout, name=""):
    w = QWidget()
    w.setObjectName(name)
    w.setLayout(layout)
    if name:
        w.setAttribute(Qt.WA_StyledBackground)
    return w


def label(t, kind="", word=False):
    w = QLabel(t)
    w.setTextFormat(Qt.PlainText)
    w.setObjectName(kind)
    w.setWordWrap(word)
    if word:
        w.setMinimumWidth(1)
    return w


def hint(t):
    return label(t, "quiet", True)


def title(t):
    return label(t, "h2")


def btn(t, fn, kind="", tip=""):
    w = QPushButton(t)
    w.setObjectName(kind)
    w.setAutoDefault(False)
    w.clicked.connect(lambda checked=False: fn())
    if tip:
        w.setToolTip(tip)
    return w


def menu(w, rows):
    m = QMenu(w)
    for v in rows:
        if v is None:
            m.addSeparator()
        else:
            m.addAction(v[0], v[1])
    m.exec(w.mapToGlobal(w.rect().bottomLeft()))


def field(value, fn=None, placeholder="", limit=64):
    w = QLineEdit(str(value))
    w.setPlaceholderText(placeholder)
    w.setMaxLength(limit)
    w.setMinimumWidth(40)
    if fn:
        w.textEdited.connect(fn)
    return w


class Combo(QComboBox):
    def wheelEvent(self, e):
        e.ignore()


def refill(w, values, cur):
    from PySide6.QtCore import QSignalBlocker

    with QSignalBlocker(w):
        w.clear()
        for k, v in values:
            w.addItem(v, k)
        w.setCurrentIndex(max(0, w.findData(cur)))


def combo(pairs, cur, fn):
    w = Combo()
    w.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    w.setMinimumContentsLength(3)
    w.setMaxVisibleItems(14)
    for k, v in pairs.items() if isinstance(pairs, dict) else pairs:
        w.addItem(v, k)
    w.setCurrentIndex(max(0, w.findData(cur)))
    w.activated.connect(lambda i: fn(w.itemData(i)))
    return w


def check(t, cur, fn):
    w = QCheckBox(t)
    w.setChecked(cur)
    w.toggled.connect(fn)
    return w


def ask(parent, title, prompt, value=""):
    v, ok = QInputDialog.getText(parent, title, prompt, text=value)
    return v.strip() if ok else ""


def rowtag(t, child):
    q = label(t, "quiet")
    q.setFixedWidth(54)
    return box(q, child)


class Gallery(QWidget):
    @property
    def sdk(self):
        return self.h.sdk

    def row(self):
        return self.sc()["lines"][1]

    def sc(self):
        return self.d["chapters"][0]

    def view(self, view):
        self.views[view].setChecked(True)
        self.preview.view = view
        self.preview.update()

    def set_skin(self, k):
        self.follow = k == "auto"
        s.restyle(self.d, s.art.garden.MAP[self.preset] if self.follow else k)
        self.sync()

    def sync(self):
        o = self.d["style"]
        mixed = (
            not self.follow
            and s.art.garden.active(o)
            and any(layouts.style(o, v) != o["ornament"] for v in layouts.VIEWS)
        )
        self.skin.setCurrentIndex(
            -1 if mixed else self.skin.findData("auto" if self.follow else o["ornament"])
        )
        on = s.art.garden.active(o)
        self.palette.setEnabled(on)
        if on:
            self.palette.setCurrentIndex(self.palette.findData(o["ornament"]))
        for v, button in self.parts.items():
            button.setEnabled(on)
            button.setCurrentIndex(button.findData(layouts.style(o, v)) if on else -1)
        self.preview.update()

    def tint(self, k):
        self.follow = False
        s.restyle(self.d, k, True)
        self.sync()

    def set_part(self, view, k):
        self.follow = False
        layouts.apply(self.d["style"], view, k)
        self.sync()
        self.view(view)

    def rename(self, v):
        self.d["title"] = v or s.art.THEMES[self.preset][0]
        self.view("main")

    def view_button(self, v, title):
        b = btn(title, lambda: self.view(v), "seg")
        b.setCheckable(True)
        self.group.addButton(b)
        self.views[v] = b
        return b

    def __init__(self, h):
        super().__init__()
        self.h = h
        self.preset = ""
        self.books = {}
        self.name = field("", placeholder="作品标题", limit=24)
        self.start = btn("创建故事   →", self.create, "main")
        self.start.setMinimumHeight(30)
        self.story_mode = combo(
            [
                ("demo", "场景示例 / 双结局"),
                ("interactive", "互动示例 / 信任值"),
                ("oc", "OC 双人 / 明信片"),
                ("blank", "从空白开始"),
            ],
            "demo",
            self.change_story,
        )
        self.story_mode.setMinimumWidth(173)
        self.file = s.HERE / "story.rpylite"
        self.follow = True
        self.d = None
        skins = [(k, v[0]) for k, v in s.art.garden.PALETTES.items()]
        self.skin = combo([("auto", "随场景推荐")] + skins + [("theme", "经典简约")], "auto", self.set_skin)
        self.skin.setPlaceholderText("自由搭配")
        self.skin.setMinimumWidth(157)
        self.palette = combo(
            {k: v[0].split()[0] for k, v in s.art.garden.PALETTES.items()}, "leaf", self.tint
        )
        self.palette.setMinimumWidth(100)
        self.name.textEdited.connect(self.rename)
        self.dest = h.home
        self.where = btn("", self.choose_dir, "ghost")
        self.where.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.show_dest()
        grid = QGridLayout()
        grid.setSpacing(7)
        for i, k in enumerate(s.KEYS):
            w = Book(k, True)
            self.books[k] = w
            w.picked.connect(self.pick)
            grid.addWidget(w, i // 2, i % 2)
        self.recent = btn("最近打开  ▼", h.recent, "ghost")
        self.open = btn("打开故事…", h.openfile)
        self.info = btn("引擎设置", h.engine, "ghost")
        self.saved = btn("我的搭配 ▼", lambda: h.recipes(self.saved, True), "ghost")
        self.preview = Stage(self, readonly=True)
        self.views = {}
        self.group = QButtonGroup(self)
        views = [
            self.view_button(v, t)
            for v, t in [
                ("main", "主菜单"),
                ("say", "对白"),
                ("slots", "存读档"),
                ("choice", "选项"),
                ("prefs", "设置"),
            ]
        ]
        self.parts = {}
        choices = box(gap=11)
        for v, t in layouts.VIEWS.items():
            button = combo(layouts.STYLES[v], "leaf", lambda k, v=v: self.set_part(v, k))
            button.setAccessibleName(t)
            button.setMinimumWidth(145)
            button.setToolTip("切换" + t + "的结构，并立即预览。")
            choices.addLayout(stack(label(t, "quiet"), button, gap=4), 1)
            self.parts[v] = button
        self.desc = hint("")
        left = stack(box(title("选择故事场景"), None, label("8 套示例", "quiet")), grid, self.desc, gap=8)
        left.setStretchFactor(grid, 1)
        right = stack(
            box(*views, None, label("即时预览", "tag"), gap=1),
            self.preview,
            wrap(
                stack(
                    box(
                        label("整套样式", "quiet"),
                        self.skin,
                        8,
                        label("配色", "quiet"),
                        self.palette,
                        None,
                        self.saved,
                        btn("恢复推荐", lambda: self.set_skin("auto"), "ghost"),
                    ),
                    choices,
                    pad=12,
                    gap=7,
                ),
                "panel",
            ),
            gap=6,
        )
        right.setStretchFactor(self.preview, 1)
        body = box(left, 14, right)
        body.setStretchFactor(left, 32)
        body.setStretchFactor(right, 68)
        actions = box(
            label("作品名", "quiet"),
            self.name,
            self.story_mode,
            8,
            btn("一键生成游戏", self.publish, "", "在新工程的成品目录中生成 Windows 游戏"),
            self.start,
        )
        self.setLayout(
            stack(
                box(
                    label(PRODUCT, "h2"),
                    label(VERSION, "tag"),
                    None,
                    self.info,
                    self.recent,
                    self.open,
                ),
                body,
                actions,
                box(label("工程位置", "quiet"), self.where, None, label("Windows   /   Ren’Py", "quiet")),
                pad=20,
                gap=10,
            )
        )
        self.pick("harbor")
        self.view("main")

    def show_dest(self):
        try:
            where = "我的文档 / " + str(
                self.dest.relative_to(Path(QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)))
            )
        except ValueError:
            where = str(self.dest)
        self.where.setText(self.h.fontMetrics().elidedText(where, Qt.ElideMiddle, 460) + "    修改")
        self.where.setToolTip(str(self.dest))

    def choose_dir(self):
        p = QFileDialog.getExistingDirectory(self, "工程位置", str(self.dest))
        if p:
            self.dest = Path(p)
            self.show_dest()

    def change_story(self, mode):
        if self.name.text() in ("留给明天的信", "知夏的明信片", s.art.THEMES[self.preset][0]):
            self.name.setText(
                {"interactive": "留给明天的信", "oc": "知夏的明信片"}.get(mode, s.art.THEMES[self.preset][0])
            )
        self.pick(self.preset)
        if mode == "oc":
            self.view("say")
        elif mode == "interactive":
            self.view("choice")
        else:
            self.view("main")

    def pick(self, k):
        if not self.preset or self.name.text() in ("", s.art.THEMES[self.preset][0]):
            self.name.setText(s.art.THEMES[k][0])
        self.preset = k
        for key, w in self.books.items():
            w.selected = k == key
            w.update()
        old = self.d
        interactive = self.story_mode.currentData() == "interactive"
        self.d = (
            s.postcard(k, self.name.text().strip())
            if self.story_mode.currentData() == "oc"
            else s.interactive(k, self.name.text().strip())
            if interactive
            else s.new(k, self.name.text().strip())
        )
        if old and not self.follow:
            s.use_recipe(self.d, s.recipe(old["style"]))
        self.desc.setText(
            "3 章  /  双人、换景、两种结局"
            if self.story_mode.currentData() == "oc"
            else "空白工程  /  无预设人物"
            if self.story_mode.currentData() == "blank"
            else "6 章  /  信任值、隐藏选项、两种结局"
            if interactive
            else s.TAGS[k] + "   /   " + s.art.THEMES[k][7][0]
        )
        self.sync()

    def publish(self):
        if self.story_mode.currentData() == "blank":
            return self.h.error("空白剧情需要先写一句台词。切换为场景示例或互动示例后可直接导出。")
        if not self.create():
            return
        if self.h.d:
            try:
                s.validate(self.h.d, self.h.file.parent)
                dest = self.h.file.parent / "成品"
                dest.mkdir(exist_ok=True)
                self.h.start_job("win", dest)
            except Exception as err:
                self.h.error(err)

    def create(self):
        try:
            mode = self.story_mode.currentData()
            d = (
                s.postcard(self.preset, self.name.text().strip())
                if mode == "oc"
                else s.interactive(self.preset, self.name.text().strip())
                if mode == "interactive"
                else s.new(self.preset, self.name.text().strip(), mode == "blank")
            )
            from copy import deepcopy

            d["style"] = deepcopy(self.d["style"])
            for i, a in enumerate(d["cast"]):
                a["color"] = d["style"]["colors"][i]
                a["x"] = {"left": 74, "right": 26}.get(s.art.talk_layout(d["style"]), 50)
            f = s.create(self.dest, d)
            self.h.home = self.dest
            self.h.settings.setValue("home", str(self.dest))
            self.h.load(f)
            return self.h.file == f
        except Exception as err:
            self.h.error(err)
