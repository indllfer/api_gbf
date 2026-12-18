import pytest

import gbf_tmdb.main as main_module
from gbf_tmdb.main import Film
from gbf_tmdb.moods import (
    GBFMoodError,
    Mood,
    mood_list,
)


def test_positive_mood_builds_or_parameters():
    mood = Mood([35, 16], [0.6, 0.4], [303310, 325765])

    assert mood.with_genres_param() == "35|16"
    assert mood.with_keywords_param() == "303310|325765"


def test_positive_mood_calculates_genre_score():
    mood = Mood([35, 16], [0.6, 0.4], [303310])

    assert mood.calculate_genre_score([16, 35]) == pytest.approx(1.0)
    assert mood.calculate_genre_score([35]) == pytest.approx(0.6)


def test_positive_mood_calculates_combined_score():
    mood = Mood([35, 16], [0.6, 0.4], [303310, 325765])

    score = mood.calculate_score([35, 16], [303310])

    assert score == pytest.approx(1.5)


def test_positive_film_has_default_fields():
    film = Film(id=123, genre_ids=[35, 16])

    assert film.id == 123
    assert film.genre_ids == [35, 16]
    assert film.alo_keyword is False
    assert film.keyword_ids is None


def test_positive_get_best_sorts_by_score(monkeypatch):
    films = [
        Film(id=1, genre_ids=[35]),
        Film(id=2, genre_ids=[16]),
    ]

    def fake_get_films(*args):
        return films

    def fake_score_films(scored_films, mood, fast_mode):
        return [(1, 0.3), (2, 1.2)]

    monkeypatch.setattr(main_module, "__get_films", fake_get_films)
    monkeypatch.setattr(main_module, "__score_films", fake_score_films)

    result = main_module.get_best(mood_index=0, sort_type=0)

    assert result == [(2, 1.2), (1, 0.3)]


def test_negative_mood_with_empty_keyword_list_raises_error():
    mood = Mood([9648], [1.0], [])

    with pytest.raises(GBFMoodError):
        mood.calculate_score([9648], [])


def test_negative_mood_rejects_none_genre_ids():
    mood = Mood([35], [1.0], [303310])

    with pytest.raises(GBFMoodError):
        mood.calculate_score(None, [303310])


def test_negative_mood_rejects_none_keyword_ids():
    mood = Mood([35], [1.0], [303310])

    with pytest.raises(GBFMoodError):
        mood.calculate_score([35], None)


def test_negative_get_best_rejects_unknown_mood_index():
    with pytest.raises(IndexError):
        main_module.get_best(mood_index=len(mood_list), sort_type=0)


def test_negative_get_best_rejects_unknown_sort_index():
    with pytest.raises(IndexError):
        main_module.get_best(mood_index=0, sort_type=len(main_module.sort_types))
