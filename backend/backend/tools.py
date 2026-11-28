"""الأدوات (Tools) التي يستدعيها الوكيل الذكي. تقرأ وتكتب بيانات حقيقية."""
import json
import os
import uuid
from datetime import date

from recommender import recommend

BASE = os.path.dirname(os.path.abspath(__file__))
HOTELS_FILE = os.path.join(BASE, "data", "hotels.json")
BOOKINGS_FILE = os.path.join(BASE, "data", "bookings.json")


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _save_bookings(bookings):
    with open(BOOKINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(bookings, f, ensure_ascii=False, indent=2)


def _parse_dates(check_in: str, check_out: str):
    try:
        a, b = date.fromisoformat(check_in), date.fromisoformat(check_out)
    except ValueError:
        return None, None, "صيغة التاريخ يجب أن تكون YYYY-MM-DD"
    if b <= a:
        return None, None, "تاريخ المغادرة يجب أن يكون بعد تاريخ الوصول"
    if a < date.today():
        return None, None, "تاريخ الوصول في الماضي"
    return a, b, None


def _rooms_booked(bookings, hotel_id, room_type, a, b):
    """عدد الغرف المحجوزة التي تتقاطع فترتها مع [a, b)."""
    total = 0
    for bk in bookings:
        if bk["hotel_id"] == hotel_id and bk["room_type"] == room_type and bk["status"] != "cancelled":
            x, y = date.fromisoformat(bk["check_in"]), date.fromisoformat(bk["check_out"])
            if x < b and a < y:
                total += bk["rooms"]
    return total


def search_hotels(city: str, guests: int, budget_usd_per_night: float = 0,
                  purpose: str = "", amenities: str = "") -> dict:
    """ابحث عن فنادق في مدينة يمنية ورتّبها حسب الملاءمة.

    Args:
        city: اسم المدينة (مثل عدن، صنعاء، تعز، المكلا، سيئون، إب، الحديدة).
        guests: عدد الأشخاص.
        budget_usd_per_night: الميزانية القصوى لليلة بالدولار (0 = بدون حد).
        purpose: غرض الرحلة: عمل / عائلة / سياحة (اختياري).
        amenities: مرافق مطلوبة مفصولة بفواصل بالإنجليزية، مثل wifi,pool (اختياري).
    """
    hotels = _load(HOTELS_FILE)
    am = [x.strip() for x in amenities.split(",") if x.strip()]
    res = recommend(hotels, city, int(guests), budget_usd_per_night or None, purpose or None, am)
    if not res:
        return {"found": False, "message": "لا توجد فنادق مطابقة. جرّب رفع الميزانية أو تغيير المدينة."}
    return {"found": True, "results": res}


def check_availability(hotel_id: str, room_type: str, check_in: str, check_out: str,
                       rooms: int = 1) -> dict:
    """تحقق من توفر غرف في فندق لفترة محددة.

    Args:
        hotel_id: معرّف الفندق مثل H003.
        room_type: single أو double أو family.
        check_in: تاريخ الوصول YYYY-MM-DD.
        check_out: تاريخ المغادرة YYYY-MM-DD.
        rooms: عدد الغرف المطلوبة.
    """
    a, b, err = _parse_dates(check_in, check_out)
    if err:
        return {"available": False, "error": err}
    hotel = next((h for h in _load(HOTELS_FILE) if h["id"] == hotel_id), None)
    if not hotel:
        return {"available": False, "error": "فندق غير موجود"}
    room = next((r for r in hotel["rooms"] if r["type"] == room_type), None)
    if not room:
        return {"available": False, "error": "نوع الغرفة غير موجود في هذا الفندق"}
    free = room["count"] - _rooms_booked(_load(BOOKINGS_FILE), hotel_id, room_type, a, b)
    nights = (b - a).days
    return {"available": free >= rooms, "free_rooms": free, "nights": nights,
            "total_usd": room["price_usd"] * rooms * nights}


def create_booking(hotel_id: str, room_type: str, guest_name: str, phone: str,
                   check_in: str, check_out: str, rooms: int = 1) -> dict:
    """أنشئ حجزًا بعد تأكيد بيانات الضيف. لا تستدعها إلا بعد موافقة المستخدم الصريحة.

    Args:
        hotel_id: معرّف الفندق.
        room_type: single أو double أو family.
        guest_name: اسم الضيف.
        phone: رقم هاتف الضيف.
        check_in: تاريخ الوصول YYYY-MM-DD.
        check_out: تاريخ المغادرة YYYY-MM-DD.
        rooms: عدد الغرف.
    """
    av = check_availability(hotel_id, room_type, check_in, check_out, rooms)
    if not av.get("available"):
        return {"success": False, "error": av.get("error", "الغرف غير متوفرة في هذه الفترة")}
    if not guest_name.strip() or not phone.strip():
        return {"success": False, "error": "الاسم ورقم الهاتف مطلوبان"}
    bookings = _load(BOOKINGS_FILE)
    bk = {"booking_id": "NZ-" + uuid.uuid4().hex[:6].upper(), "hotel_id": hotel_id,
          "room_type": room_type, "rooms": rooms, "guest_name": guest_name.strip(),
          "phone": phone.strip(), "check_in": check_in, "check_out": check_out,
          "total_usd": av["total_usd"], "status": "pending_payment"}
    bookings.append(bk)
    _save_bookings(bookings)
    return {"success": True, "booking": bk}
