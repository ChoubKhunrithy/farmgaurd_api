"""Template-based Khmer/English advice. Have a native Khmer speaker review wording before launch."""
from __future__ import annotations

from src.services.risk_engine import Assessment

LEVEL_KM = {"low": "ទាប", "medium": "មធ្យម", "high": "ខ្ពស់"}
TREND_KM = {"rising": "កើនឡើង", "steady": "ថេរ", "falling": "ថយចុះ", "unknown": "មិនទាន់ដឹង"}
CONF_KM = {"high": "ខ្ពស់", "medium": "មធ្យម", "low": "ទាប"}


def kh(n: object) -> str:
    return "".join(chr(0x17E0 + ord(c) - 48) if "0" <= c <= "9" else c for c in str(n))


def _rain_km(a: Assessment) -> str:
    return "" if a.rain_3d_mm is None else f" ភ្លៀងប៉ាន់ស្មាន {kh(round(a.rain_3d_mm))} មម. ក្នុង ៣ ថ្ងៃ។"


def _rain_en(a: Assessment) -> str:
    return "" if a.rain_3d_mm is None else f" Expected rain: about {round(a.rain_3d_mm)} mm in 3 days."


def advice_for(a: Assessment, province_km: str, province_en: str, crop_km: str, crop_en: str) -> tuple[str, str]:
    rising = a.trend == "rising"
    if a.level == "high":
        km = (f"ហានិភ័យជំនន់ខ្ពស់នៅ{province_km}ក្នុង ៧ ថ្ងៃខាងមុខ។"
              + (" ទឹកទន្លេកំពុងឡើង។" if rising else "")
              + _rain_km(a)
              + f" គួរប្រមូលផល{crop_km}ដែលចាស់ល្មមមុន ហើយដឹកផលិតផលទៅកន្លែងខ្ពស់។")
        en = (f"High flood risk in {province_en} over the next 7 days."
              + (" River levels are rising." if rising else "")
              + _rain_en(a)
              + f" Consider harvesting mature {crop_en} early and moving produce to higher ground.")
    elif a.level == "medium":
        km = (f"មានហានិភ័យមធ្យមនៅ{province_km}។" + _rain_km(a)
              + " សូមត្រៀមប្រឡាយបង្ហូរទឹក និងតាមដានដំណឹងជារៀងរាល់ថ្ងៃ។")
        en = (f"Moderate risk in {province_en}." + _rain_en(a)
              + " Prepare drainage channels and check updates daily.")
    else:
        km = f"ស្ថានភាពនៅ{province_km}ល្អ។ មិនមានហានិភ័យជំនន់ខ្ពស់ក្នុងសប្តាហ៍ខាងមុខ។"
        en = f"Conditions in {province_en} look fine. No high flood risk expected in the coming week."
    return km, en


def drought_text(level: str, outlook: int | None, province_km: str, province_en: str, crop_km: str) -> tuple[str, str]:
    n = "" if outlook is None else kh(outlook)
    if level == "not_assessed":
        return ("រដូវប្រាំង៖ មិនវាយតម្លៃហានិភ័យគ្រោះរាំងស្ងួតទេ (ភ្លៀងតិចជារឿងធម្មតា)។",
                "Dry season: drought risk is not assessed (little rain is normal).")
    if level == "high":
        return (f"គ្មានភ្លៀងជិត {n} ថ្ងៃជាប់គ្នានៅ{province_km}។ គួរសន្សំទឹក និងពិនិត្យការស្រោចស្រពសម្រាប់{crop_km}។",
                f"Almost {outlook} dry days in a row in {province_en}. Save water and review irrigation.")
    if level == "medium":
        return (f"ភ្លៀងតិចជាប់គ្នាប្រហែល {n} ថ្ងៃនៅ{province_km}។ តាមដានសំណើមដី និងត្រៀមទឹកស្រោចស្រព។",
                f"About {outlook} dry days in a row in {province_en}. Watch soil moisture and prepare irrigation water.")
    if level == "low":
        return ("មិនមានហានិភ័យគ្រោះរាំងស្ងួតខ្ពស់ក្នុងពេលនេះ។", "No high drought risk at the moment.")
    return ("មិនទាន់មានទិន្នន័យគ្រប់គ្រាន់សម្រាប់វាយតម្លៃគ្រោះរាំងស្ងួត។", "Not enough data to assess drought risk.")
