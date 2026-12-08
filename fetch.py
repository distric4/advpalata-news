
def is_boilerplate(text):
    """Отсекает контакты, адреса и служебные блоки сайта."""

    text = clean_text(text).lower()

    patterns = [
        r"664047",
        r"г\.\s*иркутск",
        r"байкальская",
        r"офис\s*901",
        r"8-3952",
        r"246-822",
        r"246-703",
        r"@yandex",
        r"при перепечатке",
        r"copyright",
        r"©\s*2006",
        r"адвокатская палата иркутской области!?",
        r"с уважением,\s*адвокатская палата",
    ]

    return any(re.search(pattern, text) for pattern in patterns)


def extract_description(url, title):
    """Загружает страницу новости и извлекает начало текста."""

    try:
        page = download(url)

        parser = ArticleParser()
        parser.feed(page)

        paragraphs = []

        for paragraph in parser.paragraphs:
            paragraph = clean_text(paragraph)

            if not paragraph:
                continue

            if paragraph.lower() == clean_text(title).lower():
                continue

            if is_boilerplate(paragraph):
                continue

            paragraphs.append(paragraph)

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
