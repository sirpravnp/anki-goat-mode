"""Anki Goat Mode: a configurable look for Anki. Settings: Tools > Theme settings."""
import json
import os
from urllib.parse import quote

from aqt import gui_hooks, mw
from aqt.qt import QAction, QFontDatabase, QTimer
from aqt.theme import theme_manager
from aqt.utils import tooltip

from . import icon, stats

HERE = os.path.dirname(__file__)
MCP = "ankimcp-status"
EASES = {4: "Easy", 3: "Good", 2: "Hard", 1: "Again"}
# name: (tooltip, label)
BUTTONS = {"home": ("Home (D)", "Home"), "add": ("Add cards (A)", "Add"), "browse": ("Browse (B)", "Browse"),
           "deep": ("Deep review (Ctrl+Shift+D)", "Deep"), "stats": ("Stats (T)", "Stats"), "mcp": ("AnkiMCP status", "AnkiMCP"), "theme": ("Light / dark", "Theme"),
           "sync": ("Sync (Y)", "Sync")}
SCREENS = {"DeckBrowser", "Overview", "Reviewer", "TopToolbar", "BottomToolbar",
           "DeckBrowserBottomBar", "OverviewBottomBar", "ReviewerBottomBar"}
POSITIONS = ("left", "right", "top", "bottom")
answers = []  # shortcut: undo does not take an answer back out


def defaults():
    with open(os.path.join(HERE, "config.json"), encoding="utf-8") as f:
        return json.load(f)


def config():
    """Your settings over the defaults, so a partly edited "colors" still works."""
    def merge(base, over):
        if isinstance(base, dict) and isinstance(over, dict):
            return {**base, **{k: merge(base.get(k), v) for k, v in over.items()}}
        return base if over is None else over

    return merge(defaults(), mw.addonManager.getConfig(__name__) or {})


def read(*parts):
    """A file from the add-on; your copy in user_files wins."""
    path = os.path.join(HERE, "user_files", *parts)
    if not os.path.exists(path):
        path = os.path.join(HERE, *parts)
    with open(path, encoding="utf-8") as f:
        return f.read()


def js(value):
    return json.dumps(value).replace("<", "\\u003c")


def style(text):
    return "<style>" + text + "</style>"


# ---- your font files ----

FONTS = os.path.join(HERE, "user_files", "fonts")
# "Name-Bold.ttf" is the bold of "Name"
FACES = {"Regular": (400, "normal"), "Medium": (500, "normal"), "Bold": (700, "normal"),
         "Italic": (400, "italic"), "BoldItalic": (700, "italic")}


def font_files():
    names = os.listdir(FONTS) if os.path.isdir(FONTS) else []
    return sorted(n for n in names if n.lower().endswith((".ttf", ".otf", ".woff", ".woff2")))


def font_faces():
    css = ""
    for name in font_files():
        stem = os.path.splitext(name)[0]
        family, _, face = stem.rpartition("-")
        if face not in FACES:
            family, face = stem, "Regular"
        weight, slant = FACES[face]
        css += (f'@font-face {{ font-family: {js(family)}; src: url("/_addons/{__name__}/user_files/fonts/{quote(name)}"); '
                f"font-weight: {weight}; font-style: {slant}; }}")
    return css


def load_fonts():
    """Lets Anki's own windows use them too."""
    for name in font_files():
        QFontDatabase.addApplicationFont(os.path.join(FONTS, name))


# ---- colors and light/dark ----

def grain():
    def noise(frequency, matrix, size):
        return ('url("data:image/svg+xml,%3Csvg xmlns=\'http://www.w3.org/2000/svg\' '
                f"width='{size}' height='{size}'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' "
                f"baseFrequency='{frequency}' numOctaves='2' stitchTiles='stitch'/%3E%3CfeColorMatrix values='{matrix}'/%3E"
                "%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E\")")

    return ",".join([noise(".9", "0 0 0 0 .42 0 0 0 0 .36 0 0 0 0 .3 0 0 0 .14 0", 220),
                     noise("1.15", "0 0 0 0 .3 0 0 0 0 .25 0 0 0 0 .2 1.5 0 0 0 -.72", 300)])


def variables(cfg):
    def block(selector, values):
        return selector + " {" + "".join(f"--{k}: {v};" for k, v in values.items()) + "}"

    paper = (grain() + "," if cfg["grain"] else "") + "var(--bg)"
    colors = cfg["colors"]
    return (block(":root", {**colors["dark"], **colors["mascot"], "font": cfg["font"], "grain": paper})
            + block(":root.ak-light", colors["light"]))


def is_light():
    fallback = not theme_manager.night_mode
    return mw.col.get_config("ak_light", fallback) if mw.col else fallback


def mode_script():
    return """
window.akMode = light => {
  window.akLight = light;
  const root = document.documentElement;
  root.classList.toggle("ak-light", light);
  root.classList.toggle("night-mode", !light);
  if (document.body) ["nightMode", "night_mode"].forEach(c => document.body.classList.toggle(c, !light));
};
akMode(%s);
document.addEventListener("DOMContentLoaded", () => akMode(window.akLight));
""" % js(is_light())


def sync_mode():
    for web in (mw.web, mw.toolbar.web, mw.bottomWeb):
        web.eval(f"window.akMode && akMode({js(is_light())})")


def toggle_theme():
    mw.col.set_config("ak_light", not is_light())
    sync_mode()


# ---- pieces of the page ----

def shared_head(cfg):
    hidden = "".join(f"{selector} {{ display: none !important; }}" for selector in cfg["hide"])
    return (style(font_faces() + variables(cfg) + read("web", "theme.css") + hidden) + "<script>" + mode_script() + "</script>")


def mascots():
    """Name to SVG: the built-in animals, plus your own user_files/mascot.svg as "custom"."""
    folder = os.path.join(HERE, "mascots")
    found = {n[:-4]: read("mascots", n) for n in sorted(os.listdir(folder)) if n.endswith(".svg")}
    if os.path.exists(os.path.join(HERE, "user_files", "mascot.svg")):
        found["custom"] = read("mascot.svg")
    return found


def mascot():
    found = mascots()
    return found.get(config()["mascot"], found["elephant"]).strip()


def mascot_css():
    return read("web", "mascot.css")


def sidebar(cfg, studying):
    links = mw.toolbar.link_handlers
    keys = [k for k in cfg["sidebar"] if k in BUTTONS and (k != "home" or studying) and (k != "mcp" or MCP in links)]
    if not keys:
        return ""
    buttons = "".join(
        f'<button id="ak-{k}" aria-label="{BUTTONS[k][1]}" title="{BUTTONS[k][0]}" '
        f'onclick="this.blur(); pycmd(\'ak_nav:{k}\')">{read("icons", k + ".svg").strip()}<span>{BUTTONS[k][1]}</span></button>'
        for k in keys)
    position = cfg["sidebar_position"]
    return style(read("web", "sidebar.css")) + f'<nav class="ak-side ak-{position if position in POSITIONS else "left"}">{buttons}</nav>'


def add_theme(web_content, context):
    name = type(context).__name__
    if name not in SCREENS:
        return
    cfg = config()
    web_content.head += shared_head(cfg)
    if name in ("DeckBrowser", "Overview", "Reviewer"):
        web_content.body += sidebar(cfg, name != "DeckBrowser")
    if name == "Reviewer":
        web_content.head += style(read("web", "cards.css") + mascot_css())
    elif name == "DeckBrowser":
        web_content.head += style(read("web", "home.css") + mascot_css())
    elif name == "TopToolbar" and cfg["sidebar"]:
        web_content.head += style(".hitem { display: none !important; } .header, .toolbar "
                                  "{ background: transparent !important; border: 0 !important; box-shadow: none !important; }")


def center_question(text, card, kind):
    return f'<div class="ak-q"><div>{text}</div></div>' if kind == "reviewQuestion" else text


# ---- home screen ----

def main_decks(every, cfg):
    """Decks the home screen counts, and the ones you pinned there with +."""
    names = cfg["main_decks"]
    found = [d for d in every if d.name in names]
    if not found:  # nothing chosen (or a typo): every top-level deck
        return [d for d in every if "::" not in d.name], [], []
    saved = set(mw.col.get_config("ak_pinned", []))
    pinned = [d for d in every if d.id in saved and d not in found]
    return found + pinned, pinned, found


def home(deck_browser, content):
    cfg = config()
    every = mw.col.decks.all_names_and_ids()
    roots, pinned, fixed = main_decks(every, cfg)

    def subtree(decks):
        return [str(d.id) for d in every if any(d.name == r.name or d.name.startswith(r.name + "::") for r in decks)]

    ids = {d.id for d in roots}
    share = stats.progress(ids) if ids else 0
    cards = stats.today_count()
    mood = "sleep" if not cards else "happy" if share >= 1 else "awake"
    data = {"keep": subtree(roots), "fixed": subtree(fixed or roots), "pinned": [str(d.id) for d in pinned],
            "estimate": stats.estimate(ids) if ids else "Add a deck to see a time estimate",
            "done": round(share, 3), "mood": mood, "day": stats.day_summary(cards) if mood == "happy" else "",
            "name": cfg["name"], "greetings": cfg["greetings"], "mascot": mascot()}
    content.stats += f"<script>window.akData = {js(data)};</script><script>{read('web', 'home.js')}</script>"


# ---- mascot reports every N answers ----

def summary(eases):
    return " \u00b7 ".join(f"{eases.count(e)} {name}" for e, name in EASES.items() if e in eases)


def count(reviewer, card, ease):
    cfg = config()
    every = cfg["popup_every"]
    if every <= 0:
        return
    answers.append(ease)
    if len(answers) < every:
        return
    html = mascot() + f"<p><b>Last {len(answers)} cards</b><br>{summary(answers)}</p>"
    answers.clear()
    if getattr(mw, "contanki", None):  # buzz the controller with the popup
        mw.contanki.eval("buzz(500)")
    css = mascot_css() + read("web", "popup.css")
    mw.web.eval("""
document.getElementById("ak-pop")?.remove();
{
  const box = document.createElement("div");
  box.id = "ak-pop";
  box.setAttribute("role", "status");
  box.innerHTML = %s;
  box.onclick = () => box.remove();
  document.body.appendChild(box);
  setTimeout(() => box.remove(), 6000);
}""" % js(style(css) + html))


# ---- Anki's "finished for now" page, which the normal page hook never sees ----

def finished_page(web):
    if os.path.basename(web.page().url().path()) not in ("congrats", "congrats.html"):
        return
    cfg = config()
    html = (style(font_faces() + variables(cfg) + read("web", "theme.css") + mascot_css() + read("web", "finished.css"))
            + sidebar(cfg, True) + mascot().replace('class="ak-pal"', 'class="ak-pal ak-mood-happy"'))
    html += finished_day(cfg)
    web.eval(mode_script() + """
if (!document.getElementById("ak-finish")) {
  const box = document.createElement("div");
  box.id = "ak-finish";
  box.innerHTML = %s;
  document.body.prepend(box);
}""" % js(html))


def finished_day(cfg):
    """The day's summary, once nothing is left on the main decks."""
    roots = main_decks(mw.col.decks.all_names_and_ids(), cfg)[0]
    cards = stats.today_count()
    if not (roots and cards and stats.progress({d.id for d in roots}) >= 1):
        return ""
    return f'<div class="ak-day">{stats.day_summary(cards)}</div>'


# ---- buttons and screen changes ----

def deep_button():
    from . import deep
    deep.mark() if mw.state == "review" else deep.start()


def on_message(handled, message, context):
    if message.startswith("ak_pin:"):
        did = int(message.split(":", 1)[1])
        pinned = mw.col.get_config("ak_pinned", [])
        mw.col.set_config("ak_pinned", [d for d in pinned if d != did] if did in pinned else pinned + [did])
        mw.deckBrowser.refresh()
    elif message.startswith("ak_nav:"):
        key = message.split(":", 1)[1]
        actions = {"home": lambda: mw.moveToState("deckBrowser"), "add": mw.onAddCard, "browse": mw.onBrowse,
                   "deep": deep_button, "stats": mw.onStats, "sync": mw.on_sync_button_clicked, "theme": toggle_theme,
                   "mcp": mw.toolbar.link_handlers.get(MCP)}
        if actions.get(key):
            actions[key]()
    else:
        return handled
    return (True, None)


def on_state(new_state, old_state):
    cfg = config()
    mw.bottomWeb.setVisible(new_state != "deckBrowser" or not cfg["sidebar"])


def paint_mcp():
    """Copy AnkiMCP's status dot colour onto its side button."""
    if MCP not in mw.toolbar.link_handlers:
        return

    def paint(color):
        value = color if color and color != "rgb(136, 136, 136)" else ""
        mw.web.eval(f"(document.getElementById('ak-mcp') || {{style: {{}}}}).style.color = {js(value)};")

    mw.toolbar.web.evalWithCallback(
        "(document.getElementById('ankimcp-status-dot') || {style: {}}).style.color || ''", paint)


def apply_icon():
    if not icon.apply(config(), mascots(), os.path.join(HERE, "user_files")):
        tooltip("Goat Mode: macOS would not let Anki change its app icon. Allow Anki under "
                "System Settings > Privacy & Security > App Management.", period=8000)


def save_settings(cfg):
    mw.addonManager.writeConfig(__name__, cfg)
    apply_icon()
    mw.toolbar.draw()
    if mw.state in ("deckBrowser", "overview", "review"):
        mw.moveToState(mw.state)  # redraws the screen with the new look


def open_settings():
    from .settings import Settings
    decks = [d.name for d in mw.col.decks.all_names_and_ids() if "::" not in d.name]
    families = sorted({os.path.splitext(n)[0].rsplit("-", 1)[0] if os.path.splitext(n)[0].rsplit("-", 1)[-1] in FACES
                       else os.path.splitext(n)[0] for n in font_files()})
    os.makedirs(FONTS, exist_ok=True)
    Settings(mw, config(), defaults(), decks, BUTTONS, families, mascots(),
             os.path.join(HERE, "user_files"), save_settings).exec()


def qt_style(text):
    return text + f"\n* {{ font-family: {config()['font']}; }}"


mw.addonManager.setWebExports(__name__, r"user_files/fonts/.*")
mw.addonManager.setConfigAction(__name__, open_settings)  # the Add-ons screen's Config button
menu_item = QAction("Theme settings\u2026", mw)
menu_item.triggered.connect(lambda *_: open_settings())
mw.form.menuTools.addAction(menu_item)
load_fonts()
mcp_timer = QTimer(mw)
mcp_timer.timeout.connect(paint_mcp)
mcp_timer.start(2000)

gui_hooks.webview_will_set_content.append(add_theme)
gui_hooks.card_will_show.append(center_question)
gui_hooks.deck_browser_will_render_content.append(home)
gui_hooks.webview_did_receive_js_message.append(on_message)
gui_hooks.state_did_change.append(on_state)
gui_hooks.reviewer_did_answer_card.append(count)
gui_hooks.webview_did_inject_style_into_page.append(finished_page)
gui_hooks.style_did_init.append(qt_style)
gui_hooks.profile_did_open.append(sync_mode)
gui_hooks.profile_did_open.append(apply_icon)

from . import deep  # noqa: E402,F401  registers its own hooks
