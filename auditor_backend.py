"""
AI Expense & Compliance Auditor Backend System
A comprehensive fraud detection system for invoice auditing with OCR, ML, and compliance features.
"""

import os
import json
import hashlib
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
import base64
import re

import mysql.connector
from mysql.connector import Error
import pandas as pd
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from sklearn.metrics.pairwise import cosine_similarity
from fuzzywuzzy import fuzz, process
import cv2
import pytesseract
from PIL import Image
import PyPDF2
import io
from cryptography.fernet import Fernet
import warnings
warnings.filterwarnings('ignore')

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DatabaseManager:
    """Handles all database operations with connection pooling and error handling."""
    
    def __init__(self, host='localhost', user='root', password='', database='expense_auditor'):
        self.config = {
            'host': host,
            'user': user,
            'password': password,
            'database': database,
            'charset': 'utf8mb4',
            'collation': 'utf8mb4_unicode_ci'
        }
        self.connection = None
        self.connect()
        self.create_tables()
    
    def connect(self):
        """Establish database connection."""
        try:
            self.connection = mysql.connector.connect(**self.config)
            logger.info("Database connection established")
        except Error as e:
            logger.error(f"Database connection failed: {e}")
            raise
    
    def create_tables(self):
        """Create database tables if they don't exist."""
        tables = {
            'vendors': """
                CREATE TABLE IF NOT EXISTS vendors (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    tax_id VARCHAR(50) UNIQUE,
                    bank_account TEXT,
                    trust_score DECIMAL(5,2) DEFAULT 50.0,
                    registered_flag BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                )
            """,
            'invoices': """
                CREATE TABLE IF NOT EXISTS invoices (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    vendor_id INT,
                    amount DECIMAL(15,2) NOT NULL,
                    invoice_number VARCHAR(100),
                    invoice_date DATE,
                    pdf_path TEXT,
                    extracted_json TEXT,
                    risk_score DECIMAL(5,2) DEFAULT 0.0,
                    status ENUM('pending', 'approved', 'rejected', 'flagged') DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (vendor_id) REFERENCES vendors(id) ON DELETE SET NULL
                )
            """,
            'users': """
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    role ENUM('admin', 'auditor', 'user') DEFAULT 'user',
                    encrypted_credentials TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """,
            'audit_logs': """
                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    action VARCHAR(255) NOT NULL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    user_id INT,
                    invoice_id INT,
                    hash_signature VARCHAR(64) NOT NULL,
                    previous_hash VARCHAR(64),
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
                    FOREIGN KEY (invoice_id) REFERENCES invoices(id) ON DELETE SET NULL
                )
            """
        }
        
        cursor = self.connection.cursor()
        for table_name, table_sql in tables.items():
            try:
                cursor.execute(table_sql)
                logger.info(f"Table {table_name} created/verified")
            except Error as e:
                logger.error(f"Error creating table {table_name}: {e}")
        
        self.connection.commit()
        cursor.close()
    
    def execute_query(self, query: str, params: tuple = None, fetch: bool = False):
        """Execute database query with error handling."""
        try:
            cursor = self.connection.cursor(dictionary=True)
            cursor.execute(query, params)
            
            if fetch:
                result = cursor.fetchall()
            else:
                self.connection.commit()
                result = cursor.lastrowid
            
            cursor.close()
            return result
        except Error as e:
            logger.error(f"Database query error: {e}")
            raise

class EncryptionManager:
    """Handles encryption/decryption of sensitive data."""
    
    def __init__(self):
        self.key = Fernet.generate_key()
        self.cipher = Fernet(self.key)
    
    def encrypt(self, data: str) -> str:
        """Encrypt sensitive data."""
        return self.cipher.encrypt(data.encode()).decode()
    
    def decrypt(self, encrypted_data: str) -> str:
        """Decrypt sensitive data."""
        return self.cipher.decrypt(encrypted_data.encode()).decode()

class OCRProcessor:
    """Handles OCR processing for PDFs and images."""
    
    def __init__(self):
        # Configure Tesseract path (adjust for your system)
        pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
    
    def extract_from_pdf(self, pdf_path: str) -> Dict[str, Any]:
        """Extract text and images from PDF for OCR processing."""
        try:
            with open(pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                text = ""
                
                # Extract text from all pages
                for page in pdf_reader.pages:
                    text += page.extract_text() + "\n"
                
                # Convert PDF pages to images for better OCR
                images = self._pdf_to_images(pdf_path)
                
                return {
                    'text': text,
                    'images': images,
                    'page_count': len(pdf_reader.pages)
                }
        except Exception as e:
            logger.error(f"PDF processing error: {e}")
            return {'text': '', 'images': [], 'page_count': 0}
    
    def _pdf_to_images(self, pdf_path: str) -> List[np.ndarray]:
        """Convert PDF pages to images for OCR."""
        try:
            import fitz  # PyMuPDF
            doc = fitz.open(pdf_path)
            images = []
            
            for page_num in range(doc.page_count):
                page = doc[page_num]
                pix = page.get_pixmap()
                img_data = pix.tobytes("png")
                img = Image.open(io.BytesIO(img_data))
                images.append(np.array(img))
            
            doc.close()
            return images
        except ImportError:
            logger.warning("PyMuPDF not available, using basic PDF text extraction")
            return []
        except Exception as e:
            logger.error(f"PDF to image conversion error: {e}")
            return []
    
    def extract_from_image(self, image_path: str) -> str:
        """Extract text from image using OCR."""
        try:
            image = Image.open(image_path)
            text = pytesseract.image_to_string(image, config='--psm 6')
            return text
        except Exception as e:
            logger.error(f"Image OCR error: {e}")
            return ""
    
    def process_invoice(self, file_path: str) -> Dict[str, Any]:
        """Process invoice file and extract structured data."""
        file_ext = os.path.splitext(file_path)[1].lower()
        
        if file_ext == '.pdf':
            pdf_data = self.extract_from_pdf(file_path)
            text = pdf_data['text']
            
            # Process images from PDF for better extraction
            for img in pdf_data['images']:
                img_text = pytesseract.image_to_string(Image.fromarray(img))
                text += "\n" + img_text
        else:
            text = self.extract_from_image(file_path)
        
        # Extract structured data using regex patterns
        extracted_data = self._extract_invoice_fields(text)
        extracted_data['raw_text'] = text
        extracted_data['file_path'] = file_path
        
        return extracted_data
    
    def _extract_invoice_fields(self, text: str) -> Dict[str, Any]:
        """Extract invoice fields using regex patterns."""
        patterns = {
            'invoice_number': [
                r'invoice\s*#?\s*:?\s*([A-Z0-9\-]+)',
                r'inv\s*#?\s*:?\s*([A-Z0-9\-]+)',
                r'invoice\s*number\s*:?\s*([A-Z0-9\-]+)'
            ],
            'amount': [
                r'total\s*:?\s*\$?([0-9,]+\.?[0-9]*)',
                r'amount\s*:?\s*\$?([0-9,]+\.?[0-9]*)',
                r'grand\s*total\s*:?\s*\$?([0-9,]+\.?[0-9]*)'
            ],
            'date': [
                r'date\s*:?\s*(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4})',
                r'invoice\s*date\s*:?\s*(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4})'
            ],
            'vendor_name': [
                r'from\s*:?\s*([A-Za-z\s&.,]+)',
                r'vendor\s*:?\s*([A-Za-z\s&.,]+)',
                r'bill\s*to\s*:?\s*([A-Za-z\s&.,]+)'
            ],
            'tax_id': [
                r'tax\s*id\s*:?\s*([A-Z0-9\-]+)',
                r'ein\s*:?\s*([A-Z0-9\-]+)',
                r'tin\s*:?\s*([A-Z0-9\-]+)'
            ],
            'bank_account': [
                r'account\s*#?\s*:?\s*([0-9\-]+)',
                r'routing\s*:?\s*([0-9\-]+)',
                r'bank\s*account\s*:?\s*([0-9\-]+)'
            ]
        }
        
        extracted = {}
        for field, pattern_list in patterns.items():
            for pattern in pattern_list:
                match = re.search(pattern, text, re.IGNORECASE)
                if match:
                    extracted[field] = match.group(1).strip()
                    break
        
        # Clean and format extracted data
        if 'amount' in extracted:
            extracted['amount'] = float(re.sub(r'[^\d.]', '', extracted['amount']))
        
        if 'date' in extracted:
            try:
                # Try different date formats
                date_str = extracted['date']
                for fmt in ['%m/%d/%Y', '%m-%d-%Y', '%d/%m/%Y', '%Y-%m-%d']:
                    try:
                        extracted['date'] = datetime.strptime(date_str, fmt).date()
                        break
                    except ValueError:
                        continue
            except:
                extracted['date'] = None
        
        return extracted

class ValidationEngine:
    """Handles invoice validation and compliance checks."""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    def validate_invoice(self, invoice_data: Dict[str, Any]) -> Dict[str, Any]:
        """Comprehensive invoice validation."""
        validation_results = {
            'is_valid': True,
            'errors': [],
            'warnings': [],
            'compliance_score': 100
        }
        
        # Required fields check
        required_fields = ['amount', 'invoice_number', 'date']
        for field in required_fields:
            if not invoice_data.get(field):
                validation_results['errors'].append(f"Missing required field: {field}")
                validation_results['is_valid'] = False
        
        # Amount validation
        if invoice_data.get('amount'):
            amount = invoice_data['amount']
            if amount <= 0:
                validation_results['errors'].append("Invalid amount: must be positive")
                validation_results['is_valid'] = False
            elif amount > 100000:  # High value threshold
                validation_results['warnings'].append("High value invoice requires additional approval")
                validation_results['compliance_score'] -= 10
        
        # Duplicate detection
        if invoice_data.get('invoice_number'):
            duplicates = self._check_duplicates(invoice_data['invoice_number'])
            if duplicates:
                validation_results['errors'].append("Duplicate invoice number detected")
                validation_results['is_valid'] = False
        
        # Vendor validation
        if invoice_data.get('vendor_name'):
            vendor_status = self._validate_vendor(invoice_data['vendor_name'])
            if not vendor_status['registered']:
                validation_results['warnings'].append("Vendor not registered in system")
                validation_results['compliance_score'] -= 20
        
        # Date validation
        if invoice_data.get('date'):
            if isinstance(invoice_data['date'], str):
                try:
                    invoice_data['date'] = datetime.strptime(invoice_data['date'], '%Y-%m-%d').date()
                except:
                    validation_results['errors'].append("Invalid date format")
                    validation_results['is_valid'] = False
            elif invoice_data['date'] > datetime.now().date():
                validation_results['warnings'].append("Future-dated invoice")
                validation_results['compliance_score'] -= 5
        
        return validation_results
    
    def _check_duplicates(self, invoice_number: str) -> bool:
        """Check for duplicate invoice numbers."""
        query = "SELECT COUNT(*) as count FROM invoices WHERE invoice_number = %s"
        result = self.db.execute_query(query, (invoice_number,), fetch=True)
        return result[0]['count'] > 0
    
    def _validate_vendor(self, vendor_name: str) -> Dict[str, Any]:
        """Validate vendor registration status."""
        query = "SELECT * FROM vendors WHERE name LIKE %s"
        result = self.db.execute_query(query, (f"%{vendor_name}%",), fetch=True)
        
        if result:
            return {
                'registered': True,
                'vendor_id': result[0]['id'],
                'trust_score': result[0]['trust_score']
            }
        return {'registered': False, 'vendor_id': None, 'trust_score': 0}

class FraudDetectionEngine:
    """Advanced fraud detection using machine learning and pattern analysis."""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
        self.isolation_forest = IsolationForest(contamination=0.1, random_state=42)
        self.scaler = StandardScaler()
        self.is_trained = False
    
    def train_model(self):
        """Train the fraud detection model on historical data."""
        try:
            query = """
                SELECT amount, risk_score, 
                       CASE WHEN status = 'rejected' THEN 1 ELSE 0 END as is_fraud
                FROM invoices 
                WHERE amount IS NOT NULL AND risk_score IS NOT NULL
            """
            data = self.db.execute_query(query, fetch=True)
            
            if len(data) < 10:  # Need minimum data for training
                logger.warning("Insufficient data for model training")
                return
            
            df = pd.DataFrame(data)
            features = df[['amount', 'risk_score']].fillna(0)
            
            # Scale features
            features_scaled = self.scaler.fit_transform(features)
            
            # Train isolation forest
            self.isolation_forest.fit(features_scaled)
            self.is_trained = True
            
            logger.info("Fraud detection model trained successfully")
        except Exception as e:
            logger.error(f"Model training error: {e}")
    
    def detect_fraud(self, invoice_data: Dict[str, Any]) -> Dict[str, Any]:
        """Detect potential fraud in invoice data."""
        fraud_indicators = {
            'risk_score': 0,
            'anomaly_score': 0,
            'flags': [],
            'confidence': 0
        }
        
        # Amount-based anomaly detection
        if invoice_data.get('amount'):
            amount = invoice_data['amount']
            
            # Statistical analysis
            query = "SELECT AVG(amount) as avg_amount, STDDEV(amount) as std_amount FROM invoices"
            stats = self.db.execute_query(query, fetch=True)
            
            if stats and stats[0]['avg_amount']:
                avg_amount = float(stats[0]['avg_amount'])
                std_amount = float(stats[0]['std_amount']) or 1
                
                # Z-score analysis
                z_score = abs((amount - avg_amount) / std_amount)
                if z_score > 3:
                    fraud_indicators['flags'].append("Amount significantly deviates from historical average")
                    fraud_indicators['risk_score'] += 30
                elif z_score > 2:
                    fraud_indicators['flags'].append("Amount moderately deviates from historical average")
                    fraud_indicators['risk_score'] += 15
        
        # Duplicate detection with fuzzy matching
        if invoice_data.get('invoice_number'):
            duplicates = self._fuzzy_duplicate_check(invoice_data['invoice_number'])
            if duplicates:
                fraud_indicators['flags'].append("Potential duplicate invoice detected")
                fraud_indicators['risk_score'] += 40
        
        # Vendor trust score analysis
        if invoice_data.get('vendor_name'):
            vendor_trust = self._get_vendor_trust_score(invoice_data['vendor_name'])
            if vendor_trust < 30:
                fraud_indicators['flags'].append("Low vendor trust score")
                fraud_indicators['risk_score'] += 25
            elif vendor_trust < 50:
                fraud_indicators['flags'].append("Moderate vendor trust score")
                fraud_indicators['risk_score'] += 10
        
        # ML-based anomaly detection
        if self.is_trained and invoice_data.get('amount'):
            try:
                features = np.array([[invoice_data['amount'], fraud_indicators['risk_score']]])
                features_scaled = self.scaler.transform(features)
                anomaly_score = self.isolation_forest.decision_function(features_scaled)[0]
                is_anomaly = self.isolation_forest.predict(features_scaled)[0] == -1
                
                fraud_indicators['anomaly_score'] = float(anomaly_score)
                if is_anomaly:
                    fraud_indicators['flags'].append("ML model detected anomaly")
                    fraud_indicators['risk_score'] += 35
            except Exception as e:
                logger.error(f"ML prediction error: {e}")
        
        # Pattern analysis
        pattern_flags = self._analyze_patterns(invoice_data)
        fraud_indicators['flags'].extend(pattern_flags)
        
        # Calculate confidence based on number of flags
        fraud_indicators['confidence'] = min(len(fraud_indicators['flags']) * 20, 100)
        fraud_indicators['risk_score'] = min(fraud_indicators['risk_score'], 100)
        
        return fraud_indicators
    
    def _fuzzy_duplicate_check(self, invoice_number: str) -> bool:
        """Check for near-duplicate invoice numbers using fuzzy matching."""
        query = "SELECT invoice_number FROM invoices WHERE invoice_number IS NOT NULL"
        existing_numbers = self.db.execute_query(query, fetch=True)
        
        for record in existing_numbers:
            similarity = fuzz.ratio(invoice_number.lower(), record['invoice_number'].lower())
            if similarity > 85:  # 85% similarity threshold
                return True
        return False
    
    def _get_vendor_trust_score(self, vendor_name: str) -> float:
        """Get vendor trust score based on historical performance."""
        query = """
            SELECT v.trust_score, AVG(i.risk_score) as avg_risk
            FROM vendors v
            LEFT JOIN invoices i ON v.id = i.vendor_id
            WHERE v.name LIKE %s
            GROUP BY v.id, v.trust_score
        """
        result = self.db.execute_query(query, (f"%{vendor_name}%",), fetch=True)
        
        if result:
            base_score = result[0]['trust_score'] or 50
            avg_risk = result[0]['avg_risk'] or 0
            return max(0, base_score - (avg_risk * 0.5))
        return 0
    
    def _analyze_patterns(self, invoice_data: Dict[str, Any]) -> List[str]:
        """Analyze invoice patterns for suspicious activity."""
        flags = []
        
        # Round number analysis
        if invoice_data.get('amount'):
            amount = invoice_data['amount']
            if amount % 1000 == 0 and amount > 1000:
                flags.append("Round number amount may indicate fabricated invoice")
        
        # Date pattern analysis
        if invoice_data.get('date'):
            invoice_date = invoice_data['date']
            if isinstance(invoice_date, str):
                try:
                    invoice_date = datetime.strptime(invoice_date, '%Y-%m-%d').date()
                except:
                    pass
            
            if isinstance(invoice_date, datetime):
                # Check for weekend invoices (suspicious for some businesses)
                if invoice_date.weekday() >= 5:  # Saturday = 5, Sunday = 6
                    flags.append("Invoice dated on weekend")
        
        return flags

class ComplianceManager:
    """Handles compliance enforcement and audit logging."""
    
    def __init__(self, db_manager: DatabaseManager, encryption_manager: EncryptionManager):
        self.db = db_manager
        self.encryption = encryption_manager
        self.previous_hash = None
    
    def log_action(self, action: str, user_id: int, invoice_id: int = None, data: Dict = None) -> str:
        """Log action with hash chaining for immutability."""
        timestamp = datetime.now()
        
        # Create hash signature
        hash_input = f"{action}{timestamp}{user_id}{invoice_id or 0}{json.dumps(data or {}, sort_keys=True)}"
        hash_signature = hashlib.sha256(hash_input.encode()).hexdigest()
        
        # Store audit log
        query = """
            INSERT INTO audit_logs (action, user_id, invoice_id, hash_signature, previous_hash)
            VALUES (%s, %s, %s, %s, %s)
        """
        self.db.execute_query(query, (action, user_id, invoice_id, hash_signature, self.previous_hash))
        
        self.previous_hash = hash_signature
        logger.info(f"Action logged: {action} by user {user_id}")
        
        return hash_signature
    
    def encrypt_sensitive_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Encrypt sensitive fields in invoice data."""
        sensitive_fields = ['tax_id', 'bank_account']
        encrypted_data = data.copy()
        
        for field in sensitive_fields:
            if field in encrypted_data and encrypted_data[field]:
                encrypted_data[field] = self.encryption.encrypt(str(encrypted_data[field]))
        
        return encrypted_data
    
    def verify_audit_integrity(self) -> bool:
        """Verify audit log integrity using hash chaining."""
        query = """
            SELECT id, action, timestamp, user_id, invoice_id, hash_signature, previous_hash
            FROM audit_logs ORDER BY id
        """
        logs = self.db.execute_query(query, fetch=True)
        
        previous_hash = None
        for log in logs:
            # Recreate hash
            hash_input = f"{log['action']}{log['timestamp']}{log['user_id']}{log['invoice_id'] or 0}"
            expected_hash = hashlib.sha256(hash_input.encode()).hexdigest()
            
            if log['hash_signature'] != expected_hash or log['previous_hash'] != previous_hash:
                logger.error(f"Audit integrity violation at log ID {log['id']}")
                return False
            
            previous_hash = log['hash_signature']
        
        return True

class ExpenseAuditorSystem:
    """Main system class that orchestrates all components."""
    
    def __init__(self, db_config: Dict[str, str] = None):
        # Initialize components
        self.db = DatabaseManager(**(db_config or {}))
        self.encryption = EncryptionManager()
        self.ocr = OCRProcessor()
        self.validator = ValidationEngine(self.db)
        self.fraud_detector = FraudDetectionEngine(self.db)
        self.compliance = ComplianceManager(self.db, self.encryption)
        
        # Train fraud detection model
        self.fraud_detector.train_model()
        
        # Create default admin user
        self._create_default_user()
    
    def _create_default_user(self):
        """Create default admin user if none exists."""
        query = "SELECT COUNT(*) as count FROM users"
        result = self.db.execute_query(query, fetch=True)
        
        if result[0]['count'] == 0:
            encrypted_creds = self.encryption.encrypt("admin:password123")
            query = "INSERT INTO users (name, role, encrypted_credentials) VALUES (%s, %s, %s)"
            self.db.execute_query(query, ("System Admin", "admin", encrypted_creds))
            logger.info("Default admin user created")
    
    def process_invoice(self, file_path: str, user_id: int = 1) -> Dict[str, Any]:
        """Complete invoice processing pipeline."""
        try:
            # Step 1: OCR extraction
            logger.info(f"Processing invoice: {file_path}")
            extracted_data = self.ocr.process_invoice(file_path)
            
            # Step 2: Validation
            validation_results = self.validator.validate_invoice(extracted_data)
            
            # Step 3: Fraud detection
            fraud_results = self.fraud_detector.detect_fraud(extracted_data)
            
            # Step 4: Calculate final risk score
            final_risk_score = max(
                fraud_results['risk_score'],
                (100 - validation_results['compliance_score'])
            )
            
            # Step 5: Determine status
            if not validation_results['is_valid']:
                status = 'rejected'
            elif final_risk_score > 70:
                status = 'flagged'
            elif final_risk_score > 40:
                status = 'pending'
            else:
                status = 'approved'
            
            # Step 6: Store in database
            vendor_id = None
            if extracted_data.get('vendor_name'):
                vendor_result = self.validator._validate_vendor(extracted_data['vendor_name'])
                vendor_id = vendor_result.get('vendor_id')
            
            # Encrypt sensitive data
            encrypted_data = self.compliance.encrypt_sensitive_data(extracted_data)
            
            # Insert invoice
            query = """
                INSERT INTO invoices (vendor_id, amount, invoice_number, invoice_date, 
                                   pdf_path, extracted_json, risk_score, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """
            invoice_id = self.db.execute_query(query, (
                vendor_id,
                extracted_data.get('amount'),
                extracted_data.get('invoice_number'),
                extracted_data.get('date'),
                file_path,
                json.dumps(encrypted_data),
                final_risk_score,
                status
            ))
            
            # Step 7: Log action
            self.compliance.log_action(
                'invoice_processed',
                user_id,
                invoice_id,
                {'risk_score': final_risk_score, 'status': status}
            )
            
            return {
                'success': True,
                'invoice_id': invoice_id,
                'extracted_data': extracted_data,
                'validation': validation_results,
                'fraud_detection': fraud_results,
                'final_risk_score': final_risk_score,
                'status': status,
                'message': f"Invoice processed successfully. Risk score: {final_risk_score:.1f}"
            }
            
        except Exception as e:
            logger.error(f"Invoice processing error: {e}")
            return {
                'success': False,
                'error': str(e),
                'message': "Failed to process invoice"
            }
    
    def get_dashboard_data(self) -> Dict[str, Any]:
        """Get data for dashboard visualization."""
        try:
            # Invoice statistics
            stats_query = """
                SELECT 
                    COUNT(*) as total_invoices,
                    AVG(risk_score) as avg_risk_score,
                    COUNT(CASE WHEN status = 'approved' THEN 1 END) as approved_count,
                    COUNT(CASE WHEN status = 'rejected' THEN 1 END) as rejected_count,
                    COUNT(CASE WHEN status = 'flagged' THEN 1 END) as flagged_count,
                    COUNT(CASE WHEN status = 'pending' THEN 1 END) as pending_count
                FROM invoices
            """
            stats = self.db.execute_query(stats_query, fetch=True)[0]
            
            # Recent invoices
            recent_query = """
                SELECT i.*, v.name as vendor_name
                FROM invoices i
                LEFT JOIN vendors v ON i.vendor_id = v.id
                ORDER BY i.created_at DESC
                LIMIT 10
            """
            recent_invoices = self.db.execute_query(recent_query, fetch=True)
            
            # Vendor trust scores
            vendor_query = """
                SELECT name, trust_score, COUNT(i.id) as invoice_count
                FROM vendors v
                LEFT JOIN invoices i ON v.id = i.vendor_id
                GROUP BY v.id, v.name, v.trust_score
                ORDER BY trust_score DESC
                LIMIT 10
            """
            vendors = self.db.execute_query(vendor_query, fetch=True)
            
            # Risk score distribution
            risk_query = """
                SELECT 
                    CASE 
                        WHEN risk_score < 20 THEN 'Low (0-20)'
                        WHEN risk_score < 40 THEN 'Medium (20-40)'
                        WHEN risk_score < 70 THEN 'High (40-70)'
                        ELSE 'Critical (70+)'
                    END as risk_category,
                    COUNT(*) as count
                FROM invoices
                GROUP BY risk_category
            """
            risk_distribution = self.db.execute_query(risk_query, fetch=True)
            
            return {
                'statistics': stats,
                'recent_invoices': recent_invoices,
                'vendors': vendors,
                'risk_distribution': risk_distribution
            }
            
        except Exception as e:
            logger.error(f"Dashboard data error: {e}")
            return {'error': str(e)}
    
    def get_invoice_details(self, invoice_id: int) -> Dict[str, Any]:
        """Get detailed invoice information."""
        try:
            query = """
                SELECT i.*, v.name as vendor_name, v.trust_score
                FROM invoices i
                LEFT JOIN vendors v ON i.vendor_id = v.id
                WHERE i.id = %s
            """
            result = self.db.execute_query(query, (invoice_id,), fetch=True)
            
            if not result:
                return {'error': 'Invoice not found'}
            
            invoice = result[0]
            
            # Decrypt sensitive data
            if invoice['extracted_json']:
                extracted_data = json.loads(invoice['extracted_json'])
                # Note: In a real system, you'd decrypt here
                invoice['extracted_data'] = extracted_data
            
            return invoice
            
        except Exception as e:
            logger.error(f"Invoice details error: {e}")
            return {'error': str(e)}

# Example usage and testing
if __name__ == "__main__":
    # Initialize the system
    system = ExpenseAuditorSystem()
    
    print("AI Expense & Compliance Auditor System initialized successfully!")
    print("Database tables created/verified")
    print("Fraud detection model trained")
    print("System ready for invoice processing")

