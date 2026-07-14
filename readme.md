# LUMORA – AI Document Processing & Summarization System

LUMORA is an AI-powered document processing application built with Streamlit that enables users to upload documents and images, extract text, generate summaries, and ask questions based on the uploaded content. The application combines OCR and Large Language Models to provide an intelligent document interaction experience.

---

## Features

- Upload and process PDF, DOCX, PPTX, XLSX, TXT, and image files
- Extract text from documents and scanned images
- OCR support using Tesseract
- AI-powered document summarization
- Ask questions based on uploaded documents
- Interactive and user-friendly Streamlit interface
- Support for multiple document formats

---

## Tech Stack

- Python
- Streamlit
- Groq API
- PyMuPDF
- pytesseract
- OpenCV
- python-docx
- pandas
- CSS

---

## Project Structure

```
LUMORA
│── app.py
│── styles/
│     └── main.css
│── processing/
│     ├── pdf_processor.py
│     ├── docx_processor.py
│     ├── excel_processor.py
│     ├── ppt_processor.py
│     ├── ocr_processor.py
│     ├── summarizer.py
│     ├── qa_engine.py
│     └── studio_engine.py
│── requirements.txt
│── README.md
```

---

## Installation

Clone the repository:

```bash
git clone https://github.com/varshini843/Text-Image.git
```

Navigate to the project directory:

```bash
cd Text-Image
```

Install the required dependencies:

```bash
pip install -r requirements.txt
```

Run the application:

```bash
streamlit run app.py
```

---

## Environment Variables

Create a `.env` file in the project directory and add your Groq API key:

```env
GROQ_API_KEY=your_api_key_here
```

---

## Workflow

1. Upload one or more supported documents or images.
2. The application extracts text using document parsers and OCR.
3. The extracted content is processed and summarized.
4. Users can ask questions related to the uploaded documents.
5. Responses are generated using the Groq Large Language Model.

---

## Supported File Formats

- PDF
- DOCX
- PPTX
- XLSX
- TXT
- PNG
- JPG
- JPEG

---

## Future Enhancements

- Multi-language document support
- Voice-based interaction
- Cloud deployment
- Chat history
- Vector database integration
- Advanced document analytics

---

## Author

**Varshini G**

B.Tech – Computer Science and Business Systems (CSBS)
