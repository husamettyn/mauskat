"""The cat maker: colours, coat and shape of your own cat, shown live on the stage above. Cats are saved next to the settings."""
import copy
import os
import random
import re
import urllib.parse

from PySide6.QtCore import QFile, QPointF, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPen
from PySide6.QtWidgets import (QAbstractButton, QButtonGroup, QColorDialog, QComboBox, QFrame, QGridLayout, QHBoxLayout, QInputDialog,
                               QLineEdit, QPushButton, QSlider, QStackedWidget, QVBoxLayout, QWidget)

from .characters import EXTRA, NATURAL, PATTERN, SHAPE, SPECIES, finish, parse, slugify, surprise, text
from .draw import INK
from .settings import CAST, DRAFT, OWN
from .widgets import AMBER, TEAL, label

REPO = "https://github.com/husamettyn/mauskat"
WELLS = (("fur", "Fur"), ("belly", "Belly"), ("mark", "Markings"), ("patch", "Patches"), ("eyes", "Eyes"), ("eyes2", "Other eye"), ("collar", "Collar"), ("horn", "Beak"))
COAT = (("stripes", "Stripes"), ("rings", "Tail rings"), ("mask", "White face"), ("socks", "Socks"), ("patches", "Patches"), ("crown", "Van cap"),
        ("points", "Siamese"), ("spots", "Spots"))
FORM = (("head", "Head"), ("body", "Tummy"), ("ear_length", "Ear length"), ("ear_width", "Ear width"), ("ear_round", "Round ears"),
        ("tail_length", "Tail length"), ("tail_width", "Tail width"), ("tail_fluff", "Fluffy tail"))
TIP_NAMES = dict(mark="Like the markings", belly="Like the belly", none="Like the fur")
ANIMALS = dict(cat="Cat", dog="Dog", fox="Fox", rabbit="Rabbit", seal="Seal", penguin="Penguin")
PLAIN = {"collar": "The collar has nearly the same colour as the fur.", "eyes": "The eyes get lost in the fur."}


class Well(QAbstractButton):
    """A round pot of colour with its name below."""

    def __init__(self, name):
        super().__init__()
        self.colour, self.fg = "#888888", "#ffffff"
        self.setText(name)
        self.setAccessibleName(name + " colour")
        self.setFixedSize(70, 62)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, e):
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        if self.hasFocus() or self.underMouse():
            qp.setPen(QPen(QColor(TEAL if self.hasFocus() else "#7f918b"), 2))
            qp.drawEllipse(QPointF(35, 21), 19.5, 19.5)
        qp.setPen(QPen(INK, 1.4))
        qp.setBrush(QColor(self.colour))
        qp.drawEllipse(QPointF(35, 21), 15.5, 15.5)
        qp.setPen(QColor(self.fg))
        f = self.font()
        f.setPixelSize(12)
        qp.setFont(f)
        qp.drawText(self.rect().adjusted(0, 42, 0, 0), Qt.AlignHCenter | Qt.AlignTop, self.text())


class Chip(QAbstractButton):
    """A coat to start from: half fur, half markings."""

    def __init__(self, coat, name):
        super().__init__()
        self.coat = coat
        self.setFixedSize(26, 30)
        self.setToolTip(name)
        self.setAccessibleName(name)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, e):
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        r = self.rect().adjusted(3, 5, -3, -5)
        qp.setPen(Qt.NoPen)
        for start, k in ((90, "fur"), (270, "mark")):
            qp.setBrush(QColor(self.coat[k]))
            qp.drawPie(r, start * 16, 180 * 16)
        if "patch" in self.coat:
            qp.setBrush(QColor(self.coat["patch"]))
            qp.drawPie(r, 270 * 16, 90 * 16)
        qp.setBrush(Qt.NoBrush)
        lit = self.hasFocus() or self.underMouse()
        qp.setPen(QPen(QColor(AMBER) if lit else INK, 2 if lit else 1.2))
        qp.drawEllipse(r)


CHIPS = ("Ginger", "Ginger and white", "Brown tabby", "Brown tabby and white", "Silver tabby", "Blue", "Blue and white", "Black", "Tuxedo", "Chocolate",
         "Cream", "Calico", "Dilute calico", "Tortoiseshell", "Van, auburn", "Van, black", "White", "Seal point", "Blue point")
assert len(CHIPS) == len(NATURAL["coats"])


class Maker(QWidget):
    edited = Signal()                    # CAST[DRAFT] shows something new
    finished = Signal(str)               # the cat that was saved, or "" when nothing was
    deleted = Signal(str)
    revision = 0

    def __init__(self, portrait):
        super().__init__()
        self.portrait = portrait         # (coat, path): saves a picture of that cat
        self.slug, self.cat, self.filling, self.sure = None, None, False, False
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(10)
        line = QHBoxLayout()
        line.setSpacing(8)
        self.name, self.motto = QLineEdit(), QLineEdit()
        for box, hint, most in ((self.name, "Name", 16), (self.motto, "One line about it", 48)):
            box.setPlaceholderText(hint)
            box.setAccessibleName(hint)
            box.setMaxLength(most)
            box.textEdited.connect(self._typed)
        self.name.setFixedWidth(150)
        self.dice = QPushButton(" Surprise me")
        self.dice.clicked.connect(self.roll)
        line.addWidget(self.name)
        line.addWidget(self.motto, 1)
        line.addWidget(self.dice)
        col.addLayout(line)

        card = QFrame()
        card.setObjectName("card")
        inner = QVBoxLayout(card)
        inner.setContentsMargins(14, 12, 14, 10)
        inner.setSpacing(8)
        segs = QFrame()
        segs.setObjectName("segs")
        row = QHBoxLayout(segs)
        row.setContentsMargins(2, 2, 2, 2)
        row.setSpacing(2)
        self.tabs, self.stack = QButtonGroup(self), QStackedWidget()
        for i, (text_, page) in enumerate((("Colours", self._colours()), ("Coat", self._coat()), ("Shape", self._shape()))):
            b = QPushButton(text_)
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self.tabs.addButton(b, i)
            row.addWidget(b)
            self.stack.addWidget(page)
        self.tabs.button(0).setChecked(True)
        self.tabs.idClicked.connect(self.stack.setCurrentIndex)
        self.issue = label("", "warn", True)       # beside the tabs, so nothing moves when it appears
        self.issue.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        head = QHBoxLayout()
        head.setSpacing(14)
        head.addWidget(segs)
        head.addWidget(self.issue, 1)
        inner.addLayout(head)
        inner.addWidget(self.stack)
        col.addWidget(card)

        col.addStretch()
        foot = QHBoxLayout()
        foot.setSpacing(8)
        self.keep = QPushButton("Save cat")
        self.keep.setObjectName("main")
        self.keep.clicked.connect(self.save)
        self.drop = QPushButton("Cancel")
        self.drop.clicked.connect(lambda: self.close_with(""))
        self.share = QPushButton(" Share on GitHub")
        self.share.setToolTip("Opens GitHub in your browser with the file filled in. Nothing is sent before you press the button there.")
        self.share.clicked.connect(self.send)
        self.bin = QPushButton(" Delete")
        self.bin.clicked.connect(self.remove)
        for b in (self.keep, self.drop, None, self.share, self.bin):
            foot.addWidget(b) if b else foot.addStretch()
        col.addLayout(foot)
        self.calm = QTimer(self, singleShot=True)
        self.calm.setInterval(3000)
        self.calm.timeout.connect(self._doubt)

    # -- the three pages -------------------------------------------------------------
    def _colours(self):
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(6)
        wells = QHBoxLayout()
        wells.setSpacing(0)
        self.wells = {}
        for key, name in WELLS:
            w = self.wells[key] = Well(name)
            w.clicked.connect(lambda _=False, k=key: self.pick(k))
            wells.addWidget(w)
        wells.addStretch()
        col.addLayout(wells)
        col.addWidget(label("Coats of real cats, to start from", "note"))
        chips = QHBoxLayout()
        chips.setSpacing(0)
        self.chips = []
        for coat, name in zip(NATURAL["coats"], CHIPS):
            c = Chip(coat, name)
            c.clicked.connect(lambda _=False, coat=coat: self.wear(coat))
            self.chips.append(c)
            chips.addWidget(c)
        chips.addStretch()
        col.addLayout(chips)
        col.addStretch()
        return page

    def _sliders(self, group, names):
        page = QWidget()
        grid = QGridLayout(page)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(0)
        self.sliders = getattr(self, "sliders", {})
        for i, (key, name) in enumerate(names):
            _, lo, hi = (SHAPE if group == "shape" else PATTERN)[key]
            s = QSlider(Qt.Horizontal)
            s.setRange(0, 100)
            s.setMinimumHeight(34)
            s.setAccessibleName(name)
            s.valueChanged.connect(lambda v, g=group, k=key, lo=lo, hi=hi: self.slide(g, k, lo + (hi - lo) * v / 100))
            self.sliders[group, key] = s, lo, hi
            text_ = label(name)
            text_.setFixedWidth(78)
            grid.addWidget(text_, i // 2, i % 2 * 2 + (i % 2))
            grid.addWidget(s, i // 2, i % 2 * 2 + 1 + (i % 2))
        grid.setColumnMinimumWidth(2, 10)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(4, 1)
        return page

    def _shape(self):
        page = self._sliders("shape", FORM)
        grid = page.layout()
        row = grid.rowCount()
        grid.addWidget(label("Animal"), row, 0)
        self.kind = QComboBox()
        self.kind.setAccessibleName("Animal")
        for k in SPECIES:
            self.kind.addItem(ANIMALS[k], k)
        self.kind.currentIndexChanged.connect(lambda _: self.become(self.kind.currentData()))
        grid.addWidget(self.kind, row, 1)
        return page

    def become(self, species):
        if self.filling or not self.cat:
            return
        self.cat["species"] = species
        self.update_cat()

    def _coat(self):
        page = self._sliders("pattern", COAT)
        grid = page.layout()
        grid.addWidget(label("Tail tip"), 4, 0)
        self.tip = QComboBox()
        self.tip.setAccessibleName("Tail tip")
        for t in ("mark", "belly", "none"):
            self.tip.addItem(TIP_NAMES[t], t)
        self.tip.currentIndexChanged.connect(lambda _: self.slide("pattern", "tail_tip", self.tip.currentData()))
        grid.addWidget(self.tip, 4, 1)
        return page

    # -- editing -----------------------------------------------------------------------
    def begin(self, coat, edit):
        """Starts from the cat called coat; with edit it is changed itself, otherwise a new one is made."""
        self.slug = coat if edit else None
        self.cat = copy.deepcopy({k: CAST[coat][k] for k in ("name", "motto", "author", "species", "colors", "shape", "pattern")})
        if not edit:
            self.cat.update(name="", motto="", author="local")
        self.name.setText(self.cat["name"])
        self.motto.setText(self.cat["motto"])
        self.bin.setVisible(edit)
        self._doubt()
        self.tabs.button(0).setChecked(True)
        self.stack.setCurrentIndex(0)
        self.fill()

    def fill(self):
        self.filling = True
        for (group, key), (s, lo, hi) in self.sliders.items():
            s.setValue(round(100 * (self.cat[group][key] - lo) / (hi - lo)))
        self.tip.setCurrentIndex(self.tip.findData(self.cat["pattern"]["tail_tip"]))
        self.kind.setCurrentIndex(self.kind.findData(self.cat.get("species", "cat")))
        self.filling = False
        self.update_cat()

    def update_cat(self):
        """Shows the draft on the stage and says what still stands in the way of saving it."""
        for k, lead in EXTRA.items():    # a colour nobody chose follows its lead, so a missing one can never stop the maker
            self.cat["colors"].setdefault(k, self.cat["colors"][lead])
        for key, w in self.wells.items():
            w.colour = self.cat["colors"][key]
            w.setVisible(key != "horn" or self.cat.get("species") == "penguin")
            w.update()
        Maker.revision += 1
        c, errors = self.checked()
        if c:
            CAST[DRAFT] = dict(c, slug=DRAFT, rev=Maker.revision)
        note = next((PLAIN[k] for k in PLAIN for e in errors if e.startswith("colors." + k)), "")
        named = len(slugify(self.cat["name"])) > 1
        self.issue.setText(note)
        ready = named and not note and not errors
        for b in (self.keep, self.share):
            b.setEnabled(ready)
        self.keep.setText("Save " + ANIMALS.get(self.cat.get("species"), "cat").lower())
        self.keep.setToolTip("" if named else "Give it a name first")
        self.edited.emit()

    def checked(self):
        c = dict(self.cat, name=self.cat["name"].strip() or "Cat", motto=self.cat["motto"].strip() or "Made at home.")
        return parse(self.slug or "cat", c)

    def _typed(self, _):
        self.cat.update(name=self.name.text(), motto=self.motto.text())
        self.update_cat()

    def slide(self, group, key, value):
        if self.filling or not self.cat:
            return
        self.cat[group][key] = value if isinstance(value, str) else round(value, 2)
        c = self.cat["colors"]
        if key == "patches" and c["patch"] == c["mark"]:       # one colour would not look like patches
            c["patch"] = "#45393a" if c["mark"] != "#45393a" else "#e2914a"
        self.update_cat()

    def paint(self, key, colour):
        c = self.cat["colors"]
        for lead, other in (("eyes", "eyes2"), ("mark", "patch"), ("collar", "horn")):
            if key == lead and c[other] == c[lead]:
                c[other] = colour
        c[key] = colour
        self.cat["colors"] = finish(c) if key == "fur" else c
        self.update_cat()

    def pick(self, key):
        """The system's colour dialog; the cat follows while you try, and gets its old colour back on Cancel."""
        old = dict(self.cat["colors"])
        box = QColorDialog(QColor(old[key]), self)
        box.setWindowTitle(dict(WELLS)[key])
        box.setAttribute(Qt.WA_DeleteOnClose)
        box.currentColorChanged.connect(lambda q: self.paint(key, q.name()))

        def back():
            self.cat["colors"] = old
            self.update_cat()
        box.rejected.connect(back)
        box.open()
        self.box = box

    def wear(self, coat):
        c = {k: v for k, v in coat.items() if k not in ("pattern", "pale")}
        old = self.cat["colors"]
        self.cat["colors"] = finish(dict(old, patch=c["mark"], **c) if "patch" not in c else dict(old, **c))
        self.cat["pattern"] = dict({k: v[0] for k, v in PATTERN.items()}, tail_tip="mark")
        self.cat["pattern"].update(coat["pattern"])
        self.fill()

    def roll(self):
        old = self.cat["colors"]
        colors, self.cat["shape"], self.cat["pattern"] = surprise(random)
        for k, lead in EXTRA.items():    # surprise() leaves out what it does not choose: those follow their colour, or keep yours
            colors.setdefault(k, colors[lead] if old.get(k, old[lead]) == old[lead] else old[k])
        self.cat["colors"] = colors
        self.fill()

    # -- keeping it ----------------------------------------------------------------------
    def _file(self, slug, end=".json"):
        return os.path.join(OWN, slug + end)

    def save(self):
        c, errors = self.checked()
        base = slug = self.slug or slugify(self.cat["name"])
        n = 2
        while not self.slug and (slug in CAST or os.path.exists(self._file(slug))):
            slug, n = f"{base[:20].rstrip('-')}-{n}", n + 1
        c, errors = parse(slug, {k: v for k, v in c.items() if k != "slug"})
        if errors:
            return
        try:
            os.makedirs(OWN, exist_ok=True)
            with open(self._file(slug) + ".tmp", "w", encoding="utf-8") as f:
                f.write(text(c))
            os.replace(self._file(slug) + ".tmp", self._file(slug))
        except OSError as e:
            self.issue.setText(f"Could not be saved: {e.strerror}")
            return
        CAST[slug] = dict(c, rev=Maker.revision)
        self.portrait(slug, self._file(slug, ".png"))
        self.close_with(slug)

    def close_with(self, slug):
        self.finished.emit(slug)

    def _doubt(self):
        self.sure = False
        self.bin.setText(" Delete")

    def remove(self):
        if not self.sure:                # the second click means it
            self.sure = True
            self.bin.setText(" Really delete?")
            self.calm.start()
            return
        for end in (".json", ".png"):
            path = self._file(self.slug, end)
            if os.path.exists(path) and not QFile.moveToTrash(path):
                os.remove(path)
        self.deleted.emit(self.slug)

    def send(self):
        ask, name = "Your GitHub user name, shown under your cat:", "" if self.cat["author"] == "local" else self.cat["author"]
        while True:
            name, ok = QInputDialog.getText(self, "Share on GitHub", ask, QLineEdit.Normal, name)
            name = name.strip().lstrip("@")
            if not ok:
                return
            if re.match(r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\Z", name) and len(name) < 40:
                break
            ask = "GitHub names have only letters, digits and dashes. Try again:"
        self.cat["author"] = name
        c, _ = self.checked()
        slug = slugify(c["name"])
        QDesktopServices.openUrl(QUrl.fromEncoded(
            f"{REPO}/new/main/characters?filename={slug}.json&value={urllib.parse.quote(text(c))}".encode()))
