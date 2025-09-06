"""
Enhanced Data Models for Global AI Expense & Compliance Auditor
"""
import json
import hashlib
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum
import uuid


class InvoiceStatus(Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    FLAGGED = "flagged"
    APPROVED = "approved"
    REJECTED = "rejected"
    PAID = "paid"


class FraudType(Enum):
    GHOST_VENDOR = "ghost_vendor"
    DUPLICATE_INVOICE = "duplicate_invoice"
    BILL_SPLITTING = "bill_splitting"
    VENDOR_AUTH_FAILED = "vendor_auth_failed"
    AMOUNT_ANOMALY = "amount_anomaly"


class ApprovalStatus(Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    ESCALATED = "escalated"


@dataclass
class Vendor:
    """Vendor master data model"""
    vendor_id: str
    name: str
    tax_id: str
    address: Dict[str, str]
    contact_info: Dict[str, str]
    region: str
    currency: str
    trust_score: float = 1.0
    is_verified: bool = False
    created_at: datetime = None
    updated_at: datetime = None
    
    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now(timezone.utc)
        if self.updated_at is None:
            self.updated_at = datetime.now(timezone.utc)
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Vendor':
        return cls(**data)


@dataclass
class LineItem:
    """Invoice line item model"""
    description: str
    quantity: float
    unit_price: float
    total: float
    tax_rate: float = 0.0
    category: str = ""


@dataclass
class Invoice:
    """Enhanced invoice model with fraud detection fields"""
    invoice_id: str
    invoice_number: str
    vendor_id: str
    vendor_name: str
    date: datetime
    due_date: Optional[datetime] = None
    line_items: List[LineItem] = None
    subtotal: float = 0.0
    tax_amount: float = 0.0
    total_amount: float = 0.0
    currency: str = "USD"
    region: str = "US-East"
    status: InvoiceStatus = InvoiceStatus.PENDING
    fraud_flags: List[FraudType] = None
    fraud_score: float = 0.0
    approval_status: ApprovalStatus = ApprovalStatus.PENDING
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    created_at: datetime = None
    updated_at: datetime = None
    file_path: Optional[str] = None
    ocr_data: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.line_items is None:
            self.line_items = []
        if self.fraud_flags is None:
            self.fraud_flags = []
        if self.created_at is None:
            self.created_at = datetime.now(timezone.utc)
        if self.updated_at is None:
            self.updated_at = datetime.now(timezone.utc)
    
    def calculate_hash(self) -> str:
        """Generate hash for duplicate detection"""
        hash_data = {
            'invoice_number': self.invoice_number,
            'vendor_id': self.vendor_id,
            'line_items': [item.__dict__ for item in self.line_items],
            'total_amount': self.total_amount
        }
        return hashlib.sha256(json.dumps(hash_data, sort_keys=True).encode()).hexdigest()
    
    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        # Convert datetime objects to ISO strings
        for key, value in data.items():
            if isinstance(value, datetime):
                data[key] = value.isoformat()
            elif isinstance(value, list) and value and isinstance(value[0], LineItem):
                data[key] = [item.__dict__ for item in value]
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Invoice':
        # Convert ISO strings back to datetime objects
        for key in ['date', 'due_date', 'created_at', 'updated_at', 'approved_at']:
            if key in data and data[key]:
                data[key] = datetime.fromisoformat(data[key].replace('Z', '+00:00'))
        
        # Convert line items
        if 'line_items' in data and data['line_items']:
            data['line_items'] = [LineItem(**item) for item in data['line_items']]
        
        return cls(**data)


@dataclass
class AuditLog:
    """Immutable audit log entry"""
    log_id: str
    timestamp: datetime
    user_id: Optional[str]
    action: str
    resource_type: str
    resource_id: str
    details: Dict[str, Any]
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    digital_signature: Optional[str] = None
    status: str = 'success'  # success, warning, error
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now(timezone.utc)
        if self.log_id is None:
            self.log_id = str(uuid.uuid4())
    
    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data['timestamp'] = self.timestamp.isoformat()
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AuditLog':
        if 'timestamp' in data and data['timestamp']:
            data['timestamp'] = datetime.fromisoformat(data['timestamp'].replace('Z', '+00:00'))
        return cls(**data)


@dataclass
class ApprovalRequest:
    """Approval request model"""
    request_id: str
    invoice_id: str
    amount: float
    currency: str
    vendor_name: str
    region: str
    requested_by: str
    requested_at: datetime
    approver_id: str
    status: ApprovalStatus = ApprovalStatus.PENDING
    approved_at: Optional[datetime] = None
    comments: Optional[str] = None
    escalation_level: int = 1
    
    def __post_init__(self):
        if self.request_id is None:
            self.request_id = str(uuid.uuid4())
        if self.requested_at is None:
            self.requested_at = datetime.now(timezone.utc)
    
    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data['requested_at'] = self.requested_at.isoformat()
        if self.approved_at:
            data['approved_at'] = self.approved_at.isoformat()
        return data


@dataclass
class FraudDetectionResult:
    """Result of fraud detection analysis"""
    invoice_id: str
    fraud_types: List[FraudType]
    fraud_score: float
    confidence: float
    details: Dict[str, Any]
    recommendations: List[str]
    detected_at: datetime = None
    
    def __post_init__(self):
        if self.detected_at is None:
            self.detected_at = datetime.now(timezone.utc)
    
    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data['detected_at'] = self.detected_at.isoformat()
        data['fraud_types'] = [ft.value for ft in self.fraud_types]
        return data


# Global configuration
class Config:
    """Global configuration for the system"""
    # Approval thresholds by region and currency
    APPROVAL_THRESHOLDS = {
        "US-East": {"USD": 10000, "EUR": 8500, "GBP": 7500},
        "US-West": {"USD": 10000, "EUR": 8500, "GBP": 7500},
        "EU-West": {"EUR": 8500, "USD": 10000, "GBP": 7500},
        "EU-East": {"EUR": 8500, "USD": 10000, "GBP": 7500},
        "APAC": {"USD": 10000, "EUR": 8500, "GBP": 7500, "INR": 750000},
    }
    
    # Currency conversion rates (mock - in production, use real-time rates)
    CURRENCY_RATES = {
        "USD": 1.0,
        "EUR": 0.85,
        "GBP": 0.75,
        "INR": 75.0,
        "JPY": 110.0,
        "CAD": 1.25,
        "AUD": 1.35
    }
    
    # Fraud detection thresholds
    FRAUD_THRESHOLDS = {
        "ghost_vendor": 0.8,
        "duplicate_invoice": 0.9,
        "bill_splitting": 0.7,
        "vendor_auth_failed": 0.9,
        "amount_anomaly": 0.6
    }
    
    # Bill splitting detection parameters
    BILL_SPLITTING_CONFIG = {
        "time_window_hours": 24,
        "amount_tolerance_percent": 5.0,
        "max_invoices_per_vendor": 3
    }
