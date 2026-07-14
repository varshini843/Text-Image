from pptx import Presentation
from io import BytesIO
import hashlib
from processing.ocr_processor import ocr_worker
from concurrent.futures import ThreadPoolExecutor

def extract_text_from_ppt(ppt_file_or_bytes):
    if isinstance(ppt_file_or_bytes, bytes):
        ppt_file = BytesIO(ppt_file_or_bytes)
    else:
        ppt_file = ppt_file_or_bytes
        
    prs = Presentation(ppt_file)
    
    # Pass 1: Collect unique image blobs
    unique_images_blobs = []
    seen_hashes = {}
    
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.shape_type == 13: # Picture
                img_bytes = shape.image.blob
                img_hash = hashlib.md5(img_bytes).hexdigest()
                if img_hash not in seen_hashes and len(unique_images_blobs) < 50:
                    seen_hashes[img_hash] = len(unique_images_blobs)
                    unique_images_blobs.append(img_bytes)

    # Parallel OCR
    with ThreadPoolExecutor(max_workers=5) as executor:
        ocr_results = list(executor.map(ocr_worker, unique_images_blobs))

    # Filter out empty results
    valid_indices = [i for i, res in enumerate(ocr_results) if res and res.strip()]
    index_map = {old_idx: new_idx for new_idx, old_idx in enumerate(valid_indices)}

    # Content Pass
    content_output = []
    for i, slide in enumerate(prs.slides):
        s_num = i + 1
        content_output.append(f"\n=== SLIDE {s_num} ===")
        
        if slide.shapes.title:
            content_output.append(f"TITLE: {slide.shapes.title.text}")

        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text.strip() and shape != slide.shapes.title:
                content_output.append(shape.text)
            
            if shape.shape_type == 13: # Picture
                img_bytes = shape.image.blob
                img_hash = hashlib.md5(img_bytes).hexdigest()
                if img_hash in seen_hashes:
                    old_idx = seen_hashes[img_hash]
                    if old_idx in index_map:
                        new_idx = index_map[old_idx]
                        content_output.append(f"\n!!IMAGE_ID_{new_idx}_LOC_Slide {s_num}!!\n")
                    
        content_output.append(f"=== END OF SLIDE {s_num} ===\n")

    # Final output assembly
    final_output = []
    
    # Visual Reference Library at the TOP
    final_output.append("\n--- DOCUMENT VISUAL ANALYSIS SECTION (REFERENCE LIBRARY) ---")
    for old_idx in valid_indices:
        new_idx = index_map[old_idx]
        final_output.append(f"\n[REFERENCE: ANALYSIS FOR IMAGE {new_idx}]:\n{ocr_results[old_idx]}\n")
    final_output.append("--- END OF VISUAL REFERENCE LIBRARY ---\n\n")
    
    final_output.append("\n".join(content_output))

    return "".join(final_output), [unique_images_blobs[i] for i in valid_indices]
