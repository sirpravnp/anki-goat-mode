"""Deep review: fail a card, park it for the day, then study the parked topics together."""
import json

from anki.scheduler.v3 import CardAnswer
from aqt import dialogs, gui_hooks, mw
from aqt.qt import QPushButton, QToolBar
from aqt.utils import tooltip

from . import related

KEY = "ak_deep"
DECK = "Deep Review"
EDITS = "ak_deep_edits"  # your additions and removals, kept until you start
SEARCHED = "ak_deep_searched"  # cards already used or listed, so Claude is not asked about them again
found = {}  # marked cards -> Claude's matches, so reopening the list does not ask again


def queue():
    """Marked card ids that still exist."""
    cids = mw.col.get_config(KEY, [])
    return list(mw.col.find_cards("cid:" + ",".join(map(str, cids)))) if cids else []


def clash():
    """You already have an ordinary deck with our name, which must be left alone."""
    did = mw.col.decks.id_for_name(DECK)
    return bool(did) and not mw.col.decks.is_filtered(did)


def waiting():
    """Cards already in the Deep Review deck that you have not finished."""
    if clash():
        return []
    return list(mw.col.find_cards(f'deck:"{DECK}"'))


def mark():
    card = mw.reviewer.card if mw.state == "review" else None
    if not card:
        return tooltip("Open a card first")
    # record the fail as Again, then bury so it stays away until deep review
    states = mw.col._backend.get_scheduling_states(card.id)
    mw.col.sched.answer_card(mw.col.sched.build_answer(card=card, states=states, rating=CardAnswer.AGAIN))
    mw.col.sched.bury_cards([card.id])
    edits = mw.col.get_config(EDITS, {})
    if card.id in edits.get("drop", []):  # pressing Deep again brings a removed card back
        edits["drop"].remove(card.id)
        mw.col.set_config(EDITS, edits)
    saved = mw.col.get_config(KEY, [])
    if card.id not in saved:
        mw.col.set_config(KEY, saved + [card.id])
    gui_hooks.reviewer_did_answer_card(mw.reviewer, card, 1)  # so it counts like any other Again
    tooltip(f"Saved for deep review ({len(queue())})")
    mw.reviewer.nextCard()


def fail(cid):
    card = mw.col.get_card(cid)
    card.start_timer()
    states = mw.col._backend.get_scheduling_states(cid)
    mw.col.sched.answer_card(mw.col.sched.build_answer(card=card, states=states, rating=CardAnswer.AGAIN))


def launch(cids, dropped=()):
    """Build the deck from the final list, and only now count every card in it as failed today."""
    existing = mw.col.decks.id_for_name(DECK)
    if existing:  # cards you removed go back to their own decks
        mw.col.sched.empty_filtered_deck(existing)
    mw.col.sched.unbury_cards(cids + list(dropped))
    mw.col.sched.unsuspend_cards(cids)
    for cid in cids:
        card = mw.col.get_card(cid)
        if card.odid:  # sitting in another filtered deck: send it home first
            mw.col.set_deck([cid], card.odid)
    failed_today = set(mw.col.find_cards("rated:1:1"))
    for cid in cids:
        if cid not in failed_today:
            fail(cid)
    did = related.make_deck(cids, DECK)
    mw.col.set_config(KEY, [])
    mw.col.set_config(EDITS, {})
    mw.col.set_config(SEARCHED, cids)
    related.study(did)


def preview(suggested):
    """List the cards in Browse so you can edit them; nothing changes until you press Start."""
    edits = mw.col.get_config(EDITS, {})
    add, drop = edits.get("add", []), set(edits.get("drop", []))

    def current():
        return [c for c in dict.fromkeys(suggested + add) if c not in drop]

    def query():
        return "cid:" + (",".join(map(str, current())) or "0")

    browser = dialogs.open("Browser", mw, search=(query(),))
    old = getattr(browser, "ak_bar", None)
    if old:
        browser.removeToolBar(old)
    bar = browser.ak_bar = QToolBar("Deep review", browser)
    start_button = QPushButton()

    def refresh():
        start_button.setText(f"Fail and review these {len(current())} cards")
        start_button.setEnabled(bool(current()))

    def change(adding):
        picked = list(browser.selected_cards())
        if not picked:
            return tooltip("Select one or more cards first", parent=browser)
        for cid in picked:
            if adding:
                drop.discard(cid)
                if cid not in add:
                    add.append(cid)
            else:
                drop.add(cid)
                if cid in add:
                    add.remove(cid)
        mw.col.set_config(EDITS, {"add": add, "drop": list(drop)})
        refresh()
        if adding:  # stay on your search so you can keep adding
            tooltip(f"Added. {len(current())} cards in the list", parent=browser)
        else:
            browser.search_for(query())

    def begin():
        cids = current()
        browser.close()
        launch(cids, drop)

    for button, action in ((QPushButton("Add selected"), lambda: change(True)),
                           (QPushButton("Remove selected"), lambda: change(False)),
                           (QPushButton("Show my list"), lambda: browser.search_for(query())),
                           (start_button, begin)):
        button.clicked.connect(lambda *_, run=action: run())
        bar.addWidget(button)
    refresh()
    browser.addToolBar(bar)


def start():
    if clash():
        return tooltip(f'Rename your "{DECK}" deck first: deep review needs that name.', period=5000)
    cids, left = queue(), waiting()
    # nothing newly marked: search from any missed card in the deck that has not been searched yet
    seed = cids or [c for c in mw.col.find_cards(f'deck:"{DECK}" rated:2:1')
                    if c not in mw.col.get_config(SEARCHED, [])]

    def show(picks):
        preview(list(dict.fromkeys(cids + left + picks)))

    if not seed:
        if not (left or mw.col.get_config(EDITS, {}).get("add")):
            return tooltip("Nothing saved yet. While studying, press Deep on a card you miss.", period=5000)
        return show([])

    key = tuple(seed)
    if key in found:
        return show(found[key])
    notes = {mw.col.get_card(c).nid for c in seed}
    text = "\n".join("- " + related.snippet(mw.col.get_note(n), 300) for n in list(notes)[:15])

    def done(picks):
        found[key] = picks
        show(picks)

    # the marked cards are always listed, even if Claude adds nothing or cannot be reached
    related.expand(text, ",".join(map(str, notes)), min(15, 3 * len(notes)), done)


def send_home(new_state, old_state):
    """When the review session runs out, every card goes back to the deck it came from."""
    if not (old_state == "review" and new_state == "overview" and mw.col.decks.current()["name"] == DECK and not clash()):
        return  # leaving early keeps the deck, so you can carry on later
    if not mw.col.sched.get_queued_cards(fetch_limit=1).cards:
        mw.col.sched.empty_filtered_deck(mw.col.decks.current()["id"])
        tooltip("Deep review done: cards are back in their own decks", period=5000)


def home(deck_browser, content):
    n = len(set(queue()) | set(waiting()))
    if not n:
        return
    label = f"Deep review: {n} card{'s' if n != 1 else ''} waiting"
    content.stats += f"""<div class="ak-deep">{label}
      <button class="ak-more" onclick="pycmd('ak_deep:start')">Start</button></div>"""


def on_message(handled, message, context):
    if message != "ak_deep:start":
        return handled
    start()
    return (True, None)


def add_key(state, shortcuts):
    if state == "review":
        shortcuts.append(("Ctrl+Shift+D", mark))


gui_hooks.state_shortcuts_will_change.append(add_key)
gui_hooks.deck_browser_will_render_content.append(home)
gui_hooks.state_did_change.append(send_home)
gui_hooks.webview_did_receive_js_message.append(on_message)
