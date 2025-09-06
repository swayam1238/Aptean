"""
AI Chatbot Service using Google Gemini API
"""

import os
import logging
from typing import Dict, List, Optional, Any
import google.generativeai as genai
from config import Config

# Configure logging
logger = logging.getLogger(__name__)

class ChatbotService:
    """Service class for handling AI chatbot interactions"""
    
    def __init__(self):
        """Initialize the chatbot service"""
        self.api_key = Config.GEMINI_API_KEY
        self.system_prompt = Config.CHATBOT_SYSTEM_PROMPT
        self.model_name = "gemini-1.5-flash"
        self.model = None
        self.chat_sessions = {}  # Store chat sessions
        
        if self.api_key:
            try:
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel(
                    model_name=self.model_name,
                    system_instruction=self.system_prompt
                )
                logger.info("Chatbot service initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize chatbot service: {e}")
                self.model = None
        else:
            logger.warning("GEMINI_API_KEY not found. Chatbot will use mock responses.")
    
    def get_chat_session(self, session_id: str) -> Any:
        """Get or create a chat session"""
        if session_id not in self.chat_sessions:
            if self.model:
                self.chat_sessions[session_id] = self.model.start_chat(history=[])
            else:
                self.chat_sessions[session_id] = None
        return self.chat_sessions[session_id]
    
    def process_message(self, message: str, session_id: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Process a user message and return AI response
        
        Args:
            message: User's message
            session_id: Unique session identifier
            context: Optional context about current page/data
            
        Returns:
            Dict containing response and metadata
        """
        try:
            # Add context to message if provided
            enhanced_message = self._enhance_message_with_context(message, context)
            
            if self.model and self.api_key:
                # Use real Gemini API
                chat_session = self.get_chat_session(session_id)
                if chat_session:
                    response = chat_session.send_message(enhanced_message)
                    return {
                        'success': True,
                        'response': response.text,
                        'model': self.model_name,
                        'session_id': session_id
                    }
                else:
                    return self._get_mock_response(enhanced_message)
            else:
                # Use mock response when API key is not available
                return self._get_mock_response(enhanced_message)
                
        except Exception as e:
            logger.error(f"Error processing message: {e}")
            return {
                'success': False,
                'error': str(e),
                'response': "I'm sorry, I'm experiencing technical difficulties. Please try again later."
            }
    
    def _enhance_message_with_context(self, message: str, context: Optional[Dict] = None) -> str:
        """Enhance user message with relevant context"""
        if not context:
            return message
        
        context_info = []
        
        # Add page context
        if context.get('page'):
            context_info.append(f"Current page: {context['page']}")
        
        # Add recent invoice data if available
        if context.get('recent_invoices'):
            invoices = context['recent_invoices'][:3]  # Last 3 invoices
            invoice_info = []
            for invoice in invoices:
                invoice_info.append(f"Invoice {invoice.get('invoice_id', 'N/A')}: {invoice.get('vendor_name', 'N/A')} - ${invoice.get('total_amount', 0):,.2f}")
            if invoice_info:
                context_info.append(f"Recent invoices: {'; '.join(invoice_info)}")
        
        # Add fraud detection context
        if context.get('fraud_stats'):
            stats = context['fraud_stats']
            context_info.append(f"Fraud detection stats: {stats.get('total_flagged', 0)} flagged invoices, {stats.get('pending_approvals', 0)} pending approvals")
        
        if context_info:
            enhanced_message = f"Context: {'; '.join(context_info)}\n\nUser question: {message}"
            return enhanced_message
        
        return message
    
    def _get_mock_response(self, message: str) -> Dict[str, Any]:
        """Generate mock responses when API is not available"""
        message_lower = message.lower()
        
        # Mock responses based on keywords
        if any(word in message_lower for word in ['fraud', 'flagged', 'suspicious']):
            response = """I can help you understand fraud detection in our system. We use several algorithms:

1. **Ghost Vendor Detection**: Identifies vendors not in our master database
2. **Duplicate Invoice Detection**: Finds invoices with same number/vendor
3. **Bill Splitting Detection**: Detects multiple invoices just below approval thresholds
4. **Amount Anomaly Detection**: Identifies unusual spending patterns

To view detailed fraud analysis, visit the Fraud Dashboard. Would you like me to explain any specific detection method?"""

        elif any(word in message_lower for word in ['approval', 'approve', 'threshold']):
            response = """Our approval workflow is threshold-based:

- **Auto-approval**: Invoices below $10,000 (US), €8,000 (EU), ₹750,000 (India)
- **Manager approval**: Invoices above thresholds require manager review
- **Director approval**: Invoices above $50,000 require director approval

You can view pending approvals in the Approvals section. Need help with a specific approval?"""

        elif any(word in message_lower for word in ['upload', 'invoice', 'process']):
            response = """To upload and process invoices:

1. Go to "Upload Invoice" page
2. Select your file (PDF, PNG, JPG, CSV supported)
3. Enable fraud detection and vendor authentication
4. Submit for processing

The system will automatically:
- Extract text using OCR
- Detect fraud patterns
- Route for approval if needed
- Log all activities

Need help with a specific upload issue?"""

        elif any(word in message_lower for word in ['audit', 'log', 'compliance']):
            response = """Our audit system provides complete compliance tracking:

- **Immutable logs**: All actions are permanently recorded
- **Digital signatures**: Each log entry is cryptographically signed
- **Real-time monitoring**: View audit trail in Audit Logs section
- **Export capability**: Download logs for compliance reporting

Every invoice upload, fraud check, and approval is logged with timestamp, user, and details. Would you like to see specific audit information?"""

        elif any(word in message_lower for word in ['vendor', 'supplier']):
            response = """Vendor management features:

- **Master database**: 10,000+ verified vendors globally
- **Authentication**: Real-time vendor verification
- **Trust scores**: Vendor reliability ratings
- **Multi-region support**: Vendors across US, EU, APAC

To add a new vendor or check vendor status, visit the Fraud Dashboard. Need help with vendor verification?"""

        else:
            response = """I'm your Compliance Co-pilot! I can help you with:

🔍 **Fraud Detection**: Explain why invoices are flagged
✅ **Approval Workflows**: Guide you through approval processes  
📤 **Invoice Upload**: Help with file processing
📊 **Audit Logs**: Navigate compliance tracking
🏢 **Vendor Management**: Assist with supplier verification

What would you like to know about our expense compliance system?"""

        return {
            'success': True,
            'response': response,
            'model': 'mock-response',
            'session_id': 'mock-session'
        }
    
    def clear_session(self, session_id: str) -> bool:
        """Clear a chat session"""
        try:
            if session_id in self.chat_sessions:
                del self.chat_sessions[session_id]
            return True
        except Exception as e:
            logger.error(f"Error clearing session {session_id}: {e}")
            return False
    
    def get_session_history(self, session_id: str) -> List[Dict]:
        """Get chat history for a session"""
        try:
            chat_session = self.get_chat_session(session_id)
            if chat_session and hasattr(chat_session, 'history'):
                history = []
                for message in chat_session.history:
                    history.append({
                        'role': message.role,
                        'content': message.parts[0].text if message.parts else ''
                    })
                return history
            return []
        except Exception as e:
            logger.error(f"Error getting session history: {e}")
            return []
    
    def is_available(self) -> bool:
        """Check if chatbot service is available"""
        return self.model is not None and bool(self.api_key)
