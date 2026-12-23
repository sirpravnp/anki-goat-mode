"""Puts a picture of your choice on Anki: the Dock and window icon, and on a Mac the app file itself."""
import hashlib
import os
import re
import subprocess
import sys

from aqt import mw
from aqt.qt import QColor, QIcon, QImage, QPainter, QPainterPath, QRectF, Qt
from PyQt6.QtSvg import QSvgRenderer

# NSWorkspace gives a file a custom icon; an empty image takes it off again
SCRIPT = """function run(argv) {
  ObjC.import('AppKit');
  const image = argv[1] ? $.NSImage.alloc.initWithContentsOfFile(argv[1]) : $();
  return $.NSWorkspace.sharedWorkspace.setIconForFileOptions(image, argv[0], 0);
}"""
original = None


def tile(art, background):
    """1024 px rounded square. art is SVG text (a mascot) or the path of a picture."""
    image = QImage(1024, 1024, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    square = QRectF(100, 100, 824, 824)  # the margin macOS icons leave
    clip = QPainterPath()
    clip.addRoundedRect(square, 185, 185)
    painter.setClipPath(clip)
    if art.lstrip().startswith("<"):
        painter.fillRect(square, QColor(background))
        QSvgRenderer(art.encode()).render(painter, QRectF(192, 252, 640, 520))
    else:
        picture = QImage(art)
        if picture.isNull():
            painter.end()
            return None
        picture = picture.scaled(824, 824, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                 Qt.TransformationMode.SmoothTransformation)
        painter.drawImage(100 - (picture.width() - 824) // 2, 100 - (picture.height() - 824) // 2, picture)
    painter.end()
    return image


def artwork(cfg, mascots, files_dir):
    choice = cfg["icon"]
    if choice == "anki":
        return None
    if choice == "custom":
        path = os.path.join(files_dir, "icon.png")
        return path if os.path.exists(path) else None
    svg = mascots.get(cfg["mascot"] if choice == "mascot" else choice)
    if not svg:
        return None
    colors = {**cfg["colors"]["mascot"], "accent": cfg["colors"]["dark"]["accent"]}
    return re.sub(r"var\(--([\w-]+)\)", lambda m: colors.get(m.group(1), "#888888"), svg)


def app_bundle():
    path = os.path.realpath(sys.executable)
    head, found, _ = path.partition(".app/")
    return head + ".app" if found and sys.platform == "darwin" else None


def set_file_icon(app, picture):
    try:
        done = subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", "-e", SCRIPT, app, picture],
                              capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.stdout.strip() == "true"


def apply(cfg, mascots, files_dir):
    """Returns False only if the Mac refused to change the app file."""
    global original
    if original is None:
        original = mw.app.windowIcon()
    art = artwork(cfg, mascots, files_dir)
    image = tile(art, cfg["colors"]["dark"]["bg"]) if art else None
    saved = os.path.join(files_dir, "icon_applied.png")
    app = app_bundle()
    if image is None:
        mw.app.setWindowIcon(original)
        if app and os.path.exists(saved):  # we set one earlier, so take it off
            if not set_file_icon(app, ""):
                return False
            os.remove(saved)
        return True
    mw.app.setWindowIcon(QIcon(_pixmap(image)))
    if not app:
        return True
    os.makedirs(files_dir, exist_ok=True)
    new = os.path.join(files_dir, "icon_new.png")
    image.save(new)
    # skip when unchanged; an Anki update drops the "Icon\r" file, so then set it again
    if _digest(new) == _digest(saved) and os.path.exists(os.path.join(app, "Icon\r")):
        os.remove(new)
        return True
    if not set_file_icon(app, new):
        os.remove(new)
        return False
    os.replace(new, saved)
    return True


def _pixmap(image):
    from aqt.qt import QPixmap
    return QPixmap.fromImage(image)


def _digest(path):
    if not os.path.exists(path):
        return None
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()
