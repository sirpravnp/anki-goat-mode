"""Time estimate, progress and the end-of-day summary, read from your review log."""
from aqt import mw


def attempts(steps, p):
    """Expected answers to pass `steps` times in a row, where each Again (chance p) restarts."""
    if p <= 0:
        return float(steps)
    q = 1 - p
    return (1 - q ** steps) / (p * q ** steps)


def today_pace(dids):
    """(again rate, seconds per answer) today in these decks; last 30 days until 20 answers."""
    marks = ",".join(str(int(d)) for d in dids) or "0"
    start = mw.col.sched.day_cutoff - 86400
    for days in (0, 30):
        n, again, ms = mw.col.db.first(
            "select count(), sum(r.ease = 1), sum(r.time) from revlog r join cards c on c.id = r.cid "
            f"where r.ease > 0 and r.id > ? and (c.did in ({marks}) or c.odid in ({marks}))",
            (start - days * 86400) * 1000)
        if n >= 20:
            break
    if not n:
        return 0.1, 10.0
    return min(again / n, 0.8), ms / 1000 / n


def estimate(roots):
    nodes, todo = [], [mw.col.sched.deck_due_tree()]
    while todo:
        node = todo.pop()
        if node.deck_id in roots:
            nodes.append(node)  # its counts already include its subdecks
        else:
            todo.extend(node.children)
    dids = [d for node in nodes for d in mw.col.decks.deck_and_child_ids(node.deck_id)]
    p, secs = today_pace(dids)
    cards = answers = 0
    for node in nodes:
        # shortcut: subdecks are assumed to share the parent's steps, and Easy is ignored
        conf = mw.col.decks.config_dict_for_deck_id(node.deck_id)
        new_steps = len(conf.get("new", {}).get("delays", [1, 10])) or 1
        lapse_steps = len(conf.get("lapse", {}).get("delays", [10]))
        relearn = p * attempts(lapse_steps, p) if lapse_steps else 0
        cards += node.new_count + node.learn_count + node.review_count
        answers += (node.new_count * attempts(new_steps, p)
                    + node.learn_count * attempts(1, p)
                    + node.review_count * (1 + relearn))
    if not cards:
        return "Nothing left on these decks today"
    mins = round(answers * secs / 60)
    left = f"{mins // 60} h {mins % 60} min" if mins >= 60 else f"{mins} min"
    return (f"About {left} left \u00b7 {round(answers)} answers for {cards} cards "
            f"\u00b7 {secs:.1f} s each \u00b7 {p:.0%} Again")


def progress(roots):
    nodes, todo = [], [mw.col.sched.deck_due_tree()]
    while todo:
        node = todo.pop()
        if node.deck_id in roots:
            nodes.append(node)
        else:
            todo.extend(node.children)
    dids = ",".join(str(int(d)) for n in nodes for d in mw.col.decks.deck_and_child_ids(n.deck_id)) or "0"
    done = mw.col.db.scalar(
        "select count(distinct r.cid) from revlog r join cards c on c.id = r.cid "
        f"where r.ease > 0 and r.id > ? and (c.did in ({dids}) or c.odid in ({dids}))",
        (mw.col.sched.day_cutoff - 86400) * 1000) or 0
    left = sum(n.new_count + n.learn_count + n.review_count for n in nodes)
    return done / (done + left) if done + left else 0.0


def today_count():
    start = (mw.col.sched.day_cutoff - 86400) * 1000
    return mw.col.db.scalar("select count() from revlog where ease > 0 and id > ?", start) or 0


def day_summary(cards):
    cutoff = mw.col.sched.day_cutoff
    ms = mw.col.db.scalar("select sum(time) from revlog where ease > 0 and id > ?", (cutoff - 86400) * 1000) or 0
    days = set(mw.col.db.list("select distinct cast((? - id / 1000) / 86400 as int) from revlog where ease > 0", cutoff))
    streak = 0
    while streak in days:
        streak += 1
    return " \u00b7 ".join(["All done for today", f"{cards} review{'s' if cards != 1 else ''}",
                           f"{round(ms / 60000)} min", f"{streak}-day streak"])
