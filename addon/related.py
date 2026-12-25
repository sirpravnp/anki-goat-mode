"""Asks Claude which other cards test the same thing as the ones marked for deep review."""
import json
import os
import re
import shutil
import subprocess

from anki.utils import strip_html
from aqt import mw
from aqt.operations import QueryOp
from aqt.utils import showWarning

busy = False


def ask_claude(prompt, model="haiku"):
    # uses the person's own Claude Code login; no tools, MCP servers or settings files are loaded
    exe = shutil.which("claude") or os.path.expanduser("~/.local/bin/claude")
    done = subprocess.run(
        [exe, "-p", "--model", model, "--tools", "", "--strict-mcp-config", "--setting-sources", "",
         "--no-session-persistence", "--system-prompt", "You help a student. Reply with JSON only."],
        input=prompt, capture_output=True, text=True, encoding="utf-8", timeout=90, cwd=os.path.expanduser("~"))
    found = re.search(r"\{.*\}", done.stdout, re.S)
    if done.returncode or not found:
        raise RuntimeError((done.stdout + done.stderr).strip()[:300] or "no reply")
    return json.loads(found.group(0))


def snippet(note, limit):
    return " ".join(strip_html(" | ".join(note.fields[:2])).split())[:limit]


def search_phrase(term):
    return re.sub(r'["*_:\\]', " ", str(term)).strip()


def candidates(terms, skip_nid):
    """Card ids ranked by how many search phrases hit them; rarer phrases count for more."""
    score, locked = {}, set()
    for term in filter(None, map(search_phrase, terms)):
        usable = mw.col.find_cards(f'"{term}" -is:suspended -is:buried -deck:filtered -nid:{skip_nid}')
        locked.update(mw.col.find_cards(f'"{term}" (is:suspended or deck:filtered) -nid:{skip_nid}'))
        for cid in usable:
            score[cid] = score.get(cid, 0) + 1 / (1 + len(usable) / 20)
    return sorted(score, key=score.get, reverse=True)[:90], len(locked)


def make_deck(cids, name):
    existing = mw.col.decks.id_for_name(name)
    deck = mw.col.sched.get_or_create_filtered_deck(existing or 0)
    deck.name = name
    deck.config.reschedule = True
    del deck.config.search_terms[:]
    term = deck.config.search_terms.add()
    term.search = "cid:" + ",".join(map(str, cids))
    term.limit = len(cids)
    return mw.col.sched.add_or_update_filtered_deck(deck).id


def study(did):
    mw.col.decks.select(did)
    mw.moveToState("review")


def stop(message):
    global busy
    busy = False
    mw.progress.finish()
    showWarning(message)


def failed(error):
    stop("Claude could not be reached.\n\nIf it says you are not logged in, run `claude` in "
         f"Terminal once and type /login.\n\n{error}")


def claude_step(prompt, then, fallback, model="haiku"):
    # without_collection: you can keep the app responsive while Claude thinks
    QueryOp(parent=mw, op=lambda _: ask_claude(prompt, model), success=then).failure(
        lambda error: (failed(error), fallback())).without_collection().run_in_background()


def expand(text, skip_nids, limit, done):
    """Call done(card_ids) with up to `limit` closely matching cards; an empty list is a normal answer."""
    global busy
    if not mw.addonManager.getConfig(__name__).get("deep_claude"):
        return done([])  # off by default: it sends card text to Anthropic
    if busy:
        return
    busy = True
    mw.progress.start(label="Asking Claude for closely related cards...")

    def finish(cids):
        global busy
        busy = False
        mw.progress.finish()
        done(cids)

    def got_terms(reply):
        cids, _ = candidates(reply.get("terms", [])[:18], skip_nids)
        if not cids:
            return finish([])
        listing = "\n".join(f"{i}. {snippet(mw.col.get_card(c).note(), 220)}" for i, c in enumerate(cids))

        def got_picks(reply):
            picks = [cids[i] for i in reply.get("pick", []) if isinstance(i, int) and 0 <= i < len(cids)]
            finish(picks[:limit])

        claude_step(f"A student failed these flashcards:\n{text}\n\nFrom the numbered cards below, pick at most "
                    f"{limit}. Be strict. Include a card if it either (a) tests the same specific disease, drug or "
                    "mechanism and knowing it would help get a failed card right, or (b) is a close look-alike: a "
                    "different diagnosis or choice that a question with similar wording could be asking about, where "
                    "one or two findings decide between them (for example, a new periumbilical mass after surgery: "
                    "incisional hernia versus rectus sheath hematoma). For (b), include the cards that give the "
                    "deciding findings. Sharing only an organ, a symptom, a drug class or a specialty is not enough. "
                    'If unsure, leave it out. Picking none is a good answer.\n'
                    f'Reply {{"pick": [numbers]}}.\n\n{listing}',
                    got_picks, lambda: done([]), model="sonnet")

    claude_step(f"Failed flashcards:\n{text}\n\nGive up to 18 short search phrases (1-3 words) for finding other "
                "cards. For each flashcard name its exact diagnosis, drug or mechanism, and the closest look-alikes: "
                "the other diagnoses a question with similar wording and findings could be testing instead. No broad "
                'words such as an organ, symptom, "treatment" or "diagnosis".\nReply {"terms": ["..."]}.',
                got_terms, lambda: done([]), model="sonnet")
