import asyncio
import os
import json
import re

from aiohttp import ClientTimeout
from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ReplyKeyboardMarkup,
    KeyboardButton,
)
from dotenv import load_dotenv

from app.services.pdf_service import extract_text
from app.services.ai_service import generate_quiz, generate_quiz_from_topic, generate_feedback
import sys

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
# ---------------- ENV ----------------
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

if not BOT_TOKEN:
    raise Exception("BOT_TOKEN not found")

bot = Bot(token=BOT_TOKEN, timeout=ClientTimeout(total=120))
dp = Dispatcher()

# ---------------- MEMORY ----------------
user_sessions = {}

# ---------------- CONFIG ----------------
LANGUAGES = {
    "🇷🇺 Русский": "ru",
    "🇬🇧 English": "en",
    "🇹🇯 Тоҷикӣ": "tj"
}

LEVELS = {
    "🟢 Easy": "easy",
    "🟡 Medium": "medium",
    "🔴 Hard": "hard"
}

# ---------------- TEXT ----------------
TEXT = {
    "ru": {
        "processing": "⏳ Обработка...",
        "error": "❌ Ошибка генерации",
        "finish": "🏁 Тест завершён"
    },
    "en": {
        "processing": "⏳ Processing...",
        "error": "❌ Error",
        "finish": "🏁 Finished"
    },
    "tj": {
        "processing": "⏳ Коркард...",
        "error": "❌ Хато",
        "finish": "🏁 Тамом"
    }
}

# ---------------- JSON PARSER ----------------
def safe_parse_json(text: str):
    if not text:
        raise ValueError("Empty response")

    text = text.replace("```json", "").replace("```", "").strip()

    match = re.search(r"\[.*\]", text, re.S)
    if not match:
        raise ValueError("No JSON found")

    raw = match.group(0)

    raw = re.sub(r",\s*}", "}", raw)
    raw = re.sub(r",\s*]", "]", raw)

    return json.loads(raw)

# ---------------- KEYBOARDS ----------------
def language_menu():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=k)] for k in LANGUAGES.keys()],
        resize_keyboard=True
    )

def level_menu():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=k)] for k in LEVELS.keys()],
        resize_keyboard=True
    )

def main_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📄 PDF тест")],
            [KeyboardButton(text="🧠 Тема тест")],
        ],
        resize_keyboard=True
    )

def get_keyboard(options):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=opt, callback_data=str(i))]
            for i, opt in enumerate(options)
        ]
    )

# ---------------- START ----------------
@dp.message(F.text == "/start")
async def start(message: Message):
    await message.answer("🌐 Выбери язык:", reply_markup=language_menu())

# ---------------- LANGUAGE ----------------
@dp.message(F.text.in_(LANGUAGES.keys()))
async def set_language(message: Message):
    uid = message.from_user.id

    user_sessions[uid] = {
        "lang": LANGUAGES[message.text],
        "level": "medium",
        "mode": None
    }

    await message.answer("🎚 Выбери уровень:", reply_markup=level_menu())

# ---------------- LEVEL ----------------
@dp.message(F.text.in_(LEVELS.keys()))
async def set_level(message: Message):
    uid = message.from_user.id

    session = user_sessions.setdefault(uid, {
        "lang": "ru",
        "level": "medium",
        "mode": None
    })

    session["level"] = LEVELS[message.text]

    await message.answer("📌 Готово", reply_markup=main_menu())

# ---------------- PDF MODE ----------------
@dp.message(F.document)
async def handle_pdf(message: Message):
    uid = message.from_user.id
    session = user_sessions.get(uid, {})

    lang = session.get("lang", "ru")
    level = session.get("level", "medium")

    await message.answer(TEXT[lang]["processing"])

    file = await bot.get_file(message.document.file_id)

    os.makedirs("files", exist_ok=True)
    path = f"files/{message.document.file_name}"

    await bot.download_file(file.file_path, destination=path)

    text = extract_text(path)

    quiz_raw = generate_quiz(text[:4000], lang, level)
    quiz = safe_parse_json(quiz_raw)

    user_sessions[uid].update({
        "quiz": quiz,
        "current": 0,
        "score": 0,
        "mode": "quiz"
    })

    await send_question(uid, message)

# ---------------- TOPIC MODE ----------------
@dp.message(F.text == "🧠 Тема тест")
async def topic_mode(message: Message):
    uid = message.from_user.id
    user_sessions[uid]["mode"] = "topic"

    await message.answer("✍️ Введите тему:")

@dp.message(F.text)
async def handle_topic(message: Message):
    uid = message.from_user.id
    session = user_sessions.get(uid, {})

    if session.get("mode") != "topic":
        return

    topic = message.text
    lang = session.get("lang", "ru")
    level = session.get("level", "medium")

    await message.answer(TEXT[lang]["processing"])

    quiz_raw = generate_quiz_from_topic(topic, lang, level)
    quiz = safe_parse_json(quiz_raw)

    user_sessions[uid].update({
        "quiz": quiz,
        "current": 0,
        "score": 0,
        "mode": "quiz"
    })

    await send_question(uid, message)

# ---------------- QUESTIONS ----------------
async def send_question(uid, message):
    session = user_sessions.get(uid)
    quiz = session["quiz"]
    i = session["current"]
    lang = session.get("lang", "ru")

    if i >= len(quiz):
        score = session["score"]
        total = len(quiz)

        await message.answer(f"🏁 {score}/{total}")

        feedback = generate_feedback(
            text=" ".join([q["question"] for q in quiz]),
            score=score,
            total=total,
            lang=lang
        )

        await message.answer("📊 AI анализ:")
        await message.answer(feedback)

        del user_sessions[uid]
        return

    q = quiz[i]

    text = f"📖 {i+1}/{len(quiz)}\n\n{q['question']}\n\n" + "\n".join(q["options"])

    await message.answer(text, reply_markup=get_keyboard(q["options"]))

# ---------------- ANSWERS ----------------
@dp.callback_query()
async def answer(callback: CallbackQuery):
    uid = callback.from_user.id
    session = user_sessions.get(uid)

    if not session:
        return

    i = session["current"]
    q = session["quiz"][i]

    if int(callback.data) == q["answer_index"]:
        session["score"] += 1

    session["current"] += 1

    await callback.answer()
    await send_question(uid, callback.message)

# ---------------- RUN ----------------
async def main():
    print("Bot started")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())