"""Offline check with a stand-in for Anki. Writes preview pages to a temporary folder."""
import json
import os
import sys
import tempfile
import types

sys.dont_write_bytecode = True
ADDON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "addon")
NS = types.SimpleNamespace
for name in ("aqt", "aqt.qt", "aqt.theme", "aqt.utils", "pkg"):
    sys.modules[name] = types.ModuleType(name)
sys.modules["pkg"].__path__ = [ADDON]


class Hooks(dict):
    def __getattr__(self, name):
        return self.setdefault(name, [])


class Timer:
    def __init__(self, *a):
        self.timeout = NS(connect=lambda f: None)

    def start(self, ms):
        pass

    singleShot = staticmethod(lambda ms, f: f())


user, saved, shown = {}, {}, []
decks = [NS(id=1, name="AnKing"), NS(id=2, name="Surgery"), NS(id=3, name="AnKing::Sub")]
node = lambda i: NS(deck_id=i, new_count=5, learn_count=0, review_count=30, children=[])
col = NS(
    get_config=saved.get, set_config=saved.__setitem__,
    sched=NS(day_cutoff=10**9, deck_due_tree=lambda: NS(deck_id=0, children=[node(1), node(2)])),
    decks=NS(all_names_and_ids=lambda: decks, deck_and_child_ids=lambda i: [i], config_dict_for_deck_id=lambda i: {}),
    db=NS(first=lambda *a: (100, 20, 800000), scalar=lambda *a: 40, list=lambda *a: [0, 1]))
col.get_config = lambda k, d=None: saved.get(k, d)
mw = NS(col=col, state="deckBrowser", addonManager=NS(getConfig=lambda n: user, setWebExports=lambda *a: None, setConfigAction=lambda *a: None),
        toolbar=NS(link_handlers={}), form=NS(menuTools=NS(addAction=lambda a: None)), web=NS(eval=shown.append), bottomWeb=NS(setVisible=lambda v: None))
sys.modules["aqt"].mw, sys.modules["aqt"].gui_hooks = mw, Hooks()
sys.modules["aqt.qt"].QTimer = Timer
sys.modules["aqt.qt"].QFontDatabase = NS(addApplicationFont=lambda p: None)
sys.modules["aqt.qt"].QAction = lambda *a: NS(triggered=NS(connect=lambda f: None))
sys.modules["aqt.theme"].theme_manager = NS(night_mode=True)
sys.modules["aqt.utils"].tooltip = lambda *a, **k: None
# drawing the app icon needs real Qt, so it is left out here
sys.modules["pkg.icon"] = NS(apply=lambda *a: True)
# deep review's Anki imports
for name, attrs in {"anki": {}, "anki.scheduler": {}, "anki.scheduler.v3": {"CardAnswer": NS(AGAIN=0)},
                    "anki.utils": {"strip_html": lambda s: s}, "aqt.operations": {"QueryOp": None}}.items():
    sys.modules[name] = types.ModuleType(name)
    sys.modules[name].__dict__.update(attrs)
sys.modules["aqt"].dialogs = None
sys.modules["aqt.qt"].QPushButton = sys.modules["aqt.qt"].QToolBar = None
sys.modules["aqt.utils"].showWarning = lambda *a: None

import importlib.util
spec = importlib.util.spec_from_file_location("pkg", os.path.join(ADDON, "__init__.py"), submodule_search_locations=[ADDON])
theme = importlib.util.module_from_spec(spec)
sys.modules["pkg"] = theme
spec.loader.exec_module(theme)


def page(screen="DeckBrowser"):
    web = NS(head="", body="")
    theme.add_theme(web, type(screen, (), {})())
    return web


def home():
    content = NS(stats="")
    theme.home(None, content)
    return content.stats


def preview(path):
    web = page()
    rows = "".join(f'<tr class="deck" id="{d.id}"><td><a class="deck">{d.name}</a></td><td>5</td><td>30</td></tr>'
                   for d in decks[:2])
    with open(path, "w", encoding="utf-8") as f:
        f.write(f'<!doctype html><meta charset="utf-8">{web.head}<body><script>function pycmd(){{}}</script>'
                f"<center><table><tr><th>Deck</th><th>New</th><th>Due</th></tr>{rows}</table>{home()}</center>{web.body}")


# defaults: no name, every top-level deck, no AnkiMCP button without that add-on
assert '"name": ""' in home() and '"keep": ["1", "2", "3"]' in home()
assert 'id="ak-sync"' in page().body and 'id="ak-mcp"' not in page().body and 'id="ak-home"' not in page().body
assert 'id="ak-home"' in page("Reviewer").body
out = tempfile.mkdtemp()
preview(out + "/default.html")

# your settings win, and a partial "colors" keeps the rest of the palette
user.update(name="Sam", main_decks=["AnKing"], grain=False, popup_every=2,
            colors={"dark": {"bg": "#10231b", "accent": "#7fe0a8"}, "mascot": {"pal-body": "#e89ac0"}},
            sidebar=["browse", "add"])
assert '"name": "Sam"' in home() and '"keep": ["1", "3"]' in home()
head = page().head
assert "--bg: #10231b" in head and "--fg: #ece6dc" in head and "--grain: var(--bg)" in head
body = page().body
assert body.index('id="ak-browse"') < body.index('id="ak-add"') and 'id="ak-sync"' not in body
theme.count(None, None, 3)
theme.count(None, None, 1)
assert "1 Good \\u00b7 1 Again" in shown[-1] or "1 Good \u00b7 1 Again" in shown[-1]
preview(out + "/custom.html")
user["sidebar_position"] = "bottom"
preview(out + "/bottom.html")
del user["sidebar_position"]

# button bar position, with a safe fallback
for wanted, got in (("bottom", "bottom"), ("right", "right"), ("sideways", "left")):
    user["sidebar_position"] = wanted
    assert f'class="ak-side ak-{got}"' in page().body
# dropped-in font files become families, grouped by their suffix
theme.FONTS = tempfile.mkdtemp()
for name in ("My Font.ttf", "My Font-Bold.ttf", "notes.txt"):
    open(os.path.join(theme.FONTS, name), "w").close()
faces = theme.font_faces()
assert faces.count('font-family: "My Font"') == 2 and "font-weight: 700" in faces and "My%20Font-Bold.ttf" in faces
assert "notes" not in faces

# every animal loads, can be chosen, and falls back to the elephant
found = theme.mascots()
assert len(found) == 8 and all("ak-pal-eyes" in s and "ak-happy-eyes" in s for s in found.values())
for name in found:
    user["mascot"] = name
    assert theme.mascot() == found[name].strip()
user["mascot"] = "dragon"
assert theme.mascot() == found["elephant"].strip()
del user["mascot"]
# one page with all of them, awake, asleep and happy
pals = "".join(f"<div>{n}" + "".join(s.replace('class="ak-pal"', f'class="ak-pal ak-mood-{m}"') for m in ("awake", "sleep", "happy"))
               + "</div>" for n, s in found.items())
with open(out + "/animals.html", "w", encoding="utf-8") as f:
    f.write('<!doctype html><meta charset="utf-8">' + page().head + "<style>" + theme.mascot_css() +
            "div{display:flex;align-items:center;gap:60px;margin:14px 30px;width:600px}svg{width:80px;height:65px;overflow:visible;margin-left:auto}"
            "svg~svg{margin-left:0}</style>" + pals)

# the finished page adds the day's summary only when nothing is left
theme.stats.progress = lambda ids: 1.0
assert "All done for today" in theme.finished_day(theme.config())
theme.stats.progress = lambda ids: 0.5
assert theme.finished_day(theme.config()) == ""

# a typo in main_decks falls back to all decks; an empty sidebar keeps Anki's own bar
user.update(main_decks=["Nope"], sidebar=[])
assert '"keep": ["1", "2", "3"]' in home()
assert page().body == "" and ".hitem { display: none" not in page("TopToolbar").head

# pin and unpin
theme.mw.deckBrowser = NS(refresh=lambda: None)
for expected in ([2], []):
    theme.on_message((False, None), "ak_pin:2", None)
    assert saved["ak_pinned"] == expected

# deep review: Claude is not contacted unless switched on, and an ordinary deck with our name is left alone
import pkg.deep as deep
import pkg.related as related
got = []
mw.addonManager.getConfig = lambda n: {"deep_claude": False}
related.ask_claude = lambda *a: (_ for _ in ()).throw(AssertionError("Claude was contacted"))
related.expand("card", "1", 3, got.append)
assert got == [[]]
col.decks.id_for_name, col.decks.is_filtered = lambda n: 9, lambda d: False
assert deep.clash() and deep.waiting() == []

with open(os.path.join(ADDON, "config.json"), encoding="utf-8") as f:
    json.load(f)
# every file must at least parse, including ones this test cannot import
for n in os.listdir(ADDON):
    if n.endswith(".py"):
        with open(os.path.join(ADDON, n), encoding="utf-8") as f:
            compile(f.read(), n, "exec")
print("checks passed; previews in", out)
