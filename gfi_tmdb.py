"""Модуль для получения постера и информации о фильме из TMDB.

Публичные функции:
    get_poster(movie_id) -> str | None
    get_info(movie_id)   -> str

Ключи читаются из переменных окружения и в коде не хранятся.

Авторизация в TMDB: переменная окружения TMDB_TOKEN.
Нужен API Read Access Token (длинный, начинается с "eyJ"): он передаётся
в заголовке Authorization. Короткий API Key (32 символа) не подходит.
Токен берётся на https://www.themoviedb.org/settings/api

Если у фильма нет русского описания, берётся английское и переводится
на русский через DeepL API (ключ в переменной окружения DEEPL_API_KEY;
без неё импорт модуля завершится ошибкой).

Attributes:
    client (deepl.DeepLClient): Клиент DeepL для перевода текста. Ключ берётся
        из переменной окружения DEEPL_API_KEY.
    API_URL (str): Базовый адрес API TMDB версии 3.
    IMAGE_URL (str): Базовый адрес изображений TMDB в оригинальном размере.
    SITE_URL (str): Базовый адрес страницы фильма на сайте TMDB.
    LANGUAGE (str): Язык, на котором запрашивается информация о фильме.
    TIMEOUT (int): Максимальное время ожидания ответа сервера в секундах.
    CAPTION_LIMIT (int): Максимальная длина подписи к фото в Telegram.
    TMDB_TOKEN (str | None): Токен авторизации из переменной окружения
        TMDB_TOKEN. Если переменная не задана, равен None, и TMDB отвечает
        ошибкой 401.
    _session (requests.Session): Общая HTTP-сессия для запросов к TMDB.
"""
import os
from typing import Optional
import deepl
client = deepl.DeepLClient(os.getenv("DEEPL_API_KEY"))
import requests

API_URL = "https://api.themoviedb.org/3"
IMAGE_URL = "https://image.tmdb.org/t/p/original"  # см. image-basics
SITE_URL = "https://www.themoviedb.org/movie"
LANGUAGE = "ru-RU"
TIMEOUT = 15

CAPTION_LIMIT = 1024  # лимит подписи к фото в Telegram

TMDB_TOKEN = os.getenv("TMDB_TOKEN")  # токен только из окружения, в коде его нет

_session = requests.Session()  # одна сессия на все запросы: переиспользует соединение

def _get(path: str, **params) -> dict:
    """Выполняет GET-запрос к TMDB с авторизацией.

    Args:
        path (str): Путь метода API, начинающийся с "/",
            например "/movie/550".
        **params: Параметры строки запроса, например language="ru-RU".

    Returns:
        dict: Ответ сервера, разобранный из JSON.

    Raises:
        requests.HTTPError: Если сервер вернул код ошибки 4xx или 5xx.
        requests.RequestException: Если запрос не удалось выполнить
            (нет соединения, истекло время ожидания и т. п.).
    """
    headers = {"accept": "application/json"}
    headers["Authorization"] = f"Bearer {TMDB_TOKEN}"  # без токена TMDB вернёт 401

    response = _session.get(
        f"{API_URL}{path}", params=params, headers=headers, timeout=TIMEOUT
    )
    response.raise_for_status()  # ошибка 4xx/5xx превращается в исключение сразу
    return response.json()


def get_poster(movie_id: int) -> Optional[str]:
    """Возвращает полную ссылку на постер фильма.

    Сначала ищется постер на русском языке, если такого нет, берётся
    первый из доступных. Учитываются только постеры на русском, английском
    и без указания языка.

    Args:
        movie_id (int): ID фильма в TMDB.

    Returns:
        Optional[str]: URL постера или None, если у фильма нет
        подходящих постеров.

    Raises:
        requests.HTTPError: Если сервер вернул код ошибки.
        requests.RequestException: Если запрос не удалось выполнить.
    """
    data = _get(
        f"/movie/{movie_id}/images",
        include_image_language="ru,en,null",
    )
    posters = data.get("posters") or []
    if not posters:
        return None

    chosen = next((p for p in posters if p.get("iso_639_1") == "ru"), posters[0])  # русский постер в приоритете, иначе первый
    return IMAGE_URL + chosen["file_path"]


def _format_runtime(minutes: Optional[int]) -> str:
    """Преобразует длительность из минут в читаемую строку.

    Args:
        minutes (Optional[int]): Длительность фильма в минутах.

    Returns:
        str: Строка вида "2 ч 15 мин", "2 ч" или "45 мин". Пустая строка,
        если длительность равна None или 0.
    """
    if not minutes:
        return ""
    hours, mins = divmod(minutes, 60)
    if hours and mins:
        return f"{hours} ч {mins} мин"
    if hours:
        return f"{hours} ч"
    return f"{mins} мин"


def _shorten(text: str, limit: int) -> str:
    """Обрезает текст до заданной длины по возможности по границе слова.

    Args:
        text (str): Исходный текст.
        limit (int): Максимальная длина результата вместе с многоточием.

    Returns:
        str: Исходный текст, если он не длиннее limit. Иначе обрезанный
        текст с многоточием в конце. Пустая строка, если limit не больше 0.
    """
    if limit <= 0:
        return ""
    if len(text) <= limit:
        return text
    cut = text[: limit - 1].rsplit(" ", 1)[0]  # limit - 1 оставляет место под «…», rsplit убирает неполное слово
    return cut.rstrip(" ,.;:—-") + "…"

def _translate(text: str) -> str:
    """Переводит текст на русский язык с помощью DeepL API.

    Исключения не пробрасываются: при ошибке перевода сообщение выводится
    в консоль, а функция возвращает исходный текст.

    Args:
        text (str): Текст для перевода.

    Returns:
        str: Переведённый текст. Пустая строка, если text пустой.
        Исходный текст, если перевод не удался.
    """
    if not text:
        return ""
    try:
        result = client.translate_text(text, target_lang="RU")
        return result.text
    except Exception as e:  # при сбое возвращаем оригинал, чтобы бот не падал
        print(f"Ошибка перевода текста: {e}")
        return text

def get_info(movie_id: int) -> str:
    """Возвращает текст с информацией о фильме для отправки в Telegram.

    Текст обычный (без разметки), с эмодзи. Описание фильма обрезается,
    чтобы текст по возможности уместился в подпись к фото (1024 символа).
    Если описания на русском языке нет, берётся английское и переводится
    на русский.

    Args:
        movie_id (int): ID фильма в TMDB.

    Returns:
        str: Отформатированный многострочный текст: название, год, рейтинг,
        длительность, жанры, страны, режиссёр, актёры, описание и ссылка.
        Строки, для которых нет данных, пропускаются.

    Raises:
        requests.HTTPError: Если сервер вернул код ошибки.
        requests.RequestException: Если запрос не удалось выполнить.
    """
    movie = _get(
        f"/movie/{movie_id}",
        language=LANGUAGE,
        append_to_response="credits",  # актёры и съёмочная группа тем же запросом
    )

    # Если описания на русском нет, берём английское и переводим
    overview = (movie.get("overview") or "").strip()
    if not overview:
        en = _get(f"/movie/{movie_id}", language="en-US")
        overview = (en.get("overview") or "").strip()
        overview = _translate(overview)
    title = movie.get("title") or movie.get("original_title") or "Без названия"
    original = movie.get("original_title") or ""
    year = (movie.get("release_date") or "")[:4]

    lines = [f"🎬 {title}" + (f" ({year})" if year else "")]
    if original and original != title:
        lines.append(f"({original})")

    tagline = (movie.get("tagline") or "").strip()
    if tagline:
        lines.append(f"«{tagline}»")

    lines.append("")

    rating = movie.get("vote_average")
    votes = movie.get("vote_count")
    if rating and votes:
        lines.append(f"⭐ Рейтинг: {rating:.1f}/10 ({votes} оценок)")

    runtime = _format_runtime(movie.get("runtime"))
    if runtime:
        lines.append(f"⏱ Длительность: {runtime}")

    genres = ", ".join(g["name"] for g in movie.get("genres", []))
    if genres:
        lines.append(f"🎭 Жанр: {genres}")

    countries = ", ".join(c["name"] for c in movie.get("production_countries", []))
    if countries:
        lines.append(f"🌍 Страна: {countries}")

    credits = movie.get("credits") or {}
    directors = [
        p["name"] for p in credits.get("crew", []) if p.get("job") == "Director"
    ]
    if directors:
        lines.append(f"🎥 Режиссёр: {', '.join(directors[:2])}")

    cast = [p["name"] for p in credits.get("cast", [])[:5]]
    if cast:
        lines.append(f"👥 В ролях: {', '.join(cast)}")

    link = f"🔗 {SITE_URL}/{movie_id}"

    # Описание подрезаем так, чтобы всё влезло в подпись к фото
    head = "\n".join(lines)
    if overview:
        room = CAPTION_LIMIT - len(head) - len(link) - 6  # 6 символов запаса под переносы строк
        overview = _shorten(overview, room)
        parts = [head, "", overview, "", link] if overview else [head, "", link]
    else:
        parts = [head, "", link]

    return "\n".join(parts)