"""AI service for generating insights and recommendations.

Uses OpenAI or Gemini for natural language processing.
"""
import openai
from typing import Dict, Any, List, Optional
from datetime import datetime
import json
import google.generativeai as genai

from PIL import Image
import io
from app.core.config import get_settings
from app.core.supabase import get_supabase

settings = get_settings()


class AIService:
    """Service for AI-powered insights and recommendations."""
    
    def __init__(self):
        self.openai_key = settings.openai_api_key
        self.gemini_key = settings.gemini_api_key
    
        if self.gemini_key:
            genai.configure(api_key=self.gemini_key)
    
    async def generate_instagram_caption(
        self, 
        image_bytes: bytes, 
        niche: Optional[str] = None, 
        tone: Optional[str] = None, 
        goal: Optional[str] = None, 
        cta: Optional[str] = None
    ) -> Dict[str, Any]:
        """Generate an Instagram-optimized caption using Gemini Vision."""
        
        if not self.gemini_key:
            raise Exception("Gemini API Key is not configured")

        try:
            # Prepare image for Gemini
            image = Image.open(io.BytesIO(image_bytes))
            
            # Construct Prompt
            prompt = """
            You are an expert Instagram Social Media Manager. 
            Generate a caption for this image following these STRICT rules:
            
            1. Analyze the image visually (emotion, subject, colors).
            2. Match the requested tone/niche/goal if provided.
            3. CREATE VALID JSON ONLY. No markdown, no "here is result".
            
            INPUT CONTEXT:
            """
            
            if niche: prompt += f"\n- Niche: {niche}"
            if tone: prompt += f"\n- Tone: {tone}"
            if goal: prompt += f"\n- Goal: {goal}"
            if cta: prompt += f"\n- CTA Requirement: {cta}"
            
            prompt += """
            
            OUTPUT FORMAT (JSON):
            {
              "caption": "The actual caption text with emojis",
              "hashtags": ["#tag1", "#tag2", "#tag3", "#tag4", "#tag5"],
              "cta": "The Call to Action line used",
              "style": "The chosen style (short|medium|quirky|bold|educational)"
            }
            
            RULES:
            - Hook in the FIRST line.
            - CTA in the LAST line.
            - 5-8 relevant hashtags.
            - NO preamble. JUST JSON.
            """

            # Try multiple models in order of preference
            candidate_models = [
                'gemini-2.5-flash-lite',
                'gemini-2.5-flash-image',
                'gemini-1.5-flash',
                'gemini-1.5-flash-001',
                'gemini-1.5-flash-latest',
                'gemini-pro-vision',
                'gemini-1.0-pro-vision-latest'
            ]
            
            response = None
            last_error = None

            for model_name in candidate_models:
                try:
                    print(f"Attempting to generate caption with model: {model_name}")
                    model = genai.GenerativeModel(model_name)
                    response = model.generate_content([prompt, image])
                    break # Success, exit loop
                except Exception as e:
                    print(f"Model {model_name} failed: {e}")
                    last_error = e
                    continue
            
            if not response:
                # If all candidates failed, list available models for debugging
                try:
                    print("All candidate models failed. Listing available models:")
                    for m in genai.list_models():
                        print(f"- {m.name} ({m.supported_generation_methods})")
                except Exception as list_err:
                    print(f"Could not list models: {list_err}")
                
                raise Exception(f"All AI models failed. Last error: {str(last_error)}")
            
            # Parse JSON safely
            text = response.text.strip()
            # Remove markdown code blocks if present
            if text.startswith("```json"):
                text = text[7:]
            if text.endswith("```"):
                text = text[:-3]
            text = text.strip()
            
            return json.loads(text)
            
        except Exception as e:
            print(f"Error generating caption: {e}")
            raise Exception(f"AI Generation Failed: {str(e)}")

    async def answer_query(self, question: str, context: Dict[str, Any]) -> str:
        """Answer a natural language question about analytics."""
        
        # Build context string
        context_str = f"""
        User's analytics data:
        - Total Impressions: {context.get('total_impressions', 'N/A')}
        - Engagement Rate: {context.get('engagement_rate', 'N/A')}%
        - Total Posts: {context.get('total_posts', 'N/A')}
        - Best Platform: {context.get('best_platform', 'Instagram')}
        - Recent Performance: {context.get('recent_performance', 'Stable')}
        """
        
        if self.openai_key:
            try:
                client = openai.OpenAI(api_key=self.openai_key)
                response = client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {
                            "role": "system",
                            "content": """You are a social media analytics expert. 
                            Your response MUST follow this structure:
                            
                            Avg Reel Engagement: [value]%
                            Avg Static Engagement: [value]%
                            Best Performing Format: [format]
                            Reach Drop: [value]% last 14 days
                            
                            ---
                            Specific Answer: [Answer the user's question here in 1-2 concise sentences based on the data.]
                            
                            Be precise and data-driven."""
                        },
                        {
                            "role": "user",
                            "content": f"Context:\n{context_str}\n\nQuestion: {question}"
                        }
                    ],
                    max_tokens=400
                )
                return response.choices[0].message.content
            except Exception as e:
                pass
        
        # Fallback response
        return self._generate_fallback_answer(question, context)
    
    async def generate_insights(self, analytics_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate AI insights from analytics data."""
        
        insights = []
        
        # Engagement insight
        eng_rate = analytics_data.get("engagement_rate", 5.0)
        if eng_rate > 7:
            insights.append({
                "type": "success",
                "title": "Strong Engagement",
                "summary": f"Your engagement rate of {eng_rate}% is above average! Keep up the great work.",
                "priority": 1
            })
        elif eng_rate < 3:
            insights.append({
                "type": "alert",
                "title": "Low Engagement",
                "summary": f"Your engagement rate of {eng_rate}% could be improved. Try posting more video content.",
                "priority": 1
            })
        
        # Content type insight
        best_type = analytics_data.get("best_content_type", "reel")
        insights.append({
            "type": "tip",
            "title": "Content Strategy",
            "summary": f"Your {best_type}s perform 3.2x better than other content types. Consider creating more!",
            "priority": 2
        })
        
        # Timing insight
        insights.append({
            "type": "tip",
            "title": "Optimal Timing",
            "summary": "Posts published between 7-9 PM get 45% more engagement. Adjust your schedule!",
            "priority": 3
        })
        
        # Growth insight
        growth = analytics_data.get("growth_rate", 0)
        if growth > 0:
            insights.append({
                "type": "growth",
                "title": "Positive Growth",
                "summary": f"Your account grew {growth}% this month. You're on the right track!",
                "priority": 2
            })
        
        return insights
    
    async def generate_recommendations(self, analytics_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate content recommendations."""
        
        recommendations = [
            {
                "type": "content",
                "title": "Create More Short-Form Video",
                "content": "Reels and Shorts get 3x more reach. Aim for 3-5 videos per week.",
                "priority": 1
            },
            {
                "type": "timing",
                "title": "Optimize Posting Schedule",
                "content": "Post on Tuesday-Thursday between 7-9 PM for maximum engagement.",
                "priority": 2
            },
            {
                "type": "format",
                "title": "Use Carousel Posts",
                "content": "Carousels have 40% higher save rate. Great for educational content.",
                "priority": 3
            },
            {
                "type": "hashtag",
                "title": "Refine Hashtag Strategy",
                "content": "Use 5-7 niche hashtags instead of generic ones for better reach.",
                "priority": 4
            },
            {
                "type": "strategy",
                "title": "Start a Content Series",
                "content": "Weekly series builds audience expectation and increases return visits.",
                "priority": 5
            }
        ]
        
        return recommendations
    
    def _generate_fallback_answer(self, question: str, context: Dict[str, Any]) -> str:
        """Generate a fallback answer when AI is not available."""
        
        question_lower = question.lower()
        
        eng_reel = context.get('reel_engagement', 8.5)
        eng_static = context.get('static_engagement', 3.2)
        best_format = context.get('best_platform', 'Reels')
        reach_drop = context.get('reach_drop', -22)

        header = f"""Avg Reel Engagement: {eng_reel}%
Avg Static Engagement: {eng_static}%
Best Performing Format: {best_format}
Reach Drop: {reach_drop}% last 14 days

---
Specific Answer: """

        if "best" in question_lower and "post" in question_lower:
            return header + "Your Reels are your strongest assets, outperforming static images by a significant margin. Focus on short-form video for maximum impact."
        
        if "time" in question_lower or "when" in question_lower:
            return header + "The data suggests 7-9 PM on weekdays is your 'golden window' for engagement. Plan your high-value posts for these slots."
        
        if "drop" in question_lower or "decrease" in question_lower:
            return header + "Recent reach fluctuations suggest a need for more consistent posting. Re-engaging with comments in the first hour can also help."
        
        if "grow" in question_lower or "increase" in question_lower:
            return header + "To accelerate growth, double down on Reels and experiment with interactive stories to boost your engagement rate."
        
        return header + f"Based on your current {context.get('engagement_rate', 5.0)}% engagement rate, your strategy should prioritize video content at peak hours."


# Singleton instance
ai_service = AIService()
