"""Тесты функций модуля gfi_tmdb.

Запуск из корневой папки проекта:
    pytest -v

Запуск только этого файла из той же папки:
    pytest test_gfi_tmdb.py -v

Для этих восьми тестов интернет и ключи API не нужны.
В тестах перевода patch.object временно заменяет клиент DeepL.
"""

from unittest.mock import patch

import gfi_tmdb as api


def test_runtime_normal():
    """Проверяет вывод часов с минутами, целых часов и отдельных минут."""
    assert api._format_runtime(136) == "2 ч 16 мин"
    assert api._format_runtime(120) == "2 ч"
    assert api._format_runtime(45) == "45 мин"


def test_runtime_negative():
    """Проверяет пустой результат для None, нуля и отрицательных минут."""
    assert api._format_runtime(None) == ""
    assert api._format_runtime(0) == ""
    assert api._format_runtime(-5) == ""


def test_shorten_normal():
    """Проверяет два способа обрезки и текст ровно на границе лимита."""
    assert api._shorten("Привет мир", 8) == "Привет…"
    assert api._shorten("Текст", 5) == "Текст"
    assert api._shorten("Слово", 3) == "Сл…"


def test_shorten_negative():
    """Проверяет пустой результат при нулевом и отрицательном лимите."""
    assert api._shorten("Текст", 0) == ""
    assert api._shorten("Текст", -5) == ""


def test_names_normal():
    """Проверяет порядок названий и разделитель между ними."""
    genres = [{"name": "Комедия"}, {"name": "Драма"}]
    assert api._names(genres) == "Комедия, Драма"


def test_names_negative():
    """Проверяет пустой список, отсутствие ключа name и пустое имя."""
    assert api._names([]) == ""
    assert api._names([{}, {"name": ""}]) == ""  # нет ключа или имя пустое


def test_translate_normal():
    """Проверяет текст перевода и единственный вызов с языком RU."""
    with patch.object(api, "client") as translator:  # временно подменяем клиент
        translator.translate_text.return_value.text = "Привет"
        assert api._translate("Hello") == "Привет"
        translator.translate_text.assert_called_once_with(
            "Hello", target_lang="RU"
        )


def test_translate_without_key():
    """Проверяет, что без клиента DeepL сохраняется исходный текст."""
    with patch.object(api, "client", None):  # имитируем отсутствие ключа
        assert api._translate("Hello") == "Hello"
