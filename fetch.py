"""Новости с главной advpalata-irk.ru -> public/news.json.

Запускается GitHub Actions каждые 4 часа (см. .github/workflows/news.yml),
можно запустить и вручную: python fetch.py
"""
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone
from html import unescape
from pathlib import Path

PAGE = "https://advpalata-irk.ru/"
LIST = "https://advpalata-irk.ru/novosti-2"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
LIMIT = 10

DATE = re.compile(r'element-itemcreated"[^>]*>\s*(\d{1,2}\.\d{1,2}\.\d{2,4})')
ITEM = re.compile(r'element-itemname"[^>]*>\s*<a\b([^>]*)>(.*?)</a>', re.S)
HREF = re.compile(r'''href\s*=\s*["']?([^"' >]+)''', re.I)
TAG = re.compile(r"<[^>]+>")


def download(url):
    error = None
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read().decode("utf-8", "replace")
        except OSError as exc:
            error = exc
            time.sleep(5 * (attempt + 1))
    sys.exit(f"Не удалось скачать {url}: {error}")


def parse(page):
    dates = [(match.start(), match.group(1)) for match in DATE.finditer(page)]
    items = []
    for match in ITEM.finditer(page):
        href = HREF.search(match.group(1))
        if not href or "/item/" not in href.group(1):
            continue
        url = href.group(1)
        if url.startswith("/"):
            url = "https://advpalata-irk.ru" + url
        title = " ".join(unescape(TAG.sub(" ", match.group(2))).replace("\xa0", " ").split())
        older = [date for position, date in dates if position < match.start()]
        items.append({"date": older[-1] if older else "", "title": title, "url": url})
    return items[:LIMIT]


def main():
    items = parse(download(PAGE))
    if not items:
        sys.exit("Новости не найдены: похоже, изменилась вёрстка advpalata-irk.ru")
    data = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "source": LIST, "items": items}
    public = Path(__file__).with_name("public")
    public.mkdir(exist_ok=True)
    (public / "news.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Ок: {len(items)} новостей, последняя — {items[0]['date']} {items[0]['title']}")


if __name__ == "__main__":
    main()
