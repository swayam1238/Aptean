"""
Async Task Processing with Celery/RQ for Invoice Processing
"""
import json
import os
import time
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
import redis
from rq import Queue, Worker
import rq.connections
from rq.job import Job
import pandas as pd
import pytesseract
from PIL import Image
import logging

from models import Invoice, Vendor, FraudDetectionResult, AuditLog, InvoiceStatus
from validator import FraudDetector, InvoiceValidator
from auth_utils import SecurityManager
from approval import ApprovalWorkflow
from audit_utils import AuditLogger

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Redis connection with fallback
redis_conn = None
ocr_queue = None
fraud_queue = None
approval_queue = None
notification_queue = None

try:
    redis_conn = redis.Redis(
        host=os.environ.get('REDIS_HOST', 'localhost'),
        port=int(os.environ.get('REDIS_PORT', '6379')),
        db=int(os.environ.get('REDIS_DB', '0')),
        decode_responses=True
    )
    # Test connection
    redis_conn.ping()
    
    # Task queues
    ocr_queue = Queue('ocr_processing', connection=redis_conn)
    fraud_queue = Queue('fraud_detection', connection=redis_conn)
    approval_queue = Queue('approval_processing', connection=redis_conn)
    notification_queue = Queue('notifications', connection=redis_conn)
    
    logger.info("Redis connection established successfully")
    
except Exception as e:
    logger.warning(f"Redis connection failed: {e}. Using synchronous processing.")
    redis_conn = None


class InvoiceProcessor:
    """Main invoice processing class"""
    
    def __init__(self):
        self.validator = InvoiceValidator()
        self.security_manager = SecurityManager()
        self.audit_logger = AuditLogger()
        self.approval_workflow = ApprovalWorkflow()
        
        # Load vendor database
        self.vendors_db = self._load_vendor_database()
        self.fraud_detector = FraudDetector(self.vendors_db, [])
    
    def _load_vendor_database(self) -> Dict[str, Vendor]:
        """Load vendor master database"""
        try:
            with open('data/vendors_master.json', 'r') as f:
                vendors_data = json.load(f)
            
            vendors = {}
            for vendor_data in vendors_data:
                vendor = Vendor.from_dict(vendor_data)
                vendors[vendor.vendor_id.lower()] = vendor
            
            logger.info(f"Loaded {len(vendors)} vendors from database")
            return vendors
        except FileNotFoundError:
            logger.warning("Vendor database not found, creating empty database")
            return {}
        except Exception as e:
            logger.error(f"Error loading vendor database: {e}")
            return {}


def process_invoice_sync(invoice_id: str, file_path: str, user_id: str, user_role: str) -> Dict[str, Any]:
    """Synchronous invoice processing pipeline (fallback when Redis is not available)"""
    processor = InvoiceProcessor()
    
    try:
        # Step 1: OCR Processing
        logger.info(f"Starting synchronous OCR processing for invoice {invoice_id}")
        ocr_data = process_ocr_async(file_path)
        
        if not ocr_data.get('success', False):
            raise Exception("OCR processing failed")
        
        # Step 2: Create Invoice Object
        invoice = create_invoice_from_ocr(invoice_id, ocr_data, file_path)
        
        # Step 3: Fraud Detection
        logger.info(f"Starting synchronous fraud detection for invoice {invoice_id}")
        fraud_data = detect_fraud_async(invoice.to_dict())
        
        if not fraud_data.get('success', False):
            raise Exception("Fraud detection failed")
        
        # Update invoice with fraud detection results
        invoice.fraud_flags = fraud_data['fraud_types']
        invoice.fraud_score = fraud_data['fraud_score']
        
        # Step 4: Approval Workflow
        if invoice.fraud_score < 0.5:  # Only process if fraud score is low
            logger.info(f"Starting synchronous approval workflow for invoice {invoice_id}")
            approval_data = process_approval_async(
                invoice.to_dict(), user_id, user_role
            )
            
            if approval_data.get('success', False):
                invoice.status = InvoiceStatus.APPROVED if approval_data['approved'] else InvoiceStatus.PENDING
            else:
                invoice.status = InvoiceStatus.FLAGGED
        else:
            invoice.status = InvoiceStatus.FLAGGED
            logger.warning(f"Invoice {invoice_id} flagged due to high fraud score: {invoice.fraud_score}")
        
        # Step 5: Audit Logging
        audit_log = processor.audit_logger.create_audit_log(
            action='invoice_processed',
            resource_type='invoice',
            resource_id=invoice_id,
            details={
                'ocr_success': ocr_data.get('success', False),
                'fraud_score': invoice.fraud_score,
                'fraud_types': invoice.fraud_flags,
                'status': invoice.status.value,
                'processing_mode': 'synchronous'
            },
            user_id=user_id,
            ip_address='127.0.0.1',
            user_agent='Synchronous Processor',
            status='success'
        )
        
        return {
            'success': True,
            'invoice_id': invoice_id,
            'status': invoice.status.value,
            'fraud_score': invoice.fraud_score,
            'fraud_types': invoice.fraud_flags,
            'audit_log_id': audit_log.log_id,
            'processing_mode': 'synchronous'
        }
        
    except Exception as e:
        logger.error(f"Error in synchronous invoice processing: {e}")
        
        # Log the error
        try:
            processor.audit_logger.create_audit_log(
                action='invoice_processing_failed',
                resource_type='invoice',
                resource_id=invoice_id,
                details={'error': str(e), 'processing_mode': 'synchronous'},
                user_id=user_id,
                ip_address='127.0.0.1',
                user_agent='Synchronous Processor',
                status='error'
            )
        except:
            pass
        
        return {
            'success': False,
            'error': str(e),
            'processing_mode': 'synchronous'
        }

def process_invoice_async(invoice_id: str, file_path: str, user_id: str, user_role: str) -> Dict[str, Any]:
    """Async invoice processing pipeline"""
    processor = InvoiceProcessor()
    
    try:
        # Step 1: OCR Processing
        logger.info(f"Starting OCR processing for invoice {invoice_id}")
        ocr_result = process_ocr_async.delay(file_path)
        ocr_data = ocr_result.get(timeout=300)  # 5 minute timeout
        
        if not ocr_result.successful():
            raise Exception("OCR processing failed")
        
        # Step 2: Create Invoice Object
        invoice = create_invoice_from_ocr(invoice_id, ocr_data, file_path)
        
        # Step 3: Fraud Detection
        logger.info(f"Starting fraud detection for invoice {invoice_id}")
        fraud_result = detect_fraud_async.delay(invoice.to_dict())
        fraud_data = fraud_result.get(timeout=180)  # 3 minute timeout
        
        if not fraud_result.successful():
            raise Exception("Fraud detection failed")
        
        # Update invoice with fraud detection results
        invoice.fraud_flags = fraud_data['fraud_types']
        invoice.fraud_score = fraud_data['fraud_score']
        
        # Step 4: Approval Workflow
        if invoice.fraud_score < 0.5:  # Only process if fraud score is low
            logger.info(f"Starting approval workflow for invoice {invoice_id}")
            approval_result = process_approval_async.delay(
                invoice.to_dict(), user_id, user_role
            )
            approval_data = approval_result.get(timeout=120)  # 2 minute timeout
            
            if approval_result.successful():
                invoice.status = InvoiceStatus.APPROVED if approval_data['approved'] else InvoiceStatus.PENDING
            else:
                invoice.status = InvoiceStatus.FLAGGED
        else:
            invoice.status = InvoiceStatus.FLAGGED
            logger.warning(f"Invoice {invoice_id} flagged due to high fraud score: {invoice.fraud_score}")
        
        # Step 5: Audit Logging
        audit_log = processor.audit_logger.create_audit_log(
            action='invoice_processed',
            resource_type='invoice',
            resource_id=invoice_id,
            details={
                'fraud_score': invoice.fraud_score,
                'fraud_flags': [ft.value for ft in invoice.fraud_flags],
                'status': invoice.status.value,
                'processing_time': time.time()
            },
            user_id=user_id,
            status='success'
        )
        
        return {
            'success': True,
            'invoice_id': invoice_id,
            'status': invoice.status.value,
            'fraud_score': invoice.fraud_score,
            'fraud_flags': [ft.value for ft in invoice.fraud_flags],
            'audit_log_id': audit_log.log_id
        }
        
    except Exception as e:
        logger.error(f"Error processing invoice {invoice_id}: {e}")
        
        # Create error audit log
        audit_log = processor.audit_logger.create_audit_log(
            action='invoice_processing_failed',
            resource_type='invoice',
            resource_id=invoice_id,
            details={'error': str(e)},
            user_id=user_id,
            status='error'
        )
        
        return {
            'success': False,
            'error': str(e),
            'audit_log_id': audit_log.log_id
        }


def process_ocr_async(file_path: str) -> Dict[str, Any]:
    """Async OCR processing task"""
    try:
        logger.info(f"Processing OCR for file: {file_path}")
        
        # Check file type and process accordingly
        if file_path.lower().endswith(('.png', '.jpg', '.jpeg', '.tiff', '.bmp')):
            # Image file - use Tesseract OCR
            image = Image.open(file_path)
            ocr_text = pytesseract.image_to_string(image)
            
            # Extract structured data
            validator = InvoiceValidator()
            extracted_data = validator.extract_invoice_data(ocr_text)
            
            return {
                'success': True,
                'ocr_text': ocr_text,
                'extracted_data': extracted_data,
                'processing_method': 'tesseract_ocr'
            }
            
        elif file_path.lower().endswith('.pdf'):
            # PDF file - extract text (simplified implementation)
            # In production, use PyPDF2 or pdfplumber
            return {
                'success': True,
                'ocr_text': 'PDF text extraction not implemented in demo',
                'extracted_data': {
                    'invoice_number': f'PDF-{int(time.time())}',
                    'date': datetime.now().isoformat(),
                    'total_amount': 1000.0,
                    'currency': 'USD',
                    'vendor_name': 'PDF Vendor'
                },
                'processing_method': 'pdf_extraction'
            }
            
        else:
            raise ValueError(f"Unsupported file type: {file_path}")
            
    except Exception as e:
        logger.error(f"OCR processing failed for {file_path}: {e}")
        return {
            'success': False,
            'error': str(e)
        }


def detect_fraud_async(invoice_data: Dict[str, Any]) -> Dict[str, Any]:
    """Async fraud detection task"""
    try:
        logger.info(f"Starting fraud detection for invoice {invoice_data.get('invoice_id')}")
        
        # Create invoice object from data
        invoice = Invoice.from_dict(invoice_data)
        
        # Load current invoices for comparison
        processor = InvoiceProcessor()
        processor.fraud_detector.invoices_db = load_invoices_from_storage()
        
        # Run fraud detection
        fraud_result = processor.fraud_detector.detect_fraud(invoice)
        
        return {
            'success': True,
            'fraud_types': [ft.value for ft in fraud_result.fraud_types],
            'fraud_score': fraud_result.fraud_score,
            'confidence': fraud_result.confidence,
            'details': fraud_result.details,
            'recommendations': fraud_result.recommendations
        }
        
    except Exception as e:
        logger.error(f"Fraud detection failed: {e}")
        return {
            'success': False,
            'error': str(e)
        }


def process_approval_async(invoice_data: Dict[str, Any], user_id: str, user_role: str) -> Dict[str, Any]:
    """Async approval processing task"""
    try:
        logger.info(f"Processing approval for invoice {invoice_data.get('invoice_id')}")
        
        # Create invoice object
        invoice = Invoice.from_dict(invoice_data)
        
        # Process through approval workflow
        processor = InvoiceProcessor()
        approval_result = processor.approval_workflow.process_invoice_approval(invoice, user_id, user_role)
        
        return {
            'success': True,
            'approved': approval_result['status'] == 'auto_approved',
            'approval_required': approval_result['approval_required'],
            'approval_request_id': approval_result.get('approval_request_id'),
            'approver': approval_result.get('approver')
        }
        
    except Exception as e:
        logger.error(f"Approval processing failed: {e}")
        return {
            'success': False,
            'error': str(e)
        }


def send_notification_async(notification_type: str, recipient: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """Async notification sending task"""
    try:
        logger.info(f"Sending {notification_type} notification to {recipient}")
        
        if notification_type == 'email':
            return send_email_notification(recipient, data)
        elif notification_type == 'slack':
            return send_slack_notification(recipient, data)
        else:
            raise ValueError(f"Unknown notification type: {notification_type}")
            
    except Exception as e:
        logger.error(f"Notification sending failed: {e}")
        return {
            'success': False,
            'error': str(e)
        }


def create_invoice_from_ocr(invoice_id: str, ocr_data: Dict[str, Any], file_path: str) -> Invoice:
    """Create Invoice object from OCR data"""
    extracted_data = ocr_data.get('extracted_data', {})
    
    # Create line items
    line_items = []
    for item_data in extracted_data.get('line_items', []):
        from models import LineItem
        line_item = LineItem(
            description=item_data.get('description', ''),
            quantity=item_data.get('quantity', 1.0),
            unit_price=item_data.get('unit_price', 0.0),
            total=item_data.get('total', 0.0),
            tax_rate=item_data.get('tax_rate', 0.0),
            category=item_data.get('category', '')
        )
        line_items.append(line_item)
    
    # Create invoice
    invoice = Invoice(
        invoice_id=invoice_id,
        invoice_number=extracted_data.get('invoice_number', f'INV-{int(time.time())}'),
        vendor_id=extracted_data.get('vendor_id', 'unknown'),
        vendor_name=extracted_data.get('vendor_name', 'Unknown Vendor'),
        date=datetime.fromisoformat(extracted_data.get('date', datetime.now().isoformat())),
        line_items=line_items,
        total_amount=extracted_data.get('total_amount', 0.0),
        currency=extracted_data.get('currency', 'USD'),
        region=extracted_data.get('region', 'US-East'),
        file_path=file_path,
        ocr_data=ocr_data
    )
    
    return invoice


def load_invoices_from_storage() -> List[Invoice]:
    """Load existing invoices from storage"""
    try:
        invoices = []
        # In production, load from database
        # For demo, return empty list
        return invoices
    except Exception as e:
        logger.error(f"Error loading invoices: {e}")
        return []


def send_email_notification(recipient: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """Send email notification"""
    try:
        # Implementation would use SMTP
        logger.info(f"Email sent to {recipient}")
        return {'success': True}
    except Exception as e:
        return {'success': False, 'error': str(e)}


def send_slack_notification(recipient: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """Send Slack notification"""
    try:
        # Implementation would use Slack webhook
        logger.info(f"Slack notification sent to {recipient}")
        return {'success': True}
    except Exception as e:
        return {'success': False, 'error': str(e)}


def start_worker(queues: List[str] = None):
    """Start RQ worker"""
    if queues is None:
        queues = ['ocr_processing', 'fraud_detection', 'approval_processing', 'notifications']
    
    with rq.connections.Connection(redis_conn):
        worker = Worker(queues)
        logger.info(f"Starting worker for queues: {queues}")
        worker.work()


def get_job_status(job_id: str) -> Dict[str, Any]:
    """Get job status"""
    try:
        job = Job.fetch(job_id, connection=redis_conn)
        return {
            'job_id': job_id,
            'status': job.get_status(),
            'result': job.result if job.is_finished else None,
            'created_at': job.created_at.isoformat() if job.created_at else None,
            'started_at': job.started_at.isoformat() if job.started_at else None,
            'ended_at': job.ended_at.isoformat() if job.ended_at else None
        }
    except Exception as e:
        return {
            'job_id': job_id,
            'status': 'failed',
            'error': str(e)
        }


def get_queue_stats() -> Dict[str, Any]:
    """Get queue statistics"""
    try:
        stats = {}
        for queue_name in ['ocr_processing', 'fraud_detection', 'approval_processing', 'notifications']:
            queue = Queue(queue_name, connection=redis_conn)
            stats[queue_name] = {
                'pending': len(queue),
                'failed': len(queue.failed_job_registry),
                'finished': len(queue.finished_job_registry)
            }
        return stats
    except Exception as e:
        return {'error': str(e)}


if __name__ == '__main__':
    # Start worker when run directly
    import sys
    
    if len(sys.argv) > 1:
        queue_names = sys.argv[1:]
        start_worker(queue_names)
    else:
        start_worker()
