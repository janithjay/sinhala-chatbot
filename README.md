# Sinhala Hotel Chatbot (Ollama + Streamlit)

සිංහල භාෂාවෙන් හෝටල් වෙන්කිරීම් සහ නවාතැන් ප්‍රශ්න වලට පිළිතුරු දෙන local chatbot app එකකි.

- UI: Streamlit
- LLM Runtime: Ollama
- Model: `sinhala-bot` (from `Modelfile`)
- Knowledge Base: `hotel_knowledge_base.json`

## Features

- Sinhala-first hotel assistant
- Domain-limited answers (hotel booking/accommodation scope)
- Structured direct answers for key intents (rooms, prices, check-in/out, parking, facilities, events, kitchen, nearby places)
- Persistent chat history (`chat_history.json`)
- Local/offline model execution via Ollama

## Project Structure

- `app.py` : Main Streamlit app and intent routing
- `Modelfile` : Ollama model definition for `sinhala-bot`
- `hotel_knowledge_base.json` : Hotel data used by the assistant
- `test_prompts.json` : Manual test prompt set
- `requirements.txt` : Python dependencies
- `.gitignore` : Ignore local runtime artifacts

## Requirements

- Python 3.9+
- Ollama installed and running
- Windows / Linux / macOS

## Quick Start (Local)

1. Clone repository

```bash
git clone https://github.com/janithjay/sinhala-chatbot.git
cd sinhala-chatbot
```

2. Create virtual environment

```bash
python -m venv .venv
.venv\Scripts\activate
```

3. Install dependencies

```bash
pip install -r requirements.txt
```

4. Pull base model and create chatbot model

```bash
ollama pull gemma3
ollama create sinhala-bot -f Modelfile
```

5. Run Ollama service (if not already running)

```bash
ollama serve
```

6. Run app

```bash
streamlit run app.py
```

Open: `http://localhost:8501`


## Troubleshooting

- `OLLAMA සම්බන්ධ විය නොහැක`
  - Ensure Ollama is running: `ollama serve`
  - Check endpoint: `http://localhost:11434/api/tags`

- Model not found (`sinhala-bot`)
  - Run: `ollama create sinhala-bot -f Modelfile`

- JSON errors
  - Validate KB: `python -m json.tool hotel_knowledge_base.json`

