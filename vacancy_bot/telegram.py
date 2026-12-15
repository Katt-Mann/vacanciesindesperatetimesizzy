import html
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request


def send(text):
    # strip(): a secret pasted with a trailing space or line break would break the request
    token, chat = os.environ["TELEGRAM_BOT_TOKEN"].strip(), os.environ["TELEGRAM_CHAT_ID"].strip()
    data = urllib.parse.urlencode({"chat_id": chat, "text": text, "parse_mode": "HTML",
                                   "disable_web_page_preview": "true"}).encode()
    for attempt in range(4):
        try:
            with urllib.request.urlopen("https://api.telegram.org/bot%s/sendMessage" % token, data, timeout=30) as r:
                json.load(r)
            time.sleep(1.1)
            return
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 3:
                time.sleep(5 * (attempt + 1))
                continue
            raise RuntimeError("Telegram refused the message (HTTP %d)" % e.code) from None
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            if attempt == 3:
                raise RuntimeError("Could not reach Telegram after 4 tries") from None
            time.sleep(5 * (attempt + 1))  # dropped connection: wait and try again


def card(j, new=True):
    e = html.escape
    lines = ["%s<b>%s</b>" % ("🆕 " if new else "", e(j["title"]))]
    if j["company"]:
        lines.append("🏢 " + e(j["company"]))
    if j["location"]:
        lines.append("📍 " + e(j["location"]))
    when = []
    if j["published"]:
        when.append("posted " + j["published"].strftime("%d %b"))
    if j["deadline"]:
        when.append("deadline " + e(j["deadline"]))
    if when:
        lines.append("🗓 " + ", ".join(when))
    lines.append('🔗 <a href="%s">%s</a>' % (e(j["url"], quote=True), e(j["source"])))
    return "\n".join(lines)
