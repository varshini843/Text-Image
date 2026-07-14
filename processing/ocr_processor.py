import os
from dotenv import load_dotenv
import google.generativeai as genai
import base64
import hashlib
import fitz
from PIL import Image
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor

# Load environment variables
load_dotenv()

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

def ocr_worker(image_bytes):
    try:
        image = Image.open(BytesIO(image_bytes))
        # Ignore small icons, logos, or decorative elements
        if image.width < 60 or image.height < 60:
            return ""
            
        model = genai.GenerativeModel('gemini-3.1-flash-lite')
        vision_image = Image.open(BytesIO(image_bytes))

        # Combined prompt for accurate extraction and transcription
        prompt = """Perform a high-fidelity extraction of all content in this image.
        
        INSTRUCTIONS:
        1. TEXT CONTENT: Transcribe ALL text verbatim. Maintain the layout and structure as much as possible. Do not summarize; provide the exact text.
        2. VISUAL ELEMENTS: If the image contains diagrams, charts, or photos, describe them technically and concisely (e.g., "Line chart showing X vs Y", "Photo of a laboratory setting").
        3. FORMATTING: 
           - Use [TEXT_TRANSCRIPTION] for verbatim text.
           - Use [VISUAL_DESCRIPTION] for descriptions of non-text elements.
        
        FINAL INSTRUCTION: Your goal is to provide the raw information for a research notebook. Accuracy is paramount. Do not add AI commentary."""

        try:
            response = model.generate_content([prompt, vision_image])
            return response.text.strip()
        except Exception as e:
            return f"Visual data extracted (Limited analysis due to API: {str(e)})"
            
    except Exception as e:
        return f"Visual data (Processing error: {str(e)})"

def extract_ocr_from_pdf(pdf_file_or_bytes):
    unique_images_blobs = []
    seen_images = {} # key: (hash, width, height)
    
    if isinstance(pdf_file_or_bytes, bytes):
        pdf_bytes = pdf_file_or_bytes
    else:
        pdf_bytes = pdf_file_or_bytes.read()
        
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")

    for page in doc:
        images = page.get_images(full=True)
        for img in images:
            xref = img[0]
            base_image = doc.extract_image(xref)
            image_bytes = base_image["image"]
            
            # More aggressive deduplication: hash + dimensions
            img_hash = hashlib.md5(image_bytes).hexdigest()
            width, height = base_image["width"], base_image["height"]
            img_key = (img_hash, width, height)

            if img_key not in seen_images and len(unique_images_blobs) < 50:
                seen_images[img_key] = len(unique_images_blobs)
                unique_images_blobs.append(image_bytes)

    with ThreadPoolExecutor(max_workers=5) as executor:
        ocr_results = list(executor.map(ocr_worker, unique_images_blobs))

    # Filter out empty results from small/ignored images
    valid_indices = [i for i, res in enumerate(ocr_results) if res and res.strip()]
    
    # Map original indices to their new positions in the returned images list
    index_map = {old_idx: new_idx for new_idx, old_idx in enumerate(valid_indices)}

    full_text_list = []
    for i, page in enumerate(doc):
        p_num = i + 1
        full_text_list.append(f"\n=== PAGE {p_num} ===")
        full_text_list.append(page.get_text())

        images = page.get_images(full=True)
        for img in images:
            xref = img[0]
            base_image = doc.extract_image(xref)
            image_bytes = base_image["image"]
            img_hash = hashlib.md5(image_bytes).hexdigest()
            width, height = base_image["width"], base_image["height"]
            img_key = (img_hash, width, height)

            if img_key in seen_images:
                old_idx = seen_images[img_key]
                if old_idx in index_map:
                    new_idx = index_map[old_idx]
                    # Just the tag for placement reference
                    full_text_list.append(f"\n!!IMAGE_ID_{new_idx}_LOC_Page {p_num}!!\n")
        
        full_text_list.append(f"=== END OF PAGE {p_num} ===\n")
    
    # Final output assembly
    final_output = []
    
    # Visual Reference Library at the TOP for better visibility
    final_output.append("\n--- DOCUMENT VISUAL ANALYSIS SECTION (REFERENCE LIBRARY) ---")
    for old_idx in valid_indices:
        new_idx = index_map[old_idx]
        final_output.append(f"\n[REFERENCE: ANALYSIS FOR IMAGE {new_idx}]:\n{ocr_results[old_idx]}\n")
    final_output.append("--- END OF VISUAL REFERENCE LIBRARY ---\n\n")
    
    final_output.extend(full_text_list)
    
    return "".join(final_output), [unique_images_blobs[i] for i in valid_indices]

def extract_text_from_image(image_file_or_bytes):
    if isinstance(image_file_or_bytes, bytes):
        image_bytes = image_file_or_bytes
    else:
        image_bytes = image_file_or_bytes.read()
    return ocr_worker(image_bytes)
