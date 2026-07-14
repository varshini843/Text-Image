import os
from dotenv import load_dotenv
# Load environment variables at the very beginning
load_dotenv()

import streamlit as st
import hashlib
from io import BytesIO

from processing.pdf_processor import extract_text_from_pdf
from processing.ocr_processor import extract_ocr_from_pdf, extract_text_from_image
from processing.docx_processor import extract_text_from_docx
from processing.excel_processor import extract_text_from_excel
from processing.ppt_processor import extract_text_from_ppt
from processing.summarizer import generate_summary
from processing.qa_engine import ask_question
from processing.studio_engine import run_studio_tool

# PAGE CONFIG
st.set_page_config(
    page_title="LUMORA",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# LOAD CSS
with open("styles/main.css") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

# SESSION STATE
if "sources" not in st.session_state:
    st.session_state.sources = []

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

if "summary_length" not in st.session_state:
    st.session_state.summary_length = "Medium"

if "custom_summary_prompt" not in st.session_state:
    st.session_state.custom_summary_prompt = ""

if "processed_files" not in st.session_state:
    st.session_state.processed_files = {} # Now a dict: file_id -> hash or metadata

if "session_images" not in st.session_state:
    st.session_state.session_images = []

if "processing_queue" not in st.session_state:
    st.session_state.processing_queue = []

# HELPERS
def get_file_hash(file_bytes):
    return hashlib.md5(file_bytes).hexdigest()

def add_source(name, content=None, type="text", images=None, size="N/A", state="Pending"):
    # Unique ID based on name
    source_id = name
    img_offset = len(st.session_state.session_images)
    
    # If it's pure text/note, it's Ready immediately
    if type == "text" and state == "Pending":
        state = "Ready"

    for source in st.session_state.sources:
        if source["id"] == source_id:
            if content is not None: source["content"] = content
            source["type"] = type
            if images is not None:
                source["img_offset"] = img_offset
                source["img_count"] = len(images)
                st.session_state.session_images.extend(images)
            source["size"] = size
            source["state"] = state
            return
            
    st.session_state.sources.append({
        "id": source_id,
        "name": name, 
        "content": content if content else "", 
        "type": type, 
        "img_offset": img_offset if images else 0,
        "img_count": len(images) if images else 0,
        "size": size,
        "state": state,
        "selected": True
    })
    if images:
        st.session_state.session_images.extend(images)

def remove_source(source_id):
    st.session_state.sources = [s for s in st.session_state.sources if s["id"] != source_id]
    # Keep in processed_files so it's not immediately re-added if still in uploader
    st.rerun()

def clear_all_sources():
    st.session_state.sources = []
    # We don't clear processed_files here to avoid immediate re-add from uploader
    st.rerun()

def process_source_tags(content, offset):
    import re
    def shift_tag(match):
        img_id = int(match.group(1))
        loc = match.group(2)
        return f"\n<VISUAL_BLOCK index=\"{img_id + offset}\" source_location=\"{loc}\">\n"
    
    def shift_analysis(match):
        img_id = int(match.group(1))
        return f"\n[REFERENCE: ANALYSIS FOR IMAGE {img_id + offset}]:\n"
    
    # Shift placement tags (handles both old and new formats)
    content = re.sub(r"\[(?:SLIDE|DOCUMENT) VISUAL DETECTED: !!IMAGE_ID_(\d+)_LOC_([a-zA-Z0-9_ ]+)!!\]", shift_tag, content)
    content = re.sub(r"!!IMAGE_ID_(\d+)_LOC_([a-zA-Z0-9_ ]+)!!", shift_tag, content)
    # Shift analysis section labels (handles both old and new formats)
    content = re.sub(r"\[(?:REFERENCE: )?ANALYSIS FOR IMAGE (\d+)\]:", shift_analysis, content)
    
    return content

def get_all_context():
    global_context = ""
    for s in st.session_state.sources:
        if s["state"] != "Ready" or not s.get("selected", True):
            continue
        content = s["content"]
        offset = s.get("img_offset", 0)
        shifted_content = process_source_tags(content, offset)
        global_context += f"--- SOURCE: {s['name']} ---\n{shifted_content}\n--- END SOURCE: {s['name']} ---\n\n"
    return global_context

# LAYOUT
left, center, right = st.columns([1, 2.5, 1], gap="medium")

# LEFT PANEL: SOURCES
with left:
    cols_title = st.columns([0.7, 0.3])
    with cols_title[0]:
        st.markdown("<h3 class='panel-title'>Sources</h3>", unsafe_allow_html=True)
    with cols_title[1]:
        if st.session_state.sources:
            if st.button("🗑️ All", help="Clear all sources"):
                clear_all_sources()
    
    with st.expander("+ Add Source", expanded=False):
        uploaded_files = st.file_uploader("Upload Sources", type=["pdf", "png", "jpg", "jpeg", "docx", "xlsx", "pptx"], accept_multiple_files=True, label_visibility="collapsed")
        
        if uploaded_files:
            for uploaded_file in uploaded_files:
                file_id = uploaded_file.name
                if not any(s['id'] == file_id for s in st.session_state.sources):
                    # Initial "Uploading" state
                    bytes_size = uploaded_file.size
                    if bytes_size < 1024: size_str = f"{bytes_size} B"
                    elif bytes_size < 1024 * 1024: size_str = f"{bytes_size/1024:.1f} KB"
                    else: size_str = f"{bytes_size/(1024*1024):.1f} MB"
                    
                    add_source(file_id, None, "doc", None, size_str, "Uploading")
                    st.rerun()

    # PROCESSING LOOP (Non-blocking-ish)
    for source in st.session_state.sources:
        if source["state"] in ["Uploading", "Processing"]:
            file_id = source["id"]
            # Find the uploaded file object from the uploader state
            uploaded_file = next((f for f in uploaded_files if f.name == file_id), None) if uploaded_files else None
            
            if not uploaded_file:
                source["state"] = "Error (File missing)"
                continue

            # Check cache
            file_bytes = uploaded_file.getvalue()
            file_hash = get_file_hash(file_bytes)
            
            if file_hash in st.session_state.processed_files:
                # Restore from cache
                cached_data = st.session_state.processed_files[file_hash]
                source["content"] = cached_data["content"]
                source["type"] = cached_data["type"]
                source["state"] = "Ready"
                # Handle images if cached
                if cached_data.get("images"):
                    source["img_offset"] = len(st.session_state.session_images)
                    source["img_count"] = len(cached_data["images"])
                    st.session_state.session_images.extend(cached_data["images"])
                st.rerun()

            # Real processing
            source["state"] = "Processing"
            with st.spinner(f"Processing {file_id}..."):
                try:
                    name = uploaded_file.name
                    file_type = uploaded_file.type
                    images = []
                    
                    if file_type == "application/pdf":
                        full_text, images = extract_ocr_from_pdf(file_bytes)
                    elif file_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
                        full_text, images = extract_text_from_docx(file_bytes)
                    elif file_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet":
                        full_text, images = extract_text_from_excel(file_bytes)
                    elif file_type == "application/vnd.openxmlformats-officedocument.presentationml.presentation":
                        full_text, images = extract_text_from_ppt(file_bytes)
                    elif "image" in file_type:
                        ocr_text = extract_text_from_image(file_bytes)
                        images = [file_bytes]
                        full_text = (
                            f"!!IMAGE_ID_0_LOC_Image_Source!!\n"
                            f"\n--- DOCUMENT VISUAL ANALYSIS SECTION ---\n"
                            f"[ANALYSIS FOR IMAGE 0]:\n{ocr_text if ocr_text.strip() else 'Visual source image.'}\n"
                            f"--- END OF VISUAL ANALYSIS ---\n"
                        )
                    else:
                        full_text = uploaded_file.read().decode("utf-8", errors="ignore")
                        images = []

                    # Update source
                    source["content"] = full_text
                    source["type"] = "pdf" if file_type == "application/pdf" else ("image" if "image" in file_type else "doc")
                    if images:
                        source["img_offset"] = len(st.session_state.session_images)
                        source["img_count"] = len(images)
                        st.session_state.session_images.extend(images)
                    source["state"] = "Ready"
                    
                    # Cache result
                    st.session_state.processed_files[file_hash] = {
                        "content": full_text,
                        "type": source["type"],
                        "images": images
                    }
                    
                    st.toast(f"✅ {name} ready", icon="📄")
                    st.rerun()
                except Exception as e:
                    source["state"] = f"Error: {str(e)}"
                    st.rerun()

        
    st.markdown("<div class='sources-container'>", unsafe_allow_html=True)
    for i, source in enumerate(st.session_state.sources):
        icon = "📄" if source["type"] == "pdf" else ("🖼️" if source["type"] == "image" else "📝")
        
        # Source Card with selection, removal, size, and regeneration
        cols = st.columns([0.1, 0.15, 0.45, 0.15, 0.15])
        with cols[0]:
            source["selected"] = st.checkbox("", value=source.get("selected", True), key=f"sel_{source['id']}", label_visibility="collapsed")
        with cols[1]:
            st.markdown(f"<div style='font-size: 1.5em; padding-top: 5px;'>{icon}</div>", unsafe_allow_html=True)
        with cols[2]:
            st.markdown(f"**{source['name']}**")
            st.markdown(f"<div style='font-size: 0.8em; color: #888;'>{source['size']} • {source['state']}</div>", unsafe_allow_html=True)
        with cols[3]:
            if st.button("📝", key=f"sum_{source['id']}", help="Summarize Source"):
                with st.spinner(f"Summarizing {source['name']}..."):
                    # Detect if it's an image-rich source
                    is_img = source["type"] == "image" or "!!IMAGE_ID_" in source["content"]
                    
                    # Process tags so summarizer can see <VISUAL_BLOCK>
                    processed_content = process_source_tags(source["content"], source.get("img_offset", 0))
                    
                    img_bytes = None
                    if source["type"] == "image" and source.get("img_count", 0) > 0:
                        img_bytes = st.session_state.session_images[source["img_offset"]]
                    
                    summary = generate_summary(processed_content, length=st.session_state.summary_length, is_image=is_img, image_bytes=img_bytes, custom_prompt=st.session_state.custom_summary_prompt)
                    
                    st.session_state.chat_history.append({
                        "role": "assistant", 
                        "message": summary
                    })
                    st.rerun()
        with cols[4]:
            if st.button("🗑️", key=f"del_{source['id']}", help="Remove source"):
                remove_source(source['id'])
        st.markdown("<hr style='margin: 5px 0; border-color: #333;'>", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

# CENTER PANEL: CHAT / WORKSPACE
with center:
    st.markdown("<h3 class='panel-title'>Chat</h3>", unsafe_allow_html=True)
    
    # Chat Display
    chat_container = st.container(height=600, border=False)
    with chat_container:
        if not st.session_state.chat_history:
            st.markdown("""
            <div class='welcome-screen'>
                <h1>Let's start your notebook...</h1>
                <p>Upload sources or paste notes to get started. I can help you understand, create, or make progress on something new.</p>
                <div class='welcome-grid'>
                    <div class='welcome-card'>Start a project</div>
                    <div class='welcome-card'>Learn something</div>
                    <div class='welcome-card'>Create a podcast</div>
                </div>
            </div>
            """, unsafe_allow_html=True)
        
        for chat_msg in st.session_state.chat_history:
            role = chat_msg["role"]
            message = chat_msg["message"]
            
            if role == "user":
                st.markdown(f"<div class='chat-msg user-msg'>{message}</div>", unsafe_allow_html=True)
            else:
                st.markdown("<div class='chat-msg ai-msg'>", unsafe_allow_html=True)
                
                # Handle images: extract unique refs and show at top
                import re
                
                # Find all unique image references
                img_refs = re.findall(r"\[IMG_REF\s*:\s*(?:IMG_)?(\d+)\s*\]", message, re.IGNORECASE)
                unique_img_indices = []
                for idx_str in img_refs:
                    idx = int(idx_str)
                    if idx not in unique_img_indices:
                        unique_img_indices.append(idx)
                
                # Display unique images once at the top
                for idx in unique_img_indices:
                    if idx < len(st.session_state.session_images):
                        st.image(st.session_state.session_images[idx], use_container_width=True)

                # Split message for text and mermaid (skip rendering image tags in-line)
                parts = re.split(r"(\[IMG_REF\s*:\s*(?:IMG_)?\d+\s*\]|```mermaid[\s\S]*?```)", message, flags=re.IGNORECASE)
                
                for part in parts:
                    img_match = re.search(r"\[IMG_REF\s*:\s*(?:IMG_)?(\d+)\s*\]", part, re.IGNORECASE)
                    mermaid_match = re.match(r"```mermaid\s*([\s\S]*?)```", part)
                    
                    if img_match:
                        # Already rendered at top, skip in-line rendering
                        continue
                    elif mermaid_match:
                        # Render Mermaid Diagram
                        mermaid_code = mermaid_match.group(1)
                        html_code = f"""
                        <div class="mermaid">
                        {mermaid_code}
                        </div>
                        <script type="module">
                            import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.esm.min.mjs';
                            mermaid.initialize({{ startOnLoad: true, theme: 'dark' }});
                        </script>
                        """
                        st.components.v1.html(html_code, height=400, scrolling=True)
                    else:
                        st.markdown(part)
                st.markdown("</div>", unsafe_allow_html=True)

    # Unified Input
    prompt = st.chat_input("Ask a question or paste notes...")
    
    if prompt:
        # Check if it looks like a "note" (long text)
        if len(prompt) > 300:
            add_source(f"Note {len(st.session_state.sources)+1}", prompt, "text")
            st.session_state.chat_history.append({"role": "user", "message": f"*(Added as source)*: {prompt[:100]}..."})
            response = "I've added that text to your sources. What would you like me to do with it?"
        else:
            st.session_state.chat_history.append({"role": "user", "message": prompt})
            with st.spinner("Thinking..."):
                context = get_all_context()
                response = ask_question(context, prompt, st.session_state.chat_history[:-1])
        
        st.session_state.chat_history.append({"role": "assistant", "message": response})
        st.rerun()

# RIGHT PANEL: STUDIO
with right:
    st.markdown("<h3 class='panel-title'>Studio</h3>", unsafe_allow_html=True)
    
    st.session_state.summary_length = st.select_slider(
        "Summary Length",
        options=["Short", "Medium", "Long"],
        value=st.session_state.summary_length if st.session_state.summary_length in ["Short", "Medium", "Long"] else "Medium"
    )
    
    st.session_state.custom_summary_prompt = st.text_input(
        "Custom Summary Focus",
        value=st.session_state.custom_summary_prompt,
        placeholder="e.g., Focus on technical specs, find dates...",
        help="Optional: Tell the AI what to prioritize in summaries."
    )
    
    st.divider()
    
    tools = [
        {"name": "Mind Map", "icon": "🧠", "color": "#8b5cf6"},
        {"name": "Notes", "icon": "📝", "color": "#3b82f6"},
        {"name": "Reports", "icon": "📊", "color": "#10b981"},
        {"name": "Quiz", "icon": "🎯", "color": "#f59e0b"},
        {"name": "Flashcards", "icon": "📚", "color": "#ef4444"},
        {"name": "Infographic", "icon": "🎨", "color": "#ec4899"}
    ]
    
    for tool in tools:
        if st.button(f"{tool['icon']} {tool['name']}", key=f"tool_{tool['name']}", use_container_width=True):
            if not st.session_state.sources:
                st.error("Please add a source first!")
            else:
                with st.spinner(f"Generating {tool['name']}..."):
                    context = get_all_context()
                    result = run_studio_tool(tool["name"], context)
                    
                    st.session_state.chat_history.append({
                        "role": "assistant", 
                        "message": f"## {tool['icon']} {tool['name']}\n\n{result}"
                    })
                    st.rerun()
