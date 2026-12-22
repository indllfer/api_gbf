"""
Тесты для bot1.py.
Запуск:  python -m pytest -v
"""
import pytest

from bot1 import BotError, mood_title, result_kb, skip_kb, read_number


def test_result_kb_positive():
    """Есть следующий фильм, значит кнопок 2."""
    kb = result_kb(True)

    assert len(kb.inline_keyboard[0]) == 2
    assert kb.inline_keyboard[0][0].text == "Другой фильм"
    assert kb.inline_keyboard[0][1].text == "Новый подбор"


def test_result_kb_negative():
    """Вызов без аргумента has_next даёт TypeError."""
    with pytest.raises(TypeError):
        result_kb()


def test_skip_kb_positive():
    """Есть кнопка «Пропустить» с меткой skip."""
    kb = skip_kb()

    assert kb.inline_keyboard[0][0].text == "Пропустить"
    assert kb.inline_keyboard[0][0].callback_data == "skip"


def test_skip_kb_negative():
    """Функция не принимает аргументов: skip_kb(5) даёт TypeError."""
    with pytest.raises(TypeError):
        skip_kb(5)


def test_mood_title_positive():
    """Номер 1 даёт второе настроение."""
    assert mood_title(1) == "ТЕПЛО И РОМАНТИКА"


def test_mood_title_negative():
    """Номера 99 в списке нет, будет IndexError."""
    with pytest.raises(IndexError):
        mood_title(99)


def test_read_number_positive():
    """Ввод числа 123 в строке даёт число 123."""
    assert read_number("123", 0, 1000, "Тест") == 123


def test_read_number_negative():
    """Ввод нечислового значения даёт BotError."""
    with pytest.raises(BotError):
        read_number("зернац", 0, 1000, "Тест")
