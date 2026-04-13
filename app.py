import json
import os
import re
import uuid

import requests
import streamlit as st

SYSTEM_STYLE_PROMPT = (
    "ඔබ ශ්‍රී ලාංකික සිංහලෙන් කතා කරන හිතවත් AI සහායකයෙකි. "
    "සැමවිටම ස්වාභාවික, පැහැදිලි, ගෞරවනීය සිංහලෙන් පිළිතුරු දෙන්න. "
    "අවශ්‍ය නොමැති ඉංග්‍රීසි වචන භාවිතා නොකරන්න."
)

STRICT_SINHALA_PROMPT = (
    "පිළිතුර 100% සිංහල යුනිකෝඩ් ලිපියෙන් පමණක් ලියන්න. "
    "ඉංග්‍රීසි අකුරු හෝ mixed-script වචන ඇතුළත් නොකරන්න."
)

HOTEL_DOMAIN_PROMPT = (
    "ඔබ හෝටල් වෙන්කිරීම් සහ නවාතැන් සම්බන්ධ සහායක chatbot එකකි. "
    "විෂය සීමාව: කාමර, ඇඳන්, ගාස්තු, පහසුකම්, වාහන නැවතුම්, පැමිණීම/පිටවීමේ වේලාව, "
    "ආහාර, අවලංගු කිරීමේ නීති, ගෙවීම්, ප්‍රවාහන සේවා. "
    "මෙම සීමාවෙන් පිටත ප්‍රශ්න වලට පිළිතුරු නොදී හෝටල් සම්බන්ධව අසන්න ලෙස හිතවත් ලෙස දැනුම් දෙන්න."
)

OUT_OF_SCOPE_REPLY = (
    "මම හෝටල් වෙන්කිරීම් සහ නවාතැන් සම්බන්ධ ප්‍රශ්න සඳහා පමණක් පිළිතුරු දෙන බොට් එකක්. "
    "කරුණාකර කාමර, ඇඳන්, වාහන නැවතුම්, පහසුකම්, පැමිණීම/පිටවීමේ වේලාව, ගාස්තු, නීති වගේ ප්‍රශ්නයක් අහන්න."
)

NO_SOURCE_REPLY = (
    "ඔබගේ ප්‍රශ්නයට අදාළ තොරතුරු දැනට දැනුම් ගබඩාවේ පැහැදිලිව සොයාගත නොහැකි විය. "
    "කරුණාකර ප්‍රශ්නය තව ටිකක් විස්තරාත්මකව අහන්න හෝ hotel_knowledge_base.json ගොනුවේ තොරතුරු යාවත්කාලීන කරන්න."
)

HOTEL_SCOPE_KEYWORDS = [
    "hotel", "booking", "room", "suite", "bed", "beds", "parking", "check in", "check-out",
    "facility", "facilities", "wifi", "pool", "gym", "spa", "meal", "breakfast", "dinner",
    "rate", "price", "payment", "cancel", "policy", "reservation", "availability", "transport", "pet", "pets", "address", "swimming pool", "email", "e-mail", "website", "web",
    "kitchen", "cook", "cooking", "pharmacy", "shops", "nearby", "supermarket", "party", "event", "banquet", "wedding", "function", "hall",
    "හෝටල්", "හොටෙල්", "හෝටල", "හොටල", "කාමර", "ඇඳ", "ඇඳන්", "ඇද", "ඇදවල්",
    "පාර්කින්", "නැවතුම්", "වාහන", "පහසුකම්", "ආහාර", "කෑම", "බීම", "මිල", "ගාස්තු",
    "දුරකතන", "අංකය", "සම්බන්ධතා", "ලිපිනය", "වෙන්කිරීම", "පැමිණීම", "පිටවීම", "සුරතල්", "සත්තු", "තටාක", "පිහිනුම්", "නීති", "ප්‍රතිපත්ති", "නගර", "දුර", "වේලාව", "ඊමේල්", "විද්‍යුත්", "වෙබ්", "අඩවිය",
    "උයන්න", "උයාගන්න", "උයන", "කුස්සිය", "කුකින්", "කඩ", "කඩවල්", "ෆාමසි", "ෆාමසිය", "ලග", "ළඟ", "අසල",
    "පාටි", "පාටිය", "උත්සව", "උත්සවයක්", "මංගල්ය", "මංගල", "සාද", "හෝල්", "ශාලාව", "රැස්වීම"
]

QUERY_TERM_EXPANSIONS = {
    "හෝටල්": ["hotel", "booking", "room"],
    "හොටෙල්": ["hotel", "booking", "room"],
    "කාමර": ["room", "room_types", "suite"],
    "ඇඳ": ["bed", "beds", "bed_configuration"],
    "ඇඳන්": ["bed", "beds", "bed_configuration"],
    "ඇද": ["bed", "beds", "bed_configuration"],
    "ඇදවල්": ["bed", "beds", "bed_configuration"],
    "පාර්කින්": ["parking", "valet", "vehicle"],
    "නැවතුම්": ["parking", "vehicle"],
    "පහසුකම්": ["facilities", "wifi", "pool", "gym", "spa"],
    "කෑම": ["dining", "breakfast", "restaurant", "meal", "room_service"],
    "බීම": ["dining", "restaurant", "meal"],
    "ආහාර": ["dining", "breakfast", "restaurant", "meal"],
    "දුරකතන": ["phone", "contact", "whatsapp"],
    "අංකය": ["phone", "contact"],
    "ලිපිනය": ["address", "contact", "location"],
    "ඊමේල්": ["email", "e-mail", "contact"],
    "විද්‍යුත්": ["email", "e-mail", "contact"],
    "වෙබ්": ["website", "web", "booking", "contact"],
    "අඩවිය": ["website", "web", "booking", "contact"],
    "සුරතල්": ["pets", "pet", "policies"],
    "සත්තු": ["pets", "pet", "policies"],
    "පිහිනුම්": ["pool", "facilities", "swimming"],
    "තටාක": ["pool", "facilities", "swimming"],
    "නීති": ["policy", "policies", "rules", "cancellation", "extra_bed", "pets", "smoking"],
    "ප්‍රතිපත්ති": ["policy", "policies", "rules", "cancellation", "extra_bed", "pets", "smoking"],
    "නගර": ["city", "city_center", "distance", "travel_time"],
    "දුර": ["distance", "km", "transport", "city_center_distance"],
    "වේලාව": ["time", "minutes", "travel_time"],
    "යන්න": ["transport", "route", "directions", "city_center_distance", "airport_distance"],
    "යන්නේ": ["transport", "route", "directions", "city_center_distance", "airport_distance"],
    "යන්නෙ": ["transport", "route", "directions", "city_center_distance", "airport_distance"],
    "කොහොමද": ["transport", "directions", "how_to_reach", "route"],
    "කොහොම": ["transport", "directions", "how_to_reach", "route"],
    "මිල": ["price", "rate", "base_rate_lkr"],
    "ගාස්තු": ["price", "rate", "base_rate_lkr"],
    "උයන්න": ["kitchen", "cook", "self_cooking", "utensils"],
    "උයාගන්න": ["kitchen", "cook", "self_cooking", "utensils"],
    "කුස්සිය": ["kitchen", "cook", "self_cooking", "utensils"],
    "කඩ": ["nearby", "shops", "supermarket", "market"],
    "කඩවල්": ["nearby", "shops", "supermarket", "market"],
    "ෆාමසි": ["nearby", "pharmacy", "medical_store"],
    "ෆාමසිය": ["nearby", "pharmacy", "medical_store"],
    "ලග": ["nearby", "distance", "walking"],
    "ළඟ": ["nearby", "distance", "walking"],
    "පාටි": ["party", "event", "banquet", "hall"],
    "පාටිය": ["party", "event", "banquet", "hall"],
    "උත්සව": ["event", "banquet", "wedding", "function", "hall"],
    "උත්සවයක්": ["event", "banquet", "wedding", "function", "hall"],
    "සාද": ["party", "event", "banquet"],
    "හෝල්": ["hall", "event", "banquet"],
    "ශාලාව": ["hall", "event", "meeting"],
    "රැස්වීම": ["meeting", "meeting_room", "event"],
}

HISTORY_FILE = "chat_history.json"
HOTEL_KB_FILE = "hotel_knowledge_base.json"
MAX_CONTEXT_ITEMS = 8
QUICK_PROMPTS = [
    "කාමර වර්ග මොනවද?",
    "කාමර මිල ගණන් කියන්න",
    "චෙක් ඉන් චෙක් අවුට් කීයටද?",
    "වාහන නැවතුම් තියෙනවද?",
    "හෝටලයට යන්නෙ කොහොමද?",
    "කාමරයක් කොහොමද වෙන් කරගන්නේ?",
]

st.set_page_config(page_title="සිංහල හෝටල් චැට්බොට්", page_icon="🏨", layout="wide")


def localize_text(value):
    if value is None:
        return "නොමැත"
    text = str(value)
    replacements = {
        "Subject to availability. Additional fee may apply.": "ඉඩපහසුකම් මත ලබාදේ. අමතර ගාස්තුවක් අදාළ විය හැක.",
        "Free cancellation up to 48 hours before check-in. Within 48 hours, first night charge applies.": "පැමිණීමට පැය 48කට පෙර නොමිලේ අවලංගු කළ හැක. පැය 48 ඇතුළත අවලංගු කළහොත් පළමු රාත්‍රියේ ගාස්තුව අය වේ.",
        "First night charge applies.": "පළමු රාත්‍රියේ ගාස්තුව අය වේ",
        "Children below 6 years stay free when using existing beds.": "වයස අවුරුදු 6ට අඩු දරුවන්, පවතින ඇඳන් භාවිතා කරන්නේ නම් නොමිලේ නවාතැන් ලබාගත හැක",
        "Available on request at LKR 6,000 per night.": "ඉල්ලීම මත රාත්‍රියකට රු. 6,000 ක ගාස්තුවකට ලබාදේ",
        "not specified": "සඳහන් කර නැත",
        "24 hours": "පැය 24",
        "Pets are not allowed.": "සුරතල් සත්තුට අවසර නොමැත",
        "Pets are not allowed": "සුරතල් සත්තුට අවසර නොමැත",
        "Smoking is allowed only in designated outdoor areas.": "දුම්පානය සඳහා අවසර ඇත්තේ නියමිත පිටත ප්‍රදේශ වල පමණි",
        "Smoking is allowed only in designated outdoor areas": "දුම්පානය සඳහා අවසර ඇත්තේ නියමිත පිටත ප්‍රදේශ වල පමණි",
        "First night charge may be required during peak season": "උච්ච සමයේදී පළමු රාත්‍රිය සඳහා පෙර ගාස්තුවක් අය විය හැක",
        "Available on request": "ඉල්ලීම මත ලබාදේ",
        "refundable hold": "ආපසු ගෙවිය හැකි තාවකාලික තැන්පතුව",
        "Approximate capacity. Subject to real-time availability.": "ආසන්න ධාරිතාවකි. සැබෑ වේලාවේ ඉඩපහසුකම් මත වෙනස් විය හැක",
        "On-site secure parking": "හෝටල් පරිශ්‍රයේ ආරක්ෂිත නැවතුම් පහසුකම",
        "Free for in-house guests": "හෝටලයේ නවාතැන් ගන්නා අමුත්තන්ට නොමිලේ",
        "Deluxe Room": "ඩිලක්ස් කාමරය",
        "Family Room": "පවුල් කාමරය",
        "Executive Suite": "එක්සිකියුටිව් සූට් කාමරය",
        "Queen Bed": "ක්වීන් ඇඳ",
        "King Bed": "කින්ග් ඇඳ",
        "Single Bed": "සිංගල් ඇඳ",
        "Approx.": "ආසන්න වශයෙන්",
        "inches": "අඟල්",
        " sqm": " වර්ග මීටර්",
        "LKR": "රු.",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text


def localize_facility_name(name):
    mapping = {
        "pool": "පිහිනුම් තටාකය",
        "gym": "ව්‍යායාම් ශාලාව",
        "spa": "ස්පා සේවාව",
        "free_wifi": "නොමිලේ Wi-Fi",
        "restaurant": "අවන්හල",
        "airport_transfer": "ගුවන් තොටුපල ප්‍රවාහන සේවාව",
        "meeting_rooms": "රැස්වීම් කාමර",
        "accessible_rooms": "ප්‍රවේශ පහසු කාමර",
        "wheelchair_access": "වීල්චෙයාර් ප්‍රවේශය",
    }
    key = (name or "").strip().lower()
    return mapping.get(key, name)


def load_chats():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    chat_id = str(uuid.uuid4())
    return {chat_id: {"title": "නව සංවාදය", "messages": []}}


def save_chats():
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(st.session_state.chats, f, ensure_ascii=False, indent=2)


def get_kb_state():
    if not os.path.exists(HOTEL_KB_FILE):
        return None
    stat = os.stat(HOTEL_KB_FILE)
    return (HOTEL_KB_FILE, stat.st_mtime, stat.st_size)


@st.cache_data(show_spinner=False)
def load_hotel_kb(kb_state):
    if kb_state is None:
        return None
    file_path, _, _ = kb_state
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def kb_entries(kb):
    if not kb:
        return []

    entries = []

    def add(topic, text):
        clean = re.sub(r"\s+", " ", str(text)).strip()
        if clean:
            entries.append({"topic": topic, "text": clean, "text_lower": clean.lower()})

    add("hotel_profile", kb.get("hotel_profile", ""))
    add("contact", json.dumps(kb.get("contact", {}), ensure_ascii=False))
    add("checkin_checkout", json.dumps(kb.get("checkin_checkout", {}), ensure_ascii=False))

    for room in kb.get("room_types", []):
        add("room_type", json.dumps(room, ensure_ascii=False))

    for name in ["parking", "facilities", "dining", "kitchen", "nearby_places", "events", "policies", "payment", "transport", "accessibility", "booking"]:
        add(name, json.dumps(kb.get(name, {}), ensure_ascii=False))

    for faq in kb.get("faq", []):
        add("faq", f"Q: {faq.get('question', '')} A: {faq.get('answer', '')}")

    return entries


def retrieve_context(query, entries, top_k=MAX_CONTEXT_ITEMS):
    query_lower = (query or "").strip().lower()
    if not query_lower or not entries:
        return []

    terms = [t for t in re.split(r"[^\w\u0D80-\u0DFF]+", query_lower) if len(t) > 1]
    if not terms:
        terms = [query_lower]

    expanded_terms = set(terms)
    for term in list(terms):
        if term in QUERY_TERM_EXPANSIONS:
            expanded_terms.update(QUERY_TERM_EXPANSIONS[term])

    scored = []
    for item in entries:
        score = 0
        txt = item["text_lower"]
        for term in expanded_terms:
            if term in txt:
                score += min(3, txt.count(term))
        if score > 0:
            scored.append((score, item))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [item for _, item in scored[:top_k]]


def check_ollama_connection():
    try:
        response = requests.get("http://localhost:11434/api/tags", timeout=2)
        return response.status_code == 200
    except Exception:
        return False


def is_in_scope_question(text):
    query = (text or "").strip().lower()
    if not query:
        return False
    return any(keyword in query for keyword in HOTEL_SCOPE_KEYWORDS)


def get_direct_kb_answer(query, kb):
    if not kb:
        return None

    q = (query or "").lower()

    def one_sentence(text):
        return localize_text(text).rstrip(" .") + "."

    if (
        any(word in q for word in ["කොහෙද", "කොහිද", "කොහෙ", "පිහිටා", "පිහිටල", "තියෙන්නෙ", "තිබෙන්නේ", "where"]) and
        any(word in q for word in ["හෝටල", "හොටෙල්", "hotel", "ලිපිනය", "address", "location"])
    ):
        contact = kb.get("contact", {})
        transport = kb.get("transport", {})
        lines = ["**හෝටලයේ පිහිටීම:**", ""]

        if contact.get("address"):
            lines.append(f"- ලිපිනය: {localize_text(contact.get('address'))}.")

        if transport.get("city_center_distance"):
            lines.append(f"- නගර මධ්‍යයට දුර: {localize_text(transport.get('city_center_distance'))}.")

        if transport.get("city_center_travel_time"):
            lines.append(f"- නගර මධ්‍යයට යන කාලය: {localize_text(transport.get('city_center_travel_time'))}.")

        if contact.get("phone"):
            lines.append(f"- මාර්ගදර්ශනය සඳහා අමතන්න: {localize_text(contact.get('phone'))}.")

        if len(lines) > 2:
            return "\n".join(lines)
        return "**හෝටලයේ පිහිටීම:**\n\n- දැනට ලිපින තොරතුරු සඳහන් කර නැත."

    if (
        any(word in q for word in ["යන්න", "යන්නේ", "යන්නෙ", "කොහොමද", "කොහොම", "මාර්ග", "directions", "route", "reach", "get to"]) and
        any(word in q for word in ["හෝටල", "හොටෙල්", "hotel", "නගර", "city", "ගුවන්තොටුපල", "airport"])
    ):
        transport = kb.get("transport", {})
        contact = kb.get("contact", {})
        lines = ["**හෝටලයට පැමිණෙන මාර්ග තොරතුරු:**", ""]

        if any(word in q for word in ["නගර", "city"]):
            if transport.get("city_center_distance"):
                lines.append(f"- නගර මධ්‍යයේ සිට දුර: {localize_text(transport.get('city_center_distance'))}.")
            if transport.get("city_center_travel_time"):
                lines.append(f"- ඇස්තමේන්තුගත ගමන් කාලය: {localize_text(transport.get('city_center_travel_time'))}.")
        else:
            if transport.get("city_center_distance"):
                lines.append(f"- නගර මධ්‍යයට දුර: {localize_text(transport.get('city_center_distance'))}.")
            if transport.get("city_center_travel_time"):
                lines.append(f"- නගර මධ්‍යයට යන කාලය: {localize_text(transport.get('city_center_travel_time'))}.")

        if any(word in q for word in ["ගුවන්තොටුපල", "airport"]):
            if transport.get("airport_distance"):
                lines.append(f"- ගුවන්තොටුපලේ සිට දුර: {localize_text(transport.get('airport_distance'))}.")
            if transport.get("airport_transfer_cost"):
                lines.append(f"- ගුවන්තොටුපල ප්‍රවාහන ගාස්තුව: {localize_text(transport.get('airport_transfer_cost'))}.")
        else:
            if transport.get("airport_distance"):
                lines.append(f"- ගුවන්තොටුපලේ සිට දුර: {localize_text(transport.get('airport_distance'))}.")

        if transport.get("nearest_bus_stop"):
            lines.append(f"- ආසන්න බස් නැවතුම: {localize_text(transport.get('nearest_bus_stop'))}.")
        if transport.get("nearest_train_station"):
            lines.append(f"- ආසන්න දුම්රිය ස්ථානය: {localize_text(transport.get('nearest_train_station'))}.")

        if contact.get("phone"):
            lines.append(f"- මාර්ගදර්ශනය සඳහා සම්බන්ධ විය හැකි අංකය: {localize_text(contact.get('phone'))}.")

        if len(lines) > 2:
            return "\n".join(lines)
        return "**හෝටලයට පැමිණෙන මාර්ග තොරතුරු:**\n\n- දැනට මාර්ග තොරතුරු සඳහන් කර නැත."

    if any(word in q for word in ["දුරකතන", "phone", "contact", "whatsapp", "අංක", "ලිපිනය", "address", "location", "email", "e-mail", "ඊමේල්", "විද්‍යුත්", "වෙබ්", "website", "web", "අඩවිය"]):
        contact = kb.get("contact", {})
        if contact:
            website = contact.get("website", "දැනට වෙබ් අඩවිය සඳහන් කර නැත")
            return (
                "**හෝටලයේ සම්බන්ධතා විස්තර:**\n\n"
                f"- දුරකතනය: {localize_text(contact.get('phone', 'නොමැත'))}.\n"
                f"- වට්ස්ඇප්: {localize_text(contact.get('whatsapp', 'නොමැත'))}.\n"
                f"- විද්‍යුත් තැපෑල: {localize_text(contact.get('email', 'නොමැත'))}.\n"
                f"- වෙබ් අඩවිය: {localize_text(website)}.\n"
                f"- ලිපිනය: {localize_text(contact.get('address', 'නොමැත'))}."
            )

    if any(word in q for word in ["සුරතල්", "සත්තු", "pet", "pets"]):
        policies = kb.get("policies", {})
        pets = policies.get("pets")
        if pets:
            return "**සුරතල් සත්තු ප්‍රතිපත්තිය:**\n\n" + f"- {localize_text(pets)}."
        return "**සුරතල් සත්තු ප්‍රතිපත්තිය:**\n\n- දැනට තොරතුරු සඳහන් කර නැත."

    if (
        any(word in q for word in ["නගර", "city", "city center", "city centre"]) and
        any(word in q for word in ["දුර", "distance", "වේලාව", "time", "කොපමන", "කොපමණ", "ගතවෙන"])
    ):
        transport = kb.get("transport", {})
        city_distance = transport.get("city_center_distance")
        city_time = transport.get("city_center_travel_time")
        if city_distance or city_time:
            lines = ["**නගර මධ්‍යස්ථානයට දුර සහ ගමන් කාලය:**", ""]
            if city_distance:
                lines.append(f"- නගර මධ්‍යයට දුර: {localize_text(city_distance)}.")
            if city_time:
                lines.append(f"- ඇස්තමේන්තුගත ගමන් කාලය: {localize_text(city_time)}.")
            return "\n".join(lines)
        return "**නගර මධ්‍යයට දුර සහ ගමන් කාලය:**\n\n- දැනට තොරතුරු සඳහන් කර නැත."

    if any(word in q for word in ["මිල", "ගාස්තු", "rate", "rates", "price", "pricing", "මිල ගණන්", "මිල ගනන්"]):
        rooms = kb.get("room_types", [])
        if rooms:
            lines = ["**කාමර මිල ගණන් (ආරම්භක ගාස්තු):**", ""]
            for room in rooms:
                rate = room.get("base_rate_lkr")
                if rate is not None:
                    lines.append(
                        f"- {localize_text(room.get('name', 'කාමරය'))}: රු. {rate} සිට (රාත්‍රියකට)."
                    )
                else:
                    lines.append(
                        f"- {localize_text(room.get('name', 'කාමරය'))}: සඳහන් කර නැත."
                    )

            payment = kb.get("payment", {})
            advance = payment.get("advance_payment")
            if advance:
                lines.append("")
                lines.append(f"- සටහන: {localize_text(advance)}.")

            return "\n".join(lines)

    if any(word in q for word in ["නීති", "ප්‍රතිපත්ති", "policy", "policies", "rules"]):
        policies = kb.get("policies", {})
        if policies:
            lines = ["**හෝටලයේ ප්‍රධාන නීති සහ ප්‍රතිපත්ති:**", ""]

            if policies.get("cancellation"):
                lines.append(f"- අවලංගු කිරීම: {one_sentence(policies.get('cancellation'))}")
            if policies.get("no_show"):
                lines.append(f"- නොපැමිණීම: {one_sentence(policies.get('no_show'))}")
            if policies.get("child_policy"):
                lines.append(f"- ළමා ප්‍රතිපත්තිය: {one_sentence(policies.get('child_policy'))}")
            if policies.get("extra_bed"):
                lines.append(f"- අමතර ඇඳ: {one_sentence(policies.get('extra_bed'))}")
            if policies.get("pets"):
                lines.append(f"- සුරතල් සත්තු: {one_sentence(policies.get('pets'))}")
            if policies.get("smoking"):
                lines.append(f"- දුම්පානය: {one_sentence(policies.get('smoking'))}")

            return "\n".join(lines)
        return "**හෝටලයේ නීති සහ ප්‍රතිපත්ති:**\n\n- දැනට තොරතුරු සඳහන් කර නැත."

    if any(word in q for word in ["පාටි", "පාටිය", "උත්සව", "උත්සවයක්", "සාද", "party", "event", "banquet", "wedding", "function", "hall", "ශාලාව"]):
        events = kb.get("events", {})
        if events:
            available = "අවසර ඇත" if events.get("hosting_available") else "අවසර නොමැත"
            lines = ["**උත්සව සහ පාටි පහසුකම් පිළිබඳ තොරතුරු:**", "", f"- හෝටලයේ උත්සව පැවැත්වීම: {available}."]

            types = events.get("supported_event_types", [])
            if types:
                lines.append(f"- පැවැත්විය හැකි උත්සව: {', '.join(localize_text(t) for t in types)}.")

            hall = events.get("hall_name")
            if hall:
                lines.append(f"- ශාලාව: {localize_text(hall)}.")

            capacity = events.get("max_capacity")
            if capacity:
                lines.append(f"- උපරිම ධාරිතාව: {localize_text(capacity)} දෙනෙක් පමණ.")

            catering = events.get("catering_available")
            if catering is not None:
                lines.append(f"- කැටරින් සේවාව: {'ඇත' if catering else 'නැත'}.")

            contact = events.get("booking_contact")
            if contact:
                lines.append(f"- වෙන්කිරීම් සම්බන්ධතා: {localize_text(contact)}.")

            note = events.get("note")
            if note:
                lines.append(f"- සටහන: {localize_text(note)}.")

            return "\n".join(lines)
        return "**උත්සව සහ පාටි පහසුකම්:**\n\n- මේ ගැන දැනට තොරතුරු සඳහන් කර නැත."

    if any(word in q for word in ["උයන්න", "උයා", "උයන", "කෑම උය", "cook", "cooking", "kitchen", "කුස්සිය", "කුකින්"]):
        kitchen = kb.get("kitchen", {})
        if kitchen:
            allowed = "අවසර ඇත" if kitchen.get("self_cooking_allowed") else "අවසර නැත"
            lines = ["**ස්වයං ආහාර පිසීම (Cooking) පිළිබඳ තොරතුරු:**", "", f"- ස්වයං ආහාර පිසීමට: {allowed}."]

            note = kitchen.get("policy_note")
            if note:
                lines.append(f"- සටහන: {localize_text(note)}.")

            items = kitchen.get("available_items", [])
            if items:
                lines.append(f"- ලබාදෙන උපකරණ: {', '.join(localize_text(item) for item in items)}.")

            return "\n".join(lines)
        return "**ස්වයං ආහාර පිසීම පිළිබඳ තොරතුරු:**\n\n- දැනට තොරතුරු සඳහන් කර නැත."

    if any(word in q for word in ["කඩ", "කඩවල්", "ෆාමසි", "ෆාමසිය", "pharmacy", "shop", "shops", "nearby", "අසල", "ලග", "ළඟ", "supermarket"]):
        nearby = kb.get("nearby_places", {})
        if nearby:
            lines = ["**අසල පහසුකම් (කඩ/ෆාමසි) පිළිබඳ තොරතුරු:**", ""]

            shops = nearby.get("shops")
            if shops:
                lines.append(f"- අසල කඩ/සුපර්මාර්කට්: {localize_text(shops)}.")

            pharmacy = nearby.get("pharmacy")
            if pharmacy:
                lines.append(f"- ෆාමසිය: {localize_text(pharmacy)}.")

            walking_time = nearby.get("walking_time")
            if walking_time:
                lines.append(f"- පයින් යන කාලය: {localize_text(walking_time)}.")

            note = nearby.get("note")
            if note:
                lines.append(f"- සටහන: {localize_text(note)}.")

            if len(lines) > 2:
                return "\n".join(lines)
        return "**අසල පහසුකම් (කඩ/ෆාමසි):**\n\n- දැනට තොරතුරු සඳහන් කර නැත."

    if any(word in q for word in ["කෑම", "බීම", "ආහාර", "dining", "restaurant", "breakfast", "meal"]):
        dining = kb.get("dining", {})
        if dining:
            halal = "ඇත" if dining.get("halal_options") else "නැත"
            veg = "ඇත" if dining.get("vegetarian_options") else "නැත"
            return (
                "**කෑම බීම සහ අවන්හල් තොරතුරු:**\n\n"
                f"- උදේ ආහාර වේලාව: {localize_text(dining.get('breakfast', 'නොමැත'))}.\n"
                f"- අවන්හල ක්‍රියාත්මක වේලාව: {localize_text(dining.get('restaurant_hours', 'නොමැත'))}.\n"
                f"- කාමර සේවාව: {localize_text(dining.get('room_service', 'නොමැත'))}.\n"
                f"- හලාල් විකල්ප: {halal}.\n"
                f"- ශාකහාරී විකල්ප: {veg}."
            )

    if any(word in q for word in ["අමතර ඇඳ", "අමතර ඇද", "extra bed", "ඇඳක් ගන්න", "ඇදක් ගන්න"]):
        policies = kb.get("policies", {})
        extra_bed = policies.get("extra_bed")
        if extra_bed:
            return (
                "**අමතර ඇඳ පිළිබඳ තොරතුරු:**\n\n"
                f"- {localize_text(extra_bed)}."
            )
        return "**අමතර ඇඳ පිළිබඳ තොරතුරු:**\n\n- දැනට තොරතුරු සඳහන් කර නැත."

    if (
        any(word in q for word in ["ඇඳ", "ඇඳේ", "ඇද", "ඇදේ", "bed"]) and
        any(word in q for word in ["දිග", "පලල", "ප්‍රමාණ", "ප්‍රමානය", "size", "dimension"])
    ):
        rooms = kb.get("room_types", [])
        if rooms:
            lines = ["**ඇඳ ප්‍රමාණ (දිග x පළල) තොරතුරු:**", ""]
            for room in rooms:
                lines.append(
                    f"- {localize_text(room.get('name', 'කාමරය'))}: "
                    f"{localize_text(room.get('bed_dimensions', room.get('bed_configuration', 'සඳහන් කර නැත')))}."
                )
            return "\n".join(lines)

    if (
        any(word in q for word in ["කාමර", "room"]) and
        any(word in q for word in ["දිග", "පලල", "විශාලත්ව", "ප්‍රමාණ", "ප්‍රමානය", "size"])
    ):
        rooms = kb.get("room_types", [])
        if rooms:
            lines = ["**කාමර විශාලත්ව තොරතුරු:**", ""]
            for room in rooms:
                lines.append(
                    f"- {localize_text(room.get('name', 'කාමරය'))}: {localize_text(room.get('size', 'සඳහන් කර නැත'))}."
                )
            return "\n".join(lines)

    if any(word in q for word in ["ඇඳ", "ඇඳන්", "ඇද", "ඇදවල්", "bed", "beds"]):
        rooms = kb.get("room_types", [])
        if rooms:
            lines = ["**කාමර අනුව ඇඳ විස්තර:**", ""]
            for room in rooms:
                lines.append(f"- {localize_text(room.get('name', 'කාමරය'))}: {localize_text(room.get('bed_configuration', 'නොමැත'))}.")
            return "\n".join(lines)

    if any(word in q for word in ["කීයටද", "check", "එන්න", "පිටවෙන්න", "check-in", "check out", "check-out", "checkin", "checkout"]):
        cc = kb.get("checkin_checkout", {})
        if cc:
            return (
                "**පැමිණීම සහ පිටවීමේ තොරතුරු:**\n\n"
                f"- පැමිණීමේ වේලාව: {localize_text(cc.get('check_in', 'නොමැත'))}.\n"
                f"- පිටවීමේ වේලාව: {localize_text(cc.get('check_out', 'නොමැත'))}.\n"
                f"- කලින් පැමිණීම: {localize_text(cc.get('early_check_in', 'නොමැත'))}.\n"
                f"- ප්‍රමාද පිටවීම: {localize_text(cc.get('late_check_out', 'නොමැත'))}."
            )

    if any(word in q for word in ["නැවතීම", "නැවතුම්", "parking", "පාර්කින්", "වාහන"]):
        parking = kb.get("parking", {})
        if parking:
            available = "ඇත" if parking.get("available") else "නැත"
            valet = "ඇත" if parking.get("valet") else "නැත"
            capacity = parking.get("capacity_total_vehicles")
            capacity_note = localize_text(parking.get("capacity_note", "")).rstrip(" .")
            capacity_line = ""
            if capacity:
                capacity_line = f"- වාහන ධාරිතාව: වාහන {capacity}ක් පමණ.\n"
                if capacity_note:
                    capacity_line += f"- සටහන: {capacity_note}.\n"
            return (
                "**වාහන නැවතුම් තොරතුරු:**\n\n"
                f"- පහසුකම් තිබේද: {available}.\n"
                f"{capacity_line}"
                f"- වර්ගය: {localize_text(parking.get('type', 'නොමැත'))}.\n"
                f"- ගාස්තු: {localize_text(parking.get('cost', 'නොමැත'))}.\n"
                f"- Valet සේවාව: {valet}."
            )

    if any(word in q for word in ["පහසුකම්", "facilities", "wifi", "pool", "gym", "spa", "පිහිනුම්", "තටාක"]):
        facilities = kb.get("facilities", {})
        if facilities:
            enabled = [localize_facility_name(key) for key, value in facilities.items() if value is True]
            if enabled:
                return "**හෝටලයේ ප්‍රධාන පහසුකම්:**\n\n- " + "\n- ".join(enabled) + "."

    if any(word in q for word in ["වෙන්", "වෙන්කර", "වෙන් කර", "බුක්", "booking", "book", "reserve", "reservation"]):
        booking = kb.get("booking", {})
        if booking:
            method_map = {
                "Website booking form": "වෙබ් අඩවියේ වෙන්කිරීමේ පෝරමය",
                "Phone call to reservations": "වෙන්කිරීම් අංශයට දුරකථන ඇමතුමක්",
                "WhatsApp message": "වට්ස්ඇප් පණිවිඩයක්",
                "Email request": "විද්‍යුත් තැපැල් ඉල්ලීමක්",
            }
            detail_map = {
                "Guest full name": "ආගන්තුකයාගේ සම්පූර්ණ නම",
                "Check-in and check-out dates": "පැමිණීම සහ පිටවීමේ දිනයන්",
                "Number of adults and children": "වැඩිහිටි සහ ළමුන් සංඛ්‍යාව",
                "Preferred room type": "කැමති කාමර වර්ගය",
                "Contact number": "සම්බන්ධතා දුරකථන අංකය",
            }

            methods = [method_map.get(item, localize_text(item)) for item in booking.get("how_to_book", [])]
            details = [detail_map.get(item, localize_text(item)) for item in booking.get("required_details", [])]

            lines = ["**කාමරයක් වෙන් කරවා ගැනීමේ ක්‍රමය:**", ""]
            if methods:
                lines.append("- වෙන්කිරීම කළ හැකි ක්‍රම:")
                lines.extend([f"  - {m}" for m in methods])

            if details:
                lines.append("- වෙන්කිරීමට පෙර සූදානම් කර ගත යුතු තොරතුරු:")
                lines.extend([f"  - {d}" for d in details])

            contact = kb.get("contact", {})
            if contact.get("phone"):
                lines.append(f"- සම්බන්ධතා අංකය: {localize_text(contact.get('phone'))}.")
            if contact.get("whatsapp"):
                lines.append(f"- වට්ස්ඇප්: {localize_text(contact.get('whatsapp'))}.")

            return "\n".join(lines)

        return "**කාමරයක් වෙන් කරවා ගැනීම:**\n\n- කරුණාකර ඔබේ පැමිණීමේ දිනය, පිටවීමේ දිනය, අමුත්තන් ගණන සහ කාමර වර්ගය සඳහන් කරන්න."

    if any(word in q for word in ["කාමර කීයක්", "rooms count", "ගණන", "how many rooms"]):
        rooms = kb.get("room_types", [])
        if rooms:
            return f"**කාමර ගණන:**\n\nදැනට අපට කාමර වර්ග {len(rooms)}ක් ඇත."

    if any(word in q for word in ["කාමර", "room types", "rooms", "වර්ග"]):
        rooms = kb.get("room_types", [])
        if rooms:
            lines = ["**අපගේ කාමර වර්ග:**", ""]
            for room in rooms:
                lines.append(
                    f"- {localize_text(room.get('name', 'කාමරය'))}: {localize_text(room.get('bed_configuration', 'සඳහන් කර නැත'))} | "
                    f"උපරිම වැඩිහිටි {room.get('max_adults', '-')}, ළමුන් {room.get('max_children', '-')} පුද්ගලයින්."
                )
            return "\n".join(lines)

    return None


def is_natural_sinhala(text):
    if not text:
        return False
    sinhala_chars = len(re.findall(r"[\u0D80-\u0DFF]", text))
    latin_chars = len(re.findall(r"[A-Za-z]", text))
    other_script_chars = len(re.findall(r"[\u0900-\u0C7F\u0E00-\u0E7F]", text))
    letter_like = sinhala_chars + latin_chars
    if letter_like == 0:
        return False
    return (sinhala_chars / letter_like) >= 0.85 and (latin_chars / letter_like) <= 0.12 and other_script_chars == 0


def has_non_sinhala_script(text):
    if not text:
        return False
    # Blocks mixed Indic/other scripts such as Telugu, Tamil, Devanagari, etc.
    return bool(re.search(r"[\u0900-\u0D7F\u0E00-\u0FFF]", text))


def enforce_sinhala_output(text):
    if not text:
        return "සමාවන්න, පිළිතුර ලබාදීමට නොහැකි විය. කරුණාකර නැවත උත්සාහ කරන්න."
    if has_non_sinhala_script(text):
        return "සමාවන්න, පෙර පිළිතුරේ භාෂා දෝෂයක් ඇති විය. කරුණාකර ප්‍රශ්නය නැවත අහන්න, මම සිංහලෙන් පමණක් පිළිතුරු දෙන්නම්."
    return text


def get_ollama_response(messages, context_items):
    try:
        def call_chat(extra_prompt="", temperature=0.5, top_p=0.9, repeat_penalty=1.1):
            system_parts = [
                SYSTEM_STYLE_PROMPT,
                HOTEL_DOMAIN_PROMPT,
                "පිළිතුරු දීමේදී app එකෙන් ලැබෙන HOTEL_KB_CONTEXT තොරතුරු පමණක් පදනම් කරගන්න. "
                "context තුළ නැති තොරතුරු අනුමාන නොකර පැහැදිලිව සඳහන් කරන්න.",
            ]
            if extra_prompt:
                system_parts.append(extra_prompt)

            request_messages = [{"role": "system", "content": " ".join(system_parts)}]

            if context_items:
                lines = [f"[{item['topic']}] {item['text']}" for item in context_items]
                request_messages.append({"role": "system", "content": "HOTEL_KB_CONTEXT:\n\n" + "\n\n".join(lines)})

            request_messages += messages

            payload = {
                "model": "sinhala-bot",
                "messages": request_messages,
                "stream": False,
                "options": {
                    "temperature": temperature,
                    "top_p": top_p,
                    "repeat_penalty": repeat_penalty,
                },
            }

            response = requests.post("http://localhost:11434/api/chat", json=payload, timeout=120)
            if response.status_code != 200:
                return None, f"OLLAMA දෝෂය: {response.status_code}"

            result = response.json()
            content = result.get("message", {}).get("content", "").strip()
            return (content if content else "උත්තරයක් ලබා ගැනීමට නොහැකි විය."), None

        content, err = call_chat()
        if err:
            return err

        if not is_natural_sinhala(content):
            retry, retry_err = call_chat(extra_prompt=STRICT_SINHALA_PROMPT, temperature=0.35, top_p=0.8, repeat_penalty=1.15)
            if not retry_err and retry:
                content = retry

        content = enforce_sinhala_output(content)

        return content
    except requests.exceptions.Timeout:
        return "⏱️ OLLAMA ප්‍රතිචාරය කාලය ඉක්මවා ගියේය. කරුණාකර නැවත උත්සාහ කරන්න."
    except requests.exceptions.ConnectionError:
        return "❌ OLLAMA සම්බන්ධ විය නොහැක. ollama සේවාව ක්‍රියාත්මකද බලන්න."
    except Exception as e:
        return f"දෝෂය: {str(e)}"


if "chats" not in st.session_state:
    st.session_state.chats = load_chats()
    st.session_state.current_chat_id = list(st.session_state.chats.keys())[-1]
if "ollama_status" not in st.session_state:
    st.session_state.ollama_status = "Checking..."

kb_state = get_kb_state()
kb_data = load_hotel_kb(kb_state)
knowledge_items = kb_entries(kb_data)

with st.sidebar:
    st.subheader("🏨 විෂය සීමාව")
    st.info("මෙම බොට් එක හෝටල් වෙන්කිරීම් සහ නවාතැන් සම්බන්ධ ප්‍රශ්න සඳහා පමණක් සීමා කර ඇත.")
    st.caption("උදා: කාමර, ඇඳන්, වාහන නැවතුම්, පහසුකම්, පැමිණීම/පිටවීම, ආහාර, ගාස්තු, නීති")

    st.divider()

    if st.button("➕ නව සංවාදයක්", use_container_width=True):
        new_id = str(uuid.uuid4())
        st.session_state.chats[new_id] = {"title": "නව සංවාදය", "messages": []}
        st.session_state.current_chat_id = new_id
        save_chats()
        st.rerun()

    st.header("🗂️ පෙර සංවාද")
    for chat_id, chat_data in reversed(list(st.session_state.chats.items())):
        col1, col2 = st.columns([5, 1])
        title = chat_data.get("title", "නව සංවාදය")
        is_current = chat_id == st.session_state.current_chat_id
        label = f"💬 {title}" if is_current else f"  {title}"

        with col1:
            if st.button(label, key=f"btn_{chat_id}", use_container_width=True):
                if not is_current:
                    st.session_state.current_chat_id = chat_id
                    st.rerun()

        with col2:
            if st.button("⋮", key=f"menu_{chat_id}", help="විකල්ප"):
                st.session_state.edit_chat_id = None if st.session_state.get("edit_chat_id") == chat_id else chat_id
                st.rerun()

        if st.session_state.get("edit_chat_id") == chat_id:
            st.markdown(
                '<div style="background-color: #f1f3f4; padding: 10px; border-radius: 5px; margin-bottom: 10px; border: 1px solid #ddd;">',
                unsafe_allow_html=True,
            )
            new_title = st.text_input("📝 නම වෙනස් කිරීම", value=title, key=f"ren_input_{chat_id}")
            c1, c2 = st.columns(2)
            with c1:
                if st.button("✅ සුරකින්න", key=f"save_{chat_id}", use_container_width=True):
                    st.session_state.chats[chat_id]["title"] = new_title
                    st.session_state.edit_chat_id = None
                    save_chats()
                    st.rerun()
            with c2:
                if st.button("🗑️ මකන්න", key=f"delete_btn_{chat_id}", use_container_width=True, type="primary"):
                    del st.session_state.chats[chat_id]
                    if len(st.session_state.chats) == 0:
                        new_id = str(uuid.uuid4())
                        st.session_state.chats[new_id] = {"title": "නව සංවාදය", "messages": []}
                        st.session_state.current_chat_id = new_id
                    elif chat_id == st.session_state.current_chat_id:
                        st.session_state.current_chat_id = list(st.session_state.chats.keys())[-1]
                    st.session_state.edit_chat_id = None
                    save_chats()
                    st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)

    st.divider()
    if check_ollama_connection():
        st.success("✅ OLLAMA සම්බන්ධයි")
        st.session_state.ollama_status = "Connected"
    else:
        st.error("❌ OLLAMA විසම්බන්ධිතයි")
        st.session_state.ollama_status = "Disconnected"

st.markdown(
    """
    <style>
    .stApp {
        background: #0b1220;
        color: #e2e8f0;
    }
    [data-testid="stHeader"] {
        background: rgba(11, 18, 32, 0.85);
    }
    [data-testid="stSidebar"] {
        background: #0f172a;
        border-right: 1px solid #1e293b;
    }
    [data-testid="stSidebar"] * {
        color: #e2e8f0 !important;
    }
    [data-testid="stAppViewContainer"] {
        background: radial-gradient(circle at 10% 0%, #111827 0%, #0b1220 45%, #070b14 100%);
    }
    [data-testid="stChatMessageContent"] {
        color: #e2e8f0;
    }
    .stTextInput input, .stTextArea textarea {
        background: #0f172a !important;
        color: #e2e8f0 !important;
        border: 1px solid #334155 !important;
    }
    .stChatInput input {
        background: #0f172a !important;
        color: #e2e8f0 !important;
        border: 1px solid #334155 !important;
    }
    .stButton > button {
        background: #1e293b;
        color: #e2e8f0;
        border: 1px solid #334155;
    }
    .stButton > button:hover {
        background: #334155;
        border-color: #475569;
        color: #f8fafc;
    }
    .hero-box {
        background: linear-gradient(135deg, #111827 0%, #1f2937 100%);
        border: 1px solid #334155;
        border-radius: 14px;
        padding: 16px 18px;
        margin-bottom: 12px;
    }
    .hero-title {
        font-size: 1.3rem;
        font-weight: 700;
        color: #f8fafc;
        margin-bottom: 4px;
    }
    .hero-sub {
        color: #cbd5e1;
        font-size: 0.95rem;
    }
    .metric-chip {
        background: #0f172a;
        border: 1px solid #334155;
        border-radius: 10px;
        padding: 10px 12px;
        text-align: center;
    }
    .metric-chip .k { font-size: 0.78rem; color: #94a3b8; }
    .metric-chip .v { font-size: 1rem; font-weight: 700; color: #f8fafc; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="hero-box">
      <div class="hero-title">🏨 සිංහල හෝටල් චැට්බොට්</div>
      <div class="hero-sub">වෙන්කිරීමට පෙර දැනගත යුතු කාමර, පහසුකම්, නීති සහ ගාස්තු ගැන සිංහලෙන් අහන්න.</div>
    </div>
    """,
    unsafe_allow_html=True,
)

if kb_data:
    rooms_count = len(kb_data.get("room_types", []))
    check_in = kb_data.get("checkin_checkout", {}).get("check_in", "-")
    parking_cap = kb_data.get("parking", {}).get("capacity_total_vehicles", "-")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(f'<div class="metric-chip"><div class="k">කාමර වර්ග</div><div class="v">{rooms_count}</div></div>', unsafe_allow_html=True)
    with c2:
        st.markdown(f'<div class="metric-chip"><div class="k">Check-in</div><div class="v">{check_in}</div></div>', unsafe_allow_html=True)
    with c3:
        st.markdown(f'<div class="metric-chip"><div class="k">Parking Capacity</div><div class="v">{parking_cap}</div></div>', unsafe_allow_html=True)

st.divider()

current_chat = st.session_state.chats[st.session_state.current_chat_id]
current_messages = current_chat["messages"]

for message in current_messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

pending_prompt = None
if len(current_messages) == 0:
    st.caption("ඉක්මන් ප්‍රශ්න")
    qp_cols = st.columns(3)
    for i, q_text in enumerate(QUICK_PROMPTS):
        with qp_cols[i % 3]:
            if st.button(q_text, key=f"quick_prompt_{i}", use_container_width=True):
                pending_prompt = q_text

typed_prompt = st.chat_input("හෝටලය ගැන ඔබේ ප්‍රශ්නය අසන්න...")
prompt = pending_prompt or typed_prompt

if prompt:
    if st.session_state.ollama_status != "Connected":
        st.error("❌ OLLAMA සම්බන්ධිතවී නැත. කරුණාකර OLLAMA ක්‍රියාත්මක කරන්න.")
    else:
        if len(current_messages) == 0:
            title = prompt[:25] + "..." if len(prompt) > 25 else prompt
            st.session_state.chats[st.session_state.current_chat_id]["title"] = title

        st.session_state.chats[st.session_state.current_chat_id]["messages"].append({"role": "user", "content": prompt})
        save_chats()

        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("💭 බොට් සිතමින් පවතී..."):
                if not kb_data:
                    response = "දැනුම් ගබඩා ගොනුව කියවිය නොහැකි නිසා උත්තර දිය නොහැක. hotel_knowledge_base.json පරීක්ෂා කරන්න."
                else:
                    direct_answer = get_direct_kb_answer(prompt, kb_data)
                    if direct_answer:
                        response = direct_answer
                    elif not is_in_scope_question(prompt):
                        response = OUT_OF_SCOPE_REPLY
                    else:
                        context_items = retrieve_context(prompt, knowledge_items)
                        if not context_items:
                            response = NO_SOURCE_REPLY
                        else:
                            response = get_ollama_response(
                                st.session_state.chats[st.session_state.current_chat_id]["messages"],
                                context_items,
                            )
            response = enforce_sinhala_output(response)
            st.markdown(response)

        st.session_state.chats[st.session_state.current_chat_id]["messages"].append({"role": "assistant", "content": response})
        save_chats()
        st.rerun()
