from typing import List

class Mood():

    def __init__(
            self,
            genre_ids: List[int],
            genre_weights: List[float],
            keyword_ids: List[int]
        ) -> None:
        """
        **Инициализация класса настроения**

        :param genres_id: Список числовых идентификаторов жанров,
            соответствующих настроению
        :type genres_id: List[int]
        :param genre_weights: Список коэффициентов влияния жанров на
            оценку, в аналогичном порядке.
        :type genre_weights: List[float]
        """
        self.genre_ids = genre_ids
        self.genre_weights = genre_weights
        self.keyword_ids = keyword_ids

    def with_genres_param(self) -> str:
        """
        **Выдача строки параметра запроса with_genres**

        Перевод списка числовых идентификаторов жанров в строку
        логической формулы ИЛИ...ИЛИ параметра with_genres для запроса
        к API TMDB.
        
        :returns: Строка параметра with_genres
        :rtype: str
        """
        param = '|'.join(map(str, self.genre_ids))

        return param

    def with_keywords_param(self) -> str:
        """
        **Выдача строки параметра запроса with_keywords**

        Перевод списка числовых идентификаторов ключевых слов в строку
        логической формулы ИЛИ...ИЛИ параметра with_keywords для запроса
        к API TMDB.
        
        :returns: Строка параметра with_keywords
        :rtype: str
        """
        param = '|'.join(map(str, self.keyword_ids))

        return param

    def calculate_genre_score(self, movie_genre_ids: List[int]) -> float:
        """
        **Вычисление оценки соответствия жанров**
        
        Оценка соответствия жанров вычисляется на основе константно
        заданных коэффициентов. Сумма коэффициентов равна 1,
        следовательно, оценка может принимать значения от 0 до 1
        включительно.

        :param movie_genre_ids: Список числовых идентификаторов жанров
            фильма
        :type movie_genre_ids: List[int]
        :returns: Оценка соответствия жанров
        :rtype: float
        """
        score = 0
        for i in range(len(self.genre_ids)):
            if self.genre_ids[i] in movie_genre_ids:
                score += self.genre_weights[i]

        return score

    def __calculate_keyword_score(self, movie_keyword_ids: List[int]) -> float:
        """
        **Вычисление оценки соответствия ключевых слов**
        
        Оценка соответствия ключевых слов равна доле ключевых слов
        жанра, встретившихся у фильма, от общего количества ключевых
        слов жанра. Оценка может принимать значения от 0 до 1
        включительно.
        
        .. important:: Приватный метод класса Mood

        :param movie_keyword_ids: Список числовых идентификаторов
            ключевых слов фильма
        :type movie_keyword_ids: List[int]
        :returns: Оценка соответствия ключевых слов
        :rtype: float
        """
        score = 0
        for keyword in self.keyword_ids:
            if keyword in movie_keyword_ids:
                score += 1
        score /= len(self.keyword_ids)

        return score

    def calculate_score(self,
            movie_genre_ids: List[int],
            movie_keyword_ids: List[int]
        ) -> float:
        """
        **Вычисление итоговой оценки соответствия настроения**
        
        Оценка соответствия настроения равна произведению оценки
        соответствия жанров на сумму оценки соответствия ключевых слов и
        единицы. В результате итоговая оценка может принимать значения
        от 0 до 2 включительно.

        :param movie_genre_ids: Список числовых идентификаторов жанров
            фильма
        :type movie_genre_ids: List[int]
        :param movie_keyword_ids: Список числовых идентификаторов
            ключевых слов фильма
        :type movie_keyword_ids: List[int]
        :returns: Итоговая оценка соответствия настроения
        :rtype: float
        """
        try:
            genre_score = self.calculate_genre_score(movie_genre_ids)
            keyword_score = self.__calculate_keyword_score(movie_keyword_ids)
            score = genre_score * (keyword_score + 1)
        except Exception as e:
            raise GBFMoodError() from e

        return score


FUN = Mood(
    [35, 10770, 16],
    [0.6, 0.2, 0.2],
    [303310, 324713, 325765, 325782]
    )
"""
-------------------------
ПОСМЕЯТЬСЯ И РАССЛАБИТЬСЯ
-------------------------

**Жанры:**
    - комедия (35)
    - телефильм (10770)
    - мультфильм (16)

**Ключевые слова:**
    - радостный (303310)
    - игривый (324713)
    - забавный (325765)
    - жизнерадостный (325782)
"""


WARMTH = Mood(
    [10749, 10751, 35, 18],
    [0.3, 0.3, 0.2, 0.2],
    [9763, 6054, 18035, 10683]
    )
"""
-----------------
ТЕПЛО И РОМАНТИКА
-----------------

**Жанры:**
    - романтика (10749)
    - семейное (10751)
    - комедия (35)
    - драма (18)

**Ключевые слова:**
    - любовь (9763)
    - дружба (6045)
    - семья (18035)
    - взросление (10683)
"""


WONDER = Mood(
    [12, 14, 878, 10751],
    [0.2, 0.35, 0.35, 0.1],
    [170362, 1566, 322942, 170351]
)
"""
----------------------
ПРИКЛЮЧЕНИЯ И ОТКРЫТИЯ
----------------------

Жанры:
    - приключения (12)
    - фэнтези (14)
    - фантастика (878)
    - семейное (10751)

Ключевые слова:
    - мир фэнтези (170362)
    - мечта (1566)
    - приключения (322942)
    - реальность против фантазии (170351)
"""


RUSH = Mood(
    [28, 12, 53, 80],
    [0.3, 0.3, 0.2, 0.2],
    [9715, 10141]
)
"""
----------------
ЭКШН И АДРЕНАЛИН
----------------

Жанры:
    - боевик (28)
    - приключения (12)
    - триллер (53)
    - криминал (80)

Ключевые слова:
    - супергерой (9715)
    - поле боя (10141)
"""


# Mystery | Thriller | Crime | Drama
INTRIGUE = Mood(
    [9648, 53, 80, 18],
    [0.25, 0.25, 0.25, 0.25],
    [1]
)

# Science Fiction | Adventure | Fantasy
ESCAPE = Mood(
    [878, 12, 14],
    [0.3, 0.3, 0.4],
    [1]
)

# Drama | Crime | History | Comedy | Thriller
AMBITION = Mood(
    [18, 80, 36, 35, 53],
    [0.1, 0.2, 0.3, 0.1, 0.3],
    [1]
)

# Comedy | Science Fiction | Fantasy | Mystery
QUIRK = Mood(
    [35, 878, 14, 9648],
    [0.3, 0.2, 0.2, 0.3],
    [1]
)

# Comedy | Science Fiction | Fantasy | Mystery
UPLIFT = Mood(
    [18, 10751, 36, 35, 99],
    [0.1, 0.2, 0.3, 0.1, 0.3],
    [1]
)

# Drama | Thriller | Crime | War
DESCENT = Mood(
    [18, 53, 80, 10752],
    [0.25, 0.25, 0.25, 0.25],
    [1]
)

mood_list = [
    FUN,
    WARMTH,
    WONDER,
    RUSH,
    INTRIGUE,
    ESCAPE,
    AMBITION,
    QUIRK,
    UPLIFT,
    DESCENT
]

class GBFMoodError(Exception):
    """Базовый класс исключений модуля gbf_tmdb.moods"""
    def __init__(self):
        pass

    def __str__(self):
        return f"Ошибка вычисления оценки соответствия настроения"