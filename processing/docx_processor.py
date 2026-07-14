import docx
import hashlib
from processing.ocr_processor import ocr_worker
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

def extract_text_from_docx(docx_file_or_bytes):
    if isinstance(docx_file_or_bytes, bytes):
        docx_file = BytesIO(docx_file_or_bytes)
    else:
        docx_file = docx_file_or_bytes
        
    doc = docx.Document(docx_file)
    
    # Pass 1: Collect unique image blobs with deduplication
    unique_images_blobs = []
    seen_hashes = {} 
    
    for rel in doc.part.rels.values():
        # Check both target_ref and reltype for image signatures
        if "image" in rel.target_ref.lower() or "image" in rel.reltype.lower():
            try:
                img_bytes = rel.target_part.blob
                img_hash = hashlib.md5(img_bytes).hexdigest()
                # Check dimensions for filtering if possible, but at least deduplicate
                if img_hash not in seen_hashes and len(unique_images_blobs) < 50:
                    seen_hashes[img_hash] = len(unique_images_blobs)
                    unique_images_blobs.append(img_bytes)
            except:
                continue

    # Parallel OCR
    with ThreadPoolExecutor(max_workers=5) as executor:
        ocr_results = list(executor.map(ocr_worker, unique_images_blobs))

    # Filter out empty results (small/icons)
    valid_indices = [i for i, res in enumerate(ocr_results) if res and res.strip()]
    
    # Map original indices to their new positions in the returned images list
    index_map = {old_idx: new_idx for new_idx, old_idx in enumerate(valid_indices)}

    # Build the text
    content_output = []
    content_output.append("\n--- BEGIN DOCUMENT ---")
    
    # Extract from headers
    for section in doc.sections:
        for para in section.header.paragraphs:
            if para.text.strip():
                content_output.append(f"[HEADER] {para.text}")
    
    # Extract from main paragraphs
    for para in doc.paragraphs:
        if para.text.strip():
            content_output.append(para.text)
            
    # Extract from tables
    for table in doc.tables:
        content_output.append("\n[TABLE START]")
        for row in table.rows:
            row_text = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_text:
                content_output.append(" | ".join(row_text))
        content_output.append("[TABLE END]\n")

    # Extract from footers
    for section in doc.sections:
        for para in section.footer.paragraphs:
            if para.text.strip():
                content_output.append(f"[FOOTER] {para.text}")
    
    # Add tags at the end of text content
    content_output.append("\n--- DOCUMENT VISUALS ---")
    for old_idx in valid_indices:
        new_idx = index_map[old_idx]
        content_output.append(f"\n[DOCUMENT VISUAL DETECTED: !!IMAGE_ID_{new_idx}_LOC_Doc_Image_{new_idx}!!]\n")
        
    content_output.append("--- END DOCUMENT ---\n")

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
