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
    "rate", "price", "payment", "cancel", "policy", "reservation", "availability", "transport",
    "හෝටල්", "හොටෙල්", "හෝටල", "හොටල", "කාමර", "ඇඳ", "ඇඳන්", "ඇද", "ඇදවල්",
    "පාර්කින්", "නැවතුම්", "වාහන", "පහසුකම්", "ආහාර", "කෑම", "බීම", "මිල", "ගාස්තු",
    "දුරකතන", "අංකය", "සම්බන්ධතා", "වෙන්කිරීම", "පැමිණීම", "පිටවීම"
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
    "මිල": ["price", "rate", "base_rate_lkr"],
    "ගාස්තු": ["price", "rate", "base_rate_lkr"],
}

HISTORY_FILE = "chat_history.json"
HOTEL_KB_FILE = "hotel_knowledge_base.json"
MAX_CONTEXT_ITEMS = 8

st.set_page_config(page_title="සිංහල හෝටල් චැට්බොට්", page_icon="🏨", layout="wide")


def localize_text(value):
    if value is None:
        return "නොමැත"
    text = str(value)
    replacements = {
        "Subject to availability. Additional fee may apply.": "ඉඩපහසුකම් මත ලබාදේ. අමතර ගාස්තුවක් අදාළ විය හැක.",
        "not specified": "සඳහන් කර නැත",
        "24 hours": "පැය 24",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text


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

    for name in ["parking", "facilities", "dining", "policies", "payment", "transport", "accessibility", "booking"]:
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

    if any(word in q for word in ["දුරකතන", "phone", "contact", "whatsapp", "අංක"]):
        contact = kb.get("contact", {})
        if contact:
            return (
                "**හෝටලයේ සම්බන්ධතා විස්තර:**\n\n"
                f"- දුරකතනය: {localize_text(contact.get('phone', 'නොමැත'))}.\n"
                f"- වට්ස්ඇප්: {localize_text(contact.get('whatsapp', 'නොමැත'))}.\n"
                f"- විද්‍යුත් තැපෑල: {localize_text(contact.get('email', 'නොමැත'))}."
            )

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
            return (
                "**වාහන නැවතුම් තොරතුරු:**\n\n"
                f"- පහසුකම් තිබේද: {available}.\n"
                f"- වර්ගය: {localize_text(parking.get('type', 'නොමැත'))}.\n"
                f"- ගාස්තු: {localize_text(parking.get('cost', 'නොමැත'))}.\n"
                f"- Valet සේවාව: {valet}."
            )

    if any(word in q for word in ["කාමර කීයක්", "rooms count", "ගණන", "how many rooms"]):
        rooms = kb.get("room_types", [])
        if rooms:
            return f"**කාමර ගණන:**\n\nදැනට අපට කාමර වර්ග {len(rooms)}ක් ඇත."

    if any(word in q for word in ["මොනවද", "කාමර", "room types", "rooms", "වර්ග"]):
        rooms = kb.get("room_types", [])
        if rooms:
            lines = ["**අපගේ කාමර වර්ග:**", ""]
            for room in rooms:
                lines.append(
                    f"- {localize_text(room.get('name', 'කාමරය'))}: {localize_text(room.get('bed_configuration', 'සඳහන් කර නැත'))} | "
                    f"උපරිම වැඩිහිටි {room.get('max_adults', '-')}, ළමුන් {room.get('max_children', '-')} පුද්ගලයින්."
                )
            return "\n".join(lines)

    if any(word in q for word in ["පහසුකම්", "facilities", "wifi", "pool", "gym", "spa"]):
        facilities = kb.get("facilities", {})
        if facilities:
            enabled = [key.replace("_", " ") for key, value in facilities.items() if value is True]
            if enabled:
                return "**හෝටලයේ ප්‍රධාන පහසුකම්:**\n\n- " + "\n- ".join(enabled) + "."

    return None


def is_natural_sinhala(text):
    if not text:
        return False
    sinhala_chars = len(re.findall(r"[\u0D80-\u0DFF]", text))
    latin_chars = len(re.findall(r"[A-Za-z]", text))
    letter_like = sinhala_chars + latin_chars
    if letter_like == 0:
        return False
    return (sinhala_chars / letter_like) >= 0.85 and (latin_chars / letter_like) <= 0.12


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

    if kb_data:
        st.caption(f"📚 දැනුම් ගබඩාව: entries {len(knowledge_items)} load වී ඇත")
    else:
        st.error("hotel_knowledge_base.json ගොනුව නොමැත හෝ කියවිය නොහැක.")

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

st.title("🏨 සිංහල හෝටල් චැට්බොට්")
st.caption("වෙන්කිරීමට පෙර දැනගත යුතු කාමර, පහසුකම්, නීති සහ ගාස්තු ගැන සිංහලෙන් අහන්න.")
st.info("🎯 දැනට සීමාව: හෝටල් වෙන්කිරීම්/නවාතැන් විෂය පමණි")
st.divider()

current_chat = st.session_state.chats[st.session_state.current_chat_id]
current_messages = current_chat["messages"]

for message in current_messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

prompt = st.chat_input("හෝටලය ගැන ඔබේ ප්‍රශ්නය අසන්න...")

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
            st.markdown(response)

        st.session_state.chats[st.session_state.current_chat_id]["messages"].append({"role": "assistant", "content": response})
        save_chats()
        st.rerun()
