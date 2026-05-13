from fastapi import FastAPI, UploadFile, File
from fastapi import HTTPException
from app.services.ai_service import generate_quiz
import os
from app.services.pdf_service import extract_text

app = FastAPI()

UPLOAD_DIR = "files"

@app.post("/upload-pdf")
async def upload_pdf(file: UploadFile = File(...)):
    file_path = os.path.join(UPLOAD_DIR, file.filename)

    with open(file_path, "wb") as f:
        content = await file.read()
        f.write(content)

    text = extract_text(file_path)

    quiz = generate_quiz(text[:3000])  # важно ограничение
    if len(quiz) < 5:
    raise ValueError("AI сгенерировал слишком мало вопросов")

    return {
        "filename": file.filename,
        "text_preview": text[:300],
        "quiz": quiz
    }