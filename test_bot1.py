import os
import sys
import types

import pytest

os.environ["BOT_TOKEN"] = "123456:TEST_TOKEN"

try:
    import gbf_tmdb  # noqa: F401
except ImportError:
    stub = types.ModuleType("gbf_tmdb")
    stub.get_best = lambda *args, **kwargs: []
    stub.mood_list = []
    sys.modules["gbf_tmdb"] = stub

import bot1
from bot1 import mood_kb, result_kb, sort_kb

def texts(markup):
    return [[b.text for b in row] for row in markup.inline_keyboard]


def datas(markup):
    return [[b.callback_data for b in row] for row in markup.inline_keyboard]


# ------------------------- 1. result_kb --------------------------

def test_result_kb_normal():
    kb = result_kb(True)

    assert texts(kb) == [["Другой фильм", "Новый подбор"]]
    assert datas(kb) == [["next", "restart"]]


def test_result_kb_negative():
    """Фильмы закончились: остаётся только «Новый подбор»."""
    kb = result_kb(False)

    assert texts(kb) == [["Новый подбор"]]
    assert "next" not in datas(kb)[0]


# -------------------------- 2. sort_kb ---------------------------

def test_sort_kb_normal(monkeypatch):
    monkeypatch.setattr(bot1, "SORT_TYPES", {0: "По оценке", 5: "По году"})

    kb = sort_kb()

    assert texts(kb) == [["По оценке"], ["По году"]]
    assert datas(kb) == [["sort:0"], ["sort:5"]]


def test_sort_kb_negative(monkeypatch):
    monkeypatch.setattr(bot1, "SORT_TYPES", {})

    assert sort_kb().inline_keyboard == []


# -------------------------- 3. mood_kb ---------------------------

def test_mood_kb_normal(monkeypatch):
    monkeypatch.setattr(bot1, "mood_list", ["Весёлое", "Грустное", "Спокойное"])

    kb = mood_kb()

    assert texts(kb) == [["Весёлое", "Грустное"], ["Спокойное"]]
    assert datas(kb) == [["mood:0", "mood:1"], ["mood:2"]]


def test_mood_kb_negative(monkeypatch):
    monkeypatch.setattr(bot1, "mood_list", [])

    assert mood_kb().inline_keyboard == []

#python -m pytest -v
