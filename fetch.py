
"""
Новости с главной advpalata-irk.ru -> public/news.json.

Для каждой новости дополнительно загружается страница публикации
и извлекается краткое описание.

Запускается GitHub Actions каждые 4 часа.
Можно запустить вручную: python fetch.py
"""

import json
import re
import sys
import time
import urllib.request

from datetime import datetime, timezone
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin


PAGE = "https://advpalata-irk.ru/"
LIST = "https://advpalata-irk.ru/novosti-2"

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0 Safari/537.36"
)

LIMIT = 10
DESCRIPTION_LIMIT = 350


DATE = re.compile(
    r'element-itemcreated"[^>]*>\s*(\d{1,2}\.\d{1,2}\.\d{2,4})'
)

ITEM = re.compile(
    r'element-itemname"[^>]*>\s*<a\b([^>]*)>(.*?)</a>',
    re.S
)

HREF = re.compile(
    r'''href\s*=\s*["']?([^"' >]+)''',
    re.I
)

TAG = re.compile(r"<[^>]+>")


class ArticleParser(HTMLParser):
    """Извлекает текст абзацев публикации."""

    SKIP_TAGS = {
        "script", "style", "nav", "header",
        "footer", "aside", "form", "noscript"
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip_depth = 0
        self.paragraph_depth = 0
        self.current_paragraph = []
        self.paragraphs = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()

        if tag in self.SKIP_TAGS:
            self.skip_depth += 1
            return

        if self.skip_depth:
            return

        if tag == "p":
            self.paragraph_depth += 1
            if self.paragraph_depth == 1:
                self.current_paragraph = []

    def handle_endtag(self, tag):
        tag = tag.lower()

        if tag in self.SKIP_TAGS and self.skip_depth:
            self.skip_depth -= 1
            return

        if self.skip_depth:
            return

        if tag == "p" and self.paragraph_depth:
            self.paragraph_depth -= 1

            if self.paragraph_depth == 0:
                text = clean_text(" ".join(self.current_paragraph))

                if text:
                    self.paragraphs.append(text)

                self.current_paragraph = []

    def handle_data(self, data):
        if self.skip_depth:
            return

        if self.paragraph_depth:
            self.current_paragraph.append(data)


def clean_text(text):
    """Удаляет лишние пробелы и HTML-сущности."""

    text = unescape(text or "")
    text = text.replace("\xa0", " ")
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def make_description(text, limit=DESCRIPTION_LIMIT):
    """Формирует короткий анонс с завершением по границе слова."""

    text = clean_text(text)

    if len(text) <= limit:
        return text

    shortened = text[:limit].rsplit(" ", 1)[0].strip()

    # По возможности заканчиваем предложение целиком
    last_sentence = max(
        shortened.rfind("."),
        shortened.rfind("!"),
        shortened.rfind("?")
    )

    if last_sentence > limit * 0.55:
        shortened = shortened[:last_sentence + 1]
    else:
        shortened += "..."

    return shortened


def download(url):
    """Загружает страницу с несколькими попытками."""

    error = None

    for attempt in range(3):
        try:
            request = urllib.request.Request(
                url,
                headers={
                    "User-Agent": UA,
                    "Accept": "text/html"
                }
            )

            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read().decode(
                    "utf-8", "replace"
                )

        except OSError as exc:
            error = exc
            time.sleep(5 * (attempt + 1))

    raise RuntimeError(
        f"Не удалось скачать {url}: {error}"
    )


def extract_description(url, title):
    """Загружает страницу новости и извлекает начало текста."""

    try:
        page = download(url)

        parser = ArticleParser()
        parser.feed(page)

        paragraphs = parser.paragraphs

        # Убираем повтор заголовка, если он попал в текст
        paragraphs = [
            p for p in paragraphs
            if p.lower() != clean_text(title).lower()
        ]

        text = " ".join(paragraphs)

        if not text:
            print(f"Предупреждение: текст не найден — {url}")
            return ""

        return make_description(text)

    except Exception as exc:
        print(
            f"Предупреждение: не удалось получить описание "
            f"для {url}: {exc}"
        )
        return ""


def parse(page):
    """Извлекает список новостей с главной страницы."""

    dates = [
        (match.start(), match.group(1))
        for match in DATE.finditer(page)
    ]

    items = []

    for match in ITEM.finditer(page):
        href = HREF.search(match.group(1))

        if not href or "/item/" not in href.group(1):
            continue

        url = urljoin(PAGE, href.group(1))

        if not url.startswith("https://advpalata-irk.ru/"):
            continue

        title = clean_text(
            TAG.sub(" ", match.group(2))
        )

        older = [
            date for position, date in dates
            if position < match.start()
        ]

        date = older[-1] if older else ""

        items.append({
            "date": date,
            "title": title,
            "url": url,
            "description": ""
        })

    return items[:LIMIT]


def main():
    print("Загружаем список новостей...")

    items = parse(download(PAGE))

    if not items:
        sys.exit(
            "Новости не найдены: похоже, изменилась "
            "вёрстка advpalata-irk.ru"
        )

    print(f"Найдено новостей: {len(items)}")
    print("Получаем описания публикаций...")

    for index, item in enumerate(items, start=1):
        print(
            f"[{index}/{len(items)}] {item['title']}"
        )

        item["description"] = extract_description(
            item["url"],
            item["title"]
        )

        # Небольшая пауза между запросами
        time.sleep(1)

    data = {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "source": LIST,
        "items": items
    }

    public = Path(__file__).with_name("public")
    public.mkdir(exist_ok=True)

    (public / "news.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n"
    )

    print(
        f"\nГотово: {len(items)} новостей."
    )

    print(
        f"Последняя новость: "
        f"{items[0]['date']} {items[0]['title']}"
    )

    print(
        "Описаний получено: "
        f"{sum(bool(item['description']) for item in items)}"
    )


if __name__ == "__main__":
    main()
