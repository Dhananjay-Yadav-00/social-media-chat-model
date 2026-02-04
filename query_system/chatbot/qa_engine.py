import google.generativeai as genai
import os
from chatbot.prompts import PROMPTS, SYSTEM_INSTRUCTIONS

GEMINI_API_KEY = os.getenv('GEMINI_API_KEY', '')
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel("gemini-2.5-flash-lite")

def answer(question, docs, intent):
    context = "\n".join([d.page_content for d in docs])
    prompt = f"""
{SYSTEM_INSTRUCTIONS}

Current Context/Data:
{context}

Specific Task for this query:
{PROMPTS[intent]}

User Question:
{question}

Provide your analysis follow the MANDATORY RESPONSE STRUCTURE:
"""
    return model.generate_content(prompt).text
