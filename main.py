"""RpyCraft-Flash / standalone Windows visual novel studio."""

import copy
import json
import sys
from pathlib import Path

from PySide6.QtCore import (
    QLibraryInfo,
    QLockFile,
    QSettings,
    QSignalBlocker,
    QSize,
    QStandardPaths,
    Qt,
    QThread,
    QTimer,
    QTranslator,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QCursor,
    QDesktopServices,
    QIcon,
    QKeySequence,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QLayout,
    QListWidget,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSplitter,
    QStackedWidget,
)

import layouts
import rpc_templates as art
import storyplay as play
import studio as s
from canvas import Stage
from creator import CreativeTools
from version import DISPLAY_NAME, PRODUCT, VERSION
from widgets import (
    CSS,
    Gallery,
    ask,
    box,
    btn,
    check,
    combo,
    field,
    hint,
    label,
    menu,
    rowtag,
    stack,
    title,
    wrap,
)


class Job(QThread):
    note = Signal(str)

    def __init__(self, args):
        super().__init__()
        self.args = args
        self.failure = ""
        self.result = None

    def run(self):
        try:
            self.result = s.produce(*self.args, progress=self.note.emit)
        except Exception as e:
            self.failure = str(e)


def reveal(p):
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))


from designer import design
from widgets import refill


def tabs(pairs, fn):
    buttons = {}
    group = QButtonGroup()
    for k, name in pairs:
        w = btn(name, lambda k=k: fn(k), "seg")
        w.setCheckable(True)
        group.addButton(w)
        buttons[k] = w
    first = next(iter(buttons.values()))
    group.setParent(first)
    first.setChecked(True)
    return buttons, box(*buttons.values(), gap=2)


from casting import Casting, seconds
from scenes import Scenes


class Studio(Scenes, Casting, CreativeTools, QMainWindow):
    def __init__(self, settings=None):
        super().__init__()
        self.settings = settings or QSettings("YuLen", "RpyCraftFlash")
        self.home = Path(
            self.settings.value(
                "home",
                str(Path(QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)) / PRODUCT),
            )
        )
        self.sdk = Path(self.settings.value("sdk", str(s.BUNDLED)))
        if not s.valid_sdk(self.sdk):
            self.sdk = s.BUNDLED
        self.d = None
        self.job = None
        self.lock = None
        self.file = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.commit)
        self.setWindowTitle("新故事")
        self.setWindowIcon(QIcon(str(s.HERE / "rpycraft.ico")))
        self.setMinimumSize(990, 637)
        size = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1410, int(size.width() * 0.93)), min(890, size.height() - 50))
        self.pages = QStackedWidget()
        self.setCentralWidget(self.pages)
        self.gallery = Gallery(self)
        self.pages.addWidget(self.gallery)
        self.make_editor()
        self.shortcuts = []
        for key, fn in [
            ("Ctrl+S", self.commit),
            ("Ctrl+O", self.openfile),
            ("Ctrl+N", self.homepage),
            ("Ctrl+Return", self.addline),
            ("F5", self.play),
            ("Ctrl+G", self.scene_dialog),
            ("Ctrl+L", lambda: design(self)),
            ("Ctrl+Shift+L", lambda: self.preview_page("slots")),
            ("F6", lambda: self.play("line")),
            ("Ctrl+F", self.find_text),
            ("Ctrl+H", self.find_text),
            ("Ctrl+T", self.route_test),
            ("Ctrl+Shift+S", self.saveas),
            ("Ctrl+Z", lambda: self.history(-1)),
            ("Ctrl+Y", lambda: self.history(1)),
            ("Alt+Up", lambda: self.shift(-1)),
            ("Alt+Down", lambda: self.shift(1)),
        ]:
            sc = QShortcut(QKeySequence(key), self)
            sc.activated.connect(lambda f=fn: f() if self.d or f == self.openfile else None)
            self.shortcuts.append(sc)

    def error(self, err):
        QMessageBox.warning(self, DISPLAY_NAME, str(err)[:2400])

    def confirm(self, msg):
        return (
            QMessageBox.question(self, DISPLAY_NAME, msg, QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            == QMessageBox.Yes
        )

    def engine(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("引擎设置")
        dlg.setMinimumWidth(565)
        current = field(str(self.sdk))
        current.setReadOnly(True)

        def pick():
            p = QFileDialog.getExistingDirectory(dlg, "选择含 renpy.py 的可信 SDK 目录", str(self.sdk))
            if p:
                current.setText(p)

        def apply():
            sdk = Path(current.text())
            if not s.valid_sdk(sdk):
                return self.error("请选择含 Windows 解释器、打包工具和中文字体的完整 SDK。")
            self.sdk = sdk
            self.settings.setValue("sdk", str(sdk) if sdk != s.BUNDLED else "")
            if self.d:
                self.stage.update()
            else:
                self.gallery.preview.update()
            dlg.accept()

        dlg.setLayout(
            stack(
                title("运行与打包"),
                hint("Ren’Py 8.5.2  /  Windows x64\n仅对 Flash 生效。外部引擎将运行程序，请只使用可信 SDK。"),
                current,
                box(
                    btn("恢复内置", lambda: current.setText(str(s.BUNDLED))),
                    btn("浏览 SDK…", pick),
                    None,
                    btn("应用", apply, "main"),
                ),
                pad=22,
                gap=12,
            )
        )
        dlg.exec()

    def recipes(self, anchor, gallery=False):
        current = self.gallery.d if gallery else self.d
        try:
            saved = json.loads(self.settings.value("recipes", "{}"))
            if not isinstance(saved, dict):
                raise ValueError()
        except (TypeError, ValueError):
            return self.error("无法读取本机搭配列表。")

        def write():
            self.settings.setValue("recipes", json.dumps(saved, ensure_ascii=False))
            self.settings.sync()

        def remember():
            name = ask(self, "保存当前搭配", "输入一个名称。会保留颜色、排版和字号，不包含剧情和素材。")[:32]
            if not name:
                return
            if name in saved and not self.confirm("覆盖已有搭配「" + name + "」？"):
                return
            saved[name] = s.recipe(current["style"])
            write()

        def apply(name):
            try:
                s.use_recipe(current, saved[name])
            except (TypeError, KeyError, ValueError) as err:
                return self.error(err)
            if gallery:
                self.gallery.follow = False
                self.gallery.sync()
            else:
                self.modified()

        def forget(name):
            if self.confirm("从本机移除搭配「" + name + "」？使用它的工程会保留原样。"):
                del saved[name]
                write()

        popup = QMenu(self)
        popup.addAction("保存当前搭配…", remember)
        if saved:
            popup.addSeparator()
            for name in saved:
                popup.addAction(name.replace("&", "&&"), lambda checked=False, k=name: apply(k))
            popup.addSeparator()
            sub = popup.addMenu("移除搭配")
            for name in saved:
                sub.addAction(name.replace("&", "&&"), lambda checked=False, k=name: forget(k))
        popup.exec(anchor.mapToGlobal(anchor.rect().bottomLeft()))
        popup.deleteLater()

    def recent(self):
        items = self.settings.value("recent", [], type=list)
        pairs = [(str(n), lambda n=n: self.load(Path(n))) for n in items if Path(n).is_file()]
        menu(self.gallery.recent, pairs or [("打开故事…", self.openfile)])

    def openfile(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "打开 Flash 故事", str(self.home), "Flash 工程 (*.rpylite)"
        )
        if path:
            self.load(Path(path))

    def homepage(self):
        if self.job:
            return self.error("请先结束试玩或等待导出完成。")
        if self.d and not self.commit():
            return
        self.timer.stop()
        self.d = None
        self.file = None
        if self.lock:
            self.lock.unlock()
            self.lock = None
        self.pages.setCurrentIndex(0)
        self.setWindowTitle("新故事")
        self.gallery.dest = self.home
        self.gallery.show_dest()

    def load(self, f, skip=False):
        if self.job:
            return self.error("请先结束试玩或等待导出完成。")
        try:
            f = Path(f).resolve()
            if self.d and self.file == f:
                return
            if self.d and not skip and not self.commit():
                return
            s.require(f.suffix == ".rpylite", "请打开 .rpylite 工程。")
            lock = QLockFile(str(f) + ".lock")
            s.require(lock.tryLock(30), "该故事正被另一个窗口编辑，或目录不可写。")
            try:
                data = f.read_bytes()
                d = s.read(f)
            except Exception:
                lock.unlock()
                if f.with_suffix(".rpylite.bak").is_file() and self.confirm(
                    "故事读取失败。要从上次备份恢复为新副本吗？"
                ):
                    self.load(
                        s.create(f.parent.parent, s.read(f.with_suffix(".rpylite.bak")), f.parent), skip
                    )
                    return
                raise
            self.timer.stop()
            if self.lock:
                self.lock.unlock()
            self.lock = lock
            self.file = f
            self.disk = data
            self.d = d
            self.stage.loading = False
            self.scene_scope = None
            self.ci = 0
            self.li = 0
            self.ai = 0
            self.tab = "scene"
            self.stage.view = "say"
            self.snapshots = []
            self.cursor = -1
            self.snapshot()
            self.settings.setValue(
                "recent",
                ([str(f)] + [n for n in self.settings.value("recent", [], type=list) if n != str(f)])[:10],
            )
            self.pages.setCurrentIndex(1)
            self.reload()
            self.status.setText("已保存")
        except Exception as e:
            self.error(e)

    def saveas(self):
        if self.job:
            return
        p = QFileDialog.getExistingDirectory(self, "保存独立副本到…", str(self.file.parent.parent))
        if not p:
            return
        try:
            d = copy.deepcopy(self.d)
            d["id"] = s.uid()
            self.load(s.create(Path(p), d, self.file.parent), True)
        except Exception as e:
            self.error(e)

    def changed(self, now=False):
        self.status.setText("正在编辑")
        self.stage.update()
        if self.lines.currentItem():
            self.lines.currentItem().setText(self.caption(self.li))
        self.timer.start(650)
        if now:
            self.commit()

    def snapshot(self):
        data = s.serialize(self.d)
        if self.cursor >= 0 and self.snapshots[self.cursor][0] == data:
            return
        self.snapshots = self.snapshots[: self.cursor + 1]
        self.snapshots.append((data, self.ci, self.li))
        self.snapshots = self.snapshots[-65:]
        self.cursor = len(self.snapshots) - 1

    def commit(self):
        if not self.d:
            return True
        self.timer.stop()
        try:
            self.disk = s.save(self.file, self.d, self.disk)
            self.snapshot()
            self.status.setText("已保存")
            self.undo.setEnabled(self.cursor > 0)
            self.redo.setEnabled(self.cursor < len(self.snapshots) - 1)
            return True
        except Exception as e:
            self.status.setText("未保存")
            self.error(e)
            return False

    def history(self, step):
        if not self.commit():
            return
        n = self.cursor + step
        if 0 <= n < len(self.snapshots):
            self.cursor = n
            data, self.ci, self.li = self.snapshots[n]
            self.d = json.loads(data)
            self.reload()
            self.commit()

    def closeEvent(self, e):
        if self.job:
            self.error("请先退出试玩窗口或等导出结束，故事已经自动保存。")
            e.ignore()
            return
        if not self.commit():
            e.ignore()
            return
        if self.lock:
            self.lock.unlock()
        e.accept()

    def sc(self):
        return self.d["chapters"][self.ci]

    def row(self):
        return self.sc()["lines"][self.li]

    def chapter_names(self):
        return [(c["id"], "%02d   %s" % (i + 1, c["name"])) for i, c in enumerate(self.d["chapters"])]

    def actor_names(self):
        return [(a["id"], a["name"] or "未命名") for a in self.d["cast"]]

    def caption(self, i):
        l = self.sc()["lines"][i]
        a = s.getcast(self.d, l)
        cues = []
        if l.get("stage"):
            cues.append("站位")
        if l.get("cutaway"):
            cues.append("临时换景")
        elif l.get("backdrop"):
            cues.append("换景")
        if play.playable(l) and not l["text"].strip():
            return f"{i + 1:02d}   空镜    /    {play.hold(l):g} 秒\n       " + (
                "仅本句" if l.get("cutaway") else "从本句起"
            )
        if l.get("voice"):
            cues.append("语音")
        if l.get("add"):
            cues.append("数值")
        return "%02d   %s\n       %s" % (
            i + 1,
            (a["name"] if a else "旁白") + ("   /   " + " ".join(cues) if cues else ""),
            l["text"].replace("\n", "  ")[:40] or "写下一句…",
        )

    def make_editor(self):
        self.name = btn("", self.filemenu, "ghost")
        self.name.setMaximumWidth(230)
        self.status = label("", "quiet")
        self.undo = btn("撤销", lambda: self.history(-1), "ghost", "Ctrl + Z")
        self.redo = btn("重做", lambda: self.history(1), "ghost", "Ctrl + Y")
        self.playBtn = btn("▷  试玩", self.play, "", "F5 / 从标题画面试玩")
        self.pubBtn = btn("导出游戏", self.publish, "main")
        self.more = btn("更多", self.filemenu, "ghost")
        bar = box(
            btn(PRODUCT, self.homepage, "ghost", "回到故事书架"),
            self.name,
            self.status,
            None,
            btn("查找", self.find_text, "ghost", "Ctrl + F"),
            btn("路线试算", self.route_test, "ghost", "Ctrl + T"),
            self.undo,
            self.redo,
            self.more,
            6,
            self.playBtn,
            self.pubBtn,
        )
        self.chapters = combo([], None, self.set_chapter)
        self.lines = QListWidget()
        self.lines.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.lines.currentRowChanged.connect(self.set_line)
        self.lines.setContextMenuPolicy(Qt.CustomContextMenu)
        self.lines.customContextMenuRequested.connect(lambda pt: self.linemenu())
        self.chmenu = btn("更多", self.chapter_menu, "mini", "章节设置、移动、删除")
        self.linemore = btn("更多", self.linemenu, "mini", "复制、上移、下移、删除")
        self.counter = label("", "quiet")
        self.branch = btn("分支与去向", self.branch_view)
        left = wrap(
            stack(
                box(title("章节"), None, btn("＋", self.addchapter, "mini", "新章节"), self.chmenu),
                self.chapters,
                9,
                box(label("台词", "tag"), self.counter, None, self.linemore),
                self.lines,
                box(btn("＋ 一句", self.addline, "", "Ctrl + Enter"), btn("批量写入", self.bulk)),
                self.branch,
                pad=12,
                gap=8,
            ),
            "panel",
        )
        left.setMinimumWidth(198)
        left.setMaximumWidth(360)
        self.views, views = tabs(
            [("say", "对白"), ("main", "标题"), ("choice", "选项"), ("slots", "存读档"), ("prefs", "设置")],
            self.preview_page,
        )
        self.stage = Stage(self)
        self.stage.moved.connect(self.dragged)
        self.speaker = combo([], None, self.speak)
        self.pose = combo([], None, self.set_pose)
        self.speaker.setMinimumWidth(105)
        self.pose.setMinimumWidth(93)
        self.pose.setToolTip("本句表情差分")
        self.text = QPlainTextEdit()
        self.text.setObjectName("script")
        self.text.setPlaceholderText("写下台词…")
        self.text.setMinimumHeight(72)
        self.text.setMaximumHeight(124)
        self.text.textChanged.connect(self.update_text)
        self.count = label("", "quiet")
        self.effects = btn("语音与演出", self.effect_dialog, "mini")
        self.add = btn("下一句  →", self.addline, "main", "Ctrl + Enter")
        mid = stack(
            box(
                views,
                None,
                btn("布局与贴图", lambda: design(self), "mini"),
                btn("本章试玩", lambda: self.play(True), "mini"),
                gap=3,
            ),
            self.stage,
            wrap(
                stack(
                    box(
                        self.speaker,
                        self.pose,
                        None,
                        btn("换景", self.scene_dialog, "mini", "Ctrl+G"),
                        self.effects,
                    ),
                    self.text,
                    box(self.count, None, btn("拆句", self.split, "ghost", "在光标处拆成两句"), self.add),
                    pad=12,
                    gap=7,
                ),
                "panel",
            ),
            gap=6,
        )
        mid.setStretchFactor(self.stage, 3)
        center = wrap(mid, "inset")
        mid.setContentsMargins(9, 9, 9, 9)
        self.tabs, controls = tabs(
            [("scene", "场景"), ("cast", "角色"), ("stage", "演出"), ("look", "外观"), ("link", "分支")],
            self.panel,
        )
        for tab in self.tabs.values():
            tab.setStyleSheet("padding:4px 5px;")
        self.right = QScrollArea()
        self.right.setWidgetResizable(True)
        self.right.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        right = wrap(stack(controls, self.right, pad=10, gap=10), "panel")
        right.setMinimumWidth(265)
        right.setMaximumWidth(420)
        self.splitter = QSplitter()
        for w in (left, center, right):
            self.splitter.addWidget(w)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(9)
        self.splitter.setSizes([224, 760, 300])
        self.splitter.setStretchFactor(1, 1)
        self.message = label("", "quiet")
        self.message.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.footer = label("", "tag")
        bottom = box(self.message, self.footer)
        bottom.setStretch(0, 1)
        page = stack(bar, self.splitter, bottom, pad=11, gap=7)
        page.setStretchFactor(self.splitter, 1)
        self.pages.addWidget(wrap(page, "base"))

    def filemenu(self):
        menu(
            self.more,
            [
                ("新故事 / 返回书架     Ctrl+N", self.homepage),
                ("打开故事…     Ctrl+O", self.openfile),
                ("保存     Ctrl+S", self.commit),
                ("另存副本…", self.saveas),
                ("打开工程文件夹", lambda: reveal(self.file.parent)),
                None,
                ("引擎设置", self.engine),
                ("导出给 Pro…", lambda: self.play(False, "source")),
            ],
        )

    def header(self):
        self.setWindowTitle(self.d["title"])
        self.name.setText(self.fontMetrics().elidedText(self.d["title"], Qt.ElideRight, 179) + "   ▼")
        self.footer.setText(
            "%d 章    %d 句    %d 个选项"
            % (
                len(self.d["chapters"]),
                sum(len(c["lines"]) for c in self.d["chapters"]),
                sum(len(c["choices"]) for c in self.d["chapters"]),
            )
        )
        self.message.setText("F5 试玩   ·   F6 从本句开始")

    def reload(self):
        self.ci = min(self.ci, len(self.d["chapters"]) - 1)
        self.li = min(self.li, len(self.sc()["lines"]) - 1)
        self.ai = min(self.ai, max(0, len(self.d["cast"]) - 1))
        self.header()
        refill(self.chapters, self.chapter_names(), self.sc()["id"])
        with QSignalBlocker(self.lines):
            self.lines.clear()
            self.lines.addItems([self.caption(i) for i in range(len(self.sc()["lines"]))])
            self.lines.setCurrentRow(self.li)
        self.counter.setText("/  " + str(self.lines.count()))
        self.branch.setText(
            "编辑 %d 个选项" % len(self.sc()["choices"])
            if self.sc()["choices"]
            else ("下一章   →" if self.sc()["next"] else "到此结束  /  改去向")
        )
        self.refresh_line()
        self.panel(self.tab)
        self.view(self.stage.view)
        self.undo.setEnabled(self.cursor > 0)
        self.redo.setEnabled(self.cursor < len(self.snapshots) - 1)

    def refresh_line(self):
        l = self.row()
        a = s.getcast(self.d, l)
        if a:
            self.ai = self.d["cast"].index(a)
        refill(self.speaker, [("", "旁白")] + self.actor_names() + [("+", "＋ 新角色")], l["who"])
        refill(
            self.pose,
            [("", "默认立绘")] + [(v, k) for k, v in a["poses"]] if a else [("", "无立绘")],
            l["pose"],
        )
        self.pose.setVisible(bool(a and a["poses"]))
        with QSignalBlocker(self.text):
            self.text.setPlainText(l["text"])
        self.update_counter()
        self.effects.setText(
            "语音与演出"
            + ("  +" if any(l.get(k) for k in ["voice", "sfx", "move", "wait", "effect", "bgm"]) else "")
        )
        self.stage.update()

    def update_counter(self):
        pages = s.pages(s.opts(self.d), self.row())
        self.count.setText(
            "第 %02d 句   /   %d 字" % (self.li + 1, len(self.row()["text"]))
            + ("   %d 页" % len(pages) if len(pages) > 1 else "")
        )

    def update_text(self):
        if self.d:
            self.row()["text"] = self.text.toPlainText()
            self.update_counter()
            self.changed()
            if self.stage.view != "say":
                self.view("say")

    def preview_page(self, v):
        self.view(v)
        if v == "slots":
            design(self, "grid")

    def edit_at(self, key, point, context=False):
        if self.stage.view == "say":
            from PySide6.QtCore import QRectF

            import placement as P

            r = self.stage.rect_stage()
            pos = (point - r.topLeft()) * (1280 / r.width())
            role = 0
            actor = self.stage.actor()
            if actor:
                role = self.d["cast"].index(actor) % 2
            targets = (
                P.elements(art, s.opts(self.d), "say", role) if art.garden.active(s.opts(self.d)) else {}
            )
            if not context and not any(QRectF(*item[1]).contains(pos) for item in targets.values()):
                return self.scene_dialog()
            if context:
                m = QMenu(self)
                m.addAction("本句换景", lambda: self.scene_dialog())
                m.addAction("插入空镜", lambda: self.scene_dialog(scope="before"))
                m.addSeparator()
                m.addAction("调整对白布局", lambda: design(self, key))
                m.addAction("更换贴图…", lambda: design(self, key, context=True))
                m.exec(QCursor.pos())
                return
        design(self, key, context=context)

    def view(self, v):
        self.stage.view = v
        self.views[v].setChecked(True)
        self.stage.update()

    def speak(self, who):
        if who == "+":
            p = self.newactor()
            if not p:
                self.refresh_line()
                return
            who = p["id"]
        self.row().update(who=who, pose="")
        self.changed(True)
        self.view("say")
        self.refresh_line()
        if who:
            self.ai = next(i for i, a in enumerate(self.d["cast"]) if a["id"] == who)
            self.panel("stage" if self.tab == "stage" else "cast")

    def set_pose(self, pose):
        self.row()["pose"] = pose
        self.view("say")
        self.changed(True)

    def set_line(self, i):
        if not self.d or i < 0:
            return
        self.commit()
        self.li = i
        with QSignalBlocker(self.lines):
            self.lines.setCurrentRow(i)
        self.refresh_line()
        self.view("say")
        who = self.row()["who"]
        self.scene_scope = None
        if self.tab in ("stage", "link", "scene"):
            self.panel(self.tab)
        if who and self.tab == "cast":
            self.ai = next(i for i, a in enumerate(self.d["cast"]) if a["id"] == who)
            self.panel("cast")

    def set_chapter(self, k):
        self.commit()
        self.scene_scope = None
        self.ci = next(i for i, c in enumerate(self.d["chapters"]) if c["id"] == k)
        self.li = 0
        self.tab = "scene"
        self.view("say")
        self.reload()

    def modified(self):
        self.changed(True)
        self.reload()

    def addchapter(self):
        t = ask(self, "新章节", "章节标题", "第 %d 章" % (len(self.d["chapters"]) + 1))
        if not t:
            return
        c = s.scene(t[:30])
        old = self.sc()
        if not old["choices"] and not old["next"]:
            old["next"] = c["id"]
        self.d["chapters"].append(c)
        self.ci = len(self.d["chapters"]) - 1
        self.li = 0
        self.tab = "scene"
        self.view("say")
        self.modified()

    def chapter_menu(self):
        def reorder(i):
            a = self.d["chapters"]
            b = self.ci + i
            if 0 <= b < len(a):
                a[self.ci], a[b] = a[b], a[self.ci]
                self.ci = b
                self.modified()

        def remove():
            if len(self.d["chapters"]) == 1:
                return self.error("请保留一个章节。")
            if not self.confirm("删除本章及对应台词？其他章节通向这里的出口将改为结束。"):
                return
            k = self.sc()["id"]
            self.d["chapters"].pop(self.ci)
            for c in self.d["chapters"]:
                if c["next"] == k:
                    c["next"] = ""
                if c.get("branch", {}).get("to") == k:
                    c["branch"]["to"] = ""
                for v in c["choices"]:
                    if v[1] == k:
                        v[1] = ""
            self.li = 0
            self.ci = max(0, self.ci - 1)
            self.modified()

        def rename():
            t = ask(self, "重命名", "章节名称", self.sc()["name"])
            if t:
                self.sc()["name"] = t[:30]
                self.modified()

        def clone():
            c = copy.deepcopy(self.sc())
            c.update(id=s.uid(), name=c["name"] + " 副本")
            self.d["chapters"].insert(self.ci + 1, c)
            self.ci += 1
            self.modified()

        menu(
            self.chmenu,
            [
                ("重命名", rename),
                ("复制本章", clone),
                ("上移一章", lambda: reorder(-1)),
                ("下移一章", lambda: reorder(1)),
                None,
                ("删除本章", remove),
            ],
        )

    def addline(self, dup=False, tail=""):
        self.commit()
        self.scene_scope = None
        l = self.row()
        item = copy.deepcopy(l) if dup else s.line(l["who"], tail)
        if not dup:
            item["pose"] = l["pose"]
        self.li += 1
        self.sc()["lines"].insert(self.li, item)
        self.view("say")
        self.modified()
        self.text.setFocus()

    def split(self):
        cur = self.text.textCursor()
        full = self.text.toPlainText()
        n = len(full.encode("utf-16-le")[: cur.position() * 2].decode("utf-16-le"))
        if 0 < n < len(full):
            self.commit()
            self.row()["text"] = full[:n]
            self.addline(False, full[n:])
        else:
            self.addline()

    def shift(self, d):
        a = self.sc()["lines"]
        i = self.li + d
        if 0 <= i < len(a):
            a[i], a[self.li] = a[self.li], a[i]
            self.li = i
            self.modified()

    def linemenu(self):
        def delete():
            a = self.sc()["lines"]
            a.pop(self.li)
            if not a:
                a.append(s.line())
            self.li = min(self.li, len(a) - 1)
            self.modified()

        menu(
            self.linemore,
            [
                ("从本句试玩     F6", lambda: self.play("line")),
                ("本句换景     Ctrl+G", self.scene_dialog),
                ("前插空镜", lambda: self.scene_dialog(scope="before")),
                ("本句数值变化", lambda: self.rule_dialog("line")),
                ("在后面加一句", self.addline),
                ("复制本句", lambda: self.addline(True)),
                ("上移     Alt + ↑", lambda: self.shift(-1)),
                ("下移     Alt + ↓", lambda: self.shift(1)),
                ("删除本句", delete),
            ],
        )

    def bulk(self):
        import re

        dlg = QDialog(self)
        dlg.setWindowTitle("批量写入")
        dlg.resize(550, 450)
        t = QPlainTextEdit()
        t.setPlaceholderText("窗外传来一声汽笛。\n夏：你听见了吗？\n澪：走吧。")
        replace = QCheckBox("替换本章台词，保留章节去向")
        dlg.setLayout(
            stack(
                title("粘贴一段故事"),
                hint("一行一句。「名字：台词」会自动创建或匹配角色，其他行作为旁白。"),
                t,
                replace,
                box(None, btn("取消", dlg.reject), btn("写入本章", dlg.accept, "main")),
                pad=18,
            )
        )
        if not dlg.exec():
            return
        rows = []
        for st in t.toPlainText().splitlines():
            if not st.strip():
                continue
            m = re.fullmatch(r"([^：:]{1,12})[：:]\s*(.+)", st.strip())
            who = ""
            if m:
                name, st = m[1].strip(), m[2]
                if name and name != "旁白":
                    p = next((a for a in self.d["cast"] if a["name"] == name), None)
                    if not p:
                        p = s.person(name, self.d["style"]["accent"])
                        self.d["cast"].append(p)
                    who = p["id"]
            rows.append(s.line(who, st.strip()))
        if not rows:
            return
        a = self.sc()["lines"]
        if replace.isChecked() or len(a) == 1 and not a[0]["text"]:
            self.sc()["lines"] = rows
            self.li = 0
        else:
            self.li += 1
            a[self.li : self.li] = rows
        self.view("say")
        self.modified()

    def choose(self, kind, path="", parent=None):
        if not path:
            path, _ = QFileDialog.getOpenFileName(
                parent or self,
                "导入素材",
                self.settings.value("import_dir", str(self.home)),
                "支持的文件 (" + " ".join("*" + x for x in s.MEDIA[kind]) + ")",
            )
        if not path:
            return
        try:
            ref = s.add_file(self.file.parent, path, kind)
            self.settings.setValue("import_dir", str(Path(path).parent))
            return ref
        except Exception as e:
            self.error(e)

    def asset(self, obj, key, kind, caption, refresh=True):
        def assign(v):
            obj[key] = v
            self.changed(True)
            if refresh:
                self.panel(self.tab)
            else:
                update()

        def load():
            v = self.choose(kind)
            if v:
                assign(v)

        a = btn("", load)
        a.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        clear = btn("×", lambda: assign(""), "mini", "移除绑定")

        def update():
            used = bool(obj.get(key))
            a.setText(caption + ("  / 已选" if used else "…"))
            a.setToolTip("点击更换\n" + obj[key] if used else "从本地导入")
            clear.setVisible(used)

        update()
        return box(a, clear)

    def drop(self, path, key=None):
        if not path:
            return
        p = Path(path)
        if p.suffix.lower() in s.MEDIA["sound"]:
            v = self.choose("sound", path)
            if v:
                self.sc()["music"] = v
                self.panel("scene")
                self.changed(True)
            return
        if self.stage.view != "say":
            return design(self, key or "surface", path=path)
        a = self.stage.actor()
        v = self.choose("pic", path)
        if not v:
            return

        def use(obj, k, tab, view):
            obj[k] = v
            if k == "pic":
                self.row()["pose"] = ""
            self.changed(True)
            self.panel(tab)
            self.view(view)
            self.refresh_line()

        m = QMenu(self)
        m.addAction("从本句起换景", lambda: self.change_scene(v))
        m.addAction("仅替换本句", lambda: self.change_scene(v, "once"))
        m.addAction("插入独立空镜", lambda: self.change_scene(v, "before"))
        m.addAction("用作本章背景", lambda: use(self.sc(), "bg", "scene", "say"))
        if a:
            m.addAction("用作 " + a["name"] + " 的默认立绘", lambda: use(a, "pic", "cast", "say"))
        if key:
            m.addAction("更换界面贴图…", lambda: design(self, key, path=path))
        m.addAction("用作标题背景", lambda: use(self.d, "cover", "look", "main"))
        m.exec(QCursor.pos())

    def effect_dialog(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("本句演出")
        dlg.setMinimumWidth(380)
        l = copy.deepcopy(self.row())
        l.setdefault("bgm", "")

        def music(mode):
            l["bgm"] = mode
            music_label.setText(
                {"": "沿用音乐", "chapter": "恢复章节音乐", "stop": "停止音乐"}.get(mode, "播放本地音乐")
            )

        music_label = label("", "tag")
        music(l["bgm"])

        def select_track():
            path = self.choose("sound")
            if path:
                music(path)

        move = combo([("", "跟随角色")] + list(s.MOVES.items()), l["move"], lambda v: l.update(move=v))
        move.setEnabled(bool(l["who"]))
        pause = QDoubleSpinBox()
        pause.setRange(0, 30)
        pause.setSuffix(" 秒")
        pause.setSingleStep(0.1)
        pause.setValue(l["wait"])
        dlg.setLayout(
            stack(
                title("语音与演出"),
                self.asset(l, "voice", "sound", "绑定语音", False),
                self.asset(l, "sfx", "sound", "播放音效", False),
                music_label,
                box(
                    btn("沿用", lambda: music(""), "mini"),
                    btn("章节", lambda: music("chapter"), "mini"),
                    btn("停止", lambda: music("stop"), "mini"),
                    btn("选音乐…", select_track, "mini"),
                ),
                rowtag("画面效果", combo(play.EFFECTS, l.get("effect", ""), lambda v: l.update(effect=v))),
                rowtag("立绘动作", move),
                rowtag("停顿", pause),
                box(None, btn("取消", dlg.reject), btn("应用", dlg.accept, "main")),
                pad=19,
                gap=13,
            )
        )
        if dlg.exec():
            l["wait"] = pause.value()
            self.row().update(l)
            self.modified()

    def panel(self, k):
        if not self.d:
            return
        pos = self.right.verticalScrollBar().value() if k == self.tab else 0
        self.tab = k
        self.stage.update()
        if k in ("stage", "cast", "scene"):
            self.view("say")
        self.tabs[k].setChecked(True)
        w = self.right.takeWidget()
        if w:
            w.deleteLater()
        self.sliders = {}
        self.col = stack(gap=10)
        self.col.setContentsMargins(4, 5, 7, 10)
        getattr(self, "panel_" + k)()
        self.col.addStretch()
        self.right.setWidget(wrap(self.col))
        self.right.verticalScrollBar().setValue(pos)

    def put(self, *items):
        for item in items:
            if isinstance(item, QLayout):
                self.col.addLayout(item)
            elif isinstance(item, int):
                self.col.addSpacing(item)
            else:
                self.col.addWidget(item)

    def prop(self, obj, k, v, view=None):
        obj[k] = v
        if view:
            self.view(view)
        self.changed()
        if k in ("size", "line_gap"):
            self.update_counter()

    def sel(self, obj, k, t, pairs, view=None):
        self.put(rowtag(t, combo(pairs, obj[k], lambda v: self.prop(obj, k, v, view))))

    def slider(self, obj, k, t, view, low=None, high=None, suffix="", assign=None):
        if low is None:
            low, high = art.RANGES[k]
        bar = QSlider(Qt.Horizontal)
        bar.setRange(low, high)
        bar.setValue(obj[k])
        from PySide6.QtWidgets import QSpinBox

        class Numeric(QSpinBox):
            def wheelEvent(self, event):
                if self.hasFocus():
                    super().wheelEvent(event)
                else:
                    event.ignore()

        val = Numeric()
        val.setRange(low, high)
        val.setValue(obj[k])
        val.setSuffix(suffix)
        val.setKeyboardTracking(False)
        val.setFixedWidth(75)
        val.setAlignment(Qt.AlignCenter)
        val.valueChanged.connect(bar.setValue)

        def change(v):
            if assign:
                assign(v)
            else:
                self.prop(obj, k, v, view)
            with QSignalBlocker(val):
                val.setValue(v)

        bar.valueChanged.connect(change)
        self.sliders[k] = (bar, val)
        self.put(box(label(t, "quiet"), bar, val))

    def color(self, obj, key, t, view):
        def pick():
            c = QColorDialog.getColor(QColor(obj[key]), self, t)
            if c.isValid():
                self.prop(obj, key, c.name(), view)
                refresh()

        w = btn("", pick, "mini")

        def refresh():
            c = QColor(obj[key])
            w.setText(obj[key].upper())
            fg = "#101722" if c.lightness() > 135 else "#ffffff"
            w.setStyleSheet("QPushButton {background:" + obj[key] + ";color:" + fg + ";font-weight:600;}")

        refresh()
        return rowtag(t, w)

    def set_bg(self, obj, k, v, view):
        self.prop(obj, k, v, view)
        self.panel(self.tab)

    def newactor(self):
        name = ask(self, "新角色", "显示名称")
        if name:
            a = s.person(name[:12], self.d["style"]["accent"])
            self.d["cast"].append(a)
            self.ai = len(self.d["cast"]) - 1
            return a

    def dragged(self, end):
        if not self.stage.solo() and isinstance(play.inherited(self.sc(), self.li, "stage"), dict):
            if end:
                self.changed()
                self.panel("stage")
            return
        a = self.stage.actor()
        if not a:
            return
        if self.tab == "cast" and self.d["cast"][self.ai] is a:
            for k in ("x", "y", "height"):
                bar, val = self.sliders[k]
                with QSignalBlocker(bar):
                    bar.setValue(a[k])
                with QSignalBlocker(val):
                    val.setValue(a[k])
        if end:
            self.changed()

    def panel_cast(self):
        def add():
            p = self.newactor()
            if p:
                self.speak(p["id"])

        if not self.d["cast"]:
            self.put(
                btn("＋ 新建角色", add, "main"), btn("内置人物", self.library), btn("导入角色包", self.pack)
            )
            return
        a = self.d["cast"][self.ai]

        def select(k):
            self.ai = next(i for i, v in enumerate(self.d["cast"]) if v["id"] == k)
            self.panel("cast")
            self.view("say")

        def rename(v):
            a["name"] = v
            names.setItemText(self.ai, v)
            self.speaker.setItemText(self.ai + 1, v)
            for i, l in enumerate(self.sc()["lines"]):
                if l["who"] == a["id"]:
                    self.lines.item(i).setText(self.caption(i))
            self.changed()

        def remove():
            if any(
                loc["id"] == a["id"]
                for c in self.d["chapters"]
                for row in c["lines"]
                if isinstance(row.get("stage"), dict)
                for loc in row["stage"]["actors"]
            ):
                return self.error("该人物仍在舞台中，请先在演出页换人或清场。")
            if any(l["who"] == a["id"] for c in self.d["chapters"] for l in c["lines"]):
                return self.error("该角色还有台词，请先更换这些台词的说话人。")
            if self.confirm("删除该角色？已导入的图片仍会保留。"):
                self.d["cast"].pop(self.ai)
                self.modified()

        def reset():
            a.update(x=50, y=100, height=92)
            self.update_cast(a)

        self.put(box(label("单人预览", "tag"), None, btn("本句演出  →", lambda: self.panel("stage"), "mini")))
        names = combo(self.actor_names(), a["id"], select)
        self.put(
            box(names, btn("＋ 角色", add, "mini", "新建并用于本句")),
            box(
                btn("内置人物", self.library, "mini"),
                btn("导入 OC", self.pack, "mini"),
                btn("导出 OC", lambda: self.pack(a), "mini"),
            ),
            box(
                btn("从文件夹导入", lambda: self.load_folder(a), "mini"),
                btn("替换为 OC", lambda: self.pack(replace=a), "mini"),
            ),
            rowtag("姓名", field(a["name"], rename, "显示名称", 12)),
            self.color(a, "color", "姓名色", "say"),
        )
        if self.row()["who"] != a["id"]:
            self.put(btn("让该角色说本句", lambda: self.speak(a["id"]), "main"))
        from casting import character_icon

        thumbnail = btn("", lambda: self.library(a), "mini", "从内置库替换")
        thumbnail.setIcon(character_icon(self.file.parent, a["pic"]))
        thumbnail.setIconSize(QSize(92, 117))
        thumbnail.setFixedSize(91, 122)
        self.put(
            box(
                thumbnail,
                stack(
                    self.asset(a, "pic", "pic", "本地立绘"),
                    btn("替换为内置", lambda: self.library(a), "mini"),
                    check("水平翻转", a.get("mirror", False), lambda v: self.prop(a, "mirror", v, "say")),
                ),
            ),
            box(
                label("默认站位", "tag"),
                None,
                *[
                    btn(t, lambda x=x: self.set_bg(a, "x", x, "say"), "mini")
                    for x, t in [(24, "左"), (50, "中"), (76, "右")]
                ],
            ),
        )
        self.slider(a, "x", "左右", "say", 0, 100, "%")
        self.slider(a, "y", "底边", "say", 20, 180, "%")
        self.slider(a, "height", "高度", "say", 20, 230, "%")
        self.sel(a, "move", "出场", s.MOVES, "say")
        self.put(rowtag("时长", seconds(a.get("entry", 0.42), lambda v: self.prop(a, "entry", v))))

        def addpose():
            name = ask(self, "新表情", "表情名称，如「微笑」")
            if not name:
                return
            v = self.choose("pic")
            if not v:
                return
            if len(a["poses"]) >= 256:
                return self.error("最多 256 个表情。")
            if any(n == name[:16] or path == v for n, path in a["poses"]):
                return self.error("已有相同名称或图片。")
            a["poses"].append([name[:16], v])
            if not a["pic"]:
                a["pic"] = v
            if self.row()["who"] == a["id"]:
                self.row()["pose"] = v
            self.view("say")
            self.update_cast(a)

        def delete_pose(item):
            if not self.confirm("移除这个差分？使用该差分的台词将改回默认立绘。"):
                return
            a["poses"].remove(item)
            for c in self.d["chapters"]:
                for l in c["lines"]:
                    if isinstance(l.get("stage"), dict):
                        for loc in l["stage"]["actors"]:
                            if loc["id"] == a["id"] and loc["pose"] == item[1]:
                                loc["pose"] = ""
                    if l["who"] == a["id"] and l["pose"] == item[1]:
                        l["pose"] = ""
            self.update_cast(a)

        self.put(
            box(
                label("表情差分", "tag"),
                None,
                btn("批量导入", lambda: self.add_images(a), "mini"),
                btn("＋", addpose, "mini"),
            )
        )
        for item in a["poses"]:
            self.pose_row(a, item, delete_pose)
        self.put(box(btn("复位", reset, "ghost"), None, btn("删除角色", remove, "ghost")))

    def panel_look(self):
        d = self.d
        o = d["style"]

        def rename(v):
            self.prop(d, "title", v, "main")
            self.header()

        def switch(key):
            s.theme(d, key)
            self.view("main")
            self.modified()

        self.put(
            label("作品", "tag"),
            field(d["title"], rename, "标题", 24),
            field(d["author"], lambda v: self.prop(d, "author", v), "作者署名 / 显示在剧情进程页", 30),
            rowtag("主题", combo([(k, v[0]) for k, v in art.THEMES.items()], d["theme"], switch)),
        )

        def set_skin(k):
            s.restyle(d, k)
            self.modified()

        def choose_part(view, k):
            layouts.apply(o, view, k)
            self.view(view)
            self.modified()

        def tint(k):
            s.restyle(d, k, True)
            self.modified()

        active = art.garden.active(o)
        mixed = active and any(layouts.style(o, v) != o["ornament"] for v in layouts.VIEWS)
        skins = [(k, v[0]) for k, v in art.garden.PALETTES.items()] + [("theme", "经典简约")]
        picker = combo(skins, o["ornament"], set_skin)
        if mixed:
            picker.setPlaceholderText("自由搭配")
            picker.setCurrentIndex(-1)
        saved = btn("我的搭配 ▼", lambda: self.recipes(saved), "mini")
        self.put(
            5,
            box(label("界面搭配", "tag"), None, saved),
            btn("调整布局与贴图", lambda: design(self), "main"),
            rowtag("整套", picker),
        )
        if active:
            self.put(rowtag("配色", combo(skins[:-1], o["ornament"], tint)))
            for view, t in layouts.VIEWS.items():
                cut = layouts.style(o, view)
                widget = combo(layouts.STYLES[view], cut, lambda k, v=view: choose_part(v, k))
                if not cut:
                    widget.setPlaceholderText("自定位置 / 旧版")
                    widget.setCurrentIndex(-1)
                self.put(rowtag(t, widget))
        self.sel(d, "width", "画幅", [(1280, "1280 × 720"), (1920, "1920 × 1080")])
        self.put(
            6,
            label("标题画面", "tag"),
            self.asset(d, "cover", "pic", "标题背景"),
            self.asset(d, "background", "pic", "默认场景"),
            self.asset(d, "music", "sound", "标题音乐"),
        )

        def position(key, name, options, view):
            def move(v):
                o[key] = v
                self.view(view)
                self.modified()

            pairs = dict(options)
            if layouts.style(dict(o, **{key: "theme"}), view):
                pairs["theme"] = "使用样式位置"
            self.put(rowtag(name, combo(pairs, o[key], move)))

        position("menu", "导航", art.MENU, "main")
        self.slider(o, "title_size", "标题字号", "main")
        self.slider(o, "menu_size", "按钮字号", "main")
        self.slider(o, "menu_alpha", "底板浓度", "main", suffix="%")
        self.put(
            self.color(o, "panel", "底板色", "main"),
            self.color(o, "text", "正文色", "say"),
            self.color(o, "accent", "强调色", "main"),
            5,
            label("阅读", "tag"),
            self.asset(d, "font", "font", "本地字体"),
        )
        position("dialog", "位置", art.DIALOG, "say")
        self.slider(o, "size", "文字大小", "say")
        self.slider(o, "line_gap", "行间距", "say")
        self.slider(o, "say_alpha", "底板浓度", "say", suffix="%")
        self.put(
            check("显示快捷栏", o["quick"], lambda v: self.prop(o, "quick", v, "say")),
            4,
            label("选项", "tag"),
        )
        self.sel(o, "choice", "排列", art.CHOICE, "choice")
        self.slider(o, "choice_width", "按钮宽度", "choice")
        self.slider(o, "choice_size", "选项字号", "choice")
        self.put(6, label("存读档", "tag"))
        for key, t in [("cols", "每行"), ("rows", "行数"), ("pages", "页数")]:
            self.slider(o, key, t, "slots")
        self.slider(o, "slot_gap", "卡片间距", "slots")
        self.put(btn("重置主题样式", lambda: switch(d["theme"]), "ghost"))

    def branch_view(self):
        self.panel("link")
        if self.sc()["choices"]:
            self.view("choice")

    def panel_link(self):
        c = self.sc()
        options = c["choices"]

        def add():
            if len(options) >= 5:
                return
            if "rules" in c:
                c["rules"].append({})
            options.append(["选项 " + str(len(options) + 1), ""])
            self.view("choice")
            self.modified()

        def remove(i):
            if "rules" in c:
                c["rules"].pop(i)
            options.pop(i)
            if not options:
                self.view("say")
            self.modified()

        def link(obj, k, v):
            if v == "+":
                name = ask(self, "新分支", "新章节名称")
                if not name:
                    return self.panel("link")
                new = s.scene(name[:30])
                self.d["chapters"].append(new)
                v = new["id"]
            obj[k] = v
            self.modified()

        def edit(o, v):
            o[0] = v
            self.changed()
            self.view("choice")

        targets = [("", "结束 / 回到标题")] + self.chapter_names() + [("+", "＋ 新建章节并连接")]

        def go(k):
            self.set_chapter(k)
            self.panel("link")

        self.put(
            box(btn("剧情数值", self.stat_dialog, "mini"), btn("试算路线", self.route_test, "mini")),
            label("当前台词", "tag"),
            btn(play.explain(self.d, self.row()) or "＋ 改变好感或数值", lambda: self.rule_dialog("line")),
        )
        if not options or all(r.get("if") for r in play.rules(c)):
            self.put(label("备用路线" if options else "本章结束后", "tag"))
            route = c.get("branch")
            if route:

                def change_target(v):
                    link(route, "to", v)

                self.put(
                    btn("如果  " + play.explain(self.d, route), lambda: self.rule_dialog("route")),
                    combo(targets, route["to"], change_target),
                    label("否则", "quiet"),
                )
            else:
                self.put(btn("＋ 按数值自动分线", lambda: self.rule_dialog("route"), "mini"))
            self.put(combo(targets, c["next"], lambda v: link(c, "next", v)))
            if c["next"]:
                self.put(btn("前往下一章 →", lambda: go(c["next"]), "mini"))
            self.put(
                hint(
                    "全部选项隐藏时走此路线。"
                    if options
                    else "也可以让玩家自己选。添加选项后，优先展示可选项。"
                )
            )
        self.put(label("玩家选择", "tag"))
        for i, item in enumerate(options):
            self.put(
                box(label("选项 %02d" % (i + 1), "quiet"), None, btn("删除", lambda i=i: remove(i), "mini")),
                field(item[0], lambda v, obj=item: edit(obj, v), "显示给玩家的文字", 30),
                combo(targets, item[1], lambda v, obj=item: link(obj, 1, v)),
            )
            summary = play.explain(self.d, play.rules(c)[i])
            if summary:
                self.put(hint(summary))
            self.put(
                box(
                    btn("条件与影响", lambda i=i: self.rule_dialog("option", i), "mini"),
                    None,
                    btn("前往 →", lambda item=item: go(item[1]), "mini")
                    if item[1]
                    else label("结束", "quiet"),
                )
            )
        if len(options) < 5:
            self.put(btn("＋ 添加选项", add))
        orphan = s.disconnected(self.d)
        self.put(
            5,
            label("路线检查", "tag"),
            hint(
                "尚未连入主线\n" + "、".join(orphan) if orphan else "章节已连通。实际可达性请用路线试算确认。"
            ),
        )

    def publish(self):
        menu(
            self.pubBtn,
            [
                ("Windows 游戏  /  解压即可玩", lambda: self.play(False, "win")),
                ("Ren’Py 工程  /  交给 Pro", lambda: self.play(False, "source")),
            ],
        )

    def play(self, chapter=False, kind="play"):
        if self.job or not self.d or not self.commit():
            return
        try:
            s.validate(s.trial(self.d) if kind == "play" else self.d, self.file.parent)
            if not s.valid_sdk(self.sdk):
                return self.engine()
            parent = None
            if kind != "play":
                missing = s.disconnected(self.d)
                if missing and not self.confirm(
                    "这些章节尚未连入主线\n" + "、".join(missing) + "\n仍然导出吗？"
                ):
                    return
                folder = QFileDialog.getExistingDirectory(
                    self, "选择导出位置，将新建文件夹", str(self.file.parent.parent)
                )
                if not folder:
                    return
                parent = Path(folder)
            if chapter == "line" and not play.playable(self.row()):
                return self.error("当前台词还是空白，请先填写。")
            current = (self.sc()["id"], self.li) if chapter == "line" else self.sc()["id"] if chapter else ""
            if kind == "play" and isinstance(chapter, play.Checkpoint):
                current = chapter
            self.start_job(kind, parent, current)
        except Exception as e:
            self.error(e)

    def start_job(self, kind, parent=None, current=""):
        data = s.trial(self.d) if kind == "play" else copy.deepcopy(self.d)
        self.job = Job((data, self.file.parent, self.sdk, kind, parent, current))
        self.job.note.connect(self.message.setText)
        self.job.finished.connect(self.finished)
        self.pubBtn.setEnabled(False)
        self.playBtn.setEnabled(False)
        self.job.start()

    def finished(self):
        job = self.job
        self.job = None
        job.deleteLater()
        self.pubBtn.setEnabled(True)
        self.playBtn.setEnabled(True)
        if job.failure:
            self.message.setText("操作未完成")
            self.error(job.failure)
        elif job.result:
            self.message.setText("已导出到 " + str(job.result))
            tip = (
                "解压游戏.zip，打开文件夹里的 Game.exe 即可游玩。"
                if job.result.is_file()
                else "用 Pro 打开此目录即可继续编辑。"
            )
            if self.confirm(tip + "\n" + str(job.result) + "\n打开所在文件夹吗？"):
                reveal(job.result.parent if job.result.is_file() else job.result)
        else:
            self.message.setText("试玩已结束    /    改完后按 F5 可再试一次")


def main():
    if getattr(sys, "frozen", False) and sys.platform == "win32":
        import ctypes

        ctypes.windll.kernel32.SetDllDirectoryW(None)
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("YuLen.RpyCraft.Flash")
    app = QApplication(sys.argv)
    app.setApplicationName(PRODUCT)
    app.setApplicationDisplayName(DISPLAY_NAME)
    app.setApplicationVersion(VERSION)
    app.setStyle("Fusion")
    app.setStyleSheet(CSS)
    tr = QTranslator()
    if tr.load("qtbase_zh_CN", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(tr)
    if sys.argv[1:] == ["--version"]:
        if sys.stdout is not None:
            print(DISPLAY_NAME)
        return 0
    win = Studio()
    win.show()
    if len(sys.argv) > 1 and sys.argv[1].lower().endswith(".rpylite"):
        win.load(Path(sys.argv[1]))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
