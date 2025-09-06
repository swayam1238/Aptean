"""
Authentication and Encryption Utilities
"""
import json
import hashlib
import secrets
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any, Tuple
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import base64
import requests
import os

from models import Vendor, Invoice, AuditLog


class EncryptionManager:
    """Handles encryption/decryption of sensitive data"""
    
    def __init__(self, password: Optional[str] = None):
        if password is None:
            password = os.environ.get('ENCRYPTION_PASSWORD', 'default-dev-password')
        
        # Derive key from password
        salt = b'aptean_salt_2024'  # In production, use random salt
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(password.encode()))
        self.cipher = Fernet(key)
    
    def encrypt_data(self, data: str) -> str:
        """Encrypt sensitive data"""
        return self.cipher.encrypt(data.encode()).decode()
    
    def decrypt_data(self, encrypted_data: str) -> str:
        """Decrypt sensitive data"""
        return self.cipher.decrypt(encrypted_data.encode()).decode()
    
    def encrypt_dict(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Encrypt sensitive fields in a dictionary"""
        sensitive_fields = ['tax_id', 'bank_account', 'credit_card', 'ssn', 'phone', 'email']
        encrypted_data = data.copy()
        
        for field in sensitive_fields:
            if field in encrypted_data and encrypted_data[field]:
                encrypted_data[field] = self.encrypt_data(str(encrypted_data[field]))
        
        return encrypted_data
    
    def decrypt_dict(self, encrypted_data: Dict[str, Any]) -> Dict[str, Any]:
        """Decrypt sensitive fields in a dictionary"""
        sensitive_fields = ['tax_id', 'bank_account', 'credit_card', 'ssn', 'phone', 'email']
        decrypted_data = encrypted_data.copy()
        
        for field in sensitive_fields:
            if field in decrypted_data and decrypted_data[field]:
                try:
                    decrypted_data[field] = self.decrypt_data(encrypted_data[field])
                except Exception:
                    # If decryption fails, keep original value
                    pass
        
        return decrypted_data


class Tokenizer:
    """Handles tokenization of sensitive data"""
    
    def __init__(self):
        self.token_map = {}
        self.reverse_map = {}
    
    def tokenize(self, data: str, prefix: str = "TKN") -> str:
        """Generate token for sensitive data"""
        if data in self.token_map:
            return self.token_map[data]
        
        # Generate secure token
        token = f"{prefix}_{secrets.token_urlsafe(16)}"
        self.token_map[data] = token
        self.reverse_map[token] = data
        
        return token
    
    def detokenize(self, token: str) -> Optional[str]:
        """Retrieve original data from token"""
        return self.reverse_map.get(token)
    
    def tokenize_invoice(self, invoice: Invoice) -> Invoice:
        """Tokenize sensitive fields in invoice"""
        tokenized_invoice = invoice
        
        # Tokenize vendor tax ID if present
        if hasattr(invoice, 'vendor_tax_id') and invoice.vendor_tax_id:
            tokenized_invoice.vendor_tax_id = self.tokenize(invoice.vendor_tax_id, "VENDOR")
        
        # Tokenize bank details if present
        if hasattr(invoice, 'bank_details') and invoice.bank_details:
            tokenized_invoice.bank_details = self.tokenize(invoice.bank_details, "BANK")
        
        return tokenized_invoice


class VendorAuthenticator:
    """Handles vendor authentication and verification"""
    
    def __init__(self, api_base_url: str = "https://api.vendor-verification.com"):
        self.api_base_url = api_base_url
        self.cache = {}
        self.cache_ttl = 3600  # 1 hour
    
    def verify_vendor(self, vendor_id: str, vendor_data: Dict[str, Any]) -> Dict[str, Any]:
        """Verify vendor authenticity with external API"""
        # Check cache first
        cache_key = f"vendor_{vendor_id}"
        if cache_key in self.cache:
            cached_result, timestamp = self.cache[cache_key]
            if (datetime.now().timestamp() - timestamp) < self.cache_ttl:
                return cached_result
        
        # Mock API call (in production, replace with real API)
        verification_result = self._mock_vendor_verification(vendor_id, vendor_data)
        
        # Cache the result
        self.cache[cache_key] = (verification_result, datetime.now().timestamp())
        
        return verification_result
    
    def _mock_vendor_verification(self, vendor_id: str, vendor_data: Dict[str, Any]) -> Dict[str, Any]:
        """Mock vendor verification API call"""
        # Simulate API response based on vendor ID patterns
        vendor_id_lower = vendor_id.lower()
        
        # Mock verification logic
        if 'verified' in vendor_id_lower or 'trusted' in vendor_id_lower:
            return {
                'is_verified': True,
                'confidence_score': 0.95,
                'verification_method': 'tax_id_verification',
                'verified_at': datetime.now(timezone.utc).isoformat(),
                'details': {
                    'tax_id_valid': True,
                    'business_registered': True,
                    'address_verified': True,
                    'contact_verified': True
                }
            }
        elif 'suspicious' in vendor_id_lower or 'fake' in vendor_id_lower:
            return {
                'is_verified': False,
                'confidence_score': 0.1,
                'verification_method': 'tax_id_verification',
                'verified_at': datetime.now(timezone.utc).isoformat(),
                'details': {
                    'tax_id_valid': False,
                    'business_registered': False,
                    'address_verified': False,
                    'contact_verified': False
                }
            }
        else:
            # Default verification result
            return {
                'is_verified': True,
                'confidence_score': 0.7,
                'verification_method': 'basic_verification',
                'verified_at': datetime.now(timezone.utc).isoformat(),
                'details': {
                    'tax_id_valid': True,
                    'business_registered': True,
                    'address_verified': False,
                    'contact_verified': False
                }
            }
    
    def verify_vendor_api(self, vendor_id: str) -> Dict[str, Any]:
        """Public API for vendor verification"""
        try:
            # In production, make actual API call
            response = requests.get(
                f"{self.api_base_url}/verify/{vendor_id}",
                timeout=10,
                headers={'Authorization': f'Bearer {os.environ.get("VENDOR_API_KEY", "mock-key")}'}
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                return {
                    'is_verified': False,
                    'confidence_score': 0.0,
                    'error': f'API returned status {response.status_code}'
                }
        except Exception as e:
            # Fallback to mock verification
            return self._mock_vendor_verification(vendor_id, {})


class RoleBasedAccessControl:
    """Role-based access control system"""
    
    def __init__(self):
        self.roles = {
            'employee': {
                'permissions': ['submit_invoice', 'view_own_invoices'],
                'approval_limit': 0
            },
            'auditor': {
                'permissions': ['submit_invoice', 'view_all_invoices', 'review_flagged', 'view_audit_logs'],
                'approval_limit': 0
            },
            'manager': {
                'permissions': ['submit_invoice', 'view_all_invoices', 'approve_invoices', 'view_audit_logs'],
                'approval_limit': 50000
            },
            'admin': {
                'permissions': ['*'],  # All permissions
                'approval_limit': float('inf')
            }
        }
    
    def check_permission(self, user_role: str, permission: str) -> bool:
        """Check if user role has specific permission"""
        if user_role not in self.roles:
            return False
        
        role_permissions = self.roles[user_role]['permissions']
        return '*' in role_permissions or permission in role_permissions
    
    def can_approve_amount(self, user_role: str, amount: float) -> bool:
        """Check if user can approve invoices up to given amount"""
        if user_role not in self.roles:
            return False
        
        approval_limit = self.roles[user_role]['approval_limit']
        return amount <= approval_limit
    
    def get_required_approver(self, amount: float, region: str) -> str:
        """Determine required approver level based on amount and region"""
        if amount <= 1000:
            return 'manager'
        elif amount <= 10000:
            return 'senior_manager'
        elif amount <= 100000:
            return 'director'
        else:
            return 'cfo'


class DigitalSignature:
    """Digital signature for audit logs"""
    
    def __init__(self, private_key: Optional[str] = None):
        self.private_key = private_key or os.environ.get('DIGITAL_SIGNATURE_KEY', 'default-signature-key')
    
    def sign_data(self, data: str) -> str:
        """Create digital signature for data"""
        # Simple HMAC-based signature (in production, use proper digital certificates)
        signature = hashlib.sha256(f"{data}{self.private_key}".encode()).hexdigest()
        return signature
    
    def verify_signature(self, data: str, signature: str) -> bool:
        """Verify digital signature"""
        expected_signature = self.sign_data(data)
        return signature == expected_signature
    
    def sign_audit_log(self, audit_log: AuditLog) -> AuditLog:
        """Sign audit log entry"""
        # Create signature data
        signature_data = f"{audit_log.timestamp.isoformat()}{audit_log.action}{audit_log.resource_id}{json.dumps(audit_log.details, sort_keys=True)}"
        audit_log.digital_signature = self.sign_data(signature_data)
        return audit_log


class SecurityManager:
    """Main security manager combining all security components"""
    
    def __init__(self):
        self.encryption = EncryptionManager()
        self.tokenizer = Tokenizer()
        self.vendor_auth = VendorAuthenticator()
        self.rbac = RoleBasedAccessControl()
        self.digital_signature = DigitalSignature()
    
    def secure_invoice_data(self, invoice: Invoice) -> Invoice:
        """Apply all security measures to invoice data"""
        # Tokenize sensitive fields
        secure_invoice = self.tokenizer.tokenize_invoice(invoice)
        
        # Encrypt sensitive data in OCR data if present
        if secure_invoice.ocr_data:
            secure_invoice.ocr_data = self.encryption.encrypt_dict(secure_invoice.ocr_data)
        
        return secure_invoice
    
    def verify_vendor_security(self, vendor_id: str, vendor_data: Dict[str, Any]) -> Dict[str, Any]:
        """Comprehensive vendor security verification"""
        # Verify vendor authenticity
        verification_result = self.vendor_auth.verify_vendor(vendor_id, vendor_data)
        
        # Add security score
        security_score = self._calculate_security_score(verification_result)
        verification_result['security_score'] = security_score
        
        return verification_result
    
    def _calculate_security_score(self, verification_result: Dict[str, Any]) -> float:
        """Calculate overall security score for vendor"""
        base_score = verification_result.get('confidence_score', 0.0)
        
        # Adjust based on verification details
        details = verification_result.get('details', {})
        if details.get('tax_id_valid'):
            base_score += 0.1
        if details.get('business_registered'):
            base_score += 0.1
        if details.get('address_verified'):
            base_score += 0.1
        if details.get('contact_verified'):
            base_score += 0.1
        
        return min(base_score, 1.0)
    
    def create_secure_audit_log(self, action: str, resource_type: str, resource_id: str, 
                               details: Dict[str, Any], user_id: Optional[str] = None) -> AuditLog:
        """Create digitally signed audit log"""
        audit_log = AuditLog(
            log_id=None,  # Will be auto-generated
            timestamp=datetime.now(timezone.utc),
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details
        )
        
        # Sign the audit log
        return self.digital_signature.sign_audit_log(audit_log)
