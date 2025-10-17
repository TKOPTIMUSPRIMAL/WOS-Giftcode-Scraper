# scraper.py
import re
import requests
from bs4 import BeautifulSoup
import json
import hashlib
from datetime import datetime

# --- CONFIG ---
SOURCE_URLS = ["https://www.mrguider.org/codes/whiteout-survival-codes-gift"
    # Put pages that announce codes (official dev blog pages, pinned Reddit posts, etc.)
    # e.g. "https://example.com/whiteout-announcements",
]
# Regex to match typical game codes — adjust to the code format used by the game.
# Example pattern: sequences of 6-12 uppercase letters/digits, possibly with hyphens
CODE_REGEX = re.compile(r'\b[A-Z0-9]{4,12}\b')
# Minimum length to avoid false positives (tweak to get better results)
MIN_LEN = 6

# Optional webhook to notify when new codes are found
DISCORD_WEBHOOK = ""  # set to your webhook URL or leave blank

# Filenames to update/commit
JSON_FILE = "codes.json"
HTML_FILE = "codes.html"
# -----------------

def fetch_text(url):
    print("Fetching", url)
    r = requests.get(url, timeout=15, headers={"User-Agent":"Mozilla/5.0 (code-scraper)"})
    r.raise_for_status()
    return r.text

def extract_codes_from_html(html):
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(separator=" ", strip=True)
    candidates = set(m.group(0) for m in CODE_REGEX.finditer(text) if len(m.group(0)) >= MIN_LEN)
    return candidates

def load_existing():
    try:
        with open(JSON_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return {item["code"] for item in data.get("codes", [])}
    except FileNotFoundError:
        return set()

def save_files(code_set):
    now = datetime.utcnow().isoformat() + "Z"
    data = {
        "updated_at": now,
        "codes": [{"code": c, "found_at": now} for c in sorted(code_set)]
    }
    with open(JSON_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    # simple HTML
    html = f"""<!doctype html>
<html>
<head><meta charset="utf-8"><title>Whiteout Survival codes</title></head>
<body>
<h1>Whiteout Survival — Known codes</h1>
<p>Updated: {now}</p>
<ul>
"""
    for c in sorted(code_set):
        html += f"<li><code>{c}</code></li>\n"
    html += "</ul>\n</body>\n</html>"
    with open(HTML_FILE, "w", encoding="utf-8") as f:
        f.write(html)

def notify_discord(new_codes):
    if not DISCORD_WEBHOOK or not new_codes:
        return
    payload = {
        "content": None,
        "embeds": [{
            "title": "New Whiteout Survival codes found",
            "description": "\n".join(f"`{c}`" for c in new_codes),
            "color": 0x00FF00
        }]
    }
    requests.post(DISCORD_WEBHOOK, json=payload, timeout=10)

def main():
    found = set()
    for url in SOURCE_URLS:
        try:
            html = fetch_text(url)
            codes = extract_codes_from_html(html)
            found.update(codes)
        except Exception as e:
            print("Error fetching", url, e)
    # optional: further heuristics (ignore words that are just normal dictionary words)
    # dedupe and uppercase
    found = {c.upper() for c in found}
    existing = load_existing()
    new = found - existing
    if new:
        print("New codes:", new)
    else:
        print("No new codes.")
    # union of existing + found so we don't drop old ones
    all_codes = existing.union(found)
    save_files(all_codes)
    if new:
        notify_discord(sorted(new))
    # exit status
    return 0

if __name__ == "__main__":
    main()
