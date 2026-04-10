import PyPDF2


def extract_text_from_pdf(pdf_path: str) -> str:
    text_parts = []

    with open(pdf_path, "rb") as pdf_file:
        reader = PyPDF2.PdfReader(pdf_file)
        for page in reader.pages:
            text_parts.append(page.extract_text() or "")

    return "\n".join(text_parts).strip()


def extract_text_from_pdf_file(file_obj) -> str:
    text_parts = []

    if hasattr(file_obj, "seek"):
        file_obj.seek(0)

    reader = PyPDF2.PdfReader(file_obj)
    for page in reader.pages:
        text_parts.append(page.extract_text() or "")

    if hasattr(file_obj, "seek"):
        file_obj.seek(0)

    return "\n".join(text_parts).strip()
