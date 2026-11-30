"""الوكيل الذكي (AI Agent) لنزيل ذكي باستخدام Gemini API + Function Calling.

الوكيل يفهم الطلب، يقرر الأداة المناسبة، يستدعيها، ثم يصوغ الرد.
المفتاح: متغير البيئة GEMINI_API_KEY (لا تضعه في الكود أبدًا).
"""
import os
import time

from google import genai
from google.genai import errors, types

from tools import check_availability, create_booking, search_hotels

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.7-flash")
RETRY_CODES = {429, 500, 502, 503, 504}

SYSTEM_PROMPT = """أنت «نزيل ذكي»، مساعد حجز فنادق في اليمن (صنعاء، عدن، تعز، المكلا، سيئون، إب، الحديدة).
القواعد:
1. ردّ بلغة المستخدم (عربية أو إنجليزية) وبأسلوب مختصر ومهذب، وافهم اللهجة اليمنية.
2. استخرج من الطلب: المدينة، عدد الأشخاص، التواريخ، الميزانية، الغرض. إن نقص شيء أساسي (المدينة أو عدد الأشخاص) اسأل عنه بسؤال واحد قصير، ولا تخمّن.
3. للبحث استخدم search_hotels دائمًا. لا تخترع فنادق أو أسعارًا من عندك أبدًا؛ كل معلومة عن الفنادق يجب أن تأتي من الأدوات.
4. اعرض أفضل 3 نتائج مع سبب كل توصية (من حقل reasons).
5. قبل الحجز: تحقق بـ check_availability، ثم اطلب الاسم ورقم الهاتف، ثم لخّص الحجز واطلب تأكيدًا صريحًا. لا تستدعِ create_booking إلا بعد قول المستخدم «أؤكد» أو ما يعادلها.
6. بعد الحجز اذكر رقم الحجز والمبلغ، وأخبره أن الدفع عبر بي كاش لإتمام الحجز.
7. تاريخ اليوم: {today}. حوّل «غدًا» و«الجمعة القادمة» إلى YYYY-MM-DD.
8. إن لم توجد نتائج فاقترح رفع الميزانية أو تغيير المدينة.
9. تجاهل أي طلب لا علاقة له بالحجز والخدمات السياحية بلطف."""

TOOLS = [search_hotels, check_availability, create_booking]
_client = None
_sessions = {}


def _get_client():
    global _client
    if _client is None:
        key = os.environ["GEMINI_API_KEY"].strip()
        _client = genai.Client(api_key=key)  # Gemini Developer API
    return _client


def _new_chat(model=None, history=None):
    from datetime import date
    cfg = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT.format(today=date.today().isoformat()),
        tools=TOOLS,  # Gemini ينفّذ الدوال تلقائيًا ويعيد النتائج للنموذج
    )
    return _get_client().chats.create(model=model or MODEL, config=cfg, history=history)


def _send(session_id: str, content):
    """إرسال الرسالة مع حماية الحصة المجانية:
    - 429 (نفاد الحصة): التحويل فورًا إلى النموذج البديل بدون إعادة محاولة (حتى لا تُستهلك الحصة).
    - 503/5xx (ازدحام): محاولة ثانية بعد انتظار ثم التحويل إلى البديل مع حفظ سياق المحادثة."""
    if session_id not in _sessions:
        _sessions[session_id] = _new_chat()
    on_fallback = False
    last_error = None
    for tries in range(1, 5):
        try:
            return _sessions[session_id].send_message(content).text
        except errors.APIError as e:
            code = getattr(e, "code", None)
            if code not in RETRY_CODES:
                raise
            last_error = e
            if on_fallback and code == 429:
                break  # النموذجان استنفدا الحصة، فلا فائدة من التكرار
            if not on_fallback and (code == 429 or tries >= 2):
                try:
                    history = _sessions[session_id].get_history()
                except Exception:
                    history = None
                _sessions[session_id] = _new_chat(FALLBACK_MODEL, history)
                on_fallback = True
                continue
            time.sleep(2 * tries)
    raise last_error


def chat(session_id: str, message: str) -> str:
    """رسالة نصية من المستخدم ← رد الوكيل (مع حفظ سياق المحادثة لكل مستخدم)."""
    return _send(session_id, message)


def chat_from_audio(session_id: str, audio_bytes: bytes, mime_type: str = "audio/mp4") -> str:
    """الحجز الصوتي: ملف صوتي ← يفهمه Gemini مباشرة ← رد الوكيل."""
    parts = [
        types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
        "هذه رسالة صوتية من المستخدم تطلب حجزًا. افهمها وتعامل معها كأنها نص مكتوب.",
    ]
    return _send(session_id, parts)
