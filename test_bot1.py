"""
Функции: result_kb, skip_kb, mood_title.
Запуск:  python -m pytest -v
"""

#ПОДГОТОВКА
import os
import sys
import types
from bot1 import mood_title, result_kb, skip_kb
#1. result_kb: кнопки под фильмом

def test_result_kb_normal():
    """Есть следующий фильм, значит кнопок 2."""
    kb = result_kb(True)

    assert len(kb.inline_keyboard[0]) == 2
    assert kb.inline_keyboard[0][0].text == "Другой фильм"
    assert kb.inline_keyboard[0][1].text == "Новый подбор"


def test_result_kb_negative():
    """Фильмов больше нет, значит кнопка только 1."""
    kb = result_kb(False)

    assert len(kb.inline_keyboard[0]) == 1
    assert kb.inline_keyboard[0][0].text == "Новый подбор"


#2. skip_kb: кнопка «Пропустить»

def test_skip_kb_normal():
    """Есть кнопка «Пропустить» с меткой skip."""
    kb = skip_kb()

    assert kb.inline_keyboard[0][0].text == "Пропустить"
    assert kb.inline_keyboard[0][0].callback_data == "skip"


def test_skip_kb_negative():
    """Лишних кнопок нет: одна кнопка и один ряд, и это не «Другой фильм»."""
    kb = skip_kb()

    assert len(kb.inline_keyboard) == 1
    assert len(kb.inline_keyboard[0]) == 1
    assert kb.inline_keyboard[0][0].callback_data != "next"


# 3. mood_title: название настроения

def test_mood_title_normal():
    """Строка остаётся строкой."""
    assert mood_title(1) == 'ТЕПЛО И РОМАНТИКА'


def test_mood_title_negative():
    assert mood_title(5) == "ФАНТАСТИКА И НОВЫЕ МИРЫ"
