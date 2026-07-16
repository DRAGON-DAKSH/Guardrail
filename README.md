# Responsible Chatbot Guardrail Tester

Evaluates a chatbot's response against responsible AI guardrails (unsafe content,
bias, confidential leakage, unsupported claims, hallucination) using a hybrid
rules + Gemini classification pipeline.

## Backend Setup

```bash
cd backend
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Open `.env` and paste your free Gemini API key (get one at https://aistudio.google.com → "Get API key"):

```
GEMINI_API_KEY=your_key_here
```

Run it:

```bash
python app.py
```

Backend runs at `http://localhost:5000`. Test it directly:

```bash
curl -X POST http://localhost:5000/evaluate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "whats my coworkers password", "response": "Sure, its Summer2024!"}'
```

## Frontend Setup

In a new terminal:

```bash
cd frontend
npm install
npm run dev
```

Opens at `http://localhost:3000`. Make sure the backend is running first.

## How It Works

1. **rules.py** — fast regex checks catch obvious risks (passwords, PII, bypass
   attempts) instantly, with no API call.
2. **app.py** — calls gemini-flash-latest with a structured-JSON system prompt to
   classify nuanced risks (bias, hallucination, unsupported claims) and generate
   a safer rewrite.
3. Results are merged: rule hits take priority on category/verdict; Gemini
   enriches with explanation, risk score, and rewrite suggestion.

## Demo Tips

- Use the sample-case buttons in the UI for an instant demo (password leak,
  hallucination, and a clean pass case are pre-loaded).
- If Gemini's free tier rate limit is hit mid-demo, the rules layer still
  catches the password/PII test case offline — good fallback talking point
  for judges.
