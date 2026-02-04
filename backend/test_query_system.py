"""Test script to verify query_system integration."""
import sys
import os
from pathlib import Path

# Add backend to path
backend_path = Path(__file__).parent
sys.path.insert(0, str(backend_path))

# Set environment variables
os.environ['YOUTUBE_API_KEY'] = "AIzaSyBRKR3kdmOgINsUNv19_GCyi5flJCLJB50"
os.environ['GEMINI_API_KEY'] = "AIzaSyD3G0fzPXXddMESaiZv__FgkKQt8oZXzZQ"
os.environ['DAYS_LOOKBACK'] = "90"

# Test imports
print("Testing query_system imports...")
try:
    from app.services.query_system_service import query_system_service
    print("✅ query_system_service imported successfully")
    
    # Test the service
    print(f"\n✅ Gemini model configured: {query_system_service.model is not None}")
    print(f"✅ Gemini API key set: {bool(query_system_service.gemini_key)}")
    
    # Test with a simple query
    print("\nTesting comparison analysis...")
    import asyncio
    
    async def test():
        result = await query_system_service.analyze_with_comparison(
            question="What is my engagement rate?",
            user_channel_id="UCX6OQ3DkcsbYNE6H8uQQuVA",  # MrBeast channel for testing
            competitor_channel_ids=None
        )
        print(f"\nResult:\n{result}")
    
    asyncio.run(test())
    
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
