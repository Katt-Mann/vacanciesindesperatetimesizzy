"""Reads each vacancy site. Every function returns a list of job dicts."""
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"


def fetch(url, timeout=40):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code < 500 or attempt == 2:
                raise
        except Exception:  # dropped or cut-off connection: try again
            if attempt == 2:
                raise
        time.sleep(3 * (attempt + 1))


def strip_tags(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def job(source, id_, title, company, location, url, published, deadline="", scope="remote", desc=""):
    return {"source": source, "id": str(id_), "title": (title or "").strip(), "company": (company or "").strip(),
            "location": (location or "").strip(), "url": url, "published": published, "deadline": deadline,
            "scope": scope, "desc": strip_tags(desc)[:6000] if desc else ""}


def iso_date(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).date()
    except Exception:
        m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(s or ""))
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


# ----------------------------------------------------------------------------- jobs.ge
_MONTHS = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
     "november", "december"])}
_MONTHS.update({m: i + 1 for i, m in enumerate(
    ["იანვარი", "თებერვალი", "მარტი", "აპრილი", "მაისი", "ივნისი", "ივლისი", "აგვისტო", "სექტემბერი",
     "ოქტომბერი", "ნოემბერი", "დეკემბერი"])})
_ROW = re.compile(r'<tr>\s*<td><button type="button" id="(\d+)".*?</tr>', re.S)


def _jobsge_date(text, today):
    m = re.match(r"(\d{1,2})\s+(\S+)", (text or "").strip())
    if not m or m.group(2).lower() not in _MONTHS:
        return None
    d = date(today.year, _MONTHS[m.group(2).lower()], int(m.group(1)))
    if d > today:
        d = date(today.year - 1, d.month, d.day)
    return d


def _jobsge_rows(page):
    out = []
    for m in _ROW.finditer(page):
        row = m.group(0)
        t = re.search(r'<a href="/\w+/\?view=jobs&(?:amp;)?id=\d+"[^>]*>(.*?)</a>', row, re.S)
        tds = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
        if not t or len(tds) < 6:
            continue
        out.append((m.group(1), strip_tags(t.group(1)), strip_tags(tds[3]), strip_tags(tds[4]), strip_tags(tds[5])))
    return out


def jobs_ge(cfg, today):
    found = {}
    cutoff_days = cfg["backfill_days"] + 5
    searches = [("", c) for c in cfg["jobs_ge_categories"]] + [(q, 0) for q in cfg["jobs_ge_queries"]]
    for q, cid in searches:
        for lang in ("en", "ge"):
            first = None
            for page in range(1, 9):
                url = "https://jobs.ge/%s/?page=%d&q=%s&cid=%d&lid=0&jid=1" % (lang, page, urllib.parse.quote(q), cid)
                rows = _jobsge_rows(fetch(url))
                if not rows or rows[0][0] == first:
                    break  # the site repeats page 1 when there is no next page
                first = first or rows[0][0]
                for id_, title, company, pub, deadline in rows:
                    j = found.setdefault(id_, {"titles": [], "company": company, "pub": pub, "deadline": deadline})
                    if title and title not in j["titles"]:
                        j["titles"].append(title)
                dates = [d for d in (_jobsge_date(r[3], today) for r in rows) if d]
                if len(rows) < 300 or (dates and (today - max(dates)).days > cutoff_days):
                    break
    return [job("jobs.ge", id_, " / ".join(j["titles"]), j["company"], "Georgia",
                "https://jobs.ge/en/?view=jobs&id=%s" % id_, _jobsge_date(j["pub"], today), j["deadline"],
                scope="georgia") for id_, j in found.items()]


# ----------------------------------------------------------------------------- hr.ge
def hr_ge(cfg, today):
    found, ok = {}, 0
    for q in cfg["hr_ge_queries"]:
        try:
            page = fetch("https://www.hr.ge/search-posting?q=" + urllib.parse.quote(q))
        except urllib.error.HTTPError as e:
            if e.code == 404:  # hr.ge answers 404 when a search has no results
                continue
            raise
        ok += 1
        m = re.search(r'<script id="ng-state" type="application/json">(.*?)</script>', page, re.S)
        if not m:
            raise RuntimeError("hr.ge page format changed")
        for v in json.loads(m.group(1)).values():
            try:
                items = v["b"]["data"]["announcements"]["items"]
            except (KeyError, TypeError):
                continue
            for it in items:
                loc = ", ".join(it.get("locations") or []) or "Georgia"
                if it.get("isWorkFromHome"):
                    loc += " (remote)"
                found[it["announcementId"]] = job(
                    "hr.ge", it["announcementId"], it.get("title"), it.get("customerName"), loc,
                    "https://www.hr.ge/announcement/%s" % it["announcementId"],
                    iso_date(it.get("renewalDate") or it.get("publishDate")),
                    (it.get("deadlineDate") or "")[:10], scope="georgia")
    if not ok:
        raise RuntimeError("every hr.ge search failed")
    return list(found.values())


# ----------------------------------------------------------------------------- remote boards
def jobicy(cfg, today):
    out = {}
    for extra in ("industry=hr", "tag=hr", "tag=people"):
        for j in json.loads(fetch("https://jobicy.com/api/v2/remote-jobs?count=50&" + extra)).get("jobs", []):
            out[j["id"]] = job("Jobicy", j["id"], html.unescape(j.get("jobTitle", "")), html.unescape(j.get("companyName", "")),
                               j.get("jobGeo") or "Remote", j["url"], iso_date(j.get("pubDate")),
                               desc=(j.get("jobExcerpt") or "") + " " + (j.get("jobDescription") or ""))
    return list(out.values())


def remoteok(cfg, today):
    out = []
    for j in json.loads(fetch("https://remoteok.com/api")):
        if "position" not in j:
            continue
        out.append(job("Remote OK", j["id"], j["position"], j.get("company"), j.get("location") or "Worldwide",
                       j.get("url"), iso_date(j.get("date")), desc=j.get("description") or ""))
    return out


def remotive(cfg, today):
    return [job("Remotive", j["id"], j["title"], j.get("company_name"), j.get("candidate_required_location") or "Worldwide",
                j["url"], iso_date(j.get("publication_date")), desc=j.get("description") or "")
            for j in json.loads(fetch("https://remotive.com/api/remote-jobs")).get("jobs", [])]


def weworkremotely(cfg, today):
    out = []
    for item in re.findall(r"<item>(.*?)</item>", fetch("https://weworkremotely.com/remote-jobs.rss"), re.S):
        def tag(t):
            m = re.search(r"<%s>(.*?)</%s>" % (t, t), item, re.S)
            return html.unescape(re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", m.group(1), flags=re.S)).strip() if m else ""
        company, _, title = tag("title").partition(": ")
        try:
            pub = parsedate_to_datetime(tag("pubDate")).date()
        except Exception:
            pub = None
        out.append(job("We Work Remotely", tag("guid"), title or company, company if title else "",
                       tag("region") or "Worldwide", tag("guid"), pub))
    return out


def workingnomads(cfg, today):
    return [job("Working Nomads", j["url"], j["title"], j.get("company_name"), j.get("location") or "Worldwide",
                j["url"], iso_date(j.get("pub_date")), desc=j.get("description") or "")
            for j in json.loads(fetch("https://www.workingnomads.com/api/exposed_jobs/"))]


# ----------------------------------------------------------------------------- RemJobs
def remjobs(cfg, today):
    """RemJobs pages of remote roles open to people in Georgia. Only the newest roles on each
    page are public; the rest need a paid account, so this reads what is shown."""
    found = {}
    for slug in cfg.get("remjobs_pages", []):
        page = fetch("https://www.remjobs.works/jobs/remote/georgia/" + slug)
        t = re.search(r"<title>(.*?)</title>", page, re.S)
        if not t or re.match(r"\s*[\d,]+ remote jobs in Georgia", t.group(1)):
            continue  # the site has no page for this role and shows its full list instead
        for card in re.split(r'<li class="group relative', page)[1:]:
            a = re.search(r'<h3[^>]*>\s*<a[^>]*href="(/job/[^"]+)"[^>]*>(.*?)</a>', card, re.S)
            if not a:
                continue
            title = strip_tags(a.group(2))
            # the site tags every role "Worldwide"; skip the ones whose title names another region
            if any(re.search(p, title, re.I) for p in cfg.get("remjobs_title_block", [])):
                continue
            company = re.search(r'<span class="font-medium text-foreground">(.*?)</span>', card, re.S)
            loc = re.search(r'<span class="min-w-0 truncate">(.*?)<span aria-hidden', card, re.S)
            when = re.search(r'<time dateTime="([^"]+)"', card)
            id_ = a.group(1).rsplit("-", 1)[-1]
            found[id_] = job("RemJobs", id_, title, strip_tags(company.group(1)) if company else "",
                             strip_tags(loc.group(1)) if loc else "Remote",
                             "https://www.remjobs.works" + a.group(1), iso_date(when.group(1)) if when else None)
        time.sleep(1)
    return list(found.values())


# ----------------------------------------------------------------------------- Terac
def terac(cfg, today):
    """Terac's public list of open paid opportunities (expert interviews, surveys, AI-training
    projects). These are short paid gigs, not jobs. The gig description is matched together with
    the title, so the usual title filters can match on either."""
    page = fetch("https://terac.com/opportunities")
    out = []
    for m in re.finditer(r'<a [^>]*href="(/opportunities/[A-Za-z0-9_\-]{8,})"[^>]*>(.*?)</a>', page, re.S):
        link, card = m.group(1), m.group(2)
        t = re.search(r'<div class="[^"]*font-semibold[^"]*">(.*?)</div>', card, re.S)
        d = re.search(r'<div class="[^"]*line-clamp[^"]*">(.*?)</div>', card, re.S)
        pay = re.search(r"<strong[^>]*>(.*?)</strong>\s*<span[^>]*>(.*?)</span>", card, re.S)
        if not t:
            continue
        j = job("Terac", link.rsplit("/", 1)[1], strip_tags(t.group(1)), "Terac (paid gig)",
                "Remote" + (" · " + strip_tags(pay.group(1) + pay.group(2)) if pay else ""),
                "https://terac.com" + link, None, scope="georgia")
        # "$100/hr" is a pay rate, not the word HR
        text = re.sub(r"(/|\bper\s+|\ban?\s+)hr\b", " ", j["title"] + " " + (strip_tags(d.group(1)) if d else ""), flags=re.I)
        j["match_text"] = text
        out.append(j)
    if not out:
        raise RuntimeError("Terac page layout changed (no opportunities found)")
    return out


# ----------------------------------------------------------------------------- company career pages
def _board(b):
    kind, slug, name = b["kind"], b["slug"], b["name"]
    if kind == "greenhouse":
        data = json.loads(fetch("https://boards-api.greenhouse.io/v1/boards/%s/jobs" % slug))
        return [job(name, j["id"], j["title"], name, (j.get("location") or {}).get("name", ""), j["absolute_url"],
                    iso_date(j.get("first_published") or j.get("updated_at")), scope="company")
                for j in data.get("jobs", [])]
    if kind == "ashby":
        data = json.loads(fetch("https://api.ashbyhq.com/posting-api/job-board/%s" % slug))
        out = []
        for j in data.get("jobs", []):
            locs = [j.get("location") or ""] + [s.get("location", "") for s in j.get("secondaryLocations") or []]
            loc = "; ".join(x for x in locs if x) + (" (remote)" if j.get("isRemote") else "")
            out.append(job(name, j["id"], j["title"], name, loc, j["jobUrl"], iso_date(j.get("publishedAt")),
                           scope="company", desc=j.get("descriptionPlain") or ""))
        return out
    if kind == "lever":
        out = []
        for j in json.loads(fetch("https://api.lever.co/v0/postings/%s?mode=json" % slug)):
            cat = j.get("categories") or {}
            loc = "; ".join(cat.get("allLocations") or [cat.get("location") or ""])
            if j.get("workplaceType") == "remote":
                loc += " (remote)"
            pub = datetime.fromtimestamp(j["createdAt"] / 1000, timezone.utc).date() if j.get("createdAt") else None
            out.append(job(name, j["id"], j["text"], name, loc, j["hostedUrl"], pub, scope="company",
                           desc=j.get("descriptionPlain") or ""))
        return out
    raise ValueError("unknown board kind " + kind)


def company_boards(cfg, today):
    """Returns (jobs, names of boards that failed)."""
    from concurrent.futures import ThreadPoolExecutor
    def one(b):
        try:
            return _board(b), None
        except Exception:
            return [], b["name"]
    jobs, failed = [], []
    with ThreadPoolExecutor(8) as ex:
        for js, f in ex.map(one, cfg["company_boards"]):
            jobs += js
            if f:
                failed.append(f)
    return jobs, failed


SOURCES = [("jobs.ge", jobs_ge), ("hr.ge", hr_ge), ("Jobicy", jobicy), ("Remote OK", remoteok),
           ("Remotive", remotive), ("We Work Remotely", weworkremotely), ("Working Nomads", workingnomads),
           ("RemJobs", remjobs), ("Terac", terac)]
