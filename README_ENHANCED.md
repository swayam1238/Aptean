# 🛡️ Global AI Expense & Compliance Auditor

**Enhanced FinSight AI with Advanced Fraud Detection and Approval Workflow**

A comprehensive AI-powered financial analytics platform designed for global enterprises, featuring advanced fraud detection, multi-currency support, and automated approval workflows.

## 🚀 Enhanced Features

### 🔍 **AI-Powered Fraud Detection**
- **Ghost Vendor Detection**: Cross-check vendors against global master database
- **Duplicate Invoice Detection**: Hash-based duplicate identification across regions
- **Bill Splitting Detection**: Identify invoices split to avoid approval thresholds
- **Vendor Authentication**: External API verification for high-value transactions
- **Amount Anomaly Detection**: Statistical analysis for unusual spending patterns

### ⚡ **Advanced Processing Pipeline**
- **OCR Text Extraction**: Tesseract-based document processing
- **Multi-format Support**: PDF, PNG, JPG, JPEG, TIFF, BMP, CSV
- **Async Processing**: Redis + RQ for scalable background processing
- **Real-time Status**: Live processing status updates

### 🔐 **Security & Compliance**
- **Data Encryption**: AES-256 encryption for sensitive data
- **Tokenization**: Secure tokenization of PII and financial data
- **Immutable Audit Logs**: Digitally signed audit trail
- **Role-based Access Control**: Granular permission system

### 🌍 **Global Scalability**
- **Multi-region Support**: US-East, US-West, EU-West, EU-East, APAC
- **Multi-currency Processing**: USD, EUR, GBP, INR, JPY, CAD, AUD
- **Threshold-based Approvals**: Region-specific approval limits
- **Data Residency**: Region-wise data storage compliance

## 🏗️ Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Flask Web     │    │   Redis Queue   │    │   RQ Workers    │
│   Application   │◄──►│   (Task Queue)  │◄──►│   (Background)  │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Fraud         │    │   Audit         │    │   Approval      │
│   Detection     │    │   Logging       │    │   Workflow      │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

## 🛠️ Tech Stack

### **Backend**
- **Flask 3.0+**: Web framework
- **Redis + RQ**: Async task processing
- **SQLite**: Audit log storage
- **Pandas**: Data processing
- **Tesseract OCR**: Document text extraction

### **Security**
- **Cryptography**: AES-256 encryption
- **Digital Signatures**: HMAC-based audit log signing
- **Tokenization**: PII data protection

### **Frontend**
- **Bootstrap 5**: Responsive UI
- **Plotly.js**: Interactive visualizations
- **JavaScript ES6+**: Modern frontend logic

## 🚀 Quick Start

### **Docker Compose (Recommended)**

```bash
# Clone the repository
git clone <repository-url>
cd aptean-fraud-detection

# Start all services
docker-compose up -d

# Access the application
open http://localhost:5000

# Monitor task queues
open http://localhost:9181
```

### **Manual Setup**

```bash
# Install dependencies
pip install -r requirements.txt

# Install Tesseract OCR
# Ubuntu/Debian:
sudo apt-get install tesseract-ocr tesseract-ocr-eng

# macOS:
brew install tesseract

# Start Redis
redis-server

# Start workers (in separate terminals)
python tasks.py ocr_processing
python tasks.py fraud_detection
python tasks.py approval_processing
python tasks.py notifications

# Start Flask application
python app.py
```

## 📊 Usage

### **1. Upload Invoice**
- Navigate to `/upload-enhanced`
- Select file (PDF, image, or CSV)
- Choose region and processing options
- Monitor processing status

### **2. Fraud Detection Dashboard**
- View fraud statistics at `/fraud-dashboard`
- Monitor flagged invoices
- Review audit activity

### **3. Approval Management**
- Access `/approvals` for pending approvals
- Review high-value invoices
- Approve/reject with comments

### **4. Audit Logs**
- View comprehensive audit trail at `/audit-logs`
- Filter by user, action, or date range
- Export compliance reports

## 🔧 Configuration

### **Environment Variables**

```bash
# Security
SECRET_KEY=your-secret-key-here
ENCRYPTION_PASSWORD=your-encryption-password

# Redis
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0

# Email Notifications
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
EMAIL_USER=your-email@gmail.com
EMAIL_PASSWORD=your-app-password

# Slack Notifications
SLACK_WEBHOOK_URL=your-slack-webhook-url

# External APIs
VENDOR_API_KEY=your-vendor-verification-api-key
```

### **Approval Thresholds**

Configure in `models.py`:

```python
APPROVAL_THRESHOLDS = {
    "US-East": {"USD": 10000, "EUR": 8500, "GBP": 7500},
    "US-West": {"USD": 10000, "EUR": 8500, "GBP": 7500},
    "EU-West": {"EUR": 8500, "USD": 10000, "GBP": 7500},
    "APAC": {"USD": 10000, "EUR": 8500, "GBP": 7500, "INR": 750000},
}
```

## 📁 Project Structure

```
aptean-fraud-detection/
├── app.py                    # Enhanced Flask application
├── models.py                 # Data models and enums
├── validator.py              # Fraud detection engine
├── auth_utils.py             # Security and authentication
├── approval.py               # Approval workflow system
├── tasks.py                  # Async task processing
├── audit_utils.py            # Immutable audit logging
├── requirements.txt          # Python dependencies
├── docker-compose.yml        # Docker orchestration
├── Dockerfile               # Container configuration
├── data/
│   └── vendors_master.json  # Vendor database
├── templates/
│   ├── fraud_dashboard.html # Enhanced dashboard
│   ├── upload_enhanced.html # Advanced upload interface
│   ├── approvals.html       # Approval management
│   └── audit_logs.html      # Audit log viewer
└── static/
    ├── css/style.css        # Enhanced styling
    └── js/main.js           # Frontend logic
```

## 🔍 Fraud Detection Features

### **Ghost Vendor Detection**
- Cross-references vendor IDs against master database
- Fuzzy name matching for similar vendors
- Trust score calculation

### **Duplicate Invoice Detection**
- SHA-256 hash comparison of invoice data
- Line-item level duplicate detection
- Cross-region duplicate checking

### **Bill Splitting Detection**
- Time-window analysis (24-hour default)
- Amount threshold proximity detection
- Vendor-based pattern recognition

### **Vendor Authentication**
- External API integration
- Tax ID verification
- Business registration validation

## 📈 Performance & Scalability

### **Processing Capacity**
- **10M+ invoices/year** with async processing
- **Multi-region deployment** support
- **Horizontal scaling** with Redis clustering

### **Security Features**
- **AES-256 encryption** for sensitive data
- **Digital signatures** for audit logs
- **Role-based access control**
- **Data tokenization**

## 🧪 Testing

```bash
# Run fraud detection tests
python -m pytest tests/test_fraud_detection.py

# Test approval workflow
python -m pytest tests/test_approval_workflow.py

# Test audit logging
python -m pytest tests/test_audit_logging.py
```

## 📊 Monitoring

### **RQ Dashboard**
- Monitor task queues at `http://localhost:9181`
- View job status and performance
- Debug failed tasks

### **Audit Logs**
- Immutable audit trail
- Digital signature verification
- Compliance reporting

## 🚀 Deployment

### **Production Considerations**

1. **Security**
   - Use environment variables for secrets
   - Enable HTTPS/TLS
   - Configure firewall rules

2. **Performance**
   - Use Redis clustering
   - Scale workers horizontally
   - Implement caching

3. **Monitoring**
   - Set up log aggregation
   - Monitor queue performance
   - Alert on fraud detection

## 🤝 Contributing

1. Fork the repository
2. Create feature branch
3. Add tests for new features
4. Submit pull request

## 📄 License

MIT License - see LICENSE file for details

## 🙏 Acknowledgments

- Built for Aptean AI Hackathon
- Powered by open-source technologies
- Designed for global enterprise compliance

---

**🛡️ Secure • 🌍 Global • ⚡ Scalable • 🤖 AI-Powered**
