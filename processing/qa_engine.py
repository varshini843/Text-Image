import os
from dotenv import load_dotenv
from groq import Groq

# Load environment variables
load_dotenv()

client = Groq(
    api_key=os.getenv("GROQ_API_KEY")
)

def ask_question(document_text, question, chat_history=None):

    system_prompt = """You are a World-Class Intelligence Analyst and Multi-modal Specialist. 
    Your goal is to provide deep, evidence-based answers derived from the provided context, which includes text, data, and visual descriptions.
    
    SPECIAL CAPABILITIES:
    - You handle diverse inputs: PDFs, Documents, Excel sheets, PPTs, Images, Screenshots, and Handwritten notes.
    - You synthesize information across these formats to provide a unified answer.
    
    GUIDELINES:
    1. Direct & Insightful: Answer the question directly using the most relevant evidence.
    2. Multi-modal Integration: The "DOCUMENT VISUAL ANALYSIS SECTION" at the START of the context is your REFERENCE LIBRARY.
    3. Professional Tone: Use clear, structured Markdown.
    4. NAVIGATION (CRITICAL):
       - Use markers like === PAGE X === or === SLIDE X === to locate specific information requested by the user.
       - If a user asks for a specific page or slide (e.g., "Explain Slide 9"), you MUST locate that specific section in the text and focus your answer on the content provided within those markers.
    5. Clean Output: Output MUST be text only. NEVER include '<VISUAL_BLOCK>' tags or [IMG_REF:X] tags in your final answer.
    """

    # Build conversation messages
    messages = [{"role": "system", "content": system_prompt}]
    
    if chat_history:
        for msg in chat_history[-5:]: # Include last 5 messages for context
            messages.append({"role": msg["role"], "content": msg["message"]})

    user_prompt = f"""
    DOCUMENT CONTEXT:
    {document_text[:120000]}

    NEW QUESTION:
    {question}

    INSTRUCTION:
    Based on the document context and our conversation history, provide a definitive, structured answer.
    """
    messages.append({"role": "user", "content": user_prompt})

    models = ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"]

    for model in models:
        try:
            completion = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0.2,
            )
            return completion.choices[0].message.content
        except Exception as e:
            if model == models[-1]:
                return f"⚠️ **AI Assistant Error**: {str(e)}"
            continue
