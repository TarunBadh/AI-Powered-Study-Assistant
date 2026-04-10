import json
import os
import re
from math import ceil
from typing import Any, Dict, List

from dotenv import load_dotenv

load_dotenv()

DEFAULT_CONTEXT_CHAR_LIMIT = int(os.getenv("CONTEXT_CHAR_LIMIT", "50000"))
ASK_CONTEXT_CHAR_LIMIT = int(os.getenv("ASK_CONTEXT_CHAR_LIMIT", "90000"))
SUMMARY_CONTEXT_CHAR_LIMIT = int(os.getenv("SUMMARY_CONTEXT_CHAR_LIMIT", "120000"))
SUMMARY_CHUNK_CHAR_SIZE = int(os.getenv("SUMMARY_CHUNK_CHAR_SIZE", "8000"))
SUMMARY_CHUNK_LIMIT = int(os.getenv("SUMMARY_CHUNK_LIMIT", "10"))
DEFAULT_MAX_OUTPUT_TOKENS = int(os.getenv("MAX_OUTPUT_TOKENS", "2200"))
SUMMARY_MAX_OUTPUT_TOKENS = int(os.getenv("SUMMARY_MAX_OUTPUT_TOKENS", str(DEFAULT_MAX_OUTPUT_TOKENS)))
FLASHCARDS_MAX_OUTPUT_TOKENS = int(os.getenv("FLASHCARDS_MAX_OUTPUT_TOKENS", str(DEFAULT_MAX_OUTPUT_TOKENS)))
QUIZ_MAX_OUTPUT_TOKENS = int(os.getenv("QUIZ_MAX_OUTPUT_TOKENS", str(DEFAULT_MAX_OUTPUT_TOKENS)))
ANSWER_MAX_OUTPUT_TOKENS = int(os.getenv("ANSWER_MAX_OUTPUT_TOKENS", "6000"))


def _split_sentences(text: str) -> List[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def _fallback_summary(text: str) -> str:
    clean = " ".join(text.split())
    sentences = _split_sentences(clean)
    if not sentences:
        return "- No meaningful text found in notes."

    unique_sentences: List[str] = []
    seen = set()
    for s in sentences:
        key = s.lower()
        if key not in seen:
            seen.add(key)
            unique_sentences.append(s)

    definitions = [
        s for s in unique_sentences
        if any(term in s.lower() for term in [" is ", " means ", " defined ", " refers to "])
    ][:5]

    process_points = [
        s for s in unique_sentences
        if any(term in s.lower() for term in ["process", "step", "framework", "model", "theory", "method"])
    ][:5]

    core_concepts = unique_sentences[: min(6, len(unique_sentences))]
    revision_points = unique_sentences[: min(10, len(unique_sentences))]
    recap = unique_sentences[: min(3, len(unique_sentences))]

    def _fmt(items: List[str], empty_text: str) -> str:
        if not items:
            return f"- {empty_text}"
        return "\n".join(f"- {x}" for x in items)

    return (
        "1) Core Concepts\n"
        f"{_fmt(core_concepts, 'Core concepts are limited in extracted text.')}\n\n"
        "2) Important Definitions\n"
        f"{_fmt(definitions, 'No explicit definition lines detected.')}\n\n"
        "3) Processes / Frameworks\n"
        f"{_fmt(process_points, 'No explicit process/framework lines detected.')}\n\n"
        "4) High-Yield Revision Points\n"
        f"{_fmt(revision_points, 'Revision points are limited in extracted text.')}\n\n"
        "5) Quick Recap\n"
        f"{_fmt(recap, 'Recap unavailable due to limited extracted text.')}"
    )


def _chunk_text(text: str, chunk_size: int, max_chunks: int) -> List[str]:
    compact = " ".join(text.split())
    if not compact:
        return []

    chunks: List[str] = []
    start = 0
    while start < len(compact) and len(chunks) < max_chunks:
        end = min(start + chunk_size, len(compact))
        chunks.append(compact[start:end])
        start = end
    return chunks


def _fallback_flashcards(text: str, count: int = 5) -> List[Dict[str, str]]:
    sentences = _split_sentences(" ".join(text.split()))
    if not sentences:
        sentences = ["No readable text found."]

    cards: List[Dict[str, str]] = []
    for i in range(1, count + 1):
        sentence = sentences[(i - 1) % len(sentences)]
        cards.append(
            {
                "question": f"Flashcard {i}: What is an important point from the notes?",
                "answer": sentence,
            }
        )
    return cards


def _fallback_quiz(text: str, count: int = 5) -> List[Dict[str, str]]:
    sentences = _split_sentences(" ".join(text.split()))
    if not sentences:
        sentences = ["Not enough text to determine."]

    quiz_items: List[Dict[str, str]] = []
    for i in range(1, count + 1):
        sentence = sentences[(i - 1) % len(sentences)]
        quiz_items.append(
            {
                "question": f"Q{i}. Based on the notes, explain this key idea.",
                "answer": sentence,
            }
        )
    return quiz_items


def _fallback_answer(text: str, question: str) -> str:
    q_words = [w for w in re.findall(r"[a-zA-Z0-9]+", question.lower()) if len(w) > 3]
    sentences = _split_sentences(" ".join(text.split()))
    if not sentences:
        return "I could not find readable text in the uploaded notes."

    scored: List[tuple[int, str]] = []
    for sentence in sentences:
        s_lower = sentence.lower()
        score = sum(1 for w in q_words if w in s_lower)
        scored.append((score, sentence))

    scored.sort(key=lambda x: x[0], reverse=True)
    best_score, best_sentence = scored[0]
    top_sentences = [s for score, s in scored if score > 0][:8]

    if _is_answer_all_questions_prompt(question):
        expanded = sentences[: min(20, len(sentences))]
        points = "\n".join(f"- {line}" for line in expanded)
        return (
            "Detailed answer set from available notes:\n"
            "1) Core topics identified:\n"
            f"{points}\n\n"
            "2) These are expanded from the extracted text. "
            "For exact full 15-marker answers, ensure question statements are clearly visible in the uploaded PDF text."
        )

    if top_sentences:
        detail = "\n".join(f"- {line}" for line in top_sentences)
        return (
            "Detailed answer from notes:\n"
            f"{detail}\n\n"
            "Exam-focused explanation:\n"
            f"- Key idea: {best_sentence}\n"
            "- Use this as the base and add definition, example, and application for a 15-marker response."
        )

    return (
        "I could not find a direct answer in the notes. "
        f"Closest relevant point: {sentences[0]}"
    )


def _extract_candidate_questions(text: str, limit: int = 20) -> List[str]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    candidates: List[str] = []

    patterns = [
        r"^\d+[\).:-]\s+.+",
        r"^(q\.?\s*\d+|question\s*\d+)[:.)-]?\s+.+",
        r"^.+\?$",
    ]

    for line in lines:
        low = line.lower()
        if any(re.match(pat, low) for pat in patterns):
            clean = re.sub(r"\s+", " ", line).strip()
            if len(clean) > 8:
                candidates.append(clean)
        if len(candidates) >= limit:
            break

    seen = set()
    unique: List[str] = []
    for item in candidates:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            unique.append(item)

    return unique[:limit]


def _is_answer_all_questions_prompt(question: str) -> bool:
    q = question.lower()
    triggers = [
        "answer all questions",
        "answer all the questions",
        "solve all questions",
        "all questions",
        "all pyq",
        "all 15 marker",
        "all fifteen marker",
    ]
    return any(t in q for t in triggers)


def _build_answer_all_prompt(text: str, question: str) -> str:
    candidates = _extract_candidate_questions(text, limit=30)
    source = _normalize_text(text, limit=ASK_CONTEXT_CHAR_LIMIT)
    question_block = "\n".join(f"- {c}" for c in candidates) if candidates else "- No clear question lines extracted"

    return (
        "You are an expert university tutor. Generate detailed 15-mark style answers.\n"
        "Task: User asked to answer all or multiple questions from uploaded notes.\n"
        "Instructions:\n"
        "1) Use only the provided notes content.\n"
        "2) For each detected question, provide a detailed answer with headings, points, and short examples when possible.\n"
        "3) Keep exam-writing style and sufficient depth.\n"
        "4) If a question cannot be answered from notes, explicitly mention that.\n\n"
        f"User Request:\n{question}\n\n"
        f"Detected Questions:\n{question_block}\n\n"
        f"Notes:\n{source}"
    )


def _fallback_answer_all_questions(text: str, question: str) -> str:
    candidates = _extract_candidate_questions(text, limit=20)
    source_sentences = _split_sentences(" ".join(text.split()))

    if not source_sentences:
        return "I could not find readable content in the PDF to generate detailed answers."

    if not candidates:
        candidates = [
            f"Question {i}: Explain key concept {i} from the notes."
            for i in range(1, min(6, len(source_sentences)) + 1)
        ]

    blocks: List[str] = []
    for idx, q in enumerate(candidates[:10], start=1):
        base = source_sentences[(idx - 1) % len(source_sentences)]
        support = source_sentences[idx % len(source_sentences)] if len(source_sentences) > 1 else base
        blocks.append(
            f"Q{idx}. {q}\n"
            f"Answer:\n"
            f"- Introduction: {base}\n"
            f"- Core Explanation: {support}\n"
            f"- Key Points: Define concept, discuss purpose, and link to management application.\n"
            f"- Conclusion: Summarize practical relevance for a 15-marker response."
        )

    return (
        "Detailed 15-marker style answers generated from extracted notes:\n\n"
        + "\n\n".join(blocks)
        + "\n\nNote: If any original question text is truncated in PDF extraction, upload a clearer PDF for exact question-wise answers."
    )


def _normalize_text(text: str, limit: int = DEFAULT_CONTEXT_CHAR_LIMIT) -> str:
    compact = " ".join(text.split())
    if len(compact) <= limit:
        return compact

    # Preserve opening and ending context for better coverage in long PDFs.
    head_size = ceil(limit * 0.45)
    tail_size = ceil(limit * 0.35)
    mid_size = max(limit - head_size - tail_size, 0)
    mid_start = max((len(compact) // 2) - (mid_size // 2), 0)
    mid_end = mid_start + mid_size

    head = compact[:head_size]
    mid = compact[mid_start:mid_end] if mid_size else ""
    tail = compact[-tail_size:]
    return f"{head}\n\n[MIDDLE SECTION]\n{mid}\n\n[ENDING SECTION]\n{tail}"


def _extract_json(text: str) -> Any:
    text = text.strip()

    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*", "", text).strip()
        text = re.sub(r"```$", "", text).strip()

    if not text:
        raise ValueError("Model returned empty response.")

    start = text.find("[") if "[" in text else text.find("{")
    end = max(text.rfind("]"), text.rfind("}"))

    if start == -1 or end == -1:
        raise ValueError("Could not parse structured response from model.")

    return json.loads(text[start : end + 1])


def _call_gemini(prompt: str, temperature: float = 0.3, max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS) -> str:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is missing in .env")

    import google.generativeai as genai

    genai.configure(api_key=api_key)
    model_name = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
    model = genai.GenerativeModel(model_name)
    response = model.generate_content(
        prompt,
        generation_config={"temperature": temperature, "max_output_tokens": max_output_tokens},
    )
    return (response.text or "").strip()


def _call_openai(prompt: str, temperature: float = 0.3, max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS) -> str:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is missing in .env")

    from openai import OpenAI

    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    client = OpenAI(api_key=api_key)
    response = client.responses.create(
        model=model,
        input=prompt,
        temperature=temperature,
        max_output_tokens=max_output_tokens,
    )
    return (response.output_text or "").strip()


def _generate(
    prompt: str,
    temperature: float = 0.3,
    max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS,
    provider_override: str | None = None,
) -> str:
    provider = (provider_override or os.getenv("AI_PROVIDER", "gemini")).lower()

    if provider == "gemini":
        return _call_gemini(
            prompt,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )
    if provider == "openai":
        return _call_openai(
            prompt,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )

    raise RuntimeError("AI_PROVIDER must be either 'gemini' or 'openai'.")


def _generate_with_provider_chain(
    prompt: str,
    temperature: float,
    max_output_tokens: int,
    preferred_provider: str,
) -> str:
    provider_chain: List[str] = []
    for provider in [preferred_provider, os.getenv("AI_PROVIDER", "gemini").lower(), "openai", "gemini"]:
        if provider not in provider_chain:
            provider_chain.append(provider)

    for provider in provider_chain:
        try:
            return _generate(
                prompt,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
                provider_override=provider,
            )
        except Exception:
            continue

    raise RuntimeError("No AI provider available for generation.")


def generate_summary(text: str) -> str:
    source = _normalize_text(text, limit=SUMMARY_CONTEXT_CHAR_LIMIT)
    preferred = os.getenv("SUMMARY_AI_PROVIDER", "openai").lower()

    chunks = _chunk_text(source, SUMMARY_CHUNK_CHAR_SIZE, SUMMARY_CHUNK_LIMIT)
    if not chunks:
        return _fallback_summary(source)

    if len(chunks) == 1:
        prompt = (
            "You are a high-precision academic study assistant. Create an accurate, detailed, and concise summary from notes. "
            "Do not invent facts beyond notes. Use this structure:\n"
            "1) Core Concepts\n2) Definitions\n3) Important Processes/Frameworks\n"
            "4) High-Yield Revision Points\n5) Short Recap\n\n"
            f"Notes:\n{chunks[0]}"
        )
        try:
            return _generate_with_provider_chain(
                prompt=prompt,
                temperature=0.15,
                max_output_tokens=SUMMARY_MAX_OUTPUT_TOKENS,
                preferred_provider=preferred,
            )
        except Exception:
            return _fallback_summary(source)

    chunk_summaries: List[str] = []
    for idx, chunk in enumerate(chunks, start=1):
        chunk_prompt = (
            "Summarize this part of study notes accurately for exam preparation. "
            "Capture key concepts, definitions, and important facts in concise bullets. "
            "Do not add outside information.\n\n"
            f"Chunk {idx}/{len(chunks)}:\n{chunk}"
        )
        try:
            partial = _generate_with_provider_chain(
                prompt=chunk_prompt,
                temperature=0.1,
                max_output_tokens=min(1800, SUMMARY_MAX_OUTPUT_TOKENS),
                preferred_provider=preferred,
            )
        except Exception:
            partial = _fallback_summary(chunk)
        chunk_summaries.append(f"Chunk {idx} Summary:\n{partial}")

    synthesis_prompt = (
        "You are an expert summarizer. Combine chunk summaries into one accurate and detailed final summary. "
        "Keep this structure and avoid repetition:\n"
        "1) Core Concepts\n2) Definitions\n3) Processes/Frameworks\n"
        "4) High-Yield Revision Points\n5) Possible Exam Angles\n6) Quick Recap.\n"
        "Use only provided chunk summaries.\n\n"
        f"Chunk Summaries:\n{chr(10).join(chunk_summaries)}"
    )
    try:
        return _generate_with_provider_chain(
            prompt=synthesis_prompt,
            temperature=0.15,
            max_output_tokens=SUMMARY_MAX_OUTPUT_TOKENS,
            preferred_provider=preferred,
        )
    except Exception:
        return _fallback_summary(source)


def generate_flashcards(text: str, count: int = 5) -> List[Dict[str, str]]:
    source = _normalize_text(text)
    prompt = (
        "Create high-quality revision flashcards from the study notes. "
        f"Return exactly {count} items as valid JSON array. "
        "Each item must have keys: question, answer. Questions should test understanding, not only memorization. "
        "No extra text outside JSON.\n\n"
        f"Notes:\n{source}"
    )
    try:
        response = _generate(
            prompt,
            temperature=0.3,
            max_output_tokens=FLASHCARDS_MAX_OUTPUT_TOKENS,
        )
        parsed = _extract_json(response)

        if not isinstance(parsed, list):
            raise ValueError("Flashcard response is not a JSON list.")

        cards: List[Dict[str, str]] = []
        for item in parsed[:count]:
            q = str(item.get("question", "")).strip()
            a = str(item.get("answer", "")).strip()
            if q and a:
                cards.append({"question": q, "answer": a})
        return cards or _fallback_flashcards(source, count=count)
    except Exception:
        return _fallback_flashcards(source, count=count)


def generate_quiz(text: str, count: int = 5) -> List[Dict[str, str]]:
    source = _normalize_text(text)
    prompt = (
        "Generate a strong practice quiz from the study notes. "
        f"Return exactly {count} items as valid JSON array. "
        "Each item must have keys: question, answer. Mix conceptual and application-based questions. "
        "No extra text outside JSON.\n\n"
        f"Notes:\n{source}"
    )
    try:
        response = _generate(
            prompt,
            temperature=0.3,
            max_output_tokens=QUIZ_MAX_OUTPUT_TOKENS,
        )
        parsed = _extract_json(response)

        if not isinstance(parsed, list):
            raise ValueError("Quiz response is not a JSON list.")

        quiz_items: List[Dict[str, str]] = []
        for item in parsed[:count]:
            q = str(item.get("question", "")).strip()
            a = str(item.get("answer", "")).strip()
            if q and a:
                quiz_items.append({"question": q, "answer": a})
        return quiz_items or _fallback_quiz(source, count=count)
    except Exception:
        return _fallback_quiz(source, count=count)


def answer_question(text: str, question: str) -> str:
    source = _normalize_text(text, limit=ASK_CONTEXT_CHAR_LIMIT)
    is_multi_question = _is_answer_all_questions_prompt(question)

    if is_multi_question:
        prompt = _build_answer_all_prompt(text, question)
    else:
        prompt = (
            "You are a high-precision academic tutor. Answer the student question in detailed exam style using only notes. "
            "Provide structure: Intro, Core Explanation, Key Points, Example/Application, Short Conclusion. "
            "If data is missing in notes, explicitly mention the missing part.\n\n"
            f"Notes:\n{source}\n\n"
            f"Question: {question}"
        )

    preferred = os.getenv("ASK_AI_PROVIDER", "openai").lower()
    provider_chain: List[str] = []
    for provider in [preferred, os.getenv("AI_PROVIDER", "gemini").lower(), "openai", "gemini"]:
        if provider not in provider_chain:
            provider_chain.append(provider)

    for provider in provider_chain:
        try:
            return _generate(
                prompt,
                temperature=0.2,
                max_output_tokens=ANSWER_MAX_OUTPUT_TOKENS,
                provider_override=provider,
            )
        except Exception:
            continue

    if is_multi_question:
        return _fallback_answer_all_questions(text, question)

    return _fallback_answer(source, question)
