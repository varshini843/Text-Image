import os
from dotenv import load_dotenv
from groq import Groq
import google.generativeai as genai
from PIL import Image
from io import BytesIO
import base64

# Load environment variables
load_dotenv()

client = Groq(
    api_key=os.getenv("GROQ_API_KEY")
)

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

def generate_summary(text, length="Medium", is_image=False, image_bytes=None, custom_prompt=None):
    
    import re
    # Try to find the visual block index if it's an image-focused summary
    img_idx_match = re.search(r'<VISUAL_BLOCK index="(\d+)"', text)
    img_idx = img_idx_match.group(1) if img_idx_match else "0"

    length_configs = {
        "Short": {
            "instruction": "Provide a VERY CONCISE executive summary. Focus EXCLUSIVELY on the most critical findings and the 'Bottom Line Up Front' (BLUF). Use a few clear bullet points. STRICT WORD COUNT: 80-150 words.",
            "max_tokens": 400
        },
        "Medium": {
            "instruction": "Generate a BALANCED and structured report. Use thematic headers, extract key data points, and include important details. Provide a clear explanation of core concepts. STRICT WORD COUNT: 200-350 words.",
            "max_tokens": 800
        },
        "Long": {
            "instruction": "Conduct a DETAILED and exhaustive analysis. Provide in-depth coverage of concepts, granular details, examples, and nuanced conclusions. Use a clear hierarchy of headers and comprehensive sections. STRICT WORD COUNT: 500-800 words.",
            "max_tokens": 2000
        }
    }

    config = length_configs.get(length, length_configs["Medium"])
    
    custom_instruction = f"\nUSER-SPECIFIC FOCUS: {custom_prompt}\n" if custom_prompt else ""

    if is_image and image_bytes:
        try:
            model = genai.GenerativeModel('gemini-3.1-flash-lite') 
            
            # Identify image type and provide specific instructions
            image_analysis_prompt = """Analyze this image and determine its primary nature:
            A. TEXT_HEAVY: Screenshots, scanned notes, slides, posters, documents (primarily text-based).
            B. VISUAL_HEAVY: Natural photos, landscapes, people, objects, scenes, artistic works (visual scenery).
            C. MIXED: Flowcharts, diagrams, charts, graphs, infographics (structured visuals with text).
            
            Based on the type, provide a deep contextual summary.
            
            IF VISUAL_HEAVY (Photos/Scenery): Perform rich image captioning. Describe the environment, lighting, subjects, and atmosphere in detail. 
            IF TEXT_HEAVY (Documents/Screenshots): Extract the core message, key facts, and synthesize the information.
            IF MIXED (Diagrams/Infographics): Explain both the data/structure and the visual representation.
            
            STRUCTURE:
            **Image Type**: [Clear Category and Brief Description]
            **Key Findings**: [Primary data, text, or visual message]
            **Visual/Structural Detail**: [Visible components, layout, or environment details]
            **Summary**: [Comprehensive contextual summary]
            **Insights**: [If applicable, trends, implications, or deeper meaning]
            
            CRITICAL: Do not include any image tags or references like [IMG_REF:X]. Output MUST be text only."""
            
            text_context = f"\nPREVIOUS ANALYSIS DATA (FOR CONTEXT):\n{text[:10000]}\n" if text and text.strip() else ""
            
            image_user_prompt = f"""
            TASK: Conduct a {length} Visual Analysis.
            {custom_instruction}
            {text_context}
            
            STRICT LENGTH AND DEPTH REQUIREMENT:
            {config['instruction']}
            
            STRATEGY:
            - If it's a photo (VISUAL_HEAVY): Focus ENTIRELY on describing the scenery, subjects, and atmosphere. IGNORE any 'random' OCR text from the previous analysis if it seems like noise.
            - If it's text (TEXT_HEAVY): Focus on accurate synthesis of the written information.
            - If it's a diagram (MIXED): Balance the visual structure with the textual labels.
            
            IMPORTANT: You MUST adhere to the word count range specified in the requirement.
            """

            # Use PIL image for better reliability
            vision_image = Image.open(BytesIO(image_bytes))
            
            response = model.generate_content([image_analysis_prompt, image_user_prompt, vision_image])
            return response.text
        except Exception as e:
            # Fall back to text mode if Gemini fails
            is_image = False
            text = f"[Gemini Vision API unavailable, falling back to OCR analysis. Error: {str(e)}]\n\n{text}"

    # TEXT OR HYBRID MODE
    system_prompt = f"""You are a Senior Research Analyst.
    
    CORE DIRECTIVE:
    1. REFERENCE LIBRARY: The "DOCUMENT VISUAL ANALYSIS SECTION" at the START of the context is your REFERENCE LIBRARY. It contains detailed descriptions of images.
    2. ANALYSIS: Synthesize information from both the text and the reference library to create a cohesive report.
    3. NAVIGATION: Use the markers like === PAGE X === or === SLIDE X === to locate specific sections requested by the user.
    
    CRITICAL: Output MUST be text only. Do NOT include image tags like [IMG_REF:X] or any visual blocks. Do not include headers like '# Visual Analysis'."""

    user_prompt = f"""
    TASK: Generate a {length} high-fidelity report based on the provided content.
    {custom_instruction}
    
    STRICT LENGTH AND DEPTH REQUIREMENT:
    {config['instruction']}
    
    IMPORTANT: You MUST adhere to the word count range specified above. If the summary is too short or too long, it will be rejected.

    ---
    DOCUMENT CONTENT (Including Visual Descriptions):
    {text[:120000]}
    ---
    """

    models = ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"]
    
    for model in models:
        try:
            completion = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.3,
                max_tokens=config["max_tokens"]
            )
            return completion.choices[0].message.content
        except Exception as e:
            if model == models[-1]:
                return f"⚠️ **AI Intelligence Error**: {str(e)}"
            continue
