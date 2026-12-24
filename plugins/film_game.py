# plugins/film_game.py
"""
Плагин «Угадай новогодний фильм».
Реальный запуск: !фильм_старт (админ)
Тестовые команды: !фильм_тест, !фильм_тест_день, !фильм_тест_итоги, !фильм_тест_сброс
"""

import os
import json
import logging
import asyncio
import random
from datetime import datetime, date
from zoneinfo import ZoneInfo

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.enums import ParseMode

from config import CHANNEL_ID, ADMIN_IDS, MODERATOR_IDS, DATA_DIR

PLUGIN_INFO = {
    "name": "Угадай фильм",
    "icon": "🎬",
    "description": "Новогодний конкурс: угадай фильм по эмодзи, топ-10 лидеров, приз",
    "commands": [
        ("!фильм_старт", "запустить конкурс (админ)"),
        ("!фильм_напоминание", "напомнить о конкурсе в канале (админ)"),
        ("!фильм_кнопка ID_СООБЩЕНИЯ", "добавить кнопку «Участвовать» к сообщению в канале (админ)"),
        ("!фильм_хард", "включить усложнённый режим и анонсировать (админ)"),
        ("!фильм_повтор UID FILM_ID", "отправить участнику повторную загадку (админ)"),
        ("!фильм_топ", "таблица лидеров (после конкурса — всем, до — админ)"),
        ("!фильм_участники", "список участников (админ, модер)"),
        ("!фильм_выход", "выйти из конкурса (участник)"),
#        ("!фильм_тест", "тестовый запуск (админ)"),
#        ("!фильм_тест_день", "тест: следующий день (админ)"),
#       ("!фильм_тест_итоги", "тест: опубликовать итоги (админ)"),
#        ("!фильм_тест_сброс", "тест: сброс (админ)"),
    ],
    "commands_moder": [
        ("!фильм_участники", "список участников (админ, модер)"),
    ],
}

router = Router(name="film_game")

GAME_FILE = os.path.join(DATA_DIR, "film_game.json")
NSK = ZoneInfo("Asia/Novosibirsk")

START_DATE = date(2026, 12, 17)
END_DATE = date(2027, 1, 1)
RESULTS_DATE = date(2027, 1, 2)

FILMS = [
    {"id": 1, "title": "Один дома (1990, фильм)", "emoji": "🏠🎄👦😱"},
    {"id": 2, "title": "Гринч (2000, фильм)", "emoji": "🎄💚😠"},
    {"id": 3, "title": "Полярный экспресс (2004, мультфильм)", "emoji": "🚂🎅⭐"},
    {"id": 4, "title": "Хроники Нарнии (2005–2010, фильм)", "emoji": "❄️🦁👑"},
    {"id": 5, "title": "Холодное сердце (2013–2019, мультфильм)", "emoji": "❄️👸⛄"},
    {"id": 6, "title": "Щелкунчик и четыре королевства (2018, фильм)", "emoji": "🎄👑💃"},
    {"id": 7, "title": "Рождественская история (2009, мультфильм)", "emoji": "🎅👻🕰"},
    {"id": 8, "title": "Клаус (2019, мультфильм)", "emoji": "🎅📮🦌"},
    {"id": 9, "title": "Ёлки (2010–2022, фильм)", "emoji": "🎄🚀👨‍👩‍👧"},
    {"id": 10, "title": "Ирония судьбы, или С лёгким паром! (1975, фильм)", "emoji": "🧖‍♂️🍾🚿"},
    {"id": 11, "title": "Карнавальная ночь (1956, фильм)", "emoji": "🎭🎶🎄"},
    {"id": 12, "title": "Гарри Поттер (2001–2011, фильм)", "emoji": "⚡🧙‍♂️🪄"},
    {"id": 13, "title": "Морозко (1964, фильм)", "emoji": "❄️👵👧"},
    {"id": 14, "title": "Снежная королева (1957, мультфильм)", "emoji": "❄️👑🪞"},
    {"id": 15, "title": "Двенадцать месяцев (1956, мультфильм)", "emoji": "❄️🔥👑"},
    {"id": 16, "title": "Вечера на хуторе близ Диканьки (1961, фильм)", "emoji": "🌙👻🐷"},
    {"id": 17, "title": "Тайна третьей планеты (1981, мультфильм)", "emoji": "🚀🌌🎄"},
    {"id": 18, "title": "Джентльмены удачи (1971, фильм)", "emoji": "🎅👓🚗"},
    {"id": 19, "title": "Операция «Ы» и другие приключения Шурика (1965, фильм)", "emoji": "❄️🎓🚬"},
    {"id": 20, "title": "Иван Васильевич меняет профессию (1973, фильм)", "emoji": "🕰️👑🚪"},
    {"id": 21, "title": "Шрэк (2001–2010, мультфильм)", "emoji": "🟢👸🐉"},
    {"id": 22, "title": "Чарли и шоколадная фабрика (2005, фильм)", "emoji": "🍫🏭🎩"},
    {"id": 23, "title": "Сияние (1980, фильм)", "emoji": "🏨❄️👨‍👩‍👦"},
    {"id": 24, "title": "Зима в Простоквашино (1984, мультфильм)", "emoji": "❄️🐱🐶"},
    {"id": 25, "title": "Ночь перед Рождеством (1951, мультфильм)", "emoji": "👸👻💫"},
]

FILMS_BY_ID = {f["id"]: f for f in FILMS}

game = {
    "active": False,
    "test_mode": False,
    "hard_mode": False,
    "participants": {},
}
file_lock = asyncio.Lock()


def load_game():
    global game
    if os.path.exists(GAME_FILE):
        try:
            with open(GAME_FILE, "r", encoding="utf-8") as f:
                game = json.load(f)
        except Exception as e:
            logging.error(f"Ошибка загрузки film_game.json: {e}")


async def save_game():
    async with file_lock:
        try:
            tmp = GAME_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(game, f, ensure_ascii=False, indent=2)
            os.replace(tmp, GAME_FILE)
        except Exception as e:
            logging.error(f"Ошибка сохранения film_game.json: {e}")


load_game()


def _today() -> str:
    return datetime.now(NSK).strftime("%Y-%m-%d")


def _films_list_text() -> str:
    lines = []
    for i, f in enumerate(FILMS, 1):
        lines.append(f"{i}. {f['title']}")
    return "\n".join(lines)


def _pick_film_for_user(uid: str):
    """Возвращает (film_id, options) или None, если все угаданы."""
    p = game["participants"][uid]
    guessed = set(p.get("guessed", []))
    available = [f["id"] for f in FILMS if f["id"] not in guessed]
    if not available:
        return None
    correct_id = random.choice(available)
    others = [f["id"] for f in FILMS if f["id"] != correct_id]
    random.shuffle(others)

    n_others = 4 if game.get("hard_mode") else 3

    options = [correct_id] + others[:n_others]
    random.shuffle(options)
    return correct_id, options


def _start_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎬 Участвовать", callback_data="film_join", style="success")]
    ])


async def _publish_start(bot):
    text = (
        "🎬 <b>Конкурс «Угадай новогодний фильм»!</b>\n\n"
        "Привет! Мы запускаем новогодний конкурс, и у вас есть шанс выиграть приз от администрации!\n\n"
        "🎁 <b>Приз:</b> Небольшой подарок от Администрации.\n\n"
        "📜 <b>Правила:</b>\n"
        "• Каждый день в <b>08:00</b> бот будет присылать вам в личные сообщения загадку — набор эмодзи, зашифровывающий известный новогодний фильм.\n"
        "• У вас будет <b>4 варианта ответа</b>. Нужно нажать на правильный.\n"
        "• За каждый правильный ответ вы получаете <b>1 очко</b>.\n"
        "• Один фильм нельзя угадать дважды (если угадали — он больше не выпадет).\n"
        "• Если не ответили до следующего утра — попытка сгорает.\n\n"
        "📅 <b>Сроки:</b> конкурс идёт 16 дней и завершится <b>1 января</b> (последняя загадка). Итоги и список лидеров будут опубликованы <b>2 января</b>.\n\n"
        "🏆 <b>Вот фильмы, которые будут в конкурсе (25 штук):</b>\n"
        f"{_films_list_text()}\n\n"
        "⏳ <b>Приём заявок открыт до 16 декабря 23:59.</b> Успей присоединиться!\n\n"
        "⚠️ <i>Для участия нужен юзернейм в Telegram. Если его нет — установите в настройках профиля.</i>\n\n"
        "Жми кнопку ниже, чтобы участвовать 👇"
    )
    await bot.send_message(CHANNEL_ID, text, parse_mode=ParseMode.HTML, reply_markup=_start_kb())


# ==============================================================================
# ================= РЕАЛЬНЫЕ КОМАНДЫ ===========================================
# ==============================================================================

@router.message(F.text.lower() == "!фильм_старт", F.from_user.id.in_(ADMIN_IDS))
async def film_start(message: Message):
    if game.get("active"):
        await message.answer("⚠️ Конкурс уже запущен.")
        return
    game["active"] = True
    game["test_mode"] = False
    game["hard_mode"] = False
    game["participants"] = {}
    await save_game()
    try:
        await _publish_start(message.bot)
        await message.answer("✅ Конкурс анонсирован. Старт 17 декабря в 08:00.")
    except Exception as e:
        await message.answer(f"❌ Ошибка публикации: {e}")


@router.message(F.text.lower() == "!фильм_напоминание", F.from_user.id.in_(ADMIN_IDS))
async def film_reminder(message: Message):
    if not game.get("active"):
        await message.answer("⚠️ Сначала запустите конкурс (!фильм_старт).")
        return
    text = (
        "🎬 <b>Напоминание: скоро старт конкурса «Угадай новогодний фильм»!</b>\n\n"
        "Уже <b>17 декабря в 08:00</b> бот пришлёт первую загадку. Приз от администрации ждёт победителя!\n\n"
        "Если ещё не участвуешь — самое время присоединиться. Жми кнопку ниже 👇"
    )
    try:
        await message.bot.send_message(CHANNEL_ID, text, parse_mode=ParseMode.HTML, reply_markup=_start_kb())
        await message.answer("✅ Напоминание опубликовано.")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")


@router.message(F.text.lower().startswith("!фильм_кнопка"), F.from_user.id.in_(ADMIN_IDS))
async def film_add_button(message: Message):
    body = message.text[len("!фильм_кнопка"):].strip()
    if not body.isdigit():
        await message.answer("❌ Формат: <code>!фильм_кнопка ID_СООБЩЕНИЯ</code>", parse_mode=ParseMode.HTML)
        return
    msg_id = int(body)
    try:
        await message.bot.edit_message_reply_markup(
            chat_id=CHANNEL_ID,
            message_id=msg_id,
            reply_markup=_start_kb()
        )
        await message.answer(f"✅ Кнопка добавлена к сообщению {msg_id} в канале.")
    except Exception as e:
        await message.answer(f"❌ Не удалось: {e}")


@router.message(F.text.lower() == "!фильм_хард", F.from_user.id.in_(ADMIN_IDS))
async def film_hard_announce(message: Message):
    if not game.get("active"):
        await message.answer("⚠️ Сначала запустите конкурс (!фильм_старт).")
        return

    game["hard_mode"] = True
    await save_game()

    text = (
        "🔥 <b>Внимание! Конкурс «Угадай новогодний фильм» становится сложнее!</b>\n\n"
        "Мы включаем <b>усложнённый режим</b> до самого финала:\n"
        "• Теперь у загадки будет <b>5 вариантов ответа</b> вместо 4.\n"
        "• За <b>неправильный ответ</b> снимается <b>1 очко</b> (но счёт не уйдёт ниже нуля).\n\n"
        "⚠️ <b>Раньше при ошибке очки сохранялись</b> — теперь за неверный ответ придётся поплатиться.\n\n"
        "Так что думайте внимательнее! Удачи — и пусть победит самый внимательный 🎄\n\n"
        "Жми кнопку ниже, если ещё не участвуешь 👇"
    )

    try:
        await message.bot.send_message(CHANNEL_ID, text, parse_mode=ParseMode.HTML, reply_markup=_start_kb())
        await message.answer("✅ Усложнённый режим включён, анонс опубликован.")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")


@router.message(F.text.lower().startswith("!фильм_повтор"), F.from_user.id.in_(ADMIN_IDS))
async def film_repeat(message: Message):
    body = message.text[len("!фильм_повтор"):].strip()
    parts = body.split()
    if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
        await message.answer("❌ Формат: <code>!фильм_повтор UID FILM_ID</code>", parse_mode=ParseMode.HTML)
        return
    uid, film_id = parts[0], int(parts[1])
    p = game["participants"].get(uid)
    if not p:
        await message.answer("❌ Участник не найден.")
        return
    if film_id not in FILMS_BY_ID:
        await message.answer("❌ Фильм с таким ID не найден.")
        return

    correct_id = film_id
    others = [f["id"] for f in FILMS if f["id"] != correct_id]
    random.shuffle(others)

    n_others = 4 if game.get("hard_mode") else 3
    options = [correct_id] + others[:n_others]
    random.shuffle(options)

    p["active_film"] = correct_id
    p["active_options"] = options
    await save_game()

    film = FILMS_BY_ID[correct_id]
    kb_rows = []
    for idx, opt_film_id in enumerate(options):
        title = FILMS_BY_ID[opt_film_id]["title"]
        kb_rows.append([InlineKeyboardButton(text=title, callback_data=f"film_ans_{correct_id}_{idx}")])
    kb = InlineKeyboardMarkup(inline_keyboard=kb_rows)

    hard_note = "\n\n🔥 <b>Усложнённый режим:</b> 5 вариантов, за ошибку −1 очко." if game.get("hard_mode") else ""

    text = (
        f"🎬 <b>Загадка дня!</b>\n\n"
        f"{film['emoji']}\n\n"
        f"Какой фильм зашифрован? Выбери вариант:{hard_note}"
    )
    try:
        await message.bot.send_message(int(uid), text, parse_mode=ParseMode.HTML, reply_markup=kb)
        await message.answer(f"✅ Повторная загадка отправлена {uid} (фильм {film_id}).")
    except Exception as e:
        await message.answer(f"❌ Не удалось отправить: {e}")


@router.callback_query(F.data == "film_join")
async def film_join(callback: CallbackQuery):
    if not game.get("active"):
        return await callback.answer("❌ Конкурс не активен.", show_alert=True)

    if not callback.from_user.username:
        return await callback.answer(
            "❌ Для участия нужен юзернейм в Telegram. Установите его в настройках профиля и попробуйте снова.",
            show_alert=True
        )

    uid = str(callback.from_user.id)
    if uid in game["participants"]:
        return await callback.answer("✅ Ты уже участвуешь.", show_alert=True)
    game["participants"][uid] = {
        "name": callback.from_user.full_name,
        "username": callback.from_user.username,
        "score": 0,
        "guessed": [],
        "last_played": None,
        "active_film": None,
        "active_options": [],
    }
    await save_game()
    await callback.answer("🎉 Ты в игре! Жди загадок в 08:00.", show_alert=True)


@router.message(F.text.lower() == "!фильм_выход", F.chat.type == "private")
async def film_leave(message: Message):
    if not game.get("active"):
        await message.answer("⚠️ Конкурс не активен.")
        return
    uid = str(message.from_user.id)
    if uid not in game["participants"]:
        await message.answer("ℹ️ Ты не участвуешь в конкурсе.")
        return
    game["participants"].pop(uid, None)
    await save_game()
    await message.answer("❌ Ты вышел из конкурса.")


@router.message(F.text.lower() == "!фильм_топ")
async def film_top(message: Message):
    if not game.get("active") and not game.get("participants"):
        await message.answer("ℹ️ Конкурс ещё не запускался.")
        return
    now = datetime.now(NSK)
    is_admin = message.from_user.id in ADMIN_IDS
    results_open = now.date() >= RESULTS_DATE
    if not is_admin and not results_open:
        await message.answer("⏳ Таблица лидеров будет доступна после завершения конкурса (2 января).")
        return

    participants = game.get("participants", {})
    if not participants:
        await message.answer("ℹ️ Нет участников.")
        return

    max_score = max(p.get("score", 0) for p in participants.values())
    sorted_p = sorted(participants.items(), key=lambda x: x[1].get("score", 0), reverse=True)[:10]

    lines = ["🏆 <b>Топ-10 лидеров конкурса фильмов:</b>\n"]
    for i, (uid, p) in enumerate(sorted_p, 1):
        name = f"@{p['username']}" if p.get("username") else p.get("name", uid)
        mark = " 🥇" if p.get("score", 0) == max_score and max_score > 0 else ""
        lines.append(f"{i}. {name} — <b>{p.get('score', 0)}</b>{mark}")
    await message.answer("\n".join(lines), parse_mode=ParseMode.HTML)


@router.message(F.text.lower() == "!фильм_участники", F.from_user.id.in_(ADMIN_IDS + MODERATOR_IDS))
async def film_participants(message: Message):
    participants = game.get("participants", {})
    if not participants:
        await message.answer("ℹ️ Пока никто не участвует.")
        return

    lines = [f"🎬 <b>Участники конкурса фильмов ({len(participants)}):</b>"]
    for i, (uid, p) in enumerate(participants.items(), 1):
        uname = f"@{p['username']}" if p.get("username") else "без юзернейма"
        score = p.get("score", 0)
        lines.append(f"{i}. {p.get('name', uid)} ({uname}) — <b>{score}</b> очков")
    await message.answer("\n".join(lines), parse_mode=ParseMode.HTML)


# ==============================================================================
# ================= ОТВЕТЫ НА КНОПКИ ==========================================
# ==============================================================================

@router.callback_query(F.data.startswith("film_ans_"))
async def film_answer(callback: CallbackQuery):
    try:
        _, _, film_id_s, opt_idx_s = callback.data.split("_")
        film_id = int(film_id_s)
        opt_idx = int(opt_idx_s)
    except Exception:
        return await callback.answer("❌ Ошибка.", show_alert=True)

    uid = str(callback.from_user.id)
    p = game["participants"].get(uid)
    if not p:
        return await callback.answer("❌ Ты не участвуешь.", show_alert=True)
    if p.get("active_film") != film_id:
        return await callback.answer("⚠️ Эта загадка уже неактуальна.", show_alert=True)

    options = p.get("active_options", [])
    if opt_idx < 0 or opt_idx >= len(options):
        return await callback.answer("❌ Ошибка.", show_alert=True)

    chosen_id = options[opt_idx]

    if chosen_id == film_id:
        p["score"] = p.get("score", 0) + 1
        if film_id not in p["guessed"]:
            p["guessed"].append(film_id)
    else:
        if game.get("hard_mode"):
            p["score"] = max(0, p.get("score", 0) - 1)

    await callback.message.edit_text(
        "✅ <b>Ответ принят!</b> Результат узнаешь после завершения конкурса.",
        parse_mode=ParseMode.HTML
    )
    p["active_film"] = None
    p["active_options"] = []
    await save_game()
    await callback.answer("Принято!")


# ==============================================================================
# ================= ЕЖЕДНЕВНАЯ РАССЫЛКА ========================================
# ==============================================================================

async def _send_daily_riddle(bot, uid: str, p: dict):
    picked = _pick_film_for_user(uid)
    if not picked:
        try:
            await bot.send_message(int(uid), "🏆 Ты угадал все фильмы! Ждём итогов конкурса.")
        except Exception:
            pass
        return
    film_id, options = picked
    p["active_film"] = film_id
    p["active_options"] = options
    p["last_played"] = _today()

    film = FILMS_BY_ID[film_id]
    kb_rows = []
    for idx, opt_film_id in enumerate(options):
        title = FILMS_BY_ID[opt_film_id]["title"]
        kb_rows.append([InlineKeyboardButton(text=title, callback_data=f"film_ans_{film_id}_{idx}")])
    kb = InlineKeyboardMarkup(inline_keyboard=kb_rows)

    hard_note = "\n\n🔥 <b>Усложнённый режим:</b> 5 вариантов, за ошибку −1 очко." if game.get("hard_mode") else ""

    text = (
        f"🎬 <b>Загадка дня!</b>\n\n"
        f"{film['emoji']}\n\n"
        f"Какой фильм зашифрован? Выбери вариант:{hard_note}"
    )
    try:
        await bot.send_message(int(uid), text, parse_mode=ParseMode.HTML, reply_markup=kb)
    except Exception as e:
        logging.warning(f"Не удалось отправить загадку {uid}: {e}")


async def film_daily_loop(bot):
    """Раз в минуту проверяет: 08:00 НСК, конкурс активен — рассылает загадки."""
    logging.info("🎬 Цикл конкурса фильмов запущен.")
    while True:
        try:
            if game.get("active") and not game.get("test_mode"):
                now = datetime.now(NSK)
                today_str = now.strftime("%Y-%m-%d")
                today_date = now.date()

                if START_DATE <= today_date <= END_DATE:
                    if now.hour == 8 and now.minute < 5:
                        for uid, p in list(game["participants"].items()):
                            if p.get("last_played") != today_str:
                                await _send_daily_riddle(bot, uid, p)
                                await asyncio.sleep(0.1)
                        await save_game()

                elif today_date == RESULTS_DATE and now.hour == 8 and now.minute < 5:
                    if not game.get("results_published"):
                        await _publish_results(bot)
                        game["results_published"] = True
                        await save_game()
        except Exception as e:
            logging.error(f"Ошибка в film_daily_loop: {e}")
        await asyncio.sleep(60)


async def _publish_results(bot):
    participants = game.get("participants", {})
    sorted_p = sorted(participants.items(), key=lambda x: x[1].get("score", 0), reverse=True)[:10]
    lines = ["🏆 <b>Конкурс «Угадай новогодний фильм» завершён!</b>\n",
             "Спасибо всем, кто участвовал!\n",
             "🏅 <b>Топ-10 лидеров:</b>"]
    for i, (uid, p) in enumerate(sorted_p, 1):
        name = f"@{p['username']}" if p.get("username") else p.get("name", uid)
        lines.append(f"{i}. {name} — <b>{p.get('score', 0)}</b> фильмов")

    if participants:
        max_score = max(p.get("score", 0) for p in participants.values())
        winners = [p for p in participants.values() if p.get("score", 0) == max_score]
        if len(winners) == 1:
            w = winners[0]
            wname = f"@{w['username']}" if w.get("username") else w.get("name")
            lines.append(f"\n🥇 <b>Победитель:</b> {wname} ({max_score} фильмов).")
        else:
            lines.append(f"\n🥇 <b>Победители ({max_score} фильмов):</b>")
            for w in winners:
                wname = f"@{w['username']}" if w.get("username") else w.get("name")
                lines.append(f"• {wname}")
        lines.append("Приз от администрации! 🎁")

    lines.append("\n🎄 <i>Спасибо за игру! С Новым годом!</i>")
    try:
        await bot.send_message(CHANNEL_ID, "\n".join(lines), parse_mode=ParseMode.HTML)
    except Exception as e:
        logging.error(f"Ошибка публикации итогов: {e}")
