"""نظام التوصية بالاستدلال المنطقي (Rule-based Reasoning) لتطبيق نزيل ذكي.

كل قاعدة (Rule) تضيف نقاطًا أو ترفض الفندق، وتُسجَّل علة كل قاعدة
لتُعرض للمستخدم (Explainable AI). لا توجد نتائج ثابتة: الترتيب ينتج من المدخلات.
"""
import math
import re

CITY_ALIASES = {
    "sanaa": "صنعاء", "sana'a": "صنعاء", "aden": "عدن", "taiz": "تعز",
    "mukalla": "المكلا", "seiyun": "سيئون", "sayun": "سيئون",
    "ibb": "إب", "hodeidah": "الحديدة", "hudaydah": "الحديدة",
}

AMENITY_AR = {
    "wifi": "إنترنت", "generator": "مولد كهرباء", "restaurant": "مطعم",
    "meeting_room": "قاعة اجتماعات", "parking": "موقف سيارات", "pool": "مسبح",
    "sea_view": "إطلالة بحرية", "near_attractions": "قريب من المعالم",
    "tours": "برامج سياحية",
}

# القاعدة 4: الأفضليات حسب غرض الرحلة
PURPOSE_RULES = {
    "business": {"wifi": 8, "meeting_room": 10, "parking": 3},
    "family":   {"restaurant": 6, "pool": 6, "parking": 3},
    "tourism":  {"near_attractions": 10, "tours": 8, "sea_view": 4},
}
PURPOSE_ALIASES = {
    "عمل": "business", "اعمال": "business", "أعمال": "business", "business": "business",
    "عائلة": "family", "عائلي": "family", "اسرة": "family", "أسرة": "family", "family": "family",
    "سياحة": "tourism", "سياحي": "tourism", "tourism": "tourism", "رحلة": "tourism",
}


def normalize(text: str) -> str:
    t = (text or "").strip().lower()
    t = re.sub("[أإآ]", "ا", t)
    t = t.replace("ة", "ه").replace("ى", "ي")
    return t


def normalize_city(city: str) -> str:
    c = (city or "").strip()
    return CITY_ALIASES.get(c.lower(), c)


def normalize_purpose(purpose: str):
    return PURPOSE_ALIASES.get(normalize(purpose)) or PURPOSE_ALIASES.get((purpose or "").strip())


def best_room(hotel: dict, guests: int):
    """القاعدة 2: اختيار نوع الغرف الأرخص إجماليًا الذي يستوعب الضيوف."""
    options = []
    for room in hotel["rooms"]:
        n = math.ceil(guests / room["capacity"])
        if n <= room["count"]:
            options.append((room["price_usd"] * n, room, n))
    return min(options, key=lambda o: o[0], default=None)


def recommend(hotels, city, guests, budget=None, purpose=None, amenities=None, top_k=3):
    city_n = normalize(normalize_city(city))
    purpose_key = normalize_purpose(purpose) if purpose else None
    wanted = [normalize(a) for a in (amenities or [])]
    results = []

    for h in hotels:
        reasons, score = [], 0.0

        # R1: المدينة شرط إلزامي
        if normalize(h["city"]) != city_n:
            continue

        # R2: السعة
        choice = best_room(h, guests)
        if choice is None:
            continue
        nightly_total, room, n_rooms = choice
        reasons.append(f"يوفّر {n_rooms} غرفة ({room['type']}) تستوعب {guests} أشخاص")

        # R3: الميزانية (لكل ليلة)
        if budget and budget > 0:
            if nightly_total <= budget:
                score += 30
                reasons.append(f"ضمن ميزانيتك ({nightly_total}$ ≤ {budget}$ لليلة)")
                score += (budget - nightly_total) / budget * 10  # كلما كان أوفر زاد قليلًا
            elif nightly_total <= budget * 1.15:
                score += 8
                reasons.append(f"أعلى قليلًا من ميزانيتك ({nightly_total}$ مقابل {budget}$)")
            else:
                continue  # يتجاوز الميزانية بأكثر من 15% ← يُستبعد

        # R4: غرض الرحلة
        if purpose_key:
            for a, pts in PURPOSE_RULES[purpose_key].items():
                if a in h["amenities"]:
                    score += pts
                    reasons.append(f"مناسب لغرضك ({AMENITY_AR[a]})")

        # R5: التقييم والنجوم
        score += h["rating"] * 4 + h["stars"] * 1.5
        reasons.append(f"تقييم {h['rating']} / {h['stars']} نجوم")

        # R6: المرافق المطلوبة صراحة
        for a in wanted:
            if a in h["amenities"]:
                score += 10
                reasons.append(f"يحتوي {AMENITY_AR.get(a, a)} كما طلبت")

        # R7: خصوصية السياق اليمني: توفر مولد كهرباء
        if "generator" in h["amenities"]:
            score += 6
            reasons.append("مولد كهرباء احتياطي")

        results.append({
            "hotel_id": h["id"], "name": h["name"], "city": h["city"],
            "room_type": room["type"], "rooms_needed": n_rooms,
            "price_per_night_usd": nightly_total,
            "score": round(score, 1), "reasons": reasons,
        })

    results.sort(key=lambda r: r["score"], reverse=True)
    return results[:top_k]
