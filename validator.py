"""
Fraud Detection and Validation Module
"""
import json
import hashlib
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import asdict
import re

from models import (
    Invoice, Vendor, FraudType, FraudDetectionResult, 
    Config, LineItem, InvoiceStatus
)


class FraudDetector:
    """Main fraud detection engine"""
    
    def __init__(self, vendors_db: Dict[str, Vendor], invoices_db: List[Invoice]):
        self.vendors_db = vendors_db
        self.invoices_db = invoices_db
        self.config = Config()
    
    def detect_fraud(self, invoice: Invoice) -> FraudDetectionResult:
        """Main fraud detection pipeline"""
        fraud_types = []
        fraud_score = 0.0
        details = {}
        recommendations = []
        
        # Run all fraud detection checks
        ghost_vendor_result = self.detect_ghost_vendor(invoice)
        if ghost_vendor_result['is_fraud']:
            fraud_types.append(FraudType.GHOST_VENDOR)
            fraud_score += ghost_vendor_result['score']
            details['ghost_vendor'] = ghost_vendor_result['details']
            recommendations.append("Verify vendor registration and authenticity")
        
        duplicate_result = self.detect_duplicate_invoice(invoice)
        if duplicate_result['is_fraud']:
            fraud_types.append(FraudType.DUPLICATE_INVOICE)
            fraud_score += duplicate_result['score']
            details['duplicate'] = duplicate_result['details']
            recommendations.append("Review for potential duplicate payment")
        
        bill_splitting_result = self.detect_bill_splitting(invoice)
        if bill_splitting_result['is_fraud']:
            fraud_types.append(FraudType.BILL_SPLITTING)
            fraud_score += bill_splitting_result['score']
            details['bill_splitting'] = bill_splitting_result['details']
            recommendations.append("Investigate potential bill splitting scheme")
        
        amount_anomaly_result = self.detect_amount_anomaly(invoice)
        if amount_anomaly_result['is_fraud']:
            fraud_types.append(FraudType.AMOUNT_ANOMALY)
            fraud_score += amount_anomaly_result['score']
            details['amount_anomaly'] = amount_anomaly_result['details']
            recommendations.append("Review amount for unusual patterns")
        
        # Calculate confidence based on number of fraud indicators
        confidence = min(fraud_score / len(FraudType), 1.0) if fraud_types else 0.0
        
        return FraudDetectionResult(
            invoice_id=invoice.invoice_id,
            fraud_types=fraud_types,
            fraud_score=fraud_score,
            confidence=confidence,
            details=details,
            recommendations=recommendations
        )
    
    def detect_ghost_vendor(self, invoice: Invoice) -> Dict[str, Any]:
        """Detect if vendor exists in master database"""
        vendor_id = invoice.vendor_id.lower()
        vendor_name = invoice.vendor_name.lower()
        
        # Check exact vendor ID match
        if vendor_id in self.vendors_db:
            vendor = self.vendors_db[vendor_id]
            return {
                'is_fraud': False,
                'score': 0.0,
                'details': {
                    'vendor_found': True,
                    'vendor_trust_score': vendor.trust_score,
                    'vendor_verified': vendor.is_verified
                }
            }
        
        # Check name similarity (fuzzy matching)
        name_matches = []
        for vid, vendor in self.vendors_db.items():
            if self._calculate_name_similarity(vendor_name, vendor.name.lower()) > 0.8:
                name_matches.append({
                    'vendor_id': vid,
                    'name': vendor.name,
                    'similarity': self._calculate_name_similarity(vendor_name, vendor.name.lower())
                })
        
        if name_matches:
            best_match = max(name_matches, key=lambda x: x['similarity'])
            return {
                'is_fraud': False,
                'score': 0.2,  # Low score for name mismatch
                'details': {
                    'vendor_found': True,
                    'exact_match': False,
                    'best_match': best_match,
                    'recommendation': f"Consider using vendor ID: {best_match['vendor_id']}"
                }
            }
        
        # No vendor found - potential ghost vendor
        return {
            'is_fraud': True,
            'score': 0.9,
            'details': {
                'vendor_found': False,
                'vendor_id': invoice.vendor_id,
                'vendor_name': invoice.vendor_name,
                'searched_in_db': len(self.vendors_db)
            }
        }
    
    def detect_duplicate_invoice(self, invoice: Invoice) -> Dict[str, Any]:
        """Detect duplicate invoices using hash comparison"""
        invoice_hash = invoice.calculate_hash()
        duplicates = []
        
        for existing_invoice in self.invoices_db:
            if existing_invoice.invoice_id != invoice.invoice_id:
                existing_hash = existing_invoice.calculate_hash()
                if invoice_hash == existing_hash:
                    duplicates.append({
                        'invoice_id': existing_invoice.invoice_id,
                        'invoice_number': existing_invoice.invoice_number,
                        'date': existing_invoice.date.isoformat(),
                        'amount': existing_invoice.total_amount,
                        'status': existing_invoice.status.value
                    })
        
        if duplicates:
            return {
                'is_fraud': True,
                'score': 0.95,
                'details': {
                    'duplicate_count': len(duplicates),
                    'duplicates': duplicates,
                    'invoice_hash': invoice_hash
                }
            }
        
        return {
            'is_fraud': False,
            'score': 0.0,
            'details': {'duplicate_count': 0}
        }
    
    def detect_bill_splitting(self, invoice: Invoice) -> Dict[str, Any]:
        """Detect potential bill splitting schemes"""
        config = self.config.BILL_SPLITTING_CONFIG
        time_window = timedelta(hours=config['time_window_hours'])
        threshold = self._get_approval_threshold(invoice.region, invoice.currency)
        
        if not threshold:
            return {'is_fraud': False, 'score': 0.0, 'details': {}}
        
        # Find recent invoices from same vendor
        recent_invoices = []
        for existing_invoice in self.invoices_db:
            if (existing_invoice.vendor_id == invoice.vendor_id and
                existing_invoice.invoice_id != invoice.invoice_id and
                abs((existing_invoice.date - invoice.date).total_seconds()) <= time_window.total_seconds()):
                recent_invoices.append(existing_invoice)
        
        if not recent_invoices:
            return {'is_fraud': False, 'score': 0.0, 'details': {}}
        
        # Check if amounts are just below threshold
        total_amount = invoice.total_amount
        for recent_invoice in recent_invoices:
            total_amount += recent_invoice.total_amount
        
        # Check if individual invoices are below threshold but total exceeds it
        individual_below_threshold = all(
            inv.total_amount < threshold for inv in [invoice] + recent_invoices
        )
        total_above_threshold = total_amount > threshold
        
        if individual_below_threshold and total_above_threshold:
            return {
                'is_fraud': True,
                'score': 0.8,
                'details': {
                    'threshold': threshold,
                    'total_amount': total_amount,
                    'invoice_count': len(recent_invoices) + 1,
                    'recent_invoices': [
                        {
                            'invoice_id': inv.invoice_id,
                            'amount': inv.total_amount,
                            'date': inv.date.isoformat()
                        } for inv in recent_invoices
                    ]
                }
            }
        
        return {'is_fraud': False, 'score': 0.0, 'details': {}}
    
    def detect_amount_anomaly(self, invoice: Invoice) -> Dict[str, Any]:
        """Detect unusual amount patterns"""
        vendor_id = invoice.vendor_id
        
        # Get historical data for this vendor
        vendor_invoices = [
            inv for inv in self.invoices_db 
            if inv.vendor_id == vendor_id and inv.invoice_id != invoice.invoice_id
        ]
        
        if len(vendor_invoices) < 3:  # Need at least 3 historical invoices
            return {'is_fraud': False, 'score': 0.0, 'details': {}}
        
        # Calculate statistical measures
        amounts = [inv.total_amount for inv in vendor_invoices]
        mean_amount = sum(amounts) / len(amounts)
        variance = sum((x - mean_amount) ** 2 for x in amounts) / len(amounts)
        std_dev = variance ** 0.5
        
        # Check if current amount is significantly different
        z_score = abs(invoice.total_amount - mean_amount) / std_dev if std_dev > 0 else 0
        
        # Flag if z-score > 3 (statistical outlier)
        if z_score > 3:
            return {
                'is_fraud': True,
                'score': min(z_score / 5.0, 1.0),  # Normalize to 0-1
                'details': {
                    'z_score': z_score,
                    'mean_amount': mean_amount,
                    'std_dev': std_dev,
                    'current_amount': invoice.total_amount,
                    'historical_count': len(vendor_invoices)
                }
            }
        
        return {'is_fraud': False, 'score': 0.0, 'details': {}}
    
    def _calculate_name_similarity(self, name1: str, name2: str) -> float:
        """Calculate similarity between two vendor names"""
        # Simple Jaccard similarity
        words1 = set(name1.lower().split())
        words2 = set(name2.lower().split())
        
        if not words1 and not words2:
            return 1.0
        if not words1 or not words2:
            return 0.0
        
        intersection = len(words1.intersection(words2))
        union = len(words1.union(words2))
        
        return intersection / union if union > 0 else 0.0
    
    def _get_approval_threshold(self, region: str, currency: str) -> Optional[float]:
        """Get approval threshold for region and currency"""
        thresholds = self.config.APPROVAL_THRESHOLDS.get(region, {})
        return thresholds.get(currency)


class InvoiceValidator:
    """Invoice validation and normalization"""
    
    def __init__(self):
        self.config = Config()
    
    def validate_invoice(self, invoice: Invoice) -> Dict[str, Any]:
        """Validate invoice data integrity"""
        errors = []
        warnings = []
        
        # Required field validation
        if not invoice.invoice_number:
            errors.append("Invoice number is required")
        
        if not invoice.vendor_id:
            errors.append("Vendor ID is required")
        
        if not invoice.vendor_name:
            errors.append("Vendor name is required")
        
        if invoice.total_amount <= 0:
            errors.append("Total amount must be positive")
        
        # Date validation
        if invoice.date > datetime.now():
            warnings.append("Invoice date is in the future")
        
        # Currency validation
        if invoice.currency not in self.config.CURRENCY_RATES:
            warnings.append(f"Unknown currency: {invoice.currency}")
        
        # Line items validation
        if not invoice.line_items:
            warnings.append("No line items found")
        else:
            line_total = sum(item.total for item in invoice.line_items)
            if abs(line_total - invoice.subtotal) > 0.01:  # Allow for rounding
                errors.append("Line items total doesn't match subtotal")
        
        return {
            'is_valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings
        }
    
    def normalize_currency(self, amount: float, from_currency: str, to_currency: str = "USD") -> float:
        """Convert amount from one currency to another"""
        if from_currency == to_currency:
            return amount
        
        rates = self.config.CURRENCY_RATES
        if from_currency not in rates or to_currency not in rates:
            return amount  # Return original if conversion not available
        
        # Convert to USD first, then to target currency
        usd_amount = amount / rates[from_currency]
        return usd_amount * rates[to_currency]
    
    def extract_invoice_data(self, ocr_text: str) -> Dict[str, Any]:
        """Extract structured data from OCR text"""
        data = {
            'invoice_number': self._extract_invoice_number(ocr_text),
            'date': self._extract_date(ocr_text),
            'total_amount': self._extract_total_amount(ocr_text),
            'currency': self._extract_currency(ocr_text),
            'vendor_name': self._extract_vendor_name(ocr_text),
            'line_items': self._extract_line_items(ocr_text)
        }
        
        return data
    
    def _extract_invoice_number(self, text: str) -> Optional[str]:
        """Extract invoice number using regex patterns"""
        patterns = [
            r'Invoice\s*#?\s*:?\s*([A-Z0-9\-]+)',
            r'INV\s*#?\s*:?\s*([A-Z0-9\-]+)',
            r'Bill\s*#?\s*:?\s*([A-Z0-9\-]+)',
            r'Number\s*:?\s*([A-Z0-9\-]+)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1)
        
        return None
    
    def _extract_date(self, text: str) -> Optional[datetime]:
        """Extract invoice date"""
        date_patterns = [
            r'(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4})',
            r'(\d{4}[/\-]\d{1,2}[/\-]\d{1,2})',
            r'(\d{1,2}\s+\w+\s+\d{2,4})'
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, text)
            if match:
                try:
                    date_str = match.group(1)
                    # Try different date formats
                    for fmt in ['%m/%d/%Y', '%d/%m/%Y', '%Y-%m-%d', '%d %B %Y']:
                        try:
                            return datetime.strptime(date_str, fmt)
                        except ValueError:
                            continue
                except:
                    continue
        
        return None
    
    def _extract_total_amount(self, text: str) -> Optional[float]:
        """Extract total amount"""
        patterns = [
            r'Total\s*:?\s*\$?([\d,]+\.?\d*)',
            r'Amount\s*Due\s*:?\s*\$?([\d,]+\.?\d*)',
            r'Grand\s*Total\s*:?\s*\$?([\d,]+\.?\d*)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                try:
                    amount_str = match.group(1).replace(',', '')
                    return float(amount_str)
                except ValueError:
                    continue
        
        return None
    
    def _extract_currency(self, text: str) -> str:
        """Extract currency from text"""
        currency_patterns = {
            'USD': r'\$|USD|US\s*Dollar',
            'EUR': r'€|EUR|Euro',
            'GBP': r'£|GBP|Pound',
            'INR': r'₹|INR|Rupee'
        }
        
        for currency, pattern in currency_patterns.items():
            if re.search(pattern, text, re.IGNORECASE):
                return currency
        
        return 'USD'  # Default currency
    
    def _extract_vendor_name(self, text: str) -> Optional[str]:
        """Extract vendor name from text"""
        # Look for common vendor name patterns
        patterns = [
            r'From\s*:?\s*([A-Za-z\s&.,]+)',
            r'Vendor\s*:?\s*([A-Za-z\s&.,]+)',
            r'Bill\s*To\s*:?\s*([A-Za-z\s&.,]+)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        
        return None
    
    def _extract_line_items(self, text: str) -> List[Dict[str, Any]]:
        """Extract line items from OCR text"""
        # This is a simplified implementation
        # In production, you'd use more sophisticated NLP techniques
        line_items = []
        
        # Look for table-like structures
        lines = text.split('\n')
        for line in lines:
            # Simple pattern matching for line items
            if re.search(r'\d+\s+[A-Za-z\s]+\s+\$?\d+\.?\d*', line):
                parts = line.split()
                if len(parts) >= 3:
                    try:
                        quantity = float(parts[0])
                        description = ' '.join(parts[1:-1])
                        price = float(parts[-1].replace('$', ''))
                        
                        line_items.append({
                            'description': description,
                            'quantity': quantity,
                            'unit_price': price / quantity if quantity > 0 else price,
                            'total': price,
                            'tax_rate': 0.0,
                            'category': ''
                        })
                    except (ValueError, IndexError):
                        continue
        
        return line_items
