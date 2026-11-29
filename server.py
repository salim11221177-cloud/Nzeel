"""واجهة API يتصل بها تطبيق Flutter.  تشغيل: uvicorn server:app --host 0.0.0.0 --port 8000"""
import os

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

import agent
from tools import search_hotels

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = FastAPI(title="Nazeel Smart API")


@app.get("/")
def home():
    """صفحة الويب (واجهة المحادثة)."""
    return FileResponse(os.path.join(BASE_DIR, "index.html"))


@app.get("/health")
def health():
    return {"status": "ok", "app": "Nazeel Smart API"}


class ChatIn(BaseModel):
    session_id: str
    message: str


@app.post("/chat")
def chat(body: ChatIn):
    try:
        return {"reply": agent.chat(body.session_id, body.message)}
    except Exception as e:  # يعرض سبب الخطأ للمطوّر بدل رسالة عامة
        msg = f"{type(e).__name__}: {e}"
        key = os.environ.get("GEMINI_API_KEY", "").strip()
        if key:
            msg = msg.replace(key, "***")
        return {"reply": "⚠️ خطأ تقني (للمطوّر): " + msg[:500]}


@app.post("/voice")
async def voice(session_id: str = Form(...), file: UploadFile = File(...)):
    data = await file.read()
    return {"reply": agent.chat_from_audio(session_id, data, file.content_type or "audio/mp4")}


@app.get("/recommend")
def recommend_endpoint(city: str, guests: int, budget: float = 0, purpose: str = "", amenities: str = ""):
    """التوصية المنطقية مباشرة (بدون LLM)، مفيدة لشاشة البحث التقليدية."""
    return search_hotels(city, guests, budget, purpose, amenities)
