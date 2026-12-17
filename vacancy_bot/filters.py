"""Decides which vacancies fit. All word lists live in config.json."""
import re


def _any(patterns, text):
    return any(re.search(p, text, re.I) for p in patterns)


def title_ok(cfg, title):
    if not _any(cfg["include_title"], title) or _any(cfg["exclude_title"], title):
        return False
    # recruiting-only roles are skipped, unless the title is also a core HR role
    if _any(cfg["soft_exclude_title"], title) and not _any(cfg["core_title"], title):
        return False
    return True


def location_ok(cfg, j):
    """Georgian boards always pass. Remote roles pass only when the posting says they are open
    worldwide, to EMEA, or to Georgia (the country)."""
    if j["scope"] == "georgia":
        return True
    loc = j["location"].lower()
    us_state = re.search(r"\b(ga|usa?|united states|atlanta|savannah|augusta)\b", loc)
    if re.search(r"tbilisi|batumi|kutaisi", loc) or ("georgia" in loc and not us_state):
        return True
    remote = j["scope"] == "remote" or re.search(r"remote|home.?based|anywhere|distributed", loc)
    if not remote:
        return False
    if _any(cfg["remote_ok"], loc):
        return True
    if _any(cfg["remote_block"], loc):
        return False
    # "Remote" with no region named: kept only if remote_allow_unstated is true
    unstated = re.sub(r"[\s()\-|,;]|remote|fully|100%", "", loc) == ""
    return unstated and cfg.get("remote_allow_unstated", False)


# Cyrillic, Greek, Armenian, Hebrew, Arabic, Devanagari, Thai, CJK, Hangul: a posting written in these
# scripts is in a language other than English or Georgian.
_OTHER_SCRIPT = re.compile("[\u0370-\u03ff\u0400-\u052f\u0530-\u058f\u0590-\u06ff\u0900-\u097f\u0e00-\u0e7f"
                           "\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")


def language_ok(cfg, j):
    """Drop postings written in, or requiring, a language other than English or Georgian.
    Reads the title everywhere and the description where the site provides one."""
    title, langs = j["title"], cfg.get("languages_blocked", [])
    if _OTHER_SCRIPT.search(title):
        return False
    if not langs:
        return True
    names = "(?:%s)" % "|".join(re.escape(x) for x in langs)
    if re.search(r"(?<![\w])%s" % names, title, re.I):  # "German-speaking HR Manager", "HR Partner (Turkish)"
        return False
    desc = j.get("desc") or ""
    if desc:
        need = (r"(?:fluen\w+|native|proficien\w+|speak\w*|command of|knowledge of)\s+(?:in\s+|of\s+)?(?:\w+\s+(?:and|&|or)\s+)?%s\b"
                r"|\b%s[- ](?:speaking|speaker|language|fluency|skills|proficiency)"
                r"|\b%s\s+(?:is\s+)?(?:required|mandatory|essential|a must)") % (names, names, names)
        if re.search(need, desc, re.I):
            return False
    return True


def onsite(cfg, j):
    """True when a remote posting is really office-based or hybrid, or needs relocation.
    Georgian boards are not checked: an office job in Tbilisi is fine."""
    if j["scope"] == "georgia" or re.search(r"tbilisi|batumi|kutaisi", j["location"], re.I):
        return False
    if _any(cfg.get("onsite_block", []), j["title"] + " | " + j["location"]):
        return True
    desc = j.get("desc") or ""
    return bool(desc) and _any(cfg.get("onsite_block_description", []), desc)


def signature(j):
    """Same vacancy on two sites gives the same signature."""
    norm = lambda s: re.sub(r"[^\w]+", " ", s.lower(), flags=re.U).strip()
    return norm(j["title"].split(" / ")[0]) + "|" + norm(j["company"])
