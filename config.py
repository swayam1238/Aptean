"""
Configuration file for the Global AI Expense & Compliance Auditor
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Config:
    """Base configuration class"""
    
    # Flask Configuration
    SECRET_KEY = os.environ.get('FLASK_SECRET_KEY', 'dev-secret-key-change-in-production')
    
    # Google Gemini API Configuration
    GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '')
    
    # Redis Configuration
    REDIS_URL = os.environ.get('REDIS_URL', 'redis://localhost:6379/0')
    
    # Application Configuration
    APP_ENV = os.environ.get('APP_ENV', 'development')
    DEBUG = os.environ.get('DEBUG', 'True').lower() == 'true'
    
    # File Upload Configuration
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size
    UPLOAD_FOLDER = 'uploads'
    ALLOWED_EXTENSIONS = {'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', 'tiff', 'bmp', 'csv'}
    
    # Chatbot Configuration
    CHATBOT_SYSTEM_PROMPT = """You are the Compliance Co-pilot, an AI assistant for the Global AI Expense & Compliance Auditor system. 

Your role is to help users with:
- Invoice validation and processing
- Fraud detection explanations
- Compliance policy guidance
- Approval workflow assistance
- Audit trail inquiries
- General system navigation

Guidelines:
- Respond clearly and concisely
- Provide specific, actionable advice
- Reference actual invoice IDs, vendor names, or system data when available
- If you don't have access to specific data, guide users to the appropriate page
- Be professional but friendly
- Keep responses under 200 words unless detailed explanation is needed

Current system capabilities:
- OCR invoice processing
- Ghost vendor detection
- Duplicate invoice detection
- Bill splitting detection
- Vendor authentication
- Threshold-based approval workflows
- Multi-region and multi-currency support
- Immutable audit logging

Always be helpful and guide users to the right resources within the system."""

class DevelopmentConfig(Config):
    """Development configuration"""
    DEBUG = True

class ProductionConfig(Config):
    """Production configuration"""
    DEBUG = False

# Configuration dictionary
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}
