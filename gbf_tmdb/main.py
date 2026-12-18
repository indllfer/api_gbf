# ver. 0.1
import datetime as dt
import time

from dataclasses import dataclass
from typing import List, Tuple, Union

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

r = requests.Session()
r.mount("https://", HTTPAdapter(max_retries=Retry(
    total=5,
    backoff_factor=1,                      # паузы 1, 2, 4... секунд
    status_forcelist=[429, 500, 502, 503, 504],
    allowed_methods=["GET"],
)))


from .moods import Mood
from .moods import mood_list

from .config import API_TOKEN, API_URL, KWORDS_URL
from .config import FAST_MODE_KEYWORD_BONUS, MAX_CANDIDATE_MOVIES, QUERY_TIMEOUT


@dataclass
class Film:
    """
    **Датакласс информации о фильме**

    Содержит информацию, необходимую для оценки и ранжирования фильмов
    внутри выдачи API TMDB, с привязкой к ID фильма.

    :param id: ID фильма на TMDB
    :type id: int
    :param genre_ids: Список числовых идентификаторов жанров фильма
    :type genre_ids: List[int]
    :param alo_keyword: Флаг наличия у фильма как минимум одного
        ключевого слова, соответствующего ключевым словам настроения.
        Значение по умолчанию `False`
    :type alo_keyword: bool
    :param keyword_ids: Список числовых идентификаторов ключевых слов
        фильма
    :type keyword_ids: int
    """
    id: int
    genre_ids: List[int]
    alo_keyword: bool = False
    keyword_ids: Union[list, None] = None


headers = {
    "accept": "application/json",
    "Authorization": f"Bearer {API_TOKEN}"
}

sort_types = [
    'popularity.desc',
    'primary_release_date.desc',
    'primary_release_date.asc',
    'vote_average.desc'
]


def __get_keywords(movie_id: int) -> List[int]:
    """
    **Получение ключевых слов фильма**

    Функция осуществляет GET-запрос к API TMDB на получение списка
    ключевых слов фильма по его ID. Запрос повторяется до момента
    получения ответа, с кодом ответа отличным от 429.

    .. note:: Согласно документации API TMDB ограничивает частоту
        запросов 40 запросами в секунду, а также допускает возможность
        его изменения в любой момент времени. В связи с необходимостью
        совершать большее количество запросов (рекомендованное
        значение — 100) на получение ключевых слов, был реализован
        механизм повторной отправки запросов, в случае получения кода
        ответа 429.
    
    URL запроса содержится в константе `KWORDS_URL` из файла
    `config.py`.
    Для используемой версии API TMDB v3 ссылка:
    https://api.themoviedb.org/3/movie/{movie_id}/keywords

    Задержка повторной отправки запроса задается в секундах в константе
    `QUERY_TIMEOUT` из файла `config.py`

    :param movie_id: ID фильма на TMDB
    :type movie_id: int

    :return: Список числовых идентификаторов ключевых слов фильма
    :rtype: List[int]
    """
    while True:
        ans = r.get(KWORDS_URL(movie_id), headers=headers)
        if ans.status_code == 429:
            time.sleep(QUERY_TIMEOUT)
        else:
            keyword_ids = [d['id'] for d in ans.json()['keywords']]
            return keyword_ids

def __get_films(
        mood: Mood,
        sort_type: int,
        year_min: int,
        year_max: int,
        runtime_max: int,
    ) -> List[Film]:
    """
    **Получение списка фильмов по критериям**

    Функция осуществляет некоторое количество GET-запросов к API TMDB с
    различными параметрами.

    Константно заданы параметры `include_adult:false`,
    `include_video:false`, `language:ru-RU`. Запросы выполняются, пока
    количество фильмов на выдачу не достигнет константы
    `MAX_CANDIDATE_MOVIES` из файла `config.py`; если количество фильмов
    по критериям окажется меньше `MAX_CANDIDATE_MOVIES`, то запросы
    продолжаются с параметром `without_keywords` вместо `with_keywords`;
    если и тогда количество фильмов в выдаче оказывается меньше
    `MAX_CANDIDATE_MOVIES`, то функция возвращает имеющееся количество
    фильмов.

    :param mood: Настроение, по которому осуществляется поиск фильмов
    :type mood: Mood
    :param sort_type: Тип сортировки фильмов в выдаче
    :type sort_type: int
    :param year_min: Минимальный год выпуска фильма
    :type year_min: int
    :param year_max: Максимальный год выпуска фильма
    :type year_max: int
    :param runtime_max: Максимальная продолжительность фильма в минутах
    :type runtime_max: int

    :return: Список экземпляров класса Film, содержащих информацию о
        фильмах
    :rtype: List[Film]
    """
    params = {
        'include_adult': 'false',
        'include_video': 'false',
        'language': 'ru-RU'
    }
    films = []

    params['with_genres'] = mood.with_genres_param()
    params['with_keywords'] = mood.with_keywords_param()
    params['sort_by'] = sort_types[sort_type]
    if year_min:
        params['primary_release_date.gte'] = f'{year_min}-01-01'
    if year_max:
        params['primary_release_date.lte'] = f'{year_max}-12-31'
    else:
        params['primary_release_date.lte'] = str(dt.date.today())
    if runtime_max:
        params['with_runtime.lte'] = runtime_max

    page = 0

    while len(films) < MAX_CANDIDATE_MOVIES:
        page += 1
        params['page'] = page
        ans = r.get(API_URL, headers=headers, params=params).json()

        for film in ans['results']:
            films.append(Film(
                film['id'],
                film['genre_ids'],
                alo_keyword='with_keywords' in params.keys()
            ))
            if len(films) == MAX_CANDIDATE_MOVIES:
                break
        if ans['total_pages'] == page:
            if 'with_keywords' in params.keys():
                params['without_keywords'] = params.pop('with_keywords')
                page = 0
            else:
                break

    return films


def __score_films(
        films: List[Film],
        mood: Mood,
        fast_mode: bool
    ) -> List[Tuple[int, float]]:
    """
    **Вычисление оценки фильмов по критериям настроения**

    Для списка фильмов вычисляется оценка соответствия настроению на
    основе жанров и ключевых слов. В случае, если `fast_mode` установлен
    в `True`, оценка вычисляется как сумма оценки соответствия жанров и
    бонуса (константа `FAST_MODE_KEYWORD_BONUS` из файла `config.py`) за
    наличие как минимум одного ключевого слова, соответствующего
    настроению.
    
    :param films: Список экземпляров класса Film, содержащих информацию о
        фильмах
    :type films: List[Film]
    :param mood: Настроение, по которому осуществляется поиск фильмов
    :type mood: Mood
    :param fast_mode: Флаг использования быстрого режима вычисления
        оценки фильмов.
    :type fast_mode: bool

    :returns: Список кортежей, содержащих ID фильма и его оценку
    :rtype: List[Tuple[int, float]]
    """
    film_scores = []
    for film in films:
        if fast_mode:
            score = mood.calculate_genre_score(film.genre_ids)
            if film.alo_keyword is True:
                score += FAST_MODE_KEYWORD_BONUS
        else:
            if film.alo_keyword is True:
                film.keyword_ids = __get_keywords(film.id)
            else:
                film.keyword_ids = []
            score = mood.calculate_score(
                film.genre_ids,
                film.keyword_ids
                )
        film_scores.append((
            film.id,
            score
        ))

    return film_scores
    
def get_best(mood_index: int,
        sort_type: int,
        year_min: Union[int, None] = None,
        year_max: Union[int, None] = None,
        runtime_max: Union[int, None] = None,
        fast_mode: bool = False
    ) -> List[Tuple[int, float]]:
    """
    Получение упорядоченного по оценке списка фильмов

    Функция вызывает функцию `score_films` для вычисления оценки фильмов
    по критериям настроения и возвращает отсортированный по убыванию
    оценки список кортежей, содержащих ID фильма и саму его оценку.

    :param mood_index: Индекс настроения в списке `mood_list` из файла
        `moods.py`
    :type mood_index: int
    :param sort_type: Тип сортировки фильмов в выдаче
    :type sort_type: int
    :param year_min: Минимальный год выпуска фильма
    :type year_min: int
    :param year_max: Максимальный год выпуска фильма
    :type year_max: int
    :param runtime_max: Максимальная продолжительность фильма в минутах
    :type runtime_max: int
    :param fast_mode: Флаг использования быстрого режима вычисления
        оценки фильмов.
    :type fast_mode: bool

    :return: Список кортежей, содержащих ID фильма и его оценку
    :rtype: List[Tuple[int, float]]
    """
    films = __get_films(mood_list[mood_index],
                sort_type,
                year_min,
                year_max,
                runtime_max
            )
    
    scored_list = __score_films(films, mood_list[mood_index], fast_mode)
    return sorted(scored_list, key=lambda x: x[1], reverse=True)