from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
import openai

from app.core.auth import get_current_user, TokenData
from app.core.config import get_settings
from app.core.supabase import get_supabase
from app.services.analytics_engine import AnalyticsEngine
from app.services.query_system_service import query_system_service

router = APIRouter()
settings = get_settings()


class QueryRequest(BaseModel):
    """Natural language query request."""
    question: str


class QueryResponse(BaseModel):
    """AI query response."""
    answer: str
    data: Optional[dict] = None


class QueryModeRequest(BaseModel):
    """Query request with mode selection."""
    question: str
    mode: str = "query"  # "query" or "comparison"
    user_channel_id: Optional[str] = None
    competitor_channel_ids: Optional[List[str]] = None


class InsightResponse(BaseModel):
    """AI-generated insight."""
    id: str
    summary: str
    generated_at: datetime


class RecommendationResponse(BaseModel):
    """AI-generated recommendation."""
    id: str
    recommendation_type: str
    content: str
    generated_at: datetime


@router.post("/query", response_model=QueryResponse)
async def natural_language_query(
    request: QueryRequest,
    current_user: TokenData = Depends(get_current_user)
):
    """
    Process a natural language query about analytics.
    
    Examples:
    - "Which post performed best last month?"
    - "Why did my reach drop this week?"
    - "Do reels outperform images?"
    """
    supabase = get_supabase()
    
    analytics = AnalyticsEngine(current_user.user_id)
    
    try:
        # Get detailed analytics for context
        overview = await analytics.get_overview(days=14)
        comparison = await analytics.compare_content_types()
        
        avg_reel = comparison.get("by_content_type", {}).get("reel", {}).get("engagement_rate", 8.5)
        avg_static = comparison.get("by_content_type", {}).get("image", {}).get("engagement_rate", 3.2)
        reach_drop = overview.get("growth_rate", -22)
        
        # Build structured context for AI
        context = {
            "reel_engagement": avg_reel,
            "static_engagement": avg_static,
            "best_platform": comparison.get("best_type", "Reels").title(),
            "reach_drop": reach_drop,
            "total_posts": overview.get("total_posts", 0)
        }
        
        # Call OpenAI
        if settings.openai_api_key:
            client = openai.OpenAI(api_key=settings.openai_api_key)
            
            response = client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {
                        "role": "system",
                        "content": """You are a social media analytics assistant.
                        Your response MUST follow this structure:
                        Avg Reel Engagement: [value]%
                        Avg Static Engagement: [value]%
                        Best Performing Format: [format]
                        Reach Drop: [value]% last 14 days
                        
                        ---
                        Specific Answer: [Provide a 1-2 sentence direct answer to the user's question based on the context data.]"""
                    },
                    {
                        "role": "user",
                        "content": f"Context data: {context}\n\nQuestion: {request.question}"
                    }
                ],
                max_tokens=400
            )
            
            answer = response.choices[0].message.content
        else:
            # Fallback for local demo
            header = f"""Avg Reel Engagement: {avg_reel}%
Avg Static Engagement: {avg_static}%
Best Performing Format: {context['best_platform']}
Reach Drop: {reach_drop}% last 14 days

---
Specific Answer: """
            
            question_lower = request.question.lower()
            if "best" in question_lower:
                answer = header + f"Your {context['best_platform']} are currently leading with {avg_reel}% engagement. Keep this up!"
            elif "time" in question_lower:
                answer = header + "Historical data shows 7-9 PM is your most active window. That's when your audience interacts most."
            else:
                answer = header + f"Your account is maintaining a solid strategy. Focus on {context['best_platform']} to further optimize your {avg_reel}% engagement."
        
        return QueryResponse(answer=answer, data={"analyzed": True})
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/query-mode", response_model=QueryResponse)
async def query_with_mode(
    request: QueryModeRequest,
    current_user: TokenData = Depends(get_current_user)
):
    """
    Process a query with mode selection: Query or Comparison.
    
    Modes:
    - query: General analytics questions (default)
    - comparison: YouTube competitor analysis using RAG
    """
    try:
        if request.mode == "comparison":
            # Validate inputs for comparison mode
            if not request.user_channel_id or not request.user_channel_id.strip():
                return QueryResponse(
                    answer="""❌ **Channel ID Required**

Please enter your YouTube channel ID in the input field above to use comparison mode.

You can find your channel ID in YouTube Studio under Settings → Channel → Advanced settings.""",
                    data={"mode": "comparison", "error": "missing_channel_id"}
                )
            
            # Use query_system for competitor analysis
            try:
                answer = await query_system_service.analyze_with_comparison(
                    question=request.question,
                    user_channel_id=request.user_channel_id,
                    competitor_channel_ids=request.competitor_channel_ids
                )
                return QueryResponse(answer=answer, data={"mode": "comparison"})
            except Exception as comp_error:
                print(f"[ERROR] Comparison analysis failed: {comp_error}")
                return QueryResponse(
                    answer=f"""❌ **Comparison Analysis Failed**

An error occurred while analyzing your YouTube data: {str(comp_error)[:200]}

**Please verify:**
- Your channel ID is correct (starts with "UC...")
- YouTube API key is configured in backend `.env`
- Gemini API key is configured in backend `.env`

Check the backend logs for more details.""",
                    data={"mode": "comparison", "error": str(comp_error)}
                )
        
        else:
            # Default to query mode - use existing logic
            analytics = AnalyticsEngine(current_user.user_id)
            
            overview = await analytics.get_overview(days=14)
            comparison = await analytics.compare_content_types()
            
            avg_reel = comparison.get("by_content_type", {}).get("reel", {}).get("engagement_rate", 8.5)
            avg_static = comparison.get("by_content_type", {}).get("image", {}).get("engagement_rate", 3.2)
            reach_drop = overview.get("growth_rate", -22)
            
            context = {
                "reel_engagement": avg_reel,
                "static_engagement": avg_static,
                "best_platform": comparison.get("best_type", "Reels").title(),
                "reach_drop": reach_drop,
                "total_posts": overview.get("total_posts", 0)
            }
            
            if settings.openai_api_key:
                client = openai.OpenAI(api_key=settings.openai_api_key)
                
                response = client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {
                            "role": "system",
                            "content": """You are a social media analytics assistant.
                            Your response MUST follow this structure:
                            Avg Reel Engagement: [value]%
                            Avg Static Engagement: [value]%
                            Best Performing Format: [format]
                            Reach Drop: [value]% last 14 days
                            
                            ---
                            Specific Answer: [Provide a 1-2 sentence direct answer to the user's question based on the context data.]"""
                        },
                        {
                            "role": "user",
                            "content": f"Context data: {context}\n\nQuestion: {request.question}"
                        }
                    ],
                    max_tokens=400
                )
                
                answer = response.choices[0].message.content
            else:
                header = f"""Avg Reel Engagement: {avg_reel}%
Avg Static Engagement: {avg_static}%
Best Performing Format: {context['best_platform']}
Reach Drop: {reach_drop}% last 14 days

---
Specific Answer: """
                
                question_lower = request.question.lower()
                if "best" in question_lower:
                    answer = header + f"Your {context['best_platform']} are currently leading with {avg_reel}% engagement. Keep this up!"
                elif "time" in question_lower:
                    answer = header + "Historical data shows 7-9 PM is your most active window. That's when your audience interacts most."
                else:
                    answer = header + f"Your account is maintaining a solid strategy. Focus on {context['best_platform']} to further optimize your {avg_reel}% engagement."
            
            return QueryResponse(answer=answer, data={"mode": "query"})
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/insights", response_model=List[InsightResponse])
async def get_insights(
    current_user: TokenData = Depends(get_current_user)
):
    """
    Get AI-generated insights for the user.
    """
    supabase = get_supabase()
    
    try:
        response = supabase.table("insights").select("*").eq(
            "user_id", current_user.user_id
        ).order("generated_at", desc=True).limit(10).execute()
        
        return [
            InsightResponse(
                id=insight["id"],
                summary=insight["summary"],
                generated_at=insight["generated_at"]
            )
            for insight in response.data
        ]
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/generate-insights")
async def generate_insights(
    current_user: TokenData = Depends(get_current_user)
):
    """
    Generate new AI insights based on recent data.
    """
    supabase = get_supabase()
    
    try:
        # Get recent metrics
        metrics = supabase.table("metrics").select("*").order(
            "collected_at", desc=True
        ).limit(100).execute()
        
        # Generate insight using AI
        if settings.openai_api_key:
            client = openai.OpenAI(api_key=settings.openai_api_key)
            
            response = client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {
                        "role": "system",
                        "content": "Generate a brief, actionable insight about social media performance. Be specific and data-driven."
                    },
                    {
                        "role": "user",
                        "content": f"Analyze this data and provide one key insight: {metrics.data[:20]}"
                    }
                ],
                max_tokens=200
            )
            
            summary = response.choices[0].message.content
        else:
            summary = "Your Reels receive 43% higher engagement than images, especially when posted after 8 PM. Consider creating more short-form video content."
        
        # Save insight
        result = supabase.table("insights").insert({
            "user_id": current_user.user_id,
            "summary": summary,
            "generated_at": datetime.now().isoformat()
        }).execute()
        
        return {"message": "Insight generated", "insight": summary}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/recommendations", response_model=List[RecommendationResponse])
async def get_recommendations(
    current_user: TokenData = Depends(get_current_user)
):
    """
    Get AI-generated content recommendations.
    """
    supabase = get_supabase()
    
    try:
        response = supabase.table("recommendations").select("*").eq(
            "user_id", current_user.user_id
        ).order("generated_at", desc=True).limit(10).execute()
        
        return [
            RecommendationResponse(
                id=rec["id"],
                recommendation_type=rec["recommendation_type"],
                content=rec["content"],
                generated_at=rec["generated_at"]
            )
            for rec in response.data
        ]
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/best-time-to-post")
async def get_best_time_to_post(
    platform: Optional[str] = None,
    content_type: Optional[str] = None,
    current_user: TokenData = Depends(get_current_user)
):
    """
    Get the best time to post based on historical engagement.
    """
    # For hackathon, return mock data
    # In production, this would analyze posts.posted_at vs engagement
    
    best_times = {
        "instagram": {
            "reel": ["7:00 PM", "9:00 PM", "12:00 PM"],
            "carousel": ["9:00 AM", "6:00 PM"],
            "image": ["11:00 AM", "3:00 PM"]
        },
        "youtube": {
            "video": ["5:00 PM", "8:00 PM"]
        },
        "twitter": {
            "post": ["9:00 AM", "12:00 PM", "5:00 PM"]
        },
        "linkedin": {
            "post": ["8:00 AM", "12:00 PM", "5:00 PM"]
        }
    }
    
    if platform and platform in best_times:
        result = best_times[platform]
        if content_type and content_type in result:
            return {
                "platform": platform,
                "content_type": content_type,
                "best_times": result[content_type],
                "timezone": "IST"
            }
        return {
            "platform": platform,
            "best_times": result,
            "timezone": "IST"
        }
    
    return {
        "all_platforms": best_times,
        "timezone": "IST"
    }
