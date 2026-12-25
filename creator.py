"""Optional tools for directing a line, authoring story rules and trying routes."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDoubleSpinBox,
    QHeaderView,
    QListWidget,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
)

import storyplay as play
import studio as s
from widgets import (
    box,
    btn,
    check,
    combo,
    field,
    hint,
    label,
    rowtag,
    stack,
    title,
    wrap,
)


def amount(value):
    w = QSpinBox()
    w.setRange(-9999, 9999)
    w.setValue(value)
    w.setMinimumWidth(80)
    return w


class CreativeTools:
    slot_id = ""

    def panel_stage(self):
        ch = self.sc()
        row = self.row()
        f = play.inherited(ch, self.li, "stage")

        def set_stage(data):
            if data:
                row["stage"] = data
            else:
                row.pop("stage", None)
            self.slot_id = ""
            self.view("say")
            self.modified()

        def place(total):
            people = sorted(self.d["cast"], key=lambda p: (not bool(p["pic"]), p["id"] != row["who"]))
            if total > len(people):
                self.panel("cast")
                return self.error("角色数量不足，请先在角色页添加人物。")
            # Keep left-to-right order stable when the speaker changes.
            people = sorted(people[:total], key=self.d["cast"].index)
            set_stage(play.template(people))

        self.put(
            box(
                label(f"第 {self.li + 1} 句起", "tag"),
                None,
                btn("本句试玩", lambda: self.play("line"), "mini", "F6"),
            ),
            box(
                *[
                    btn(name, lambda i=i: place(i), "mini")
                    for i, name in enumerate(("单人", "双人", "三人"), 1)
                ]
            ),
            box(
                btn("沿用", lambda: set_stage(None), "mini"),
                btn("跟随发言", lambda: set_stage("auto"), "mini"),
                btn("清场", lambda: set_stage(dict(time=0.25, curve="ease", actors=[], dim=False)), "mini"),
            ),
        )
        if not isinstance(f, dict):
            self.put(hint("跟随发言人"))
        elif not f["actors"]:
            self.put(hint("无人在场"))
        else:
            local = "stage" in row
            if not local:
                self.put(hint("沿用前文"))
            people = {a["id"]: a for a in self.d["cast"]}
            loc = next((v for v in f["actors"] if v["id"] == self.slot_id), f["actors"][0])
            self.slot_id = loc["id"]
            a = people[self.slot_id]

            def select(key):
                self.slot_id = key
                self.panel("stage")

            def set_value(target, k, v, refresh=False):
                actual = play.edit_frame(ch, self.li)
                actual_obj = (
                    actual if target is f else next(x for x in actual["actors"] if x["id"] == self.slot_id)
                )
                actual_obj[k] = v
                self.view("say")
                self.changed(refresh)
                if refresh:
                    self.panel("stage")

            def replace(key):
                actual = play.edit_frame(ch, self.li)
                old = next(x for x in actual["actors"] if x["id"] == self.slot_id)
                old.update(id=key, pose="")
                self.slot_id = key
                self.modified()

            def front():
                actual = play.edit_frame(ch, self.li)
                slots = actual["actors"]
                slots.append(slots.pop(next(i for i, v in enumerate(slots) if v["id"] == self.slot_id)))
                self.modified()

            self.put(
                box(label("在场人物", "tag"), None, btn("移到最前", front, "mini")),
                combo(
                    [(v["id"], f"{people[v['id']]['name']}   /   横向 {v['x']}%") for v in f["actors"]],
                    self.slot_id,
                    select,
                ),
            )
            used = {v["id"] for v in f["actors"] if v is not loc}
            self.put(
                rowtag(
                    "换人",
                    combo([(k, v) for k, v in self.actor_names() if k not in used], self.slot_id, replace),
                )
            )
            if not a["pic"] and not a["poses"]:

                def bind():
                    v = self.choose("pic")
                    if v:
                        a["pic"] = v
                        self.modified()

                self.put(btn("为 " + a["name"] + " 绑定立绘", bind, "main"))
            if a["poses"]:
                self.put(
                    rowtag(
                        "常驻表情",
                        combo(
                            [("", "默认立绘")] + [(path, name) for name, path in a["poses"]],
                            loc["pose"],
                            lambda v: set_value(loc, "pose", v),
                        ),
                    )
                )
                if row["who"] == self.slot_id and row["pose"]:
                    self.put(hint("本句表情优先"))

            for key, name, lo, hi in [
                ("x", "左右", 0, 100),
                ("y", "底边", 20, 180),
                ("height", "高度", 20, 230),
            ]:
                self.slider(loc, key, name, "say", lo, hi, "%", assign=lambda v, k=key: set_value(loc, k, v))
            seconds = QDoubleSpinBox()
            seconds.setRange(0, 8)
            seconds.setSingleStep(0.1)
            seconds.setValue(f["time"])
            seconds.setSuffix(" 秒")
            seconds.valueChanged.connect(lambda v: set_value(f, "time", v))
            self.put(
                rowtag("时长", seconds),
                rowtag("移动方式", combo(play.CURVES, f["curve"], lambda v: set_value(f, "curve", v))),
                check("突出当前说话人", f["dim"], lambda v: set_value(f, "dim", v)),
            )

        self.put(
            5,
            btn("本句换景…", self.scene_dialog),
            rowtag(
                "动效",
                combo(play.EFFECTS, row.get("effect", ""), lambda v: self.prop(row, "effect", v, "say")),
            ),
            btn("语音、音效与音乐", self.effect_dialog),
        )
        if row.get("backdrop") or row.get("cutaway"):
            self.cue(row)

    def stat_dialog(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("故事数值")
        dlg.resize(470, 416)
        table = QTableWidget(0, 2)
        table.setHorizontalHeaderLabels(["名称", "初始值"])
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setSelectionMode(QAbstractItemView.SingleSelection)
        table.verticalHeader().setDefaultSectionSize(42)
        table.setStyleSheet(
            "QTableWidget{background:#181e2a;gridline-color:#334052;} QHeaderView::section{background:#242f43;padding:5px;}"
        )

        def add(name="", initial=0, key=None):
            i = table.rowCount()
            if i >= 32:
                return
            table.insertRow(i)
            item = QTableWidgetItem(name)
            item.setData(Qt.UserRole, key or s.uid())
            table.setItem(i, 0, item)
            table.setCellWidget(i, 1, amount(initial))
            table.setCurrentCell(i, 0)
            if not name:
                table.editItem(item)

        def remove():
            i = table.currentRow()
            if i < 0:
                return
            if play.using(self.d, table.item(i, 0).data(Qt.UserRole)):
                return self.error("已有台词或分支在使用此数值，请先移除对应规则。")
            table.removeRow(i)

        def accept():
            stats = []
            for i in range(table.rowCount()):
                item = table.item(i, 0)
                name = item.text().strip()
                if not name or len(name) > 20 or any(v["name"] == name for v in stats):
                    return self.error("名称请用 1 至 20 个字，不能重复。")
                stats.append(
                    dict(name=name, id=item.data(Qt.UserRole), initial=table.cellWidget(i, 1).value())
                )
            self.d["stats"] = stats
            dlg.accept()

        for v in self.d.get("stats", []):
            add(v["name"], v["initial"], v["id"])

        def romance():
            for p in self.d["cast"]:
                name = p["name"] + "好感"
                if all(table.item(i, 0).text() != name for i in range(table.rowCount())):
                    add(name)

        dlg.setLayout(
            stack(
                title("好感度与剧情数值"),
                hint("双击改名"),
                box(
                    btn("＋ 自定义", add), btn("按角色添加好感", romance), None, btn("移除", remove, "ghost")
                ),
                table,
                box(None, btn("取消", dlg.reject), btn("保存", accept, "main")),
                pad=18,
            )
        )
        if dlg.exec():
            self.modified()

    def rule_dialog(self, mode, index=None):
        if not self.d.get("stats"):
            self.stat_dialog()
            if not self.d.get("stats"):
                return
        c = self.sc()
        old = (
            play.rules(c)[index]
            if mode == "option"
            else self.row()
            if mode == "line"
            else c.get("branch", {})
        )
        choices = [(v["id"], v["name"]) for v in self.d["stats"]]
        dlg = QDialog(self)
        dlg.setWindowTitle(dict(option="选项条件与影响", line="本句改变数值", route="自动分线")[mode])
        dlg.setMinimumWidth(465)
        cond, op, n = old.get("if", ["", ">=", 1])
        change, delta = old.get("add", ["", 1])
        test = combo([("", "无条件")] + choices, cond, lambda _: None)
        sign = combo([(k, k) for k in play.OPS], op, lambda _: None)
        sign.setMinimumWidth(70)
        num = amount(n)
        add = combo([("", "不改变数值")] + choices, change, lambda _: None)
        inc = amount(delta)
        target = combo([("", "结束故事")] + self.chapter_names(), old.get("to", ""), lambda _: None)
        items = []
        if mode != "line":
            items.extend(
                [title("满足条件时显示" if mode == "option" else "满足条件时跳转"), box(test, sign, num)]
            )
        if mode != "route":
            items.extend(
                [
                    title("选择后" if mode == "option" else "显示台词前"),
                    box(add, inc),
                    hint("正数增加，负数减少。"),
                ]
            )
        else:
            items.extend([rowtag("前往", target), hint("未满足时按默认去向继续。无条件会取消自动分线。")])
        dlg.setLayout(
            stack(*items, box(None, btn("取消", dlg.reject), btn("应用", dlg.accept, "main")), pad=20, gap=14)
        )
        if not dlg.exec():
            return
        rule = {}
        if mode != "line" and test.currentData():
            rule["if"] = [test.currentData(), sign.currentData(), num.value()]
        if mode != "route" and add.currentData() and inc.value():
            rule["add"] = [add.currentData(), inc.value()]
        if mode == "option":
            c.setdefault("rules", play.rules(c))[index] = rule
        elif mode == "route":
            if rule:
                c["branch"] = dict(rule, to=target.currentData())
            else:
                c.pop("branch", None)
        elif rule:
            self.row().update(rule)
        else:
            self.row().pop("add", None)
        self.modified()

    def route_test(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("路线试算")
        dlg.resize(798, 545)
        chapters = {c["id"]: c for c in self.d["chapters"]}
        path = []
        history = QListWidget()
        history.setMinimumWidth(190)
        history.setMaximumWidth(248)
        header = title("")
        report = hint("")
        summary = hint("")
        buttons = stack(gap=7)

        def render():
            while buttons.count():
                obj = buttons.takeAt(0).widget()
                if obj:
                    obj.hide()
                    obj.deleteLater()
            current, before = path[-1]
            after = before.copy()
            history.clear()
            for i, (key, _) in enumerate(path):
                history.addItem(f"{i + 1:02d}    " + (chapters[key]["name"] if key else "结束"))
            history.setCurrentRow(len(path) - 1)
            history.scrollToBottom()
            back.setEnabled(len(path) > 1)
            locate.setEnabled(bool(current))
            resume.setEnabled(bool(current) and not self.job)
            if current:
                c = chapters[current]
                for row in c["lines"]:
                    if play.playable(row):
                        play.apply(row, after)
                header.setText(c["name"] or "未命名")
                hidden = []
                for item, r in zip(c["choices"], play.rules(c)):
                    if not play.enabled(r, after):
                        hidden.append("隐藏「" + item[0] + "」  " + play.explain(self.d, {"if": r["if"]}))
                report.setText("\n".join(hidden) if hidden else "")
                for caption, to, values in play.destinations(c, after):
                    name = chapters[to]["name"] if to else "结束"
                    delta = "  ".join(
                        v["name"] + f"{values[v['id']] - after[v['id']]:+d}"
                        for v in self.d.get("stats", [])
                        if values[v["id"]] != after[v["id"]]
                    )
                    action = btn(
                        caption + "    " + delta + "    →    " + name, lambda t=to, a=values: push(t, a)
                    )
                    action.setToolTip(action.text())
                    buttons.addWidget(action)
            else:
                header.setText("已到达结局")
                report.setText("可后退尝试其他选项。")
            summary.setText(
                "     ".join(v["name"] + "   " + str(after[v["id"]]) for v in self.d.get("stats", []))
                or "本工程没有剧情数值。"
            )

        def push(to, values):
            path.append((to, values.copy()))
            render()

        def reset(k):
            path.clear()
            push(k, play.variables(self.d))

        def undo():
            if len(path) > 1:
                path.pop()
                render()

        def locate_now():
            if path[-1][0]:
                self.set_chapter(path[-1][0])
                self.panel("link")
                dlg.accept()

        back = btn("上一步", undo)

        def continue_play():
            chapter, values = path[-1]
            if not chapter:
                return
            dlg.accept()
            self.play(play.Checkpoint(chapter, values.copy()))

        locate = btn("编辑此章", locate_now)
        resume = btn("带入数值试玩", continue_play, "main", "按所选路线进入本章，实机从本章第一句开始。")
        history.itemDoubleClicked.connect(lambda item: rewind(history.row(item)))

        def rewind(i):
            del path[i + 1 :]
            render()

        dlg.setLayout(
            stack(
                box(
                    title("路线试算"),
                    None,
                    btn("从开头", lambda: reset(self.d["chapters"][0]["id"])),
                    btn("从本章", lambda: reset(self.sc()["id"])),
                ),
                box(
                    history, wrap(stack(header, summary, 12, buttons, report, None, pad=18, gap=12), "panel")
                ),
                hint("双击步骤回退"),
                box(back, None, btn("关闭", dlg.reject), locate, resume),
                pad=18,
                gap=12,
            )
        )
        reset(self.d["chapters"][0]["id"])
        dlg.exec()

    def find_text(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("查找与替换")
        dlg.resize(730, 490)
        phrase = field("", placeholder="输入要找的台词文字", limit=300)
        replace = field("", placeholder="替换为…", limit=300)
        who = combo([("*", "所有人"), ("", "旁白")] + self.actor_names(), "*", lambda _: refresh())
        who.setMinimumWidth(125)
        only = check("仅本章", False, lambda _: refresh())
        found = QListWidget()
        found.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        info = hint("")
        items = []

        def refresh():
            items.clear()
            found.clear()
            key = phrase.text()
            for ci, c in enumerate(self.d["chapters"]):
                if only.isChecked() and ci != self.ci:
                    continue
                for li, l in enumerate(c["lines"]):
                    if who.currentData() not in ("*", l["who"]) or key not in l["text"]:
                        continue
                    if not key and who.currentData() == "*":
                        continue
                    items.append((ci, li))
                    a = s.getcast(self.d, l)
                    found.addItem(
                        f"{c['name']}   /   {li + 1}   /   {a['name'] if a else '旁白'}      "
                        + l["text"].replace("\n", "  ")[:130]
                    )
            if items:
                found.setCurrentRow(0)
            info.setText(f"匹配 {len(items)} 句。双击定位，只替换台词文字。")
            batch.setEnabled(bool(items and key))

        def go():
            if found.currentRow() < 0:
                return
            ci, li = items[found.currentRow()]
            self.set_chapter(self.d["chapters"][ci]["id"])
            self.set_line(li)
            dlg.accept()

        def change():
            old = phrase.text()
            new = replace.text()
            if not old or old == new:
                return
            if not self.confirm(f"将匹配的 {len(items)} 句中所有「{old}」替换为「{new}」？可整体撤销。"):
                return
            if not self.commit():
                return
            for ci, li in items:
                l = self.d["chapters"][ci]["lines"][li]
                l["text"] = l["text"].replace(old, new)
            self.modified()
            dlg.accept()

        batch = btn("全部替换", change)
        batch.setEnabled(False)
        phrase.textChanged.connect(refresh)
        found.itemDoubleClicked.connect(lambda _: go())
        dlg.setLayout(
            stack(
                box(phrase, who, only),
                box(replace, batch),
                found,
                info,
                box(None, btn("关闭", dlg.reject), btn("定位到本句", go, "main")),
                pad=17,
            )
        )
        phrase.setFocus()
        dlg.exec()
