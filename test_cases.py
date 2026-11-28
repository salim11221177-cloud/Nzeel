"""حالات الاختبار لوظيفة التوصية والأدوات (تعمل بدون إنترنت): python test_cases.py"""
import json
import os
import shutil
from datetime import date, timedelta

import tools
from tools import check_availability, create_booking, search_hotels

# نسخة مؤقتة من الحجوزات حتى لا نلوّث البيانات
BK = tools.BOOKINGS_FILE
shutil.copy(BK, BK + ".bak")
with open(BK, "w") as f:
    f.write("[]")

d1 = (date.today() + timedelta(days=5)).isoformat()
d2 = (date.today() + timedelta(days=8)).isoformat()
passed = failed = 0


def check(name, cond, extra=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"✔ {name}")
    else:
        failed += 1
        print(f"✘ {name} {extra}")


# 1: طلب عادي
r = search_hotels("عدن", 2, 60)
check("1 عدن لشخصين بميزانية 60$", r["found"] and all(x["price_per_night_usd"] <= 69 for x in r["results"]), r)

# 2: كتابة المدينة بالإنجليزية
r = search_hotels("Aden", 2, 100)
check("2 المدينة بالإنجليزية", r["found"] and all(x["city"] == "عدن" for x in r["results"]))

# 3: ميزانية منخفضة جدًا
r = search_hotels("عدن", 2, 10)
check("3 ميزانية غير كافية ← لا نتائج", r["found"] is False)

# 4: مدينة غير موجودة
r = search_hotels("باريس", 2, 100)
check("4 مدينة غير موجودة", r["found"] is False)

# 5: غرض الرحلة يغيّر الترتيب
biz = search_hotels("عدن", 2, 150, "عمل")["results"][0]["name"]
tour = search_hotels("عدن", 2, 150, "سياحة")["results"][0]["name"]
check("5 الغرض يؤثر على النتيجة (عمل مقابل سياحة)", biz != tour)
print("   عمل:", biz, "| سياحة:", tour)

# 6: عائلة كبيرة (6 أشخاص) تحتاج أكثر من غرفة أو غرفة عائلية
r = search_hotels("صنعاء", 6, 300)
check("6 عائلة من 6 أشخاص", r["found"] and r["results"][0]["rooms_needed"] >= 2)

# 7: مرفق مطلوب
r = search_hotels("عدن", 2, 150, "", "pool")["results"]
check("7 طلب مسبح يرفع الفنادق التي فيها مسبح", "pool" in str(r[0]["reasons"]) or "مسبح" in str(r[0]["reasons"]))

# 8: التحقق من التوفر وحجز ناجح
av = check_availability("H003", "double", d1, d2)
check("8 توفر غرفة", av["available"] and av["nights"] == 3 and av["total_usd"] == 210, av)
bk = create_booking("H003", "double", "أحمد", "777000000", d1, d2)
check("8b إنشاء حجز", bk["success"] and bk["booking"]["booking_id"].startswith("NZ-"), bk)

# 9: إنهاء المخزون: فندق فيه 3 غرف عائلية فقط
for i in range(3):
    create_booking("H005", "family", f"ضيف{i}", "700", d1, d2)
r = create_booking("H005", "family", "ضيف جديد", "700", d1, d2)
check("9 لا حجز عند امتلاء الغرف", r["success"] is False)

# 10: تواريخ خاطئة
check("10a مغادرة قبل الوصول", check_availability("H003", "double", d2, d1)["available"] is False)
check("10b صيغة تاريخ خاطئة", check_availability("H003", "double", "غدًا", d2)["available"] is False)
check("10c تاريخ في الماضي", check_availability("H003", "double", "2020-01-01", "2020-01-03")["available"] is False)

# 11: بيانات ناقصة
r = create_booking("H004", "single", "", "", d1, d2)
check("11 اسم وهاتف فارغان", r["success"] is False)

shutil.move(BK + ".bak", BK)
print(f"\nالنتيجة: {passed} نجحت، {failed} فشلت")
