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
    if j["scope"] == "georgia":
        return True
    loc = j["location"].lower()
    us_state = re.search(r"\b(ga|usa?|united states|atlanta)\b", loc)
    if re.search(r"tbilisi|batumi|kutaisi", loc) or ("georgia" in loc and not us_state):
        return True
    remote = j["scope"] == "remote" or re.search(r"remote|home.?based|anywhere|distributed", loc)
    if not remote:
        return False
    if _any(cfg["remote_ok"], loc):
        return True
    if _any(cfg["remote_block"], loc):
        return False
    # "Remote" with no region named counts as open; a named city or country does not
    return re.sub(r"[\s()\-|,;]|remote|fully|100%", "", loc) == ""


def signature(j):
    """Same vacancy on two sites gives the same signature."""
    norm = lambda s: re.sub(r"[^\w]+", " ", s.lower(), flags=re.U).strip()
    return norm(j["title"].split(" / ")[0]) + "|" + norm(j["company"])
