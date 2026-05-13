from openai import OpenAI
import os
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("OPENROUTER_API_KEY")

if not api_key:
    raise Exception("OPENROUTER_API_KEY is missing")

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=api_key,
    default_headers={
        "HTTP-Referer": "http://localhost",
        "X-Title": "PDF Quiz Bot"
    }
)


# ---------------- QUIZ ----------------
def generate_quiz(text: str, lang: str, level: str):
    response = client.chat.completions.create(
        model="qwen/qwen-2.5-7b-instruct",
        messages=[
            {
                "role": "system",
                "content": (
                    "Ты генератор тестов. "
                    "ВСЕГДА возвращай только JSON массив без текста и markdown."
                )
            },
            {
                "role": "user",
                "content": f"""
Создай 10 экзаменационных вопросов.

Язык: {lang}
Уровень сложности: {level}

ФОРМАТ СТРОГО:
[
  {{
    "question": "...",
    "options": ["A","B","C","D"],
    "answer": "A"
  }}
]

Текст:
{text}
"""
            }
        ],
        temperature=0.3
    )

    return response.choices[0].message.content


# ---------------- TOPIC ----------------
def generate_quiz_from_topic(topic: str, lang: str, level: str):
    response = client.chat.completions.create(
        model="qwen/qwen-2.5-7b-instruct",
        messages=[
            {
                "role": "system",
                "content": "Ты создаешь тесты. Только JSON массив."
            },
            {
                "role": "user",
                "content": f"""
Создай 10 вопросов по теме: {topic}

Язык: {lang}
Уровень: {level}

Формат:
[
  {{
    "question": "...",
    "options": ["A","B","C","D"],
    "answer": "A"
  }}
]
"""
            }
        ],
        temperature=0.5
    )

    return response.choices[0].message.content


# ---------------- FEEDBACK ----------------
def generate_feedback(text: str, score: int, total: int, lang: str):
    response = client.chat.completions.create(
        model="qwen/qwen-2.5-7b-instruct",
        messages=[
            {
                "role": "system",
                "content": "Ты строгий преподаватель и анализируешь знания студента."
            },
            {
                "role": "user",
                "content": f"""
Результат теста: {score}/{total}

Что знает студент, что нет, и план обучения.
так в конце каждо гого ответа добавляй эмодзи с оценкой: 😢 - 0-4, 😐 - 5-7, 😃 - 8-10.


Язык: {lang}

Текст:
{text[:2000]}
"""
            }
        ],
        temperature=0.6
    )

    return response.choices[0].message.content