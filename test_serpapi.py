#!/usr/bin/env python3
"""
Test script to verify SERPAPI setup.
"""

import os
from dotenv import load_dotenv
from langchain_community.utilities import GoogleSearchAPIWrapper

def test_serpapi():
    """Test SERPAPI connection and search."""
    # Load environment variables
    load_dotenv()
    
    # Get API key
    serpapi_key = os.environ.get("SERPAPI_KEY")
    
    if not serpapi_key or serpapi_key == "your_serpapi_key_here":
        print("❌ SERPAPI_KEY not found or not set!")
        print("   Please add your SERPAPI key to the .env file")
        print("   Get your free key at: https://serpapi.com/")
        return False
    
    print(f"🔑 Using SERPAPI key: {serpapi_key[:20]}...")
    
    try:
        # Test direct SERPAPI API call
        import requests
        print("🔍 Testing search with: 'academic citation verification'")
        
        params = {
            'q': 'academic citation verification',
            'api_key': serpapi_key,
            'engine': 'google',
            'num': 3
        }
        response = requests.get('https://serpapi.com/search', params=params)
        
        if response.status_code == 200:
            data = response.json()
            print("✅ SERPAPI API call successful!")
            print(f"   Status code: {response.status_code}")
            
            if 'organic_results' in data and data['organic_results']:
                print(f"   Found {len(data['organic_results'])} organic results")
                first_result = data['organic_results'][0]
                print(f"   First result title: {first_result.get('title', 'N/A')}")
                print(f"   First result snippet: {first_result.get('snippet', 'N/A')[:100]}...")
                return True
            else:
                print("❌ SERPAPI returned no organic results")
                return False
        else:
            print(f"❌ SERPAPI HTTP error: {response.status_code}")
            print(f"   Response: {response.text[:200]}...")
            return False
            
    except Exception as e:
        print(f"❌ SERPAPI error: {e}")
        return False

if __name__ == "__main__":
    print("🧪 Testing SERPAPI Setup")
    print("=" * 40)
    
    success = test_serpapi()
    
    if success:
        print("\n🎉 SERPAPI is ready! You can now run the bibliography checker.")
        print("   Run: python3 checker.py")
    else:
        print("\n⚠️  Please fix the SERPAPI setup and try again.")
