import fitz

def extract_text_from_pdf(pdf_file_or_bytes):
    if isinstance(pdf_file_or_bytes, bytes):
        pdf_bytes = pdf_file_or_bytes
    else:
        pdf_bytes = pdf_file_or_bytes.read()

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    text = ""
    for page in doc:
        text += page.get_text()
    return text, pdf_bytes
