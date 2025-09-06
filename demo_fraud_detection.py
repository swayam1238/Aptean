#!/usr/bin/env python3
"""
Demo script for Global AI Expense & Compliance Auditor
Demonstrates fraud detection capabilities
"""

import json
from datetime import datetime, timezone
from models import Invoice, Vendor, LineItem, FraudType
from validator import FraudDetector, InvoiceValidator
from auth_utils import SecurityManager
from approval import ApprovalWorkflow

def create_demo_invoices():
    """Create demo invoices for testing fraud detection"""
    
    # Create a legitimate invoice
    legitimate_invoice = Invoice(
        invoice_id="INV-001",
        invoice_number="INV-2024-001",
        vendor_id="vendor001",
        vendor_name="Office Supply Co",
        date=datetime.now(timezone.utc),
        line_items=[
            LineItem(description="Office Supplies", quantity=10, unit_price=25.50, total=255.00),
            LineItem(description="Printer Paper", quantity=5, unit_price=12.00, total=60.00)
        ],
        subtotal=315.00,
        tax_amount=31.50,
        total_amount=346.50,
        currency="USD",
        region="US-East"
    )
    
    # Create a ghost vendor invoice
    ghost_vendor_invoice = Invoice(
        invoice_id="INV-002",
        invoice_number="INV-2024-002",
        vendor_id="ghost_vendor_123",
        vendor_name="Fake Vendor Corp",
        date=datetime.now(timezone.utc),
        line_items=[
            LineItem(description="Suspicious Services", quantity=1, unit_price=5000.00, total=5000.00)
        ],
        subtotal=5000.00,
        tax_amount=500.00,
        total_amount=5500.00,
        currency="USD",
        region="US-East"
    )
    
    # Create a duplicate invoice
    duplicate_invoice = Invoice(
        invoice_id="INV-003",
        invoice_number="INV-2024-001",  # Same invoice number as legitimate
        vendor_id="vendor001",
        vendor_name="Office Supply Co",
        date=datetime.now(timezone.utc),
        line_items=[
            LineItem(description="Office Supplies", quantity=10, unit_price=25.50, total=255.00),
            LineItem(description="Printer Paper", quantity=5, unit_price=12.00, total=60.00)
        ],
        subtotal=315.00,
        tax_amount=31.50,
        total_amount=346.50,
        currency="USD",
        region="US-East"
    )
    
    # Create a bill splitting invoice (just below threshold)
    bill_splitting_invoice = Invoice(
        invoice_id="INV-004",
        invoice_number="INV-2024-004",
        vendor_id="vendor001",
        vendor_name="Office Supply Co",
        date=datetime.now(timezone.utc),
        line_items=[
            LineItem(description="Expensive Equipment", quantity=1, unit_price=9500.00, total=9500.00)
        ],
        subtotal=9500.00,
        tax_amount=950.00,
        total_amount=10450.00,  # Just above $10,000 threshold
        currency="USD",
        region="US-East"
    )
    
    return [legitimate_invoice, ghost_vendor_invoice, duplicate_invoice, bill_splitting_invoice]

def load_demo_vendors():
    """Load demo vendor database"""
    try:
        with open('data/vendors_master.json', 'r') as f:
            vendors_data = json.load(f)
        
        vendors = {}
        for vendor_data in vendors_data:
            vendor = Vendor.from_dict(vendor_data)
            vendors[vendor.vendor_id.lower()] = vendor
        
        return vendors
    except FileNotFoundError:
        print("Vendor database not found. Creating sample vendors...")
        return {}

def run_fraud_detection_demo():
    """Run comprehensive fraud detection demo"""
    
    print("🛡️ Global AI Expense & Compliance Auditor - Fraud Detection Demo")
    print("=" * 70)
    
    # Load vendors and create fraud detector
    vendors_db = load_demo_vendors()
    invoices_db = []
    fraud_detector = FraudDetector(vendors_db, invoices_db)
    
    # Create demo invoices
    demo_invoices = create_demo_invoices()
    
    print(f"\n📊 Loaded {len(vendors_db)} vendors from database")
    print(f"📋 Testing {len(demo_invoices)} demo invoices\n")
    
    # Test each invoice
    for i, invoice in enumerate(demo_invoices, 1):
        print(f"🔍 Testing Invoice {i}: {invoice.invoice_number}")
        print(f"   Vendor: {invoice.vendor_name} (ID: {invoice.vendor_id})")
        print(f"   Amount: {invoice.currency} {invoice.total_amount:,.2f}")
        print(f"   Region: {invoice.region}")
        
        # Run fraud detection
        fraud_result = fraud_detector.detect_fraud(invoice)
        
        print(f"   🎯 Fraud Score: {fraud_result.fraud_score:.2f}")
        print(f"   🎯 Confidence: {fraud_result.confidence:.2f}")
        
        if fraud_result.fraud_types:
            print(f"   🚨 Fraud Types Detected:")
            for fraud_type in fraud_result.fraud_types:
                print(f"      - {fraud_type.value.replace('_', ' ').title()}")
        else:
            print(f"   ✅ No fraud detected")
        
        if fraud_result.recommendations:
            print(f"   💡 Recommendations:")
            for rec in fraud_result.recommendations:
                print(f"      - {rec}")
        
        print()
        
        # Add to database for duplicate detection
        invoices_db.append(invoice)
        fraud_detector.invoices_db = invoices_db
    
    # Test approval workflow
    print("⚡ Testing Approval Workflow")
    print("-" * 40)
    
    approval_workflow = ApprovalWorkflow()
    
    for invoice in demo_invoices:
        print(f"\n📋 Processing: {invoice.invoice_number}")
        print(f"   Amount: {invoice.currency} {invoice.total_amount:,.2f}")
        
        # Check if approval is required
        approval_required = approval_workflow._requires_approval(invoice)
        
        if approval_required:
            print(f"   ⚠️  Approval Required (above threshold)")
            # Create approval request
            approval_request = approval_workflow._create_approval_request(
                invoice, "demo_user", "employee"
            )
            approver = approval_workflow._determine_approver(invoice, "employee")
            print(f"   👤 Assigned Approver: {approver['name']} ({approver['role']})")
        else:
            print(f"   ✅ Auto-approved (below threshold)")
    
    # Test security features
    print("\n🔐 Testing Security Features")
    print("-" * 40)
    
    security_manager = SecurityManager()
    
    # Test encryption
    test_data = "Sensitive financial data"
    encrypted = security_manager.encryption.encrypt_data(test_data)
    decrypted = security_manager.encryption.decrypt_data(encrypted)
    
    print(f"✅ Encryption/Decryption: {'PASS' if test_data == decrypted else 'FAIL'}")
    
    # Test tokenization
    token = security_manager.tokenizer.tokenize("123-45-6789", "SSN")
    detokenized = security_manager.tokenizer.detokenize(token)
    
    print(f"✅ Tokenization: {'PASS' if detokenized == '123-45-6789' else 'FAIL'}")
    
    # Test vendor authentication
    vendor_auth_result = security_manager.vendor_auth.verify_vendor("vendor001", {})
    print(f"✅ Vendor Authentication: {'PASS' if vendor_auth_result['is_verified'] else 'FAIL'}")
    
    print("\n🎉 Demo completed successfully!")
    print("\n🌐 Access the web interface at: http://localhost:5000")
    print("   - Fraud Dashboard: http://localhost:5000/fraud-dashboard")
    print("   - Upload Invoice: http://localhost:5000/upload-enhanced")
    print("   - Approvals: http://localhost:5000/approvals")

if __name__ == "__main__":
    run_fraud_detection_demo()
