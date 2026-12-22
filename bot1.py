import asyncio
import logging
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from gbf_tmdb import get_best, mood_list
from gfi_tmdb import get_info, get_poster


TOKEN = os.getenv("BOT_TOKEN", '5408075277:AAFkDxpqgX1ydfecvLODm9YeN-pfS-L16b4')

SORT_TYPES = {
    0: "По оценке",
    1: "По популярности",
    2: "По году выпуска",
}

CAPTION_LIMIT = 1024
TEXT_LIMIT = 4096

dp = Dispatcher()


class BotError(Exception):
    """Ошибка, текст которой можно показать пользователю."""


def read_number(text: str, minimum: int, maximum: int, error: str) -> int:
    """Проверяет, что введено целое число в заданном диапазоне."""
    if not text.isdecimal():
        raise BotError(error)
    number = int(text)
    if not minimum <= number <= maximum:
        raise BotError(error)
    return number


class Form(StatesGroup):
    """Хранит этапы диалога при подборе фильма.

    Attributes:
        mood (State): выбор настроения пользователя.
        sort (State): выбор способа сортировки.
        year_min (State): ввод минимального года выпуска.
        year_max (State): ввод максимального года выпуска.
        runtime_max (State): ввод максимальной продолжительности фильма.
    """
    mood = State()
    sort = State()
    year_min = State()
    year_max = State()
    runtime_max = State()

def mood_title(mood) -> str:
    """Возвращает название настроения по его индексу.

    Args:
        mood (int): индекс настроения в списке названий.

    Returns:
        str: название выбранного настроения.

    Raises:
        IndexError: индекс выходит за границы списка.
    """
    mood_names = ["ПОСМЕЯТЬСЯ И РАССЛАБИТЬСЯ",
                  "ТЕПЛО И РОМАНТИКА",
                  "ПРИКЛЮЧЕНИЯ И ОТКРЫТИЯ",
                  "ЭКШН И АДРЕНАЛИН",
                  "ЗАГАДКИ И РАССЛЕДОВАНИЯ",
                  "ФАНТАСТИКА И НОВЫЕ МИРЫ",
                  "АМБИЦИИ И БОЛЬШИЕ СТАВКИ",
                  "СТРАННОСТИ И НЕОБЫЧНОЕ",
                  "ЖИЗНЕННЫЕ ИСТОРИИ И ВДОХНОВЕНИЕ",
                  "ТЕМНАЯ СТОРОНА ЧЕЛОВЕКА"
                  ]
    return mood_names[mood]


def mood_kb() -> InlineKeyboardMarkup:
    """Создаёт клавиатуру выбора настроения.

    Returns:
        InlineKeyboardMarkup: клавиатура с двумя кнопками в ряду,
            кроме последнего ряда, если кнопок нечётное количество.
    """
    rows, row = [], []
    for i, mood in enumerate(mood_list):
        row.append(InlineKeyboardButton(text=mood_title(i), callback_data=f"mood:{i}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return InlineKeyboardMarkup(inline_keyboard=rows)


def sort_kb() -> InlineKeyboardMarkup:
    """Создаёт клавиатуру выбора способа сортировки.

    Returns:
        InlineKeyboardMarkup: клавиатура с доступными способами сортировки.
    """
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=title, callback_data=f"sort:{key}")]
        for key, title in SORT_TYPES.items()
    ])


def skip_kb() -> InlineKeyboardMarkup:
    """Создаёт клавиатуру для пропуска необязательного вопроса.

    Returns:
        InlineKeyboardMarkup: клавиатура с кнопкой «Пропустить».
    """
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Пропустить", callback_data="skip")]
    ])


def result_kb(has_next: bool) -> InlineKeyboardMarkup:
    """Создаёт клавиатуру управления рекомендациями.

    Args:
        has_next (bool): доступен ли следующий фильм в списке.

    Returns:
        InlineKeyboardMarkup: клавиатура с кнопкой нового подбора
            и кнопкой следующего фильма, если он доступен.
    """
    row = []
    if has_next:
        row.append(InlineKeyboardButton(text="Другой фильм", callback_data="next"))
    row.append(InlineKeyboardButton(text="Новый подбор", callback_data="restart"))
    return InlineKeyboardMarkup(inline_keyboard=[row])


async def ask_mood(message: Message, state: FSMContext):
    """Очищает предыдущий подбор и предлагает выбрать настроение.

    Args:
        message (Message): сообщение Telegram, используемое для ответа.
        state (FSMContext): состояние пользователя для начала нового подбора.

    Returns:
        None
    """
    await state.clear()
    await state.set_state(Form.mood)
    await message.answer("Какое у тебя настроение?", reply_markup=mood_kb())


async def send_film(message: Message, state: FSMContext):
    """Отправляет очередной фильм из списка рекомендаций.

    Увеличивает индекс фильма, загружает его постер и описание.
    При отсутствии постера отправляет текст, а при ошибке загрузки
    или завершении списка сообщает об этом пользователю.

    Args:
        message (Message): сообщение Telegram, используемое для ответа.
        state (FSMContext): состояние со списком фильмов и текущим индексом.

    Returns:
        None
    """
    data = await state.get_data()
    films = data.get("films", [])
    idx = data.get("idx", 0)

    try:
        film = films[idx]
    except IndexError:
        await message.answer(
            "Фильмы закончились. Можно начать новый подбор.",
            reply_markup=result_kb(False),
        )
        return

    film_id = film[0]
    await state.update_data(idx=idx + 1)
    has_next = idx + 1 < len(films)

    # get_poster / get_info скорее всего блокирующие (сеть), запускаем в потоках
    try:
        poster, info = await asyncio.gather(
            asyncio.to_thread(get_poster, film_id),
            asyncio.to_thread(get_info, film_id),
        )
    except Exception:
        logging.exception("Не удалось получить данные фильма %s", film_id)
        await message.answer(
            "Не получилось загрузить этот фильм. Попробуй другой.",
            reply_markup=result_kb(has_next),
        )
        return

    info = str(info)[:TEXT_LIMIT]
    kb = result_kb(has_next)

    if poster is None:
        await message.answer(info, reply_markup=kb)
    elif len(info) <= CAPTION_LIMIT:
        await message.answer_photo(poster, caption=info, reply_markup=kb)
    else:
        await message.answer_photo(poster)
        await message.answer(info, reply_markup=kb)


async def find_films(message: Message, state: FSMContext):
    """Подбирает фильмы по сохранённым критериям.

    Сохраняет найденные фильмы и отправляет первый результат.
    При ошибке поиска или отсутствии результатов очищает состояние.

    Args:
        message (Message): сообщение Telegram, используемое для ответа.
        state (FSMContext): состояние с настроением, сортировкой и фильтрами.

    Returns:
        None
    """
    data = await state.get_data()
    await message.answer("Подбираю фильмы, это может занять немного времени...")
    try:
        films = await asyncio.to_thread(
            get_best,
            mood_index=data["mood_index"],
            sort_type=data["sort_type"],
            year_min=data.get("year_min"),
            year_max=data.get("year_max"),
            runtime_max=data.get("runtime_max"),
        )
        if not films:
            raise BotError("Ничего не нашлось. Попробуй смягчить критерии: /start")
    except BotError as error:
        await message.answer(str(error))
        await state.clear()
        return
    except Exception:
        logging.exception("Ошибка get_best")
        await message.answer("Ошибка при подборе фильмов. Попробуй ещё раз: /start")
        await state.clear()
        return

    await state.update_data(films=films, idx=0)
    await send_film(message, state)


# ---------- хендлеры ----------

@dp.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    """Приветствует пользователя и запускает новый подбор фильмов.

    Args:
        message (Message): сообщение Telegram, используемое для ответа.
        state (FSMContext): состояние пользователя для начала диалога.

    Returns:
        None
    """
    await message.answer(
        "Привет! Я помогу выбрать фильм. Отвечу на несколько вопросов, "
        "и я предложу подходящие варианты."
    )
    await ask_mood(message, state)


@dp.callback_query(F.data == "restart")
async def restart(callback: CallbackQuery, state: FSMContext):
    """Обрабатывает нажатие кнопки нового подбора.

    Args:
        callback (CallbackQuery): событие нажатия inline-кнопки.
        state (FSMContext): состояние пользователя, которое будет очищено.

    Returns:
        None
    """
    await callback.answer()
    await ask_mood(callback.message, state)


@dp.callback_query(Form.mood, F.data.startswith("mood:"))
async def pick_mood(callback: CallbackQuery, state: FSMContext):
    """Сохраняет индекс настроения и предлагает выбрать сортировку.

    Args:
        callback (CallbackQuery): событие нажатия inline-кнопки.
        state (FSMContext): состояние для сохранения настроения и перехода к сортировке.

    Returns:
        None
    """
    try:
        index = read_number(
            callback.data.partition(":")[2], 0, len(mood_list) - 1, "Выбери настроение ещё раз."
        )
    except BotError as error:
        await callback.answer(str(error))
        return
    await state.update_data(mood_index=index)
    await state.set_state(Form.sort)
    await callback.answer()
    await callback.message.answer("Как отсортировать фильмы?", reply_markup=sort_kb())


@dp.callback_query(Form.sort, F.data.startswith("sort:"))
async def pick_sort(callback: CallbackQuery, state: FSMContext):
    """Сохраняет способ сортировки и запрашивает минимальный год выпуска.

    Args:
        callback (CallbackQuery): событие нажатия inline-кнопки.
        state (FSMContext): состояние для сохранения сортировки и перехода к вводу года.

    Returns:
        None
    """
    try:
        index = read_number(
            callback.data.partition(":")[2], 0, len(SORT_TYPES) - 1, "Выбери способ сортировки ещё раз."
        )
    except BotError as error:
        await callback.answer(str(error))
        return
    await state.update_data(sort_type=index)
    await state.set_state(Form.year_min)
    await callback.answer()
    await callback.message.answer(
        "Минимальный год выпуска? Напиши число, например 1990.",
        reply_markup=skip_kb(),
    )


# --- минимальный год ---
@dp.callback_query(Form.year_min, F.data == "skip")
async def skip_year_min(callback: CallbackQuery, state: FSMContext):
    """Пропускает минимальный год и запрашивает максимальный.

    Args:
        callback (CallbackQuery): событие нажатия inline-кнопки.
        state (FSMContext): состояние для сохранения отсутствующего ограничения.

    Returns:
        None
    """
    await state.update_data(year_min=None)
    await state.set_state(Form.year_max)
    await callback.answer()
    await callback.message.answer(
        "Максимальный год выпуска? Например 2024.", reply_markup=skip_kb()
    )


@dp.message(Form.year_min, F.text)
async def set_year_min(message: Message, state: FSMContext):
    """Проверяет и сохраняет минимальный год выпуска.

    Допустимый диапазон составляет от 1880 до 2100 года.
    При неверном вводе предлагает повторить попытку.

    Args:
        message (Message): сообщение Telegram, используемое для ответа.
        state (FSMContext): состояние для сохранения минимального года.

    Returns:
        None
    """
    try:
        year_min = read_number(message.text, 1880, 2100, "Введи год от 1880 до 2100.")
    except BotError as error:
        await message.answer(str(error), reply_markup=skip_kb())
        return
    await state.update_data(year_min=year_min)
    await state.set_state(Form.year_max)
    await message.answer(
        "Максимальный год выпуска? Например 2024.", reply_markup=skip_kb()
    )


# --- максимальный год ---
async def to_runtime(message: Message, state: FSMContext):
    """Переводит диалог к выбору максимальной продолжительности.

    Args:
        message (Message): сообщение Telegram, используемое для ответа.
        state (FSMContext): состояние для перехода к вводу продолжительности.

    Returns:
        None
    """
    await state.set_state(Form.runtime_max)
    await message.answer(
        "Максимальная продолжительность в минутах? Например 120.",
        reply_markup=skip_kb(),
    )

@dp.callback_query(Form.year_max, F.data == "skip")
async def skip_year_max(callback: CallbackQuery, state: FSMContext):
    """Пропускает максимальный год и запрашивает продолжительность.

    Args:
        callback (CallbackQuery): событие нажатия inline-кнопки.
        state (FSMContext): состояние для сохранения отсутствующего ограничения.

    Returns:
        None
    """
    await state.update_data(year_max=None)
    await callback.answer()
    await to_runtime(callback.message, state)


@dp.message(Form.year_max, F.text)
async def set_year_max(message: Message, state: FSMContext):
    """Проверяет и сохраняет максимальный год выпуска.

    Год должен быть в диапазоне от 1880 до 2100 и не меньше
    ранее указанного минимального года.

    Args:
        message (Message): сообщение Telegram, используемое для ответа.
        state (FSMContext): состояние для проверки и сохранения максимального года.

    Returns:
        None
    """
    data = await state.get_data()
    minimum = data.get("year_min") or 1880
    try:
        year_max = read_number(message.text, minimum, 2100, f"Введи год от {minimum} до 2100.")
    except BotError as error:
        await message.answer(str(error), reply_markup=skip_kb())
        return
    await state.update_data(year_max=year_max)
    await to_runtime(message, state)

# --- продолжительность ---
@dp.callback_query(Form.runtime_max, F.data == "skip")
async def skip_runtime(callback: CallbackQuery, state: FSMContext):
    """Пропускает ограничение продолжительности и запускает поиск.

    Args:
        callback (CallbackQuery): событие нажатия inline-кнопки.
        state (FSMContext): состояние с критериями подбора фильмов.

    Returns:
        None
    """
    await state.update_data(runtime_max=None)
    await callback.answer()
    await find_films(callback.message, state)


@dp.message(Form.runtime_max, F.text)
async def set_runtime(message: Message, state: FSMContext):
    """Проверяет продолжительность и запускает поиск фильмов.

    Допустимое значение составляет от 30 до 600 минут.
    При неверном вводе предлагает повторить попытку.

    Args:
        message (Message): сообщение Telegram, используемое для ответа.
        state (FSMContext): состояние для сохранения максимальной продолжительности.

    Returns:
        None
    """
    try:
        minutes = read_number(message.text, 30, 600, "Введи число минут от 30 до 600.")
    except BotError as error:
        await message.answer(str(error), reply_markup=skip_kb())
        return
    await state.update_data(runtime_max=minutes)
    await find_films(message, state)


# --- следующий фильм ---
@dp.callback_query(F.data == "next")
async def next_film(callback: CallbackQuery, state: FSMContext):
    """Обрабатывает нажатие кнопки следующего фильма.

    Args:
        callback (CallbackQuery): событие нажатия inline-кнопки.
        state (FSMContext): состояние со списком фильмов и текущим индексом.

    Returns:
        None
    """
    await callback.answer()
    await send_film(callback.message, state)


async def main():
    """Настраивает журналирование и запускает получение обновлений Telegram.

    Returns:
        None: функция завершается после остановки бота.
    """
    logging.basicConfig(level=logging.INFO)
    try:
        bot = Bot(token=TOKEN)
        await dp.start_polling(bot)
    except Exception:
        logging.exception("Ошибка запуска или работы бота")


if __name__ == "__main__":
    asyncio.run(main())
