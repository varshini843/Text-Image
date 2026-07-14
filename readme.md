# Repository Guidelines

## Project Structure & Module Organization
This is a Streamlit-based document processing and Q&A application named **LUMORA**. The project is organized into a main application entry point and a dedicated processing module.

- **`.\app.py`**: The primary entry point for the Streamlit application. It manages session state, UI layout, and orchestrates the document processing workflow.
- **`.\processing\`**: Contains specialized modules for handling different file types and AI-driven tasks.
    - **`.\processing\pdf_processor.py`**: Extracts text from PDF files using `PyMuPDF`.
    - **`.\processing\docx_processor.py`**, **`.\processing\excel_processor.py`**, **`.\processing\ppt_processor.py`**: Handle text extraction for DOCX, XLSX, and PPTX formats.
    - **`.\processing\ocr_processor.py`**: Implements OCR using `Tesseract` for local extraction and `Groq Vision API` for advanced visual analysis and layout understanding.
    - **`.\processing\summarizer.py`**: Logic for generating document summaries.
    - **`.\processing\qa_engine.py`**: Core engine for answering questions based on processed sources.
    - **`.\processing\studio_engine.py`**: Manages advanced tools and integrations.
- **`.\styles\`**: Contains **`.\styles\main.css`** for custom application styling.

## Build, Test, and Development Commands
The application is built using Streamlit and requires several external libraries for document processing (e.g., `PyMuPDF`, `pytesseract`, `opencv-python`, `groq`).

- **Run Application**: `streamlit run app.py`

*Note: No formal build system or automated test suite is currently configured for this repository.*

## Coding Style & Naming Conventions
- **Naming**: Follow standard Python `snake_case` for functions and variable names.
- **Organization**: Logic is strictly separated into the `.\processing\` directory to keep `.\app.py` focused on UI and state management.
- **Environment**: API keys (like Groq) are currently hardcoded in modules (e.g., `.\processing\ocr_processor.py`), but should ideally be moved to environment variables or Streamlit secrets.

## Testing Guidelines
There are currently no automated tests in this repository. Manual verification via the Streamlit interface is the primary testing method.
