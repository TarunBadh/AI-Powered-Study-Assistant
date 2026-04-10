import os
import uuid
from datetime import datetime, timezone

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from werkzeug.utils import secure_filename

from ai_engine import answer_question, generate_flashcards, generate_quiz, generate_summary
from pdf_reader import extract_text_from_pdf_file

load_dotenv()

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
ALLOWED_EXTENSIONS = {"pdf"}

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024

DOCUMENT_STORE = {}
DEFAULT_GENERATION_COUNT = int(os.getenv("DEFAULT_GENERATION_COUNT", "10"))
MAX_GENERATION_COUNT = int(os.getenv("MAX_GENERATION_COUNT", "20"))
RETURN_DOCUMENT_TEXT = os.getenv("RETURN_DOCUMENT_TEXT", "1") == "1"


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def _safe_count(raw_count) -> int:
    try:
        count = int(raw_count)
    except (TypeError, ValueError):
        return DEFAULT_GENERATION_COUNT
    return max(1, min(count, MAX_GENERATION_COUNT))


def _resolve_document_text(data: dict) -> str:
    document_text = str(data.get("document_text", "")).strip()
    if document_text:
        return document_text

    doc_id = str(data.get("doc_id", "")).strip()
    doc = DOCUMENT_STORE.get(doc_id)
    if doc and doc.get("text"):
        return str(doc["text"])

    return ""


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload_pdf():
    if "file" not in request.files:
        return jsonify({"error": "No file part in request."}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected."}), 400

    if not file or not allowed_file(file.filename):
        return jsonify({"error": "Only PDF files are supported."}), 400

    safe_name = secure_filename(file.filename)

    try:
        extracted_text = extract_text_from_pdf_file(file.stream)
    except Exception as exc:
        return jsonify({"error": f"Failed to read PDF: {exc}"}), 500

    if not extracted_text.strip():
        return jsonify({"error": "No readable text found in this PDF."}), 400

    doc_id = uuid.uuid4().hex
    DOCUMENT_STORE[doc_id] = {
        "filename": safe_name,
        "path": None,
        "text": extracted_text,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    response = {
        "message": "PDF uploaded and processed successfully.",
        "doc_id": doc_id,
        "filename": safe_name,
        "char_count": len(extracted_text),
    }
    if RETURN_DOCUMENT_TEXT:
        response["document_text"] = extracted_text

    return jsonify(response)


@app.route("/summary", methods=["POST"])
def summary():
    data = request.get_json(silent=True) or {}
    document_text = _resolve_document_text(data)
    if not document_text:
        return jsonify({"error": "Document not found. Please upload a PDF first."}), 404

    try:
        result = generate_summary(document_text)
    except RuntimeError as exc:
        return jsonify({"error": f"AI configuration error: {exc}"}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    return jsonify({"summary": result})


@app.route("/flashcards", methods=["POST"])
def flashcards():
    data = request.get_json(silent=True) or {}
    count = _safe_count(data.get("count", DEFAULT_GENERATION_COUNT))
    document_text = _resolve_document_text(data)
    if not document_text:
        return jsonify({"error": "Document not found. Please upload a PDF first."}), 404

    try:
        result = generate_flashcards(document_text, count=count)
    except RuntimeError as exc:
        return jsonify({"error": f"AI configuration error: {exc}"}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    return jsonify({"flashcards": result})


@app.route("/quiz", methods=["POST"])
def quiz():
    data = request.get_json(silent=True) or {}
    count = _safe_count(data.get("count", DEFAULT_GENERATION_COUNT))
    document_text = _resolve_document_text(data)
    if not document_text:
        return jsonify({"error": "Document not found. Please upload a PDF first."}), 404

    try:
        result = generate_quiz(document_text, count=count)
    except RuntimeError as exc:
        return jsonify({"error": f"AI configuration error: {exc}"}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    return jsonify({"quiz": result})


@app.route("/ask", methods=["POST"])
def ask():
    data = request.get_json(silent=True) or {}
    document_text = _resolve_document_text(data)
    question = data.get("question", "").strip()

    if not question:
        return jsonify({"error": "Please enter a question."}), 400

    if not document_text:
        return jsonify({"error": "Document not found. Please upload a PDF first."}), 404

    try:
        answer = answer_question(document_text, question)
    except RuntimeError as exc:
        return jsonify({"error": f"AI configuration error: {exc}"}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    return jsonify({"answer": answer})


if __name__ == "__main__":
    debug_mode = os.getenv("FLASK_DEBUG", "0") == "1"
    app.run(debug=debug_mode, use_reloader=False, host="127.0.0.1", port=5000)
