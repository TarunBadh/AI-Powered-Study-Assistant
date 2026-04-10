# AI Powered Study Assistant

AI Powered Study Assistant is a Flask web app where students upload PDF notes and instantly get:

- AI summary
- Flashcards
- Quiz questions with answers
- Chat-style Q&A from uploaded notes

## Features

- PDF upload and text extraction using PyPDF2
- AI Summary generation
- Flashcards generator (Q/A format)
- Quiz generator (Q/A format)
- Ask questions directly from uploaded notes
- Modern responsive UI (desktop + mobile)

## Tech Stack

- Frontend: HTML, CSS, JavaScript
- Backend: Python, Flask
- AI: Gemini API or OpenAI API
- PDF Processing: PyPDF2

## Project Structure

```text
AI-Study-Assistant/
|-- app.py
|-- pdf_reader.py
|-- ai_engine.py
|-- requirements.txt
|-- .env.example
|-- README.md
|-- templates/
|   `-- index.html
|-- static/
|   |-- style.css
|   `-- script.js
`-- uploads/
```

## Setup

1. Clone or download this project.
2. Open terminal in project folder.
3. Create virtual environment (recommended).
4. Install dependencies:

```bash
pip install -r requirements.txt
```

5. Configure environment variables:

- Copy `.env.example` to `.env`
- Add your API key
- Set `AI_PROVIDER=gemini` or `AI_PROVIDER=openai`

## Run

```bash
python app.py
```

Open browser at:

- http://127.0.0.1:5000

## Deploy on Vercel (Free Tier)

This project is configured for Vercel serverless deployment via `vercel.json`.

1. Push project to GitHub.
2. Go to Vercel dashboard and import your GitHub repository.
3. Framework preset: `Other` (or keep auto-detected).
4. Add environment variables in Vercel Project Settings:

- `AI_PROVIDER` (`openai` or `gemini`)
- `ASK_AI_PROVIDER` (`openai` recommended)
- `SUMMARY_AI_PROVIDER` (`openai` recommended)
- `OPENAI_API_KEY` (if using OpenAI)
- `OPENAI_MODEL` (example: `gpt-4o-mini`)
- `GEMINI_API_KEY` (if using Gemini)
- `GEMINI_MODEL` (example: `gemini-1.5-flash`)

5. Deploy and open generated Vercel URL on mobile/laptop.

Notes for Vercel:

- App uses stateless PDF processing for serverless compatibility.
- Extracted PDF text is returned after upload and reused by client for summary/quiz/flashcards/ask requests.
- Very large PDFs can increase request size and response time; keep uploads moderate for free tier limits.

## Usage Flow

1. Upload PDF notes
2. Click Generate Summary
3. Click Generate Flashcards
4. Click Generate Quiz
5. Ask custom questions in the Ask section

## Important Notes

- Scanned PDFs without selectable text may return empty extraction.
- For large notes, input is trimmed before sending to AI for reliability.
- API usage may incur cost depending on provider.

## Suggested Screenshots for GitHub

- Upload screen
- Summary result
- Flashcards result
- Quiz result
- Ask from notes result

## Future Improvements

- Export summary as PDF
- User authentication
- Save study sessions
- Vector database retrieval for stronger chat with PDF
