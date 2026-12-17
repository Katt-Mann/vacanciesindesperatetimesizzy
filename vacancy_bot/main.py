"""Collects vacancies, keeps the ones that fit, and sends the unsent ones to Telegram.

    python -m vacancy_bot.main            normal run
    python -m vacancy_bot.main --dry-run  print what would be sent, send nothing, save nothing
"""
import json
import os
import sys
from datetime import date, timedelta

from . import filters, sources, telegram

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEEN = os.path.join(ROOT, "data", "seen.json")


def main():
    dry = "--dry-run" in sys.argv
    cfg = json.load(open(os.path.join(ROOT, "config.json"), encoding="utf-8"))
    state = json.load(open(SEEN, encoding="utf-8")) if os.path.exists(SEEN) else {}
    sent, fails = state.setdefault("sent", {}), state.setdefault("fails", {})
    first_run = not state.get("initialized")
    today = date.today()
    cutoff = today - timedelta(days=cfg["backfill_days"])
    company_cutoff = today - timedelta(days=cfg["company_backfill_days"])  # career pages keep roles open longer

    jobs, broken = [], []
    for name, fn in sources.SOURCES:
        try:
            got = fn(cfg, today)
            jobs += got
            fails[name] = 0
            print("%-18s %5d read" % (name, len(got)))
        except Exception as e:
            fails[name] = fails.get(name, 0) + 1
            print("%-18s FAILED: %s" % (name, e))
            if fails[name] == 3:
                broken.append(name)
    got, failed_boards = sources.company_boards(cfg, today)
    jobs += got
    print("%-18s %5d read from %d pages%s" % ("Career pages", len(got), len(cfg["company_boards"]) - len(failed_boards),
                                               ("; failed: " + ", ".join(failed_boards)) if failed_boards else ""))
    for b in cfg["company_boards"]:
        key = "board:" + b["name"]
        fails[key] = fails.get(key, 0) + 1 if b["name"] in failed_boards else 0
        if fails[key] == 3:
            broken.append(b["name"] + " career page")

    fresh, sigs = [], set()
    for j in jobs:
        key, sig = j["source"] + ":" + j["id"], filters.signature(j)
        if key in sent or ("sig:" + sig) in sent or sig in sigs:
            continue
        if j["source"] != "Terac" and not j["published"]:
            continue  # Terac gigs carry no date; everything else needs one
        if j["published"] and j["published"] < (company_cutoff if j["scope"] == "company" else cutoff):
            continue
        if not (filters.title_ok(cfg, j.get("match_text") or j["title"]) and filters.location_ok(cfg, j)):
            continue
        if not filters.language_ok(cfg, j) or filters.onsite(cfg, j):
            continue
        sigs.add(sig)
        fresh.append((key, sig, j))
    fresh.sort(key=lambda x: (x[2]["scope"] != "georgia" or x[2]["source"] == "Terac", x[2]["source"],
                              -(x[2]["published"] or today).toordinal()))
    print("%d vacancies to send%s" % (len(fresh), " (first run: last %d days)" % cfg["backfill_days"] if first_run else ""))

    if dry:
        for _, _, j in fresh:
            print("  [%s] %s | %s | %s | %s" % (j["source"], j["title"], j["company"], j["location"], j["published"]))
        return

    def mark(key, sig):
        sent[key] = sent["sig:" + sig] = today.isoformat()

    try:
        if first_run and fresh:
            telegram.send("👋 Vacancy alerts are on. Here are %d vacancies posted in the last %d days. "
                          "From now on you get only new ones, twice a day." % (len(fresh), cfg["backfill_days"]))
            block, held = "", []
            for key, sig, j in fresh + [(None, None, None)]:
                c = telegram.card(j, new=False) if j else ""
                if j is None or len(block) + len(c) > 3500:
                    if block:
                        telegram.send(block)
                        for k, s in held:
                            mark(k, s)
                    block, held = "", []
                if j:
                    block += ("\n\n" if block else "") + c
                    held.append((key, sig))
        else:
            for key, sig, j in fresh:
                telegram.send(telegram.card(j))
                mark(key, sig)
        for name in broken:
            telegram.send("⚠️ %s could not be read three runs in a row. It may have changed its format." % name)
        state["initialized"] = True
    finally:
        limit = (today - timedelta(days=120)).isoformat()
        state["sent"] = {k: v for k, v in sent.items() if v >= limit}
        with open(SEEN, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
