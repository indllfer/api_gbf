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

# ВАЖНО: в задании у библиотек разные имена (gbf_tmdb и gfi_tmdb).
# Проверь, как они называются на самом деле, и поправь импорты.
from gbf_tmdb import get_best, mood_list
from gfi_tmdb import get_info, get_poster


TOKEN = os.getenv("BOT_TOKEN", '')


# Типы сортировки: {sort_type: подпись на кнопке}.
# Подставь реальные значения sort_type из документации get_best.
SORT_TYPES = {
    0: "По оценке",
    1: "По популярности",
    2: "По году выпуска",
}

CAPTION_LIMIT = 1024  # лимит подписи к фото в Telegram
TEXT_LIMIT = 4096     # лимит обычного сообщения

bot = Bot(token=TOKEN)
dp = Dispatcher()


class Form(StatesGroup):
    mood = State()
    sort = State()
    year_min = State()
    year_max = State()
    runtime_max = State()


# ---------- клавиатуры ----------

def mood_title(mood) -> str:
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
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=title, callback_data=f"sort:{key}")]
        for key, title in SORT_TYPES.items()
    ])


def skip_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Пропустить", callback_data="skip")]
    ])


def result_kb(has_next: bool) -> InlineKeyboardMarkup:
    row = []
    if has_next:
        row.append(InlineKeyboardButton(text="Другой фильм", callback_data="next"))
    row.append(InlineKeyboardButton(text="Новый подбор", callback_data="restart"))
    return InlineKeyboardMarkup(inline_keyboard=[row])


async def ask_mood(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(Form.mood)
    await message.answer("Какое у тебя настроение?", reply_markup=mood_kb())


async def send_film(message: Message, state: FSMContext):
    data = await state.get_data()
    films = data.get("films", [])
    idx = data.get("idx", 0)

    if idx >= len(films):
        await message.answer(
            "Фильмы закончились. Можно начать новый подбор.",
            reply_markup=result_kb(False),
        )
        return

    film_id = films[idx][0]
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
    except Exception:
        logging.exception("Ошибка get_best")
        await message.answer("Ошибка при подборе фильмов. Попробуй ещё раз: /start")
        await state.clear()
        return

    if not films:
        await message.answer("Ничего не нашлось. Попробуй смягчить критерии: /start")
        await state.clear()
        return

    await state.update_data(films=films, idx=0)
    await send_film(message, state)


# ---------- хендлеры ----------

@dp.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await message.answer(
        "Привет! Я помогу выбрать фильм. Отвечу на несколько вопросов, "
        "и я предложу подходящие варианты."
    )
    await ask_mood(message, state)


@dp.callback_query(F.data == "restart")
async def restart(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await ask_mood(callback.message, state)


@dp.callback_query(Form.mood, F.data.startswith("mood:"))
async def pick_mood(callback: CallbackQuery, state: FSMContext):
    index = int(callback.data.split(":")[1])
    await state.update_data(mood_index=index)
    await state.set_state(Form.sort)
    await callback.answer()
    await callback.message.answer("Как отсортировать фильмы?", reply_markup=sort_kb())


@dp.callback_query(Form.sort, F.data.startswith("sort:"))
async def pick_sort(callback: CallbackQuery, state: FSMContext):
    await state.update_data(sort_type=int(callback.data.split(":")[1]))
    await state.set_state(Form.year_min)
    await callback.answer()
    await callback.message.answer(
        "Минимальный год выпуска? Напиши число, например 1990.",
        reply_markup=skip_kb(),
    )


# --- минимальный год ---
@dp.callback_query(Form.year_min, F.data == "skip")
async def skip_year_min(callback: CallbackQuery, state: FSMContext):
    await state.update_data(year_min=None)
    await state.set_state(Form.year_max)
    await callback.answer()
    await callback.message.answer(
        "Максимальный год выпуска? Например 2024.", reply_markup=skip_kb()
    )


@dp.message(Form.year_min, F.text)
async def set_year_min(message: Message, state: FSMContext):
    if not message.text.isdigit() or not 1880 <= int(message.text) <= 2100:
        await message.answer("Нужен год числом, например 1990.", reply_markup=skip_kb())
        return
    await state.update_data(year_min=int(message.text))
    await state.set_state(Form.year_max)
    await message.answer(
        "Максимальный год выпуска? Например 2024.", reply_markup=skip_kb()
    )


# --- максимальный год ---
async def to_runtime(message: Message, state: FSMContext):
    await state.set_state(Form.runtime_max)
    await message.answer(
        "Максимальная продолжительность в минутах? Например 120.",
        reply_markup=skip_kb(),
    )

@dp.callback_query(Form.year_max, F.data == "skip")
async def skip_year_max(callback: CallbackQuery, state: FSMContext):
    await state.update_data(year_max=None)
    await callback.answer()
    await to_runtime(callback.message, state)


@dp.message(Form.year_max, F.text)
async def set_year_max(message: Message, state: FSMContext):
    if not message.text.isdigit() or not 1880 <= int(message.text) <= 2100:
        await message.answer("Нужен год числом, например 2024.", reply_markup=skip_kb())
        return
    year_max = int(message.text)
    data = await state.get_data()
    if data.get("year_min") and year_max < data["year_min"]:
        await message.answer(
            f"Максимальный год не может быть меньше минимального ({data['year_min']}).",
            reply_markup=skip_kb(),
        )
        return
    await state.update_data(year_max=year_max)
    await state.set_state(Form.runtime_max)
    await message.answer(
        "Максимальная продолжительность в минутах? Например 120.",
        reply_markup=skip_kb(),
    )

# --- продолжительность ---
@dp.callback_query(Form.runtime_max, F.data == "skip")
async def skip_runtime(callback: CallbackQuery, state: FSMContext):
    await state.update_data(runtime_max=None)
    await callback.answer()
    await find_films(callback.message, state)


@dp.message(Form.runtime_max, F.text)
async def set_runtime(message: Message, state: FSMContext):
    if not message.text.isdigit() or not 30 <= int(message.text) <= 600:
        await message.answer(
            "Нужно число минут от 30 до 600, например 120.", reply_markup=skip_kb()
        )
        return
    await state.update_data(runtime_max=int(message.text))
    await find_films(message, state)


# --- следующий фильм ---
@dp.callback_query(F.data == "next")
async def next_film(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await send_film(callback.message, state)


async def main():
    logging.basicConfig(level=logging.INFO)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
