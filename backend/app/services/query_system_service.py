"""Query System Service - Adapter for the YouTube RAG query system.

This service integrates the query_system components into the FastAPI backend.
"""
import sys
import os
from typing import Dict, Any, List, Optional
from pathlib import Path

# Add query_system to Python path
query_system_path = Path(__file__).parent.parent.parent / "query_system"
sys.path.insert(0, str(query_system_path))

# Set environment variables for query_system before importing
from app.core.config import get_settings
backend_settings = get_settings()

# Configure query_system to use backend's API keys
os.environ['YOUTUBE_API_KEY'] = backend_settings.youtube_api_key or ""
os.environ['GEMINI_API_KEY'] = backend_settings.gemini_api_key or ""
os.environ['DAYS_LOOKBACK'] = "90"  # Default lookback period for competitor discovery

try:
    import google.generativeai as genai
    from youtube.channel_videos import get_channel_videos, get_video_details
    from youtube.competitor_discovery import discover_competitors
    from rag.document_builder import build_documents
    from rag.vector_store import create_vector_store
    from chatbot.router import route_question
    from chatbot.prompts import PROMPTS, SYSTEM_INSTRUCTIONS
    
    # Import limits from query_system
    USER_VIDEO_LIMIT = 10
    COMPETITOR_VIDEO_LIMIT = 20
except ImportError as e:
    print(f"Warning: query_system imports failed: {e}")
    # Fallback mode
    PROMPTS = {}
    SYSTEM_INSTRUCTIONS = ""
    USER_VIDEO_LIMIT = 10
    COMPETITOR_VIDEO_LIMIT = 20

settings = get_settings()


class QuerySystemService:
    """Service for YouTube competitor analysis using RAG."""
    
    def __init__(self):
        self.gemini_key = settings.gemini_api_key
        if self.gemini_key:
            genai.configure(api_key=self.gemini_key)
            self.model = genai.GenerativeModel("gemini-2.5-flash-lite")
        else:
            self.model = None
    
    async def analyze_with_comparison(
        self, 
        question: str, 
        user_channel_id: Optional[str] = None,
        competitor_channel_ids: Optional[List[str]] = None
    ) -> str:
        """Analyze using YouTube RAG system with competitor comparison."""
        
        # Debug logging
        print(f"[DEBUG] analyze_with_comparison called")
        print(f"[DEBUG] user_channel_id: {user_channel_id}")
        print(f"[DEBUG] competitor_channel_ids: {competitor_channel_ids}")
        print(f"[DEBUG] question: {question}")
        
        # Check for Gemini API key
        if not self.gemini_key or not self.model:
            print("[ERROR] Missing Gemini API key")
            return """❌ **Gemini API Key Missing**

To use AI-powered comparison analysis, please configure your Gemini API key:

1. Open the backend `.env` file
2. Add or update: `GEMINI_API_KEY=your_api_key_here`
3. Restart the backend server
4. Get your free API key at: https://makersuite.google.com/app/apikey

Once configured, you'll be able to analyze YouTube trends and competitor performance."""
        
        # Check for YouTube API key
        youtube_key = os.getenv('YOUTUBE_API_KEY') or settings.youtube_api_key
        if not youtube_key:
            print("[ERROR] Missing YouTube API key")
            return """❌ **YouTube API Key Missing**

To fetch YouTube channel data, please configure your YouTube Data API key:

1. Open the backend `.env` file
2. Add or update: `YOUTUBE_API_KEY=your_api_key_here`
3. Restart the backend server
4. Get your free API key at: https://console.cloud.google.com/apis/credentials

This allows the system to analyze your videos and compare with competitors."""
        
        # Check for user channel ID
        if not user_channel_id or not user_channel_id.strip():
            print("[ERROR] No user channel ID provided")
            return """❌ **Channel ID Required**

Please enter your YouTube channel ID to analyze your performance.

**How to find your channel ID:**
1. Go to YouTube Studio (studio.youtube.com)
2. Click on "Settings" → "Channel" → "Advanced settings"
3. Copy your Channel ID (starts with "UC...")

**Example:** UCX6OQ3DkcsbYNE6H8uQQuVA

Once you provide your channel ID, I can analyze your trending videos and compare with competitors."""
        
        try:
            print(f"[INFO] Fetching videos for channel: {user_channel_id}")
            
            # Fetch user videos
            try:
                user_video_ids = get_channel_videos(user_channel_id, USER_VIDEO_LIMIT)
                user_videos = get_video_details(user_video_ids)
            except Exception as e:
                print(f"[ERROR] Failed to fetch user videos: {e}")
                if "quotaExceeded" in str(e):
                    return """❌ **YouTube API Quota Exceeded**

The YouTube Data API has daily quota limits. Your quota has been exceeded for today.

**Solutions:**
1. Wait until tomorrow (quotas reset at midnight Pacific Time)
2. Reduce the number of API calls by limiting video fetches
3. Enable billing on your Google Cloud project for higher quotas

Learn more: https://developers.google.com/youtube/v3/getting-started#quota"""
                else:
                    return f"""❌ **Failed to Fetch Channel Data**

Could not retrieve videos for channel ID: `{user_channel_id}`

**Possible reasons:**
- Invalid channel ID format
- Channel is private or deleted
- Channel has no public videos
- Network connectivity issues

**Error details:** {str(e)[:200]}

Please verify your channel ID and try again."""
            
            if not user_videos:
                print("[ERROR] No videos found for user channel")
                return f"""❌ **No Videos Found**

No videos found for channel ID: `{user_channel_id}`

**Please check:**
1. Is the channel ID correct? (Should start with "UC...")
2. Does the channel have public videos?
3. Has the channel uploaded any content recently?

Try entering a different channel ID or verify the current one in YouTube Studio."""
            
            print(f"[INFO] Found {len(user_videos)} user videos")
            
            # Fetch competitor videos
            comp_video_ids = []
            if competitor_channel_ids and len(competitor_channel_ids) > 0:
                print(f"[INFO] Fetching competitor videos for {len(competitor_channel_ids)} competitors")
                for comp_id in competitor_channel_ids[:3]:  # Limit to 3 competitors
                    try:
                        comp_ids = get_channel_videos(comp_id, COMPETITOR_VIDEO_LIMIT // 3)
                        comp_video_ids += comp_ids
                    except Exception as e:
                        print(f"[WARNING] Failed to fetch competitor {comp_id}: {e}")
            else:
                # Auto-discover using user's first video tags
                print("[INFO] Auto-discovering competitors based on video tags")
                keywords = " ".join(user_videos[0].get("tags", [])[:3]) if user_videos[0].get("tags") else user_videos[0]["title"]
                try:
                    comp_video_ids = discover_competitors(keywords, 30)
                except Exception as e:
                    print(f"[WARNING] Failed to auto-discover competitors: {e}")
            
            competitor_videos = get_video_details(comp_video_ids) if comp_video_ids else []
            print(f"[INFO] Found {len(competitor_videos)} competitor videos")
            
            # Build documents and vector store
            docs = []
            docs += build_documents(user_videos, "user")
            if competitor_videos:
                docs += build_documents(competitor_videos, "competitor")
            
            if not docs:
                return "No video data could be gathered for analysis. Please try again later."
            
            print(f"[INFO] Created {len(docs)} documents for analysis")
            vector_db = create_vector_store(docs)
            
            # Route question and get relevant docs
            intent = route_question(question)
            relevant_docs = vector_db.similarity_search(question, k=6)
            
            print(f"[INFO] Generating AI response with intent: {intent}")
            
            # Generate answer
            context = "\n".join([d.page_content for d in relevant_docs])
            prompt = f"""
{SYSTEM_INSTRUCTIONS}

Current Context/Data:
{context}

Specific Task for this query:
{PROMPTS.get(intent, PROMPTS.get('GENERAL', 'Answer based on available data.'))}

User Question:
{question}

Provide your analysis following the MANDATORY RESPONSE STRUCTURE:
"""
            response = self.model.generate_content(prompt)
            print("[SUCCESS] Analysis completed successfully")
            return response.text
            
        except Exception as e:
            print(f"[ERROR] Unexpected error in comparison analysis: {e}")
            import traceback
            traceback.print_exc()
            return f"""❌ **Analysis Error**

An unexpected error occurred during analysis:

**Error:** {str(e)[:300]}

**Troubleshooting steps:**
1. Verify both API keys are configured correctly
2. Check that the backend server is running
3. Ensure your channel ID is valid
4. Try again with a simpler question

If the issue persists, check the backend logs for detailed error information."""
    
    def _fallback_comparison_response(self, question: str) -> str:
        """Fallback response when RAG system is unavailable."""
        return f"""📊 Competitor Comparison Analysis

To use the full competitor analysis feature, please:
1. Connect your YouTube channel in Settings
2. Add competitor channel IDs for comparison

For now, here's a general insight based on your question:
"{question}"

The comparison mode uses advanced RAG (Retrieval-Augmented Generation) to analyze:
- Upload timing patterns
- Title psychology and keywords
- Content gaps and opportunities
- Engagement rate comparisons
- 7-day action plans

This feature requires YouTube Data API access and channel configuration."""


# Singleton instance
query_system_service = QuerySystemService()
