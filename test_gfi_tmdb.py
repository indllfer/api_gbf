"""Простые тесты для 5 функций модуля gfi_tmdb.

Функции: _get, get_poster, _format_runtime, _shorten, get_info.
Для каждой: обычный тест (всё хорошо) и отрицательный (плохие данные).

Запуск:  pytest -v
Сеть не нужна: запросы к TMDB подменяются заглушками.
"""

import pytest
import requests

import gfi_tmdb
from gfi_tmdb import (
    IMAGE_URL,
    SITE_URL,
    _format_runtime,
    _get,
    _shorten,
    get_info,
    get_poster,
)


class FakeResponse:
    """Подделка ответа requests."""

    def __init__(self, data=None, error=None):
        self._data = data or {}
        self._error = error

    def raise_for_status(self):
        if self._error:
            raise self._error

    def json(self):
        return self._data


# ---------------------- 1. _format_runtime ----------------------

def test_format_runtime_normal():
    assert _format_runtime(136) == "2 ч 16 мин"
    assert _format_runtime(120) == "2 ч"
    assert _format_runtime(45) == "45 мин"


def test_format_runtime_negative():
    assert _format_runtime(None) == ""
    assert _format_runtime(0) == ""


# ------------------------- 2. _shorten --------------------------

def test_shorten_normal():
    assert _shorten("короткий текст", 100) == "короткий текст"

    result = _shorten("слово " * 50, 20)
    assert len(result) <= 20
    assert result.endswith("…")


def test_shorten_negative():
    assert _shorten("любой текст", 0) == ""
    assert _shorten("любой текст", -5) == ""


# --------------------------- 3. _get ----------------------------

def test_get_negative_http_error(monkeypatch):
    """Ошибка сервера (например 404) не прячется."""
    error = requests.HTTPError("404 Not Found")
    monkeypatch.setattr(
        gfi_tmdb._session, "get", lambda *a, **k: FakeResponse(error=error)
    )

    with pytest.raises(requests.HTTPError):
        _get("/movie/0")


# ------------------------ 4. get_poster -------------------------

def test_get_poster_normal(monkeypatch):
    data = {"posters": [{"file_path": "/a.jpg", "iso_639_1": "en"}]}
    monkeypatch.setattr(gfi_tmdb, "_get", lambda path, **params: data)

    assert get_poster(603) == IMAGE_URL + "/a.jpg"


def test_get_poster_negative(monkeypatch):
    monkeypatch.setattr(gfi_tmdb, "_get", lambda path, **params: {"posters": []})

    assert get_poster(603) is None


# ------------------------- 5. get_info --------------------------

def test_get_info_normal(monkeypatch):
    movie = {
        "title": "Матрица",
        "original_title": "The Matrix",
        "release_date": "1999-03-30",
        "vote_average": 8.2,
        "vote_count": 25000,
        "runtime": 136,
        "genres": [{"name": "фантастика"}],
        "overview": "Хакер узнаёт правду.",
    }
    monkeypatch.setattr(gfi_tmdb, "_get", lambda path, **params: movie)

    text = get_info(603)

    assert "Матрица (1999)" in text
    assert "8.2/10" in text
    assert "2 ч 16 мин" in text
    assert "фантастика" in text
    assert f"{SITE_URL}/603" in text


def test_get_info_negative_empty_data(monkeypatch):
    """Пустой ответ TMDB: нет падения, есть заглушка и ссылка."""
    monkeypatch.setattr(gfi_tmdb, "_get", lambda path, **params: {})

    text = get_info(1)

    assert "Без названия" in text
    assert f"{SITE_URL}/1" in text
