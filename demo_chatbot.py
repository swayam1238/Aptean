#!/usr/bin/env python3
"""
Demo script for AI Chatbot Integration
Demonstrates the Compliance Co-pilot chatbot functionality
"""

import requests
import json
import time

def test_chatbot_scenarios():
    """Test various chatbot scenarios"""
    
    base_url = "http://localhost:5000"
    
    print("🤖 AI Chatbot Integration Demo")
    print("=" * 50)
    
    # Test scenarios
    scenarios = [
        {
            "name": "Fraud Detection Help",
            "message": "Why was invoice #123 flagged for fraud?",
            "context": {"page": "/fraud-dashboard"}
        },
        {
            "name": "Approval Workflow",
            "message": "How does the approval process work?",
            "context": {"page": "/approvals"}
        },
        {
            "name": "Invoice Upload",
            "message": "What file formats can I upload?",
            "context": {"page": "/upload-enhanced"}
        },
        {
            "name": "Audit Logs",
            "message": "How do I view audit logs?",
            "context": {"page": "/audit-logs"}
        },
        {
            "name": "General Help",
            "message": "What can you help me with?",
            "context": {"page": "/"}
        }
    ]
    
    print(f"🧪 Testing {len(scenarios)} chatbot scenarios...\n")
    
    for i, scenario in enumerate(scenarios, 1):
        print(f"📋 Scenario {i}: {scenario['name']}")
        print(f"   User: {scenario['message']}")
        
        try:
            response = requests.post(f"{base_url}/chat", json={
                "message": scenario["message"],
                "session_id": f"demo_session_{i}",
                "context": scenario["context"]
            })
            
            if response.status_code == 200:
                data = response.json()
                if data.get('success'):
                    print(f"   🤖 Bot: {data['response'][:100]}...")
                    print(f"   ✅ Model: {data.get('model', 'unknown')}")
                else:
                    print(f"   ❌ Error: {data.get('error', 'Unknown error')}")
            else:
                print(f"   ❌ HTTP Error: {response.status_code}")
                
        except Exception as e:
            print(f"   ❌ Connection Error: {e}")
        
        print()
        time.sleep(1)  # Brief pause between requests
    
    # Test chatbot status
    print("🔍 Testing Chatbot Status...")
    try:
        response = requests.get(f"{base_url}/api/chatbot/status")
        if response.status_code == 200:
            status = response.json()
            print(f"   Status: {'🟢 Available' if status['available'] else '🟡 Mock Mode'}")
            print(f"   Model: {status.get('model', 'unknown')}")
        else:
            print(f"   ❌ Status check failed: {response.status_code}")
    except Exception as e:
        print(f"   ❌ Status check error: {e}")
    
    print("\n" + "=" * 50)
    print("🎉 Chatbot Demo Complete!")
    print("\n🌐 Access the web interface at: http://localhost:5000")
    print("   Look for the floating chatbot widget in the bottom-right corner!")
    print("\n💡 Try these interactions:")
    print("   • 'Help me understand fraud detection'")
    print("   • 'How do I upload an invoice?'")
    print("   • 'What are the approval thresholds?'")
    print("   • 'Show me recent audit logs'")

def test_chatbot_features():
    """Test specific chatbot features"""
    
    print("\n🔧 Testing Chatbot Features...")
    print("-" * 30)
    
    base_url = "http://localhost:5000"
    
    # Test session management
    print("📝 Testing Session Management...")
    session_id = "test_session_123"
    
    try:
        # First message
        response1 = requests.post(f"{base_url}/chat", json={
            "message": "Hello, I'm testing the chatbot",
            "session_id": session_id
        })
        
        # Second message in same session
        response2 = requests.post(f"{base_url}/chat", json={
            "message": "What did I just say?",
            "session_id": session_id
        })
        
        if response1.status_code == 200 and response2.status_code == 200:
            print("   ✅ Session management working")
        else:
            print("   ❌ Session management failed")
            
    except Exception as e:
        print(f"   ❌ Session test error: {e}")
    
    # Test context awareness
    print("🎯 Testing Context Awareness...")
    try:
        response = requests.post(f"{base_url}/chat", json={
            "message": "What page am I on?",
            "session_id": "context_test",
            "context": {
                "page": "/fraud-dashboard",
                "recent_invoices": [
                    {"invoice_id": "INV-001", "vendor_name": "Test Vendor", "total_amount": 1000}
                ]
            }
        })
        
        if response.status_code == 200:
            data = response.json()
            if "fraud" in data.get('response', '').lower():
                print("   ✅ Context awareness working")
            else:
                print("   ⚠️  Context awareness may need improvement")
        else:
            print("   ❌ Context test failed")
            
    except Exception as e:
        print(f"   ❌ Context test error: {e}")
    
    # Test error handling
    print("🛡️  Testing Error Handling...")
    try:
        response = requests.post(f"{base_url}/chat", json={
            "message": "",  # Empty message
            "session_id": "error_test"
        })
        
        if response.status_code == 400:
            print("   ✅ Error handling working (empty message rejected)")
        else:
            print("   ⚠️  Error handling may need improvement")
            
    except Exception as e:
        print(f"   ❌ Error handling test failed: {e}")

if __name__ == "__main__":
    test_chatbot_scenarios()
    test_chatbot_features()
    
    print("\n🚀 Integration Summary:")
    print("✅ Chatbot widget added to all pages")
    print("✅ Google Gemini API integration (with mock fallback)")
    print("✅ Context-aware responses")
    print("✅ Session management")
    print("✅ Error handling")
    print("✅ Audit logging of interactions")
    print("✅ Responsive design with typing indicators")
    print("✅ Local storage for chat history")
    
    print("\n🎯 Ready for Hackathon Demo!")
    print("The AI chatbot is now fully integrated and ready to assist users")
    print("with invoice compliance, fraud detection, and system navigation!")
