"""Модуль для получения постера и информации о фильме из TMDB.

Для запросов нужен токен TMDB_TOKEN в переменных окружения.
Ключ DEEPL_API_KEY добавляет перевод английского описания на русский.

Attributes:
    API_URL (str): Базовый адрес API TMDB.
    IMAGE_URL (str): Адрес для загрузки постеров в полном размере.
    SITE_URL (str): Основа ссылки на страницу фильма.
    LANGUAGE (str): Язык основного запроса.
    TIMEOUT (int): Время ожидания соединения и чтения в секундах.
    CAPTION_LIMIT (int): Максимальная длина подписи в символах.
    TMDB_TOKEN (str | None): Токен TMDB или None, если он не задан.
    DEEPL_API_KEY (str | None): Ключ DeepL или None, если он не задан.
    client (deepl.DeepLClient | None): Переводчик или None без ключа.
"""

import os
import requests


API_URL = "https://api.themoviedb.org/3"
IMAGE_URL = "https://image.tmdb.org/t/p/original"
SITE_URL = "https://www.themoviedb.org/movie"
LANGUAGE = "ru-RU"
TIMEOUT = 15
CAPTION_LIMIT = 1024
TMDB_TOKEN = os.getenv("TMDB_TOKEN")
DEEPL_API_KEY = os.getenv("DEEPL_API_KEY")

client = None
if DEEPL_API_KEY: # импортируем deepl только при наличии ключа для перевода
    import deepl
    client = deepl.DeepLClient(DEEPL_API_KEY)


def _get(path, params=None):
    """Запрашивает данные у TMDB.

    Args:
        path (str): Путь запроса, например /movie/603.
        params (dict | None): Параметры запроса, например язык.

    Returns:
        dict: Данные из JSON-ответа TMDB.

    Raises:
        requests.RequestException: Отсутствует токен, произошла ошибка
            запроса или ответ не удалось прочитать как словарь.
    """
    if not TMDB_TOKEN:
        raise requests.RequestException("Задайте переменную TMDB_TOKEN.")

    headers = {
        "accept": "application/json",
        "Authorization": f"Bearer {TMDB_TOKEN}",
    }

    url = API_URL + path
    response = requests.get(
        url, params=params, headers=headers, timeout=TIMEOUT
    )

    response.raise_for_status() # проверяем статус до разбора JSON, чтобы сразу выявить ошибку HTTP
    data = response.json()
    if not isinstance(data, dict):
        raise requests.RequestException("Ответ TMDB должен быть словарём.")
    return data


def get_poster(movie_id):
    """Ищет русский постер и при его отсутствии выбирает первый.

    Args:
        movie_id (int): Номер фильма в TMDB.

    Returns:
        str | None: Ссылка на постер или None, если постеров нет.

    Raises:
        requests.RequestException: Не удалось получить список постеров.
    """
    path = f"/movie/{movie_id}/images"
    params = {"include_image_language": "ru,en,null"}
    data = _get(path, params)
    # Если TMDB вернул null, цикл получит пустой список.
    posters = data.get("posters") or []
    first_url = None
    for poster in posters:
        file_path = poster.get("file_path")
        if not file_path:
            continue
        url = IMAGE_URL + file_path
        if poster.get("iso_639_1") == "ru":
            return url
        if first_url is None: # запоминаем первый постер на случай, если русского не будет
            first_url = url
    return first_url


def _format_runtime(minutes):
    """Переводит длительность в часы и минуты.

    Args:
        minutes (int | None): Длительность в минутах или None.

    Returns:
        str: Длительность вида «2 ч 15 мин». Для None, нуля и отрицательных
            значений возвращается пустая строка.
    """
    if minutes is None or minutes <= 0:
        return ""

    hours = minutes // 60
    mins = minutes % 60
    if hours == 0:
        return f"{mins} мин"
    if mins == 0:
        return f"{hours} ч"
    return f"{hours} ч {mins} мин"


def _shorten(text, limit):
    """Укорачивает текст по границе слова, когда это возможно.

    Args:
        text (str): Исходный текст.
        limit (int): Максимальное число символов вместе с многоточием.

    Returns:
        str: Текст в пределах лимита или пустая строка при limit <= 0.
    """
    if limit <= 0:
        return ""
    if len(text) <= limit:
        return text


    cut = text[:limit - 1] # оставляем один символ под многоточие
    last_space = cut.rfind(" ")
    if last_space >= limit // 2: # обрезаем по последнему пробелу только если он стоит во второй половине лимита
        cut = cut[:last_space]
    return cut.rstrip(" ,.;:—-") + "…"


def _translate(text):
    """Переводит английское описание на русский через DeepL.

    Args:
        text (str): Английское описание фильма.

    Returns:
        str: Перевод или исходный текст при отсутствии ключа или сбое DeepL.
    """
    # Без ключа DeepL оставляем английское описание.
    if text == "" or client is None:
        return text

    try:
        result = client.translate_text(text, target_lang="RU")
        return result.text
    except deepl.DeepLException:
        print("DeepL недоступен. Используем исходное описание.")
        return text


def _names(items):
    """Собирает имена или названия из ответа TMDB в одну строку.

    Args:
        items (list[dict]): Список словарей с полем name.

    Returns:
        str: Имена или названия через запятую. Для пустого списка
            возвращается пустая строка.
    """
    names = []
    # У жанров, стран и людей название или имя хранится в поле name.
    for item in items:
        name = item.get("name")
        if name:
            names.append(name)
    return ", ".join(names)


def _overview(movie, path):
    """Получает описание фильма, при необходимости запрашивает английское.

    Args:
        movie (dict): Данные фильма на русском языке.
        path (str): Путь к фильму в API TMDB.

    Returns:
        str: Описание фильма или пустая строка, если его нет.
    """
    text = movie.get("overview") or ""
    if text.strip():
        return text.strip()

    try:
        english_movie = _get(path, {"language": "en-US"}) # запрашиваем описание на английском только если русского описания нет
    except requests.RequestException:
        return "" # при сбое второго запроса показываем карточку без описания

    text = english_movie.get("overview") or ""
    return _translate(text.strip())


def get_info(movie_id):
    """Собирает карточку фильма для подписи к постеру.

    Args:
        movie_id (int): Номер фильма в TMDB.

    Returns:
        str: Подпись с данными фильма, доступным описанием и ссылкой.
            При нехватке места текст сокращается с сохранением ссылки.

    Raises:
        requests.RequestException: Не удалось выполнить основной запрос.
    """
    path = f"/movie/{movie_id}"
    params = {"language": LANGUAGE, "append_to_response": "credits"} # параметр append_to_response добавляет состав фильма к тому же ответу
    movie = _get(path, params)

    overview = _overview(movie, path)

    original = movie.get("original_title")
    title = movie.get("title") or original or "Без названия"
    first_line = f"🎬 {title}"
    date = movie.get("release_date")
    if date:
        first_line += f" ({date[:4]})"
    lines = [first_line]

    if original and original != title:
        lines.append(f"({original})")

    tagline = (movie.get("tagline") or "").strip()
    if tagline:
        lines.append(f"«{tagline}»")

    details = []
    rating = movie.get("vote_average")
    votes = movie.get("vote_count")
    if rating and votes:
        rating = round(float(rating), 1)
        details.append(f"⭐ Рейтинг: {rating}/10 ({votes} оценок)")

    runtime = _format_runtime(movie.get("runtime"))
    if runtime:
        details.append(f"⏱ Длительность: {runtime}")

    credits = movie.get("credits") or {}
    directors = []
    crew = credits.get("crew") or []
    for person in crew:
        if person.get("job") == "Director":
            directors.append(person)

    cast = credits.get("cast") or []
    # группируем списки словарей, чтобы оформить их одним циклом
    groups = {
        "🎭 Жанр": movie.get("genres"),
        "🌍 Страна": movie.get("production_countries"),
        "🎥 Режиссёр": directors[:2],
        "👥 В ролях": cast[:5],
    }
    for label in groups:
        items = groups[label]
        if items:
            details.append(label + ": " + _names(items))

    if details:
        lines.append("")
        lines += details

    header = "\n".join(lines)

    link = f"🔗 {SITE_URL}/{movie_id}"
    header_limit = CAPTION_LIMIT - len(link) - 2 # оставляем место для ссылки и двух переносов строки перед ней
    reserved = 0
    if overview:
        reserved = min(len(overview), 400) + 2 # резервируем до 400 символов описания и два переноса строки
    header = _shorten(header, header_limit - reserved)
    room = header_limit - len(header) - 2  # описание может занять всё свободное место, даже больше 400 символов
    overview = _shorten(overview, room)

    if overview:
        header += "\n\n" + overview
    return header + "\n\n" + link
