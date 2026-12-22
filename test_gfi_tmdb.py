"""Проверки длительности, текста, названий и перевода без сети."""

from unittest.mock import patch

import gfi_tmdb as api


def test_runtime_normal():
    assert api._format_runtime(136) == "2 ч 16 мин"
    assert api._format_runtime(120) == "2 ч"
    assert api._format_runtime(45) == "45 мин"


def test_runtime_negative():
    assert api._format_runtime(None) == ""
    assert api._format_runtime(0) == ""
    assert api._format_runtime(-5) == ""


def test_shorten_normal():
    assert api._shorten("Привет мир", 8) == "Привет…"
    assert api._shorten("Текст", 5) == "Текст"
    assert api._shorten("Слово", 3) == "Сл…"


def test_shorten_negative():
    assert api._shorten("Текст", 0) == ""
    assert api._shorten("Текст", -5) == ""


def test_names_normal():
    genres = [{"name": "Комедия"}, {"name": "Драма"}]
    assert api._names(genres) == "Комедия, Драма"


def test_names_negative():
    assert api._names([]) == ""
    assert api._names([{}, {"name": ""}]) == ""  # нет ключа или имя пустое


def test_translate_normal():
    with patch.object(api, "client") as translator:  # временно подменяем клиент
        translator.translate_text.return_value.text = "Привет"
        assert api._translate("Hello") == "Привет"
        translator.translate_text.assert_called_once_with(
            "Hello", target_lang="RU"
        )


def test_translate_without_key():
    with patch.object(api, "client", None):  # имитируем отсутствие ключа
        assert api._translate("Hello") == "Hello"
