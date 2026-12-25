"""Layout and interaction for the Flash stage."""

from functools import lru_cache

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QImage,
    QImageReader,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QWidget

import layouts
import placement as P
import rpc_templates as art
import storyplay as play
import studio as s


def tone(v):
    return QColor(v)


def font(px, bold=False, family="Microsoft YaHei UI"):
    f = QFont(family)
    f.setPixelSize(px)
    if bold:
        f.setWeight(QFont.Weight.DemiBold)
    return f


def roundpath(r, n=10):
    path = QPainterPath()
    path.addRoundedRect(r, n, n)
    return path


@lru_cache(15)
def readImage(path):
    reader = QImageReader(str(path))
    size = reader.size()
    if size.width() > 1800 or size.height() > 1600:
        reader.setScaledSize(size.scaled(1800, 1600, Qt.KeepAspectRatio))
    return reader.read()


@lru_cache(10)
def sprite(path, ref, light):
    im = readImage(path)
    if im.isNull():
        return im
    if ref in play.PORTRAITS:
        im = im.copy(*play.PORTRAITS[ref])
    if light < 1.0:
        # Shade the portrait itself. Reducing opacity reveals scenery through the actor.
        im = im.convertToFormat(QImage.Format_ARGB32_Premultiplied)
        painter = QPainter(im)
        painter.setCompositionMode(QPainter.CompositionMode_SourceAtop)
        painter.fillRect(im.rect(), QColor(0, 0, 0, round((1 - light) * 255)))
        painter.end()
    return im


def crop(p, img, r):
    if img.isNull():
        return
    ratio = max(r.width() / img.width(), r.height() / img.height())
    w = r.width() / ratio
    h = r.height() / ratio
    p.drawImage(r, img, QRectF((img.width() - w) / 2, (img.height() - h) / 2, w, h))


@lru_cache(8)
def skin(spec, view, role):
    import json

    o = json.loads(spec)
    im = (
        art.garden.sheet(art, o, view, 1280, 720, role)
        if art.garden.active(o)
        else art.render_ui(o, view, 1280, 720, role)
    )
    return QImage(im.tobytes(), 1280, 720, QImage.Format_RGBA8888).copy()


@lru_cache(20)
def family(path):
    i = QFontDatabase.addApplicationFont(str(path))
    return QFontDatabase.applicationFontFamilies(i)[0] if i >= 0 else "Microsoft YaHei UI"


def draw(p, r, label, size, color="#FFFFFF", bold=False, align=Qt.AlignCenter, face="Microsoft YaHei UI"):
    p.setFont(font(size, bold, face))
    p.setPen(tone(color))
    p.drawText(r, int(align | Qt.TextWordWrap), label)


class Book(QWidget):
    picked = Signal(str)

    def __init__(self, k, compact=False):
        super().__init__()
        self.key = k
        self.selected = False
        self.compact = compact
        self.setMinimumSize(131, 79) if compact else self.setMinimumSize(173, 122)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(art.THEMES[k][1])
        self.setAccessibleName(art.THEMES[k][0])
        self.setFocusPolicy(Qt.StrongFocus)

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.picked.emit(self.key)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Space, Qt.Key_Return):
            self.picked.emit(self.key)
        else:
            super().keyPressEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        w = self.width()
        h = self.height()
        r = QRectF(3, 3, w - 6, h - 6)
        path = roundpath(r, 12)
        p.setClipPath(path)
        crop(p, readImage(s.media(s.HERE, self.key)), r)
        fade = QLinearGradient(0, h * 0.26, 0, h)
        fade.setColorAt(0, tone("#00111720"))
        fade.setColorAt(0.66, tone("#9c091221"))
        fade.setColorAt(1, tone("#fa091221"))
        p.fillRect(r, fade)
        title = art.THEMES[self.key][0]
        if self.compact:
            draw(
                p, QRectF(13, h - 37, w - 21, 31), title, 16, "#ffffff", True, Qt.AlignLeft | Qt.AlignVCenter
            )
        else:
            draw(
                p, QRectF(19, h - 70, w - 38, 36), title, 21, "#ffffff", True, Qt.AlignLeft | Qt.AlignVCenter
            )
            draw(
                p,
                QRectF(20, h - 36, w - 28, 21),
                art.THEMES[self.key][1].split("·")[-1].split("/")[0].strip(),
                12,
                "#e5eef4",
                False,
                Qt.AlignLeft | Qt.AlignVCenter,
            )
        if self.selected:
            p.setPen(Qt.NoPen)
            p.setBrush(tone("#83ecd4"))
            p.drawEllipse(QPointF(w - 27, 27), 12, 12)
            p.setPen(QPen(tone("#132934"), 2.3, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(w - 33, 27, w - 29, 31)
            p.drawLine(w - 29, 31, w - 21, 22)
        p.setClipping(False)
        if self.selected or self.underMouse() or self.hasFocus():
            p.setPen(QPen(tone("#84efd5" if self.selected else "#c8d3e6"), 3 if self.selected else 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)


@lru_cache(96)
def patch(spec, kind, w, h, hot):
    import json

    im = art.garden.tile(json.loads(spec), kind, w, h, hot)
    return QImage(im.tobytes(), w, h, QImage.Format_RGBA8888).copy()


class Stage(QWidget):
    moved = Signal(bool)

    def __init__(self, host, readonly=False):
        super().__init__()
        self.host = host
        self.view = "say"
        self.drag = None
        self.sprites = []
        self.bounds = QRectF()
        self.setMinimumHeight(163)
        self.setToolTip("在对白画面中拖动立绘，滚轮调整大小。支持拖入图片。")
        self.setAcceptDrops(not readonly)
        if readonly:
            self.setToolTip("根据所选场景和界面搭配预览。")
            self.setAttribute(Qt.WA_TransparentForMouseEvents)

    def rect_stage(self):
        w = min(self.width() - 6, (self.height() - 6) * 16 / 9)
        h = w * 9 / 16
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def solo(self):
        return (
            self.view == "say"
            and getattr(self.host, "tab", "") == "cast"
            and getattr(self.host, "cast_solo", True)
            and bool(self.host.d["cast"])
        )

    def actor(self):
        if self.solo():
            return self.host.d["cast"][self.host.ai]
        if self.view == "say":
            return s.getcast(self.host.d, self.host.row())

    def hit(self, point):
        for rect, key, image in reversed(self.sprites):
            if rect.contains(point):
                u = int((point.x() - rect.left()) / rect.width() * image.width())
                v = int((point.y() - rect.top()) / rect.height() * image.height())
                if image.valid(u, v) and image.pixelColor(u, v).alpha() > 18:
                    return key

    def target(self, point, edit=True):
        key = self.hit(point)
        if not key:
            return
        if self.solo():
            return self.actor()
        frame = (
            play.edit_frame(self.host.sc(), self.host.li)
            if edit
            else play.inherited(self.host.sc(), self.host.li, "stage")
        )
        if isinstance(frame, dict):
            self.host.slot_id = key
            return next((loc for loc in frame["actors"] if loc["id"] == key), None)
        return self.actor()

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        actor = self.target(e.position(), False)
        if actor:
            self.drag = (e.position(), actor, actor["x"], actor["y"])
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self.drag:
            origin, a, x, y = self.drag
            delta = e.position() - origin
            r = self.rect_stage()
            if (
                abs(delta.x()) * 200 < r.width()
                and abs(delta.y()) * 200 < r.height()
                and a["x"] == x
                and a["y"] == y
            ):
                return
            if self.host.slot_id and not self.host.row().get("stage"):
                a = self.target(origin)
                if not a:
                    return
                self.drag = (origin, a, x, y)
            a["x"] = max(0, min(100, x + round(delta.x() * 100 / r.width())))
            a["y"] = max(20, min(180, y + round(delta.y() * 100 / r.height())))
            self.moved.emit(False)
            self.update()
        else:
            self.setCursor(Qt.OpenHandCursor if self.hit(e.position()) else Qt.ArrowCursor)

    def mouseReleaseEvent(self, e):
        if self.drag:
            self.drag = None
            self.moved.emit(True)
            self.update()

    def wheelEvent(self, e):
        actor = self.target(e.position())
        if actor and e.angleDelta().y():
            actor["height"] = max(20, min(230, actor["height"] + (4 if e.angleDelta().y() > 0 else -4)))
            self.moved.emit(True)
            self.update()
            e.accept()
        else:
            e.ignore()

    def component(self, point):
        r = self.rect_stage()
        pt = (point - r.topLeft()) * (1280 / r.width())
        actor = self.actor()
        role = self.host.d["cast"].index(actor) % 2 if actor else 0
        o = s.opts(self.host.d)
        if not art.garden.active(o):
            return "panel" if self.view == "say" else "surface"
        return P.hit(art, o, self.view, role, len(self.host.sc()["choices"]) or 2, (pt.x(), pt.y()))

    def texture_hit(self, point):
        key = self.component(point)
        if key == "grid" and self.view == "slots" and getattr(self, "hot", "") != "grid":
            r = self.rect_stage()
            pt = (point - r.topLeft()) * (1280 / r.width())
            left, top, gap, b, h = art.slot_rect(s.opts(self.host.d), 1280, 720)
            col, x = divmod(pt.x() - left, b + gap)
            row, y = divmod(pt.y() - top, h + gap)
            if (col > 0 or row > 0) and x < b and y < h:
                return "grid_empty"
        return key

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and e.mimeData().urls()[0].isLocalFile():
            e.acceptProposedAction()

    def dropEvent(self, e):
        if not e.mimeData().hasUrls():
            return
        self.host.drop(e.mimeData().urls()[0].toLocalFile(), self.texture_hit(e.position()))
        e.acceptProposedAction()

    def mouseDoubleClickEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        self.drag = None
        self.unsetCursor()
        if self.view == "say" and not hasattr(self.host, "editor") and self.hit(e.position()):
            return
        self.host.edit_at(self.texture_hit(e.position()), e.position())

    def contextMenuEvent(self, e):
        self.host.edit_at(self.component(e.pos()), e.pos(), True)

    def paintEvent(self, e):
        p = QPainter(self)
        self.paint_error = None
        try:
            self.paint(p)
        except Exception as err:
            self.paint_error = str(err)
            p.resetTransform()
            p.setClipping(False)
            draw(p, QRectF(self.rect()).adjusted(14, 4, -14, -4), "预览暂不可用\n" + str(err), 13, "#f2ad99")
        finally:
            p.end()

    def paint(self, p):
        import json

        d = self.host.d
        if not d:
            return
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r = self.rect_stage()
        p.setClipPath(roundpath(r, 9))
        p.translate(r.x(), r.y())
        k = r.width() / 1280
        p.scale(k, k)
        v = self.view
        chapter = self.host.sc()
        row = self.host.row()
        root = self.host.file.parent
        o = s.opts(d)
        actor = self.actor()
        role = 1 if actor and d["cast"].index(actor) % 2 else 0
        fontfile = (
            s.media(root, d["font"], "font")
            if d["font"]
            else self.host.sdk / "sdk-fonts/SourceHanSansLite.ttf"
        )
        face = family(fontfile) if fontfile.is_file() else "Microsoft YaHei UI"
        idx = getattr(self.host, "li", 1)
        if v == "choice":
            idx = next(
                (i for i in range(len(chapter["lines"]) - 1, -1, -1) if play.playable(chapter["lines"][i])),
                0,
            )
        bg = (
            play.bg(d, chapter, idx)
            if v in ("say", "choice")
            else d["cover"] or d.get("background") or d["theme"]
        )
        surface = P.get(o, v, "surface")
        loading = v == "slots" and getattr(self, "loading", False)
        bg = (surface.get("load") if loading else "") or surface.get("idle") or bg
        crop(p, readImage(s.media(root, bg)), QRectF(0, 0, 1280, 720))
        self.sprites = []
        if v in ("say", "choice"):
            frame = play.inherited(chapter, idx, "stage")
            scene_row = row if v == "say" else chapter["lines"][idx]
            if scene_row.get("empty_shot") and not scene_row["text"].strip():
                frame = {"actors": [], "dim": False}
            if self.solo():
                frame = None
                if actor["id"] != row["who"]:
                    scene_row = s.line(actor["id"], actor["name"])
            for person, loc, ref, alpha in play.arrangement(d, scene_row, frame):
                if not ref:
                    continue
                im = sprite(s.media(root, ref), ref, alpha)
                if person.get("mirror"):
                    im = im.mirrored(True, False)
                if im.isNull():
                    continue
                h = loc["height"] * 7.2
                w = h * im.width() / im.height()
                area = QRectF(loc["x"] * 12.8 - w / 2, loc["y"] * 7.2 - h, w, h)
                if v == "say":
                    self.sprites.append((p.worldTransform().mapRect(area), person["id"], im))
                p.drawImage(area, im)
        if v == "say" and not self.solo() and not row["text"].strip() and play.playable(row):
            return
        # Only layout and color affect the painted surfaces.
        o["title"] = ""
        # Do not invalidate the bitmap cache on edits to text, names or font.
        garden = art.garden.active(o)
        if garden:
            for attr in ("names", "colors"):
                o[attr] = ["", ""]
        if not actor and v == "say" and not garden:
            x, y, b, t = art.dialogue(o, role)
            box = art.skin.paint(o, art.palette(o), "say", b, t, art.translucent(o["panel"], o["say_alpha"]))
            p.drawImage(x, y, QImage(box.tobytes(), b, t, QImage.Format_RGBA8888).copy())
        spec = json.dumps({k: val for k, val in o.items() if k != "ui"})

        def tile(kind, b, h, hot=False):
            return patch(spec, kind, b, h, hot)

        def texture(ref):
            if ref:
                return readImage(s.media(root, ref))

        def image(k, hot=False):
            item = P.get(o, v, k)
            ref = (item.get("hover") if hot else "") or item.get("idle")
            if ref:
                return readImage(s.media(root, ref))

        base = dict(o)
        if garden:
            base["ui"] = {v: {k: P.get(o, v, k) for k in ("surface", "panel", "quick")}}
        layer = skin(json.dumps(base, ensure_ascii=False), v, role if art.talk_layout(o) == "message" else 0)
        if v == "say" and not actor and not garden:
            # Hide the nameplate without hiding the quick menu.
            if o["quick"]:
                y = 638 if art.talk_layout(o) in ("caption", "message") else 10
                p.drawImage(QRectF(748, y, 532, 52), layer, QRectF(748, y, 532, 52))
        elif v != "choice":
            p.drawImage(0, 0, layer)
        if garden and v == "say":
            for k, rec in (("panel", art.dialogue(o, role)), ("quick", P.rect(o, v, "quick", P.QUICK))):
                if k == "quick" and not o["quick"]:
                    continue
                if im := image(k):
                    p.drawImage(QRectF(*rec), im)
        if v == "choice":
            choices = chapter["choices"]
            if not choices:
                draw(p, QRectF(240, 302, 800, 112), "本章未添加选项", 30, "#ffffff", True)
                return
            base_choice = art.choice_rect(o)
            x, y, b, h = P.choice(o, len(choices), base_choice)
            gap = o["choice_gap"]
            for i, (title, to) in enumerate(choices):
                rect = QRectF(x, y + i * (gap + h), b, h)
                if garden:
                    hot = getattr(self, "hot", "") == "choice"
                    p.drawImage(rect, image("choice", hot) or tile("choice", b, h, hot))
                else:
                    p.drawImage(rect, layer, QRectF(*base_choice))
                draw(
                    p,
                    rect.adjusted(50, 0, -50, 0),
                    title,
                    o["choice_size"],
                    P.get(o, v, "choice").get("color", o["text"]),
                    face=face,
                )
            return
        if v == "slots":
            x, y, g, b, h = art.slot_rect(o, 1280, 720)
            for i in range(o["rows"] * o["cols"]):
                left = x + (i % o["cols"]) * (g + b)
                top = y + (i // o["cols"]) * (g + h)
                if garden:
                    hot = getattr(self, "hot", "") == "grid"
                    cell = P.get(o, "slots", "grid")
                    ref = (
                        (cell.get("hover") if hot else "")
                        or (cell.get("empty") if i > 0 else "")
                        or cell.get("idle")
                    )
                    p.drawImage(QRectF(left, top, b, h), texture(ref) or tile("slot", b, h, hot))
                    f = layouts.details(o, b, h, 1)
                    dark = layouts.style(o, "slots") == "star"
                    fg = o["accent"] if dark else art.garden.PALETTES[o["ornament"]][4]

                    fg = cell.get(
                        "color", "#ffffff" if any(cell.get(a) for a in ("idle", "hover", "empty")) else fg
                    )

                    def stamp(name, value, color=fg):
                        cx, cy = f[name]
                        if any(cell.get(a) for a in ("idle", "hover", "empty")):
                            for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                                draw(
                                    p,
                                    QRectF(left + cx - 83 + dx, top + cy - 17 + dy, 166, 34),
                                    value,
                                    f["size"],
                                    "#13202c",
                                    face=face,
                                )
                        draw(
                            p,
                            QRectF(left + cx - 83, top + cy - 17, 166, 34),
                            value,
                            f["size"],
                            color,
                            face=face,
                        )

                    if cell.get("showIndex", True):
                        stamp("num", "%02d" % (i + 1))
                    if i == 0:
                        xx, yy, pw, ph = f["shot"]
                        shot = cell.get("showShot", True)
                        if shot:
                            snap = readImage(s.media(root, play.bg(d, chapter, idx)))
                            ratio = min(pw / snap.width(), ph / snap.height())
                            shotrect = QRectF(0, 0, snap.width() * ratio, snap.height() * ratio)
                            shotrect.moveCenter(QPointF(left + xx + pw / 2, top + yy + ph / 2))
                            p.drawImage(shotrect, snap)
                        fmt = P.FORMATS.get(cell.get("date", "short"))
                        if fmt:
                            from datetime import datetime

                            stamp(
                                "time",
                                datetime(2026, 4, 12, 16, 25, 8).strftime(fmt),
                                cell.get(
                                    "color",
                                    "#ffffff"
                                    if dark or any(cell.get(a) for a in ("idle", "hover", "empty"))
                                    else o["panel"],
                                ),
                            )
                        if cell.get("showNote", f["side"]):
                            count = max(3, f.get("note_width", pw) // f["size"] - 1)
                            note = chapter["name"][:count]
                            if f["side"]:
                                stamp("note", note)
                            else:
                                draw(
                                    p,
                                    QRectF(left, top + (yy + ph - f["size"] if shot else h / 2) - 16, b, 32),
                                    note,
                                    f["size"],
                                    "#ffffff" if shot else fg,
                                    face=face,
                                )
                        if cell.get("showLatest", True):
                            draw(
                                p,
                                QRectF(left + xx, top + yy + 2, pw - 5, 26),
                                cell.get("latestLabel") or "最新",
                                f["size"],
                                o["accent"],
                                True,
                                Qt.AlignRight | Qt.AlignTop,
                                face,
                            )
                    elif cell.get("showEmpty", True):
                        stamp("empty", cell.get("emptyLabel") or "空白存档")
                else:
                    draw(p, QRectF(left + 12, top + 8, 44, 26), str(i + 1), 18, o["accent"], True, face=face)
                    draw(
                        p,
                        QRectF(left, top + h - 41, b, 30),
                        "空白存档",
                        min(18, round(h * 0.14)),
                        "#ffffff",
                        face=face,
                    )
        items = P.adjusted(art, o, v, role) if garden else (("", it) for it in art.plan(o, v, role))
        for key, (typ, x, y, b, h, label, fg, bg, size, _) in items:
            if garden:
                if v == "slots" and key == "title":
                    label = P.heading(o, loading)
                selected = v == "slots" and bg == "page" and (key == getattr(self, "marked", "element2"))
                hot = getattr(self, "hot", "") == key or selected
                if typ == "button":
                    im = (texture(P.get(o, v, key).get("selected")) if selected else None) or image(key, hot)
                    p.drawImage(QRectF(x, y, b, h), im or tile(bg, b, h, hot))
                    if hot:
                        fg = "#ffffff"
                    if im and P.get(o, v, key).get("artonly"):
                        continue
                if typ == "bar":
                    spec_bar = P.get(o, v, key)
                    for attr, kind, xx, ww in (
                        ("idle", "track0", x, b),
                        ("filled", "track", x, round(b * 0.6)),
                        ("thumb", "thumb", x + round(b * 0.6) - h // 2, h),
                    ):
                        p.drawImage(QRectF(xx, y, ww, h), texture(spec_bar.get(attr)) or tile(kind, ww, h))
                if v == "main" and typ == "text":
                    logo = image(key)
                    if logo:
                        scale = min(b / logo.width(), h / logo.height())
                        r = QRectF(0, 0, logo.width() * scale, logo.height() * scale)
                        r.moveCenter(QPointF(x + b / 2, y + h / 2))
                        p.drawImage(r, logo)
                        continue
            if typ in ("box", "name"):
                continue
            align = Qt.AlignLeft | Qt.AlignTop
            if typ == "who":
                if not actor:
                    continue
                label = actor["name"]
                fg = actor["color"]
            if typ == "what":
                label = (s.pages(o, row) or ["…"])[0]
                if self.solo() and actor["id"] != row["who"]:
                    label = "……"
            if typ == "button":
                align = Qt.AlignCenter
                if garden and bg.startswith("main") and layouts.style(o, "main") == "sun":
                    y += 21
                if garden and bg.startswith("quick"):
                    x += 10
                if garden and bg == "progress":
                    x += 6
                if garden and v == "slots" and label == "1":
                    fg = "#FFFFFF"
            if garden and v == "main" and typ == "text":
                align = Qt.AlignCenter
            if garden and typ == "bar":
                continue
            if typ == "text" and v == "main":
                label = d["title"]
                size = art.title_size(o, label)
            if typ == "bar":
                p.fillRect(QRectF(x, y, b, h), tone(bg))
                p.fillRect(QRectF(x, y, b * 0.65, h), tone(fg))
                continue
            if (
                garden
                and typ == "text"
                and v in ("slots", "prefs")
                and (surface.get("idle") or surface.get("load"))
            ):
                fg = P.get(o, v, key).get("color", "#ffffff")
                for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                    draw(p, QRectF(x + dx, y + dy, b, h), label, size, "#13202c", False, align, face)
            draw(p, QRectF(x, y, b, h), label, size, fg, False, align, face)
