"""Deterministic, database-grounded Hindi and English citizen assistant."""
from __future__ import annotations

from dataclasses import dataclass
import re
from urllib.parse import quote, urlparse

from sqlalchemy.orm import Session

from app.core.constants import (
    HEALTHCARE_LIVE_UNAVAILABLE,
    OFFICIAL_OPD_DISCLAIMER,
    SCHEDULE_DISCLAIMER,
)
from app.models import User
from app.schemas.assistant import AssistantCard, AssistantQuery, AssistantResponse
from app.services import (
    complaint_service,
    facility_service,
    healthcare_service,
    transport_service,
)

_COMPLAINT_REFERENCE = re.compile(r"\bST-\d{8}-[A-Z0-9]{6}\b", re.IGNORECASE)
_DEVANAGARI = re.compile(r"[\u0900-\u097F]")

_STOP_WORDS = {
    "a", "an", "and", "are", "around", "about", "at", "can", "current", "details", "find", "for",
    "from", "get", "give", "in", "is", "list", "location", "me", "my", "near", "nearby",
    "nearest", "closest", "now", "of", "on", "open", "operational", "please", "show",
    "status", "tell", "the", "there", "today", "to", "what", "where", "which", "you",
    "available", "availability", "unavailable", "closed", "facility", "facilities",
    "hospital", "hospitals", "doctor", "doctors", "physician", "clinic", "clinics", "healthcare",
    "cardiologist", "cardiology", "heart", "orthopaedic", "orthopedic", "orthopaedics",
    "dermatologist", "dermatology", "skin", "paediatric", "pediatric", "child",
    "gynaecologist", "gynecologist", "pregnancy", "neurologist", "neurology", "dentist",
    "dental", "ophthalmologist", "eye", "medical", "specialist", "specialists", "specialisation",
    "specialization", "opd", "timing", "timings",
    "bus", "buses", "route", "routes", "metro", "train", "trains", "railway", "rail",
    "station", "stations", "stop", "stops", "stand", "transport", "timetable", "schedule",
    "prediction", "predictions", "predict", "forecast", "reliability", "reliable", "risk",
    "verified", "verification", "source", "sources", "provenance", "synthetic", "demo",
    "complaint", "complaints", "report", "reports", "reference", "id",
    "कृपया", "दिखाओ", "दिखाइए", "बताओ", "बताइए", "मुझे", "मेरा", "मेरी", "मेरे", "हमारे", "कहाँ", "क्या",
    "कौन", "का", "की", "के", "में", "पर", "और", "है", "हैं", "अभी", "आज", "स्टेटस",
    "जानकारी", "उपलब्ध", "उपलब्धता", "खुला", "खुली", "बंद", "नज़दीक", "नजदीक", "पास",
    "आसपास", "अस्पताल", "अस्पतालों", "डॉक्टर", "डॉक्टरों", "क्लिनिक", "सुविधा", "सुविधाएं",
    "विशेषज्ञ", "बस", "बसों", "स्टॉप", "रूट", "मेट्रो", "ट्रेन", "ट्रेनों", "रेलवे", "स्टेशन",
    "समय", "समयसारणी", "पूर्वानुमान", "विश्वसनीयता", "जोखिम", "सत्यापित", "सत्यापन",
    "स्रोत", "प्रोवेनेंस", "शिकायत", "शिकायतें", "रिपोर्ट", "रेफरेंस",
    "हृदय", "त्वचा", "नवजात", "बच्चा", "गर्भावस्था", "स्नायु", "दंत", "नेत्र", "आँख", "हड्डी",
}

_NEAR_WORDS = {
    "near", "nearby", "nearest", "closest", "around", "पास", "नज़दीक", "नजदीक", "आसपास",
}
_PREDICTION_WORDS = {
    "prediction", "predictions", "predict", "forecast", "reliability", "reliable", "risk",
    "पूर्वानुमान", "विश्वसनीयता", "जोखिम",
}
_VERIFICATION_WORDS = {
    "verified", "verification", "provenance", "source", "sources", "synthetic", "demo",
    "सत्यापित", "सत्यापन", "प्रोवेनेंस", "स्रोत",
}

_SUGGESTIONS = {
    "en": [
        "Show hospitals near me",
        "Find a cardiologist",
        "Show doctors and their OPD timings",
        "Show bus routes",
        "Find railway stations near me",
        "Check the status of my complaint",
    ],
    "hi": [
        "मेरे पास के अस्पताल दिखाओ",
        "हृदय रोग विशेषज्ञ खोजो",
        "डॉक्टरों का OPD समय बताओ",
        "बस रूट दिखाओ",
        "मेरे पास के रेलवे स्टेशन खोजो",
        "मेरी शिकायत की स्थिति बताओ",
    ],
}


@dataclass(frozen=True)
class Intent:
    name: str
    nearby: bool = False
    availability: str | None = None
    facility_type: str | None = None
    route_type: str | None = None


def _contains_any(text: str, words: set[str]) -> bool:
    return any(re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text) for word in words)


def detect_intent(message: str) -> Intent:
    text = message.casefold()
    nearby = _contains_any(text, _NEAR_WORDS)
    availability = None
    if _contains_any(text, {"unavailable", "closed", "बंद"}):
        availability = "unavailable"
    elif _contains_any(text, {"available", "open", "operational", "उपलब्ध", "खुला", "खुली"}):
        availability = "available"

    if _COMPLAINT_REFERENCE.search(text) or _contains_any(
        text, {"complaint", "complaints", "report", "reports", "शिकायत", "शिकायतें", "रिपोर्ट"}
    ):
        return Intent("complaint", nearby=nearby)
    if _contains_any(text, _PREDICTION_WORDS):
        return Intent("prediction", nearby=nearby, availability=availability)
    if _contains_any(
        text,
        {
            "doctor", "doctors", "physician", "specialist", "specialists", "specialisation",
            "specialization", "opd", "cardiologist", "cardiology", "orthopaedic", "orthopedic",
            "dermatologist", "dermatology", "paediatric", "pediatric", "gynaecologist",
            "gynecologist", "neurologist", "neurology", "dentist", "dental", "ophthalmologist",
            "डॉक्टर", "विशेषज्ञ", "विशेषज्ञता", "हृदय", "त्वचा", "नवजात", "गर्भावस्था",
            "स्नायु", "दंत", "नेत्र", "आँख", "हड्डी",
        },
    ):
        return Intent("doctor", nearby=nearby)
    if _contains_any(
        text,
        {"hospital", "hospitals", "clinic", "clinics", "healthcare", "medical", "अस्पताल", "क्लिनिक", "स्वास्थ्य"},
    ):
        return Intent("hospital", nearby=nearby)
    if _contains_any(text, {"station", "stations", "स्टेशन"}):
        return Intent("station", nearby=nearby)
    if _contains_any(text, {"train", "trains", "railway", "ट्रेन", "रेलवे"}):
        return Intent("train", nearby=nearby)
    if _contains_any(text, {"stop", "stops", "stand", "स्टॉप"}):
        return Intent("stop", nearby=nearby)
    if _contains_any(text, {"bus", "buses", "route", "routes", "metro", "बस", "रूट", "मेट्रो"}):
        route_type = "metro" if _contains_any(text, {"metro", "मेट्रो"}) else "bus"
        return Intent("route", nearby=nearby, route_type=route_type)
    if _contains_any(text, _VERIFICATION_WORDS):
        return Intent("facility", nearby=nearby, availability=availability)
    if _contains_any(
        text,
        {
            "facility", "facilities", "toilet", "water", "school", "college", "university",
            "parking", "shelter", "office", "सुविधा", "शौचालय", "पानी", "विद्यालय", "कार्यालय",
        },
    ) or nearby:
        facility_type = None
        if _contains_any(text, {"toilet", "शौचालय"}):
            facility_type = "Public Toilet"
        elif _contains_any(text, {"water", "पानी"}):
            facility_type = "Drinking Water Facility"
        elif _contains_any(text, {"parking", "पार्किंग"}):
            facility_type = "Public Parking"
        return Intent("facility", nearby=nearby, availability=availability, facility_type=facility_type)
    if _contains_any(text, {"help", "hello", "hi", "मदद", "नमस्ते"}):
        return Intent("help")
    return Intent("unsupported")


def _resolve_language(query: AssistantQuery) -> str:
    if query.language != "auto":
        return query.language
    return "hi" if _DEVANAGARI.search(query.message) else "en"


def _text(language: str, english: str, hindi: str) -> str:
    return hindi if language == "hi" else english


def _extract_search(message: str) -> str | None:
    text = _COMPLAINT_REFERENCE.sub(" ", message.casefold())
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    tokens = [token for token in text.split() if token not in _STOP_WORDS]
    cleaned = " ".join(tokens).strip()
    return cleaned[:120] or None


_SPECIALIZATION_ALIASES = {
    "cardiology": {"cardiology", "cardiologist", "heart", "हृदय"},
    "orthopaedics": {"orthopaedics", "orthopedic", "orthopaedics", "हड्डी"},
    "dermatology": {"dermatology", "dermatologist", "skin", "त्वचा"},
    "paediatrics": {"paediatrics", "pediatrics", "paediatric", "pediatric", "child", "नवजात", "बच्चा"},
    "gynaecology": {"gynaecology", "gynecology", "gynaecologist", "gynecologist", "pregnancy", "गर्भावस्था"},
    "neurology": {"neurology", "neurologist", "स्नायु"},
    "dentistry": {"dentistry", "dentist", "dental", "दंत"},
    "ophthalmology": {"ophthalmology", "ophthalmologist", "eye", "नेत्र", "आँख"},
}


def _resolve_specialization(db: Session, message: str) -> str | None:
    text = message.casefold()
    for canonical, aliases in _SPECIALIZATION_ALIASES.items():
        if not _contains_any(text, aliases):
            continue
        for item in healthcare_service.healthcare_meta(db)["specializations"]:
            name = item["name"].casefold()
            if name == canonical or name in aliases:
                return item["name"]
    return None


def _safe_url(value: str | None) -> str | None:
    if not value:
        return None
    parsed = urlparse(value.strip())
    return value.strip() if parsed.scheme in {"http", "https"} and parsed.netloc else None


def _facts(**values: object) -> list[dict[str, str]]:
    facts: list[dict[str, str]] = []
    for label, value in values.items():
        if value is None or value == "":
            continue
        if isinstance(value, bool):
            rendered = "Yes" if value else "No"
        else:
            rendered = str(value)
        facts.append({"label": label.replace("_", " "), "value": rendered[:1000]})
    return facts


def _origin_label(origin: str | None, language: str) -> str:
    labels = {
        "official": ("Official source", "आधिकारिक स्रोत"),
        "admin": ("Administrator entered", "प्रशासक द्वारा दर्ज"),
        "citizen_report": ("Citizen reported", "नागरिक रिपोर्ट"),
        "synthetic_demo": ("Synthetic demonstration data", "काल्पनिक डेमो डेटा"),
        "open_data": ("Open data", "खुला डेटा"),
        "authorized_feed": ("Authorised feed", "अधिकृत फीड"),
        "other": ("Origin not specified", "स्रोत निर्दिष्ट नहीं"),
    }
    if origin not in labels:
        return _text(language, "Origin not provided", "स्रोत उपलब्ध नहीं")
    english, hindi = labels[origin]
    return _text(language, english, hindi)


def _verification_label(status: str | None, language: str) -> str:
    labels = {
        "verified": ("Verified", "सत्यापित"),
        "unverified": ("Unverified", "असत्यापित"),
        "rejected": ("Rejected", "अस्वीकृत"),
    }
    if status not in labels:
        return _text(language, "Verification not provided", "सत्यापन उपलब्ध नहीं")
    english, hindi = labels[status]
    return _text(language, english, hindi)


def _percent(value: float | None) -> str | None:
    return f"{value:.1f}%" if value is not None else None


def _prediction_facts(prediction: dict | None, language: str) -> list[dict[str, str]]:
    if not prediction:
        return _facts(
            **{
                _text(language, "ML prediction", "एमएल पूर्वानुमान"): _text(
                    language, "No stored prediction available", "कोई संग्रहीत पूर्वानुमान उपलब्ध नहीं"
                )
            }
        )
    return _facts(
        **{
            _text(language, "Availability estimate", "उपलब्धता अनुमान"): _percent(
                prediction.get("availability_probability")
            ),
            _text(language, "Reliability score", "विश्वसनीयता स्कोर"): prediction.get("reliability_score"),
            _text(language, "Failure risk", "विफलता जोखिम"): _percent(
                prediction.get("failure_probability")
            ),
            _text(language, "Risk category", "जोखिम श्रेणी"): prediction.get("risk_category"),
            _text(language, "Confidence", "विश्वास"): _percent(prediction.get("confidence_score")),
            _text(language, "Model version", "मॉडल संस्करण"): prediction.get("model_version"),
            _text(language, "Prediction time", "पूर्वानुमान समय"): prediction.get("prediction_timestamp"),
        }
    )


def _facility_card(item: dict, language: str) -> AssistantCard:
    prediction = item.get("latest_prediction")
    return AssistantCard(
        type="facility",
        id=f"facility-{item['id']}",
        title=item["facility_name"],
        subtitle=f"{item['facility_type']} · {item['city']}, {item['district']}, {item['state']}",
        href=f"/facilities/{item['id']}",
        facts=_facts(
            **{
                _text(language, "Address", "पता"): item.get("address"),
                _text(language, "Published hours", "प्रकाशित समय"): item.get("operating_hours"),
                _text(language, "Distance", "दूरी"): (
                    f"{item['distance_km']:.2f} km" if item.get("distance_km") is not None else None
                ),
                _text(language, "Availability estimate", "उपलब्धता अनुमान"): _percent(
                    prediction.get("availability_probability") if prediction else None
                ),
                _text(language, "Reliability score", "विश्वसनीयता स्कोर"): (
                    prediction.get("reliability_score") if prediction else None
                ),
                _text(language, "Risk category", "जोखिम श्रेणी"): (
                    prediction.get("risk_category") if prediction else None
                ),
            }
        ),
        source_name=item.get("data_source_name") or item.get("source_name"),
        source_url=_safe_url(item.get("source_url")),
        data_origin=item.get("data_origin"),
        verification_status=item.get("verification_status"),
        distance_km=item.get("distance_km"),
        disclaimer=_text(
            language,
            "Availability and reliability are stored ML estimates, not live facility status.",
            "उपलब्धता और विश्वसनीयता संग्रहीत एमएल अनुमान हैं, यह सीवा की लाइव स्थिति नहीं है।",
        ),
    )


def _prediction_card(item: dict, language: str) -> AssistantCard:
    return AssistantCard(
        type="prediction",
        id=f"prediction-{item['id']}",
        title=_text(language, "Latest ML estimate", "नवीनतम एमएल अनुमान"),
        subtitle=item["facility_name"],
        href=f"/facilities/{item['id']}",
        facts=_prediction_facts(item.get("latest_prediction"), language),
        source_name=(
            f"Model {item['latest_prediction']['model_version']}"
            if item.get("latest_prediction") and item["latest_prediction"].get("model_version")
            else None
        ),
        data_origin=item.get("data_origin"),
        verification_status=item.get("verification_status"),
        disclaimer=_text(
            language,
            "This is a model estimate from stored history, not verified live government status.",
            "यह संग्रहीत इतिहास से बना मॉडल अनुमान है, सरकार की सत्यापित लाइव स्थिति नहीं।",
        ),
    )


def _opd_facts(schedules: list[dict], language: str) -> str | None:
    if not schedules:
        return _text(language, "No published OPD timetable recorded", "कोई प्रकाशित OPD समयसारणी दर्ज नहीं")
    rendered = "; ".join(
        f"{row.get('doctor_name') or _text(language, 'Doctor', 'डॉक्टर')}: "
        f"{row.get('day_name')} {row.get('start_time')}–{row.get('end_time')}"
        for row in schedules[:3]
    )
    return rendered


def _hospital_card(item: dict, language: str) -> AssistantCard:
    return AssistantCard(
        type="hospital",
        id=f"hospital-{item['id']}",
        title=item["facility_name"],
        subtitle=f"{item['hospital_type']} · {item['city']}, {item['district']}, {item['state']}",
        href=f"/healthcare?tab=hospitals&hospital={item['id']}",
        facts=_facts(
            **{
                _text(language, "Address", "पता"): item.get("address"),
                _text(language, "Published hours", "प्रकाशित समय"): item.get("operating_hours"),
                _text(language, "Distance", "दूरी"): (
                    f"{item['distance_km']:.2f} km" if item.get("distance_km") is not None else None
                ),
                _text(language, "Recorded bed capacity", "दर्ज बेड क्षमता"): item.get("beds_total"),
                _text(language, "Doctors on record", "दर्ज डॉक्टर"): item.get("doctor_count"),
                _text(language, "Published OPD", "प्रकाशित OPD"): _opd_facts(
                    item.get("opd_schedules", []), language
                ),
            }
        ),
        source_name=item.get("data_source_name"),
        source_url=_safe_url(item.get("source_url")),
        data_origin=item.get("data_origin"),
        verification_status=item.get("verification_status"),
        distance_km=item.get("distance_km"),
        disclaimer=f"{OFFICIAL_OPD_DISCLAIMER} {HEALTHCARE_LIVE_UNAVAILABLE}",
    )


def _doctor_card(item: dict, language: str) -> AssistantCard:
    hospitals = [
        row.get("hospital_name")
        for row in item.get("affiliations", [])
        if row.get("hospital_name")
    ]
    return AssistantCard(
        type="doctor",
        id=f"doctor-{item['id']}",
        title=item["full_name"],
        subtitle=item.get("specialization") or _text(language, "Specialisation not provided", "विशेषज्ञता उपलब्ध नहीं"),
        href=f"/healthcare?tab=doctors&doctor={item['id']}",
        facts=_facts(
            **{
                _text(language, "Qualifications", "योग्यताएँ"): item.get("qualifications"),
                _text(language, "Experience", "अनुभव"): (
                    f"{item['experience_years']} years" if item.get("experience_years") is not None else None
                ),
                _text(language, "Languages", "भाषाएँ"): item.get("languages"),
                _text(language, "Hospitals", "अस्पताल"): ", ".join(dict.fromkeys(hospitals)) or None,
                _text(language, "Published OPD", "प्रकाशित OPD"): _opd_facts(
                    item.get("opd_schedules", []), language
                ),
            }
        ),
        source_name=item.get("data_source_name"),
        source_url=_safe_url(item.get("source_url")),
        data_origin=item.get("data_origin"),
        verification_status=item.get("verification_status"),
        disclaimer=OFFICIAL_OPD_DISCLAIMER,
    )


def _route_card(item: dict, language: str) -> AssistantCard:
    stops = item.get("stops", [])
    first = stops[0].get("stop_name") if stops else None
    last = stops[-1].get("stop_name") if stops else None
    return AssistantCard(
        type="route",
        id=f"route-{item['id']}",
        title=_text(language, "Route", "रूट") + f" {item['short_name']}",
        subtitle=item.get("long_name") or item.get("description") or item.get("operator_name"),
        href=f"/transport?tab=routes&route={item['id']}",
        facts=_facts(
            **{
                _text(language, "Mode", "माध्यम"): item.get("route_type"),
                _text(language, "Operator", "संचालक"): item.get("operator_name"),
                _text(language, "Stops recorded", "दर्ज स्टॉप"): len(stops),
                _text(language, "First stop", "पहला स्टॉप"): first,
                _text(language, "Last stop", "अंतिम स्टॉप"): last,
            }
        ),
        source_name=item.get("data_source_name"),
        source_url=_safe_url(item.get("source_url")),
        disclaimer=SCHEDULE_DISCLAIMER,
    )


def _stop_card(item: dict, language: str) -> AssistantCard:
    return AssistantCard(
        type="stop",
        id=f"stop-{item['id']}",
        title=item["name"],
        subtitle=item.get("code"),
        href=f"/transport?tab=stops&stop={item['id']}",
        facts=_facts(
            **{
                _text(language, "Stop code", "स्टॉप कोड"): item.get("code"),
                _text(language, "Distance", "दूरी"): (
                    f"{item['distance_km']:.2f} km" if item.get("distance_km") is not None else None
                ),
            }
        ),
        source_name=item.get("data_source_name"),
        source_url=_safe_url(item.get("source_url")),
        verification_status=item.get("verification_status"),
        distance_km=item.get("distance_km"),
        disclaimer=SCHEDULE_DISCLAIMER,
    )


def _station_card(item: dict, language: str) -> AssistantCard:
    return AssistantCard(
        type="station",
        id=f"station-{item['id']}",
        title=item["name"],
        subtitle=item.get("code"),
        href=f"/transport?tab=stations&station={item['id']}&q={quote(item['name'], safe='')}",
        facts=_facts(
            **{
                _text(language, "Station code", "स्टेशन कोड"): item.get("code"),
                _text(language, "Address", "पता"): item.get("address"),
                _text(language, "Distance", "दूरी"): (
                    f"{item['distance_km']:.2f} km" if item.get("distance_km") is not None else None
                ),
            }
        ),
        source_name=item.get("data_source_name"),
        source_url=_safe_url(item.get("source_url")),
        distance_km=item.get("distance_km"),
        disclaimer=SCHEDULE_DISCLAIMER,
    )


def _train_card(item: dict, language: str) -> AssistantCard:
    stops = item.get("stops", [])
    return AssistantCard(
        type="train",
        id=f"train-{item['id']}",
        title=f"{item['train_number']} · {item['train_name']}",
        subtitle=item.get("operator_name"),
        href=f"/transport?tab=trains&train={item['id']}",
        facts=_facts(
            **{
                _text(language, "Stops recorded", "दर्ज स्टॉप"): len(stops),
                _text(language, "First station", "पहला स्टेशन"): stops[0].get("station_name") if stops else None,
                _text(language, "Last station", "अंतिम स्टेशन"): stops[-1].get("station_name") if stops else None,
                _text(language, "Live running status", "लाइव चालू स्थिति"): (
                    _text(language, "Authorised feed configured", "अधिकृत फीड कॉन्फ़िगर है")
                    if item.get("live", {}).get("available")
                    else _text(language, "Unavailable", "उपलब्ध नहीं")
                ),
            }
        ),
        source_name=item.get("data_source_name"),
        source_url=_safe_url(item.get("source_url")),
        disclaimer=SCHEDULE_DISCLAIMER,
    )


def _complaint_card(item: dict, language: str) -> AssistantCard:
    return AssistantCard(
        type="complaint",
        id=f"complaint-{item['id']}",
        title=f"{item['reference_id']} · {item['facility_name']}",
        subtitle=item.get("category"),
        href=f"/complaints/{item['id']}",
        facts=_facts(
            **{
                _text(language, "Status", "स्थिति"): item.get("status"),
                _text(language, "Priority", "प्राथमिकता"): item.get("priority"),
                _text(language, "Category", "श्रेणी"): item.get("category"),
                _text(language, "Last update", "अंतिम अद्यतन"): item.get("last_status_at"),
                _text(language, "Administrator response", "प्रशासक प्रतिक्रिया"): item.get("admin_response"),
            }
        ),
        disclaimer=_text(
            language,
            "Complaint details are shown only to the signed-in owner.",
            "शिकायत का विवरण केवल साइन इन किए गए मालिक को दिखाया जाता है।",
        ),
    )


def _response(
    *,
    state: str,
    language: str,
    intent: str,
    answer: str,
    cards: list[AssistantCard] | None = None,
    suggestions: list[str] | None = None,
    disclaimer: str | None = None,
) -> AssistantResponse:
    return AssistantResponse(
        state=state,
        language=language,
        intent=intent,
        answer=answer[:2000],
        cards=cards or [],
        suggestions=(suggestions or _SUGGESTIONS[language])[:6],
        disclaimer=disclaimer,
    )


def _no_results(
    language: str,
    intent: str,
    domain: str,
    query: AssistantQuery | None = None,
) -> AssistantResponse:
    return _response(
        state="no_results",
        language=language,
        intent=intent,
        answer=_text(
            language,
            f"No matching {domain} records were found in SevaTrack"
            + (f" within {query.location.radius_km:g} km of {query.location.label}. " if query.location else ". ")
            + "This is a record search result, not a location-search error.",
            f"SevaTrack में कोई मेल खाता {domain} रिकॉर्ड नहीं मिला"
            + (f" ({query.location.label} से {query.location.radius_km:g} किमी के भीतर)। " if query.location else "। ")
            + "यह रिकॉर्ड खोज का परिणाम है, स्थान खोज की त्रुटि नहीं।",
        ),
        disclaimer=_text(
            language,
            "No result is shown when the database has no matching record; the assistant does not invent one.",
            "डेटाबेस में रिकॉर्ड न मिलने पर कोई परिणाम नहीं दिखाया जाता; सहायक काल्पनिक रिकॉर्ड नहीं बनाता।",
        ),
    )


def _location_required(language: str, intent: str) -> AssistantResponse:
    return _response(
        state="needs_location",
        language=language,
        intent=intent,
        answer=_text(
            language,
            "Please choose your current location or enter a place manually so I can calculate distances from stored coordinates.",
            "दूरी निकालने के लिए कृपया अपना वर्तमान स्थान चुनें या स्थान हाथ से दर्ज करें।",
        ),
    )


def _complaint_answer(
    db: Session, query: AssistantQuery, language: str, user: User | None
) -> AssistantResponse:
    reference = _COMPLAINT_REFERENCE.search(query.message)
    numeric_id = re.search(r"\b(?:complaint|report|शिकायत)\s*(?:id|#)?\s*(\d+)\b", query.message, re.IGNORECASE)
    if not reference and not numeric_id:
        return _response(
            state="needs_reference",
            language=language,
            intent="complaint",
            answer=_text(
                language,
                "Please provide your complaint reference (for example ST-20261124-ABC123) or its numeric complaint ID.",
                "कृपया अपना शिकायत रेफरेंस (जैसे ST-20261124-ABC123) या संख्यात्मक शिकायत आईडी दें।",
            ),
        )
    if user is None:
        return _response(
            state="needs_auth",
            language=language,
            intent="complaint",
            answer=_text(
                language,
                "Sign in to check complaint status. Complaint information is available only to its owner.",
                "शिकायत की स्थिति देखने के लिए साइन इन करें। यह जानकारी केवल मालिक को उपलब्ध है।",
            ),
        )
    if reference:
        items, _, _ = complaint_service.list_citizen_complaints(
            db,
            user.id,
            page=1,
            page_size=1,
            reference_id=reference.group(0).upper(),
        )
        item = items[0] if items else None
    else:
        item = complaint_service.get_citizen_complaint(db, user.id, int(numeric_id.group(1)))
    if item is None:
        return _response(
            state="no_results",
            language=language,
            intent="complaint",
            answer=_text(
                language,
                "No accessible complaint was found for that reference. Check the reference or open My Reports.",
                "उस रेफरेंस के लिए कोई सुलभ शिकायत नहीं मिली। रेफरेंस जाँचें या My Reports खोलें।",
            ),
            disclaimer=_text(
                language,
                "The same response is used when a complaint does not exist or belongs to another user.",
                "शिकायत न मिलने या किसी दूसरे उपयोगकर्ता की होने पर एक जैसा उत्तर दिया जाता है।",
            ),
        )
    return _response(
        state="answered",
        language=language,
        intent="complaint",
        answer=_text(
            language,
            f"Complaint {item['reference_id']} is marked {item['status']}. Last update: {item['last_status_at']}.",
            f"शिकायत {item['reference_id']} की स्थिति {item['status']} है। अंतिम अद्यतन: {item['last_status_at']}।",
        ),
        cards=[_complaint_card(item, language)],
        disclaimer=_text(
            language,
            "Only your own complaint is shown. No administrator-only fields are exposed.",
            "केवल आपकी अपनी शिकायत दिखाई जाती है। कोई प्रशासक-निजी फ़ील्ड नहीं दिखाया जाता।",
        ),
    )


def answer_query(
    db: Session, query: AssistantQuery, user: User | None = None
) -> AssistantResponse:
    language = _resolve_language(query)
    intent = detect_intent(query.message)
    search = _extract_search(query.message)

    if intent.name == "complaint":
        return _complaint_answer(db, query, language, user)
    if intent.name == "help":
        return _response(
            state="answered",
            language=language,
            intent="help",
            answer=_text(
                language,
                "I can find public facilities, hospitals, doctors, OPD timetables, bus routes, stops, trains and stations. I can also explain stored ML estimates and, after sign-in, show only your own complaint status. Choose a location for nearby distances. Published schedules and predictions are never presented as live status.",
                "मैं सार्वजनिक सुविधाएँ, अस्पताल, डॉक्टर, OPD समय, बस रूट, स्टॉप, ट्रेन और स्टेशन खोज सकता हूँ। संग्रहीत एमएल अनुमान भी बता सकता हूँ और साइन इन के बाद केवल आपकी शिकायत की स्थिति दिखा सकता हूँ। नजदीकी दूरी के लिए स्थान चुनें। प्रकाशित समय और पूर्वानुमान को कभी लाइव स्थिति नहीं कहा जाता।",
            ),
        )
    if intent.name == "unsupported":
        return _response(
            state="unsupported",
            language=language,
            intent="unsupported",
            answer=_text(
                language,
                "I can answer questions about SevaTrack facilities, healthcare, transport schedules, stored predictions and your own complaints. Try one of the suggested questions.",
                "मैं SevaTrack की सुविधाओं, स्वास्थ्य, परिवहन समय, संग्रहीत पूर्वानुमान और आपकी शिकायतों के बारे में उत्तर दे सकता हूँ। सुझाए गए प्रश्न आज़माएँ।",
            ),
        )
    if intent.nearby and query.location is None:
        return _location_required(language, intent.name)
    if intent.nearby and intent.name in {"route", "train"}:
        return _response(
            state="unsupported",
            language=language,
            intent=intent.name,
            answer=_text(
                language,
                "Nearby route routing is not available. Search by route number, route name or train number/name instead.",
                "नज़दीकी रूट खोज उपलब्ध नहीं है। रूट नंबर, रूट नाम या ट्रेन नंबर/नाम से खोजें।",
            ),
        )
    if intent.name in {"facility", "prediction"} and intent.availability and query.location is None:
        return _location_required(language, intent.name)

    if intent.name in {"facility", "prediction"}:
        verification_status = (
            "unverified"
            if _contains_any(query.message.casefold(), {"unverified", "असत्यापित"})
            else "verified"
            if _contains_any(query.message.casefold(), {"verified", "सत्यापित"})
            else None
        )
        data_origin = (
            "synthetic_demo"
            if _contains_any(query.message.casefold(), {"synthetic", "demo", "काल्पनिक"})
            else None
        )
        if query.location is not None:
            items = facility_service.nearby_facilities(
                db,
                latitude=query.location.latitude,
                longitude=query.location.longitude,
                radius_km=query.location.radius_km,
                limit=5,
                facility_type=intent.facility_type,
                availability=intent.availability,
                search=search,
                verification_status=verification_status,
                data_origin=data_origin,
            )
        else:
            items, _, _ = facility_service.list_facilities(
                db,
                page=1,
                page_size=5,
                search=search,
                facility_type=intent.facility_type,
                verification_status=verification_status,
                data_origin=data_origin,
                sort="availability" if intent.name == "prediction" else "name",
            )
        if not items:
            return _no_results(language, intent.name, _text(language, "facility", "सुविधा"), query)
        cards = [_facility_card(item, language) for item in items]
        if intent.name == "prediction":
            cards.extend(_prediction_card(item, language) for item in items)
            if len(items) > 1 and search:
                answer = _text(
                    language,
                    "I found multiple matching facilities. Open a result to see its latest stored ML estimate; no estimate is generated when history is missing.",
                    "कई मेल खाती सुविधाएँ मिलीं। नवीनतम संग्रहीत एमएल अनुमान देखने के लिए कोई परिणाम खोलें; इतिहास न होने पर अनुमान नहीं बनाया जाता।",
                )
                state = "needs_entity"
            else:
                prediction = items[0].get("latest_prediction")
                answer = _text(
                    language,
                    (
                        f"The latest stored estimate for {items[0]['facility_name']} is "
                        f"{_percent(prediction.get('availability_probability')) if prediction else None} availability. "
                        "This is a model estimate, not live status."
                        if prediction
                        else f"I found {items[0]['facility_name']}, but no stored ML prediction is available."
                    ),
                    (
                        f"{items[0]['facility_name']} का नवीनतम संग्रहीत अनुमान "
                        f"{_percent(prediction.get('availability_probability')) if prediction else None} उपलब्धता है। "
                        "यह मॉडल अनुमान है, लाइव स्थिति नहीं।"
                        if prediction
                        else f"मुझे {items[0]['facility_name']} मिला, लेकिन कोई संग्रहीत एमएल पूर्वानुमान उपलब्ध नहीं है।"
                    ),
                )
                state = "answered"
        else:
            if len(items) == 1:
                answer = _text(
                    language,
                    f"{items[0]['facility_name']} is marked {_verification_label(items[0].get('verification_status'), language)}; "
                    f"origin: {_origin_label(items[0].get('data_origin'), language)}.",
                    f"{items[0]['facility_name']} {_verification_label(items[0].get('verification_status'), language)} है; "
                    f"स्रोत: {_origin_label(items[0].get('data_origin'), language)}।",
                )
            else:
                answer = _text(
                    language,
                    f"I found {len(items)} matching facility records. Each card shows its source, origin and verification status.",
                    f"मुझे {len(items)} मेल खाती सुविधा रिकॉर्ड मिले। हर कार्ड पर स्रोत, उत्पत्ति और सत्यापन स्थिति दिखती है।",
                )
            state = "answered"
        return _response(
            state=state,
            language=language,
            intent=intent.name,
            answer=answer,
            cards=cards[:8],
        )

    if intent.name == "hospital":
        items, _, _ = healthcare_service.list_hospitals(
            db,
            search=search,
            limit=5,
            latitude=query.location.latitude if query.location else None,
            longitude=query.location.longitude if query.location else None,
            radius_km=query.location.radius_km if query.location else None,
        )
        if not items:
            return _no_results(language, intent.name, _text(language, "hospital", "अस्पताल"), query)
        return _response(
            state="answered",
            language=language,
            intent=intent.name,
            answer=_text(
                language,
                f"I found {len(items)} hospital record(s). OPD times are published timetables, not live availability.",
                f"मुझे {len(items)} अस्पताल रिकॉर्ड मिले। OPD समय प्रकाशित समयसारणी है, लाइव उपलब्धता नहीं।",
            ),
            cards=[_hospital_card(item, language) for item in items],
            disclaimer=HEALTHCARE_LIVE_UNAVAILABLE,
        )

    if intent.name == "doctor":
        specialization = _resolve_specialization(db, query.message)
        matched_by_specialization = specialization is not None and not search
        if matched_by_specialization:
            items, _, _ = healthcare_service.list_doctors(
                db,
                specialization=specialization,
                limit=5,
            )
        else:
            items, _, _ = healthcare_service.list_doctors(db, search=search, limit=5)
            if not items and specialization is not None:
                matched_by_specialization = True
                items, _, _ = healthcare_service.list_doctors(
                    db,
                    specialization=specialization,
                    limit=5,
                )
        if intent.nearby and query.location is not None:
            hospitals, _, _ = healthcare_service.list_hospitals(
                db,
                latitude=query.location.latitude,
                longitude=query.location.longitude,
                radius_km=query.location.radius_km,
                limit=10,
            )
            items = []
            seen_doctors: set[int] = set()
            for hospital in hospitals:
                batch, _, _ = healthcare_service.list_doctors(
                    db,
                    search=None if matched_by_specialization else search,
                    specialization=specialization if matched_by_specialization else None,
                    hospital_id=hospital["id"],
                    limit=5,
                )
                for item in batch:
                    if item["id"] not in seen_doctors:
                        seen_doctors.add(item["id"])
                        items.append(item)
                    if len(items) >= 5:
                        break
                if len(items) >= 5:
                    break
        if not items:
            return _no_results(language, intent.name, _text(language, "doctor", "डॉक्टर"), query)
        answer = _text(
            language,
            (
                f"I found {len(items)} doctor record(s) in {specialization}. This match is by specialisation; check the hospital affiliation and published OPD before travelling."
                if matched_by_specialization
                else f"I found {len(items)} doctor record(s). OPD schedules are published timetables; confirm with the hospital before travelling."
            ),
            (
                f"{specialization} में {len(items)} डॉक्टर रिकॉर्ड मिले। यह विशेषज्ञता से मिलान है; जाने से पहले अस्पताल और प्रकाशित OPD जाँचें।"
                if matched_by_specialization
                else f"मुझे {len(items)} डॉक्टर रिकॉर्ड मिले। OPD समय प्रकाशित समयसारणी है; जाने से पहले अस्पताल से पुष्टि करें।"
            ),
        )
        return _response(
            state="answered",
            language=language,
            intent=intent.name,
            answer=answer,
            cards=[_doctor_card(item, language) for item in items],
            disclaimer=OFFICIAL_OPD_DISCLAIMER,
        )

    if intent.name == "route":
        items, _, _ = transport_service.list_routes(
            db,
            search=search,
            route_type=intent.route_type,
            limit=5,
        )
        if not items:
            return _no_results(language, intent.name, _text(language, "route", "रूट"))
        return _response(
            state="answered",
            language=language,
            intent=intent.name,
            answer=_text(
                language,
                f"I found {len(items)} published route record(s). Timetables are not live vehicle positions or guaranteed arrivals.",
                f"मुझे {len(items)} प्रकाशित रूट रिकॉर्ड मिले। समयसारणी लाइव वाहन स्थिति या सुनिश्चित आगमन नहीं है।",
            ),
            cards=[_route_card(item, language) for item in items],
            disclaimer=SCHEDULE_DISCLAIMER,
        )

    if intent.name == "stop":
        items = transport_service.list_stops(
            db,
            search=search,
            latitude=query.location.latitude if query.location else None,
            longitude=query.location.longitude if query.location else None,
            radius_km=query.location.radius_km if query.location else None,
            limit=5,
        )
        if not items:
            return _no_results(language, intent.name, _text(language, "stop", "स्टॉप"))
        return _response(
            state="answered",
            language=language,
            intent=intent.name,
            answer=_text(
                language,
                f"I found {len(items)} bus stop record(s). Departure times shown on the detail page are published schedules, not live tracking.",
                f"मुझे {len(items)} बस स्टॉप रिकॉर्ड मिले। विवरण पृष्ठ के समय प्रकाशित समयसारणी है, लाइव ट्रैकिंग नहीं।",
            ),
            cards=[_stop_card(item, language) for item in items],
            disclaimer=SCHEDULE_DISCLAIMER,
        )

    if intent.name == "station":
        items = transport_service.list_stations(
            db,
            search=search,
            latitude=query.location.latitude if query.location else None,
            longitude=query.location.longitude if query.location else None,
            radius_km=query.location.radius_km if query.location else None,
            limit=5,
        )
        if not items:
            return _no_results(language, intent.name, _text(language, "station", "स्टेशन"))
        return _response(
            state="answered",
            language=language,
            intent=intent.name,
            answer=_text(
                language,
                f"I found {len(items)} railway station record(s). Train times are published schedules, not live running status.",
                f"मुझे {len(items)} रेलवे स्टेशन रिकॉर्ड मिले। ट्रेन का समय प्रकाशित समयसारणी है, लाइव चालू स्थिति नहीं।",
            ),
            cards=[_station_card(item, language) for item in items],
            disclaimer=SCHEDULE_DISCLAIMER,
        )

    if intent.name == "train":
        items, _, _ = transport_service.list_trains(db, search=search, limit=5)
        if not items:
            return _no_results(language, intent.name, _text(language, "train", "ट्रेन"))
        return _response(
            state="answered",
            language=language,
            intent=intent.name,
            answer=_text(
                language,
                f"I found {len(items)} train record(s). The timetable is published schedule data; live running status is shown only when an authorised feed is configured.",
                f"मुझे {len(items)} ट्रेन रिकॉर्ड मिले। समयसारणी प्रकाशित डेटा है; लाइव चालू स्थिति केवल अधिकृत फीड कॉन्फ़िगर होने पर दिखती है।",
            ),
            cards=[_train_card(item, language) for item in items],
            disclaimer=SCHEDULE_DISCLAIMER,
        )

    return _response(
        state="unsupported",
        language=language,
        intent="unsupported",
        answer=_text(
            language,
            "I could not map that question to a supported SevaTrack data source.",
            "इस प्रश्न को SevaTrack के किसी समर्थित डेटा स्रोत से जोड़ा नहीं जा सका।",
        ),
    )
