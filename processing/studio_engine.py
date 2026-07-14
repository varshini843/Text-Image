import os
from dotenv import load_dotenv
from groq import Groq

# Load environment variables
load_dotenv()

client = Groq(
    api_key=os.getenv("GROQ_API_KEY")
)

def run_studio_tool(tool_name, context):
    prompts = {
        "Mind Map": "Create a detailed Mermaid.js mindmap. You MUST start with the keyword 'mindmap' on its own line. Use indentation (spaces) to show hierarchy. If a node contains special characters or spaces, wrap it in double quotes. ONLY output the mermaid code block starting with ```mermaid and ending with ```. Do not include any other text.",
        "Notes": "Transform the content into clean, Cornell-style study notes. Use clear headers, key points, and a summary section. Focus strictly on the textual information provided.",
        "Reports": "Generate a professional executive report. Use thematic headers, bulleted insights, and data-driven conclusions based on the text. Do not include or reference images.",
        "Quiz": "Generate a 5-question multiple choice quiz with an answer key at the bottom. Ensure the questions test core concepts from the text.",
        "Flashcards": "Create 10 effective flashcards in a 'Question: [Text] / Answer: [Text]' format. Focus on key terms and definitions.",
        "Infographic": "Create a text-based layout for an infographic. Use emojis and clear sections to represent the data flow and key takeaways from the content."
    }

    instruction = prompts.get(tool_name, "Analyze this content.")

    prompt = f"""
    ROLE: Elite Content Architect.
    TOOL: {tool_name}
    INSTRUCTION: {instruction}
    
    IMPORTANT: The "DOCUMENT VISUAL ANALYSIS SECTION" at the START of the context is your REFERENCE LIBRARY. Use it to understand charts or diagrams, but do NOT include image tags like [IMG_REF:X]. Focus strictly on transforming the information into the requested format.

    CONTENT:
    {context[:100000]}
    """

    models = ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"]
    
    for model in models:
        try:
            completion = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": """You are a specialized content creator. 
                    Your output must be clean Markdown with generous spacing and headers. 
                    Do NOT include image references or visual analysis tags.
                    Focus on providing a high-quality, professional version of the requested tool output."""},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
            )
            return completion.choices[0].message.content
        except Exception as e:
            if model == models[-1]:
                return f"⚠️ **Studio Error**: {str(e)}"
            continue
