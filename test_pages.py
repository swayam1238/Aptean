#!/usr/bin/env python3
"""
Test script to verify all pages are working
"""

import requests

def test_pages():
    base_url = "http://localhost:5000"
    pages = [
        ("/", "Home"),
        ("/fraud-dashboard", "Fraud Dashboard"),
        ("/upload-enhanced", "Enhanced Upload"),
        ("/approvals", "Approvals"),
        ("/audit-logs", "Audit Logs"),
        ("/insights", "AI Insights")
    ]
    
    print("🧪 Testing all pages...")
    print("=" * 50)
    
    all_working = True
    
    for page, name in pages:
        try:
            response = requests.get(f"{base_url}{page}")
            status = "✅ WORKING" if response.status_code == 200 else "❌ ERROR"
            print(f"{name:20} {page:20} {status} ({response.status_code})")
            
            if response.status_code != 200:
                all_working = False
                
        except Exception as e:
            print(f"{name:20} {page:20} ❌ CONNECTION ERROR")
            all_working = False
    
    print("=" * 50)
    if all_working:
        print("🎉 ALL PAGES ARE WORKING PERFECTLY!")
        print("🌐 Access the system at: http://localhost:5000")
    else:
        print("⚠️  Some pages have issues. Check the server logs.")
    
    return all_working

if __name__ == "__main__":
    test_pages()
