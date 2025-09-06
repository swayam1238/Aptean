/**
 * AI Chatbot Widget for Global AI Expense & Compliance Auditor
 */

class ChatbotWidget {
    constructor() {
        this.isOpen = false;
        this.sessionId = this.generateSessionId();
        this.chatHistory = this.loadChatHistory();
        this.isTyping = false;
        
        this.init();
    }
    
    init() {
        this.createWidget();
        this.bindEvents();
        this.checkServiceStatus();
    }
    
    generateSessionId() {
        return 'chat_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
    }
    
    createWidget() {
        // Create chatbot container
        const chatbotHTML = `
            <div id="chatbot-widget" class="chatbot-widget">
                <!-- Chat Button -->
                <div id="chatbot-button" class="chatbot-button">
                    <i class="fas fa-robot"></i>
                    <span class="chatbot-badge" id="chatbot-badge" style="display: none;">1</span>
                </div>
                
                <!-- Chat Window -->
                <div id="chatbot-window" class="chatbot-window" style="display: none;">
                    <div class="chatbot-header">
                        <div class="chatbot-title">
                            <i class="fas fa-robot me-2"></i>
                            <span>Compliance Co-pilot</span>
                            <span class="chatbot-status" id="chatbot-status">
                                <i class="fas fa-circle text-success"></i>
                            </span>
                        </div>
                        <div class="chatbot-controls">
                            <button class="btn btn-sm btn-outline-light" onclick="chatbot.clearChat()" title="Clear Chat">
                                <i class="fas fa-trash"></i>
                            </button>
                            <button class="btn btn-sm btn-outline-light" onclick="chatbot.toggle()" title="Minimize">
                                <i class="fas fa-minus"></i>
                            </button>
                        </div>
                    </div>
                    
                    <div class="chatbot-body">
                        <div class="chatbot-messages" id="chatbot-messages">
                            <div class="chatbot-message chatbot-message-bot">
                                <div class="chatbot-avatar">
                                    <i class="fas fa-robot"></i>
                                </div>
                                <div class="chatbot-content">
                                    <div class="chatbot-text">
                                        👋 Hi! I'm your Compliance Co-pilot. I can help you with:
                                        <br>• Invoice validation & fraud detection
                                        <br>• Approval workflows & compliance
                                        <br>• System navigation & troubleshooting
                                        <br><br>What can I help you with today?
                                    </div>
                                    <div class="chatbot-time">${this.formatTime(new Date())}</div>
                                </div>
                            </div>
                        </div>
                        
                        <div class="chatbot-typing" id="chatbot-typing" style="display: none;">
                            <div class="chatbot-avatar">
                                <i class="fas fa-robot"></i>
                            </div>
                            <div class="chatbot-content">
                                <div class="typing-indicator">
                                    <span></span>
                                    <span></span>
                                    <span></span>
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    <div class="chatbot-footer">
                        <div class="chatbot-input-group">
                            <input type="text" 
                                   id="chatbot-input" 
                                   class="chatbot-input" 
                                   placeholder="Ask about invoices, fraud detection, approvals..."
                                   maxlength="500">
                            <button class="chatbot-send" id="chatbot-send" onclick="chatbot.sendMessage()">
                                <i class="fas fa-paper-plane"></i>
                            </button>
                        </div>
                        <div class="chatbot-footer-text">
                            <small class="text-muted">
                                <i class="fas fa-shield-alt me-1"></i>
                                Powered by AI • All conversations are logged for compliance
                            </small>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        // Add to page
        document.body.insertAdjacentHTML('beforeend', chatbotHTML);
        
        // Add CSS styles
        this.addStyles();
    }
    
    addStyles() {
        const styles = `
            <style>
            .chatbot-widget {
                position: fixed;
                bottom: 20px;
                right: 20px;
                z-index: 1000;
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            }
            
            .chatbot-button {
                width: 60px;
                height: 60px;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                border-radius: 50%;
                display: flex;
                align-items: center;
                justify-content: center;
                cursor: pointer;
                box-shadow: 0 4px 20px rgba(0,0,0,0.15);
                transition: all 0.3s ease;
                position: relative;
                color: white;
                font-size: 24px;
            }
            
            .chatbot-button:hover {
                transform: scale(1.1);
                box-shadow: 0 6px 25px rgba(0,0,0,0.2);
            }
            
            .chatbot-badge {
                position: absolute;
                top: -5px;
                right: -5px;
                background: #dc3545;
                color: white;
                border-radius: 50%;
                width: 20px;
                height: 20px;
                font-size: 12px;
                display: flex;
                align-items: center;
                justify-content: center;
                font-weight: bold;
            }
            
            .chatbot-window {
                position: absolute;
                bottom: 80px;
                right: 0;
                width: 380px;
                height: 500px;
                background: white;
                border-radius: 12px;
                box-shadow: 0 10px 40px rgba(0,0,0,0.15);
                display: flex;
                flex-direction: column;
                overflow: hidden;
                border: 1px solid #e9ecef;
            }
            
            .chatbot-header {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 15px 20px;
                display: flex;
                justify-content: space-between;
                align-items: center;
            }
            
            .chatbot-title {
                font-weight: 600;
                font-size: 16px;
                display: flex;
                align-items: center;
            }
            
            .chatbot-status i {
                font-size: 8px;
                margin-left: 8px;
            }
            
            .chatbot-controls {
                display: flex;
                gap: 5px;
            }
            
            .chatbot-body {
                flex: 1;
                overflow-y: auto;
                padding: 20px;
                background: #f8f9fa;
            }
            
            .chatbot-messages {
                display: flex;
                flex-direction: column;
                gap: 15px;
            }
            
            .chatbot-message {
                display: flex;
                gap: 10px;
                align-items: flex-start;
            }
            
            .chatbot-message-user {
                flex-direction: row-reverse;
            }
            
            .chatbot-avatar {
                width: 32px;
                height: 32px;
                border-radius: 50%;
                display: flex;
                align-items: center;
                justify-content: center;
                font-size: 14px;
                flex-shrink: 0;
            }
            
            .chatbot-message-bot .chatbot-avatar {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
            }
            
            .chatbot-message-user .chatbot-avatar {
                background: #6c757d;
                color: white;
            }
            
            .chatbot-content {
                max-width: 280px;
            }
            
            .chatbot-text {
                background: white;
                padding: 12px 16px;
                border-radius: 18px;
                font-size: 14px;
                line-height: 1.4;
                box-shadow: 0 2px 8px rgba(0,0,0,0.1);
                word-wrap: break-word;
            }
            
            .chatbot-message-user .chatbot-text {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
            }
            
            .chatbot-time {
                font-size: 11px;
                color: #6c757d;
                margin-top: 4px;
                text-align: right;
            }
            
            .chatbot-message-user .chatbot-time {
                text-align: left;
            }
            
            .chatbot-typing {
                display: flex;
                gap: 10px;
                align-items: flex-start;
            }
            
            .typing-indicator {
                display: flex;
                gap: 4px;
                padding: 12px 16px;
                background: white;
                border-radius: 18px;
                box-shadow: 0 2px 8px rgba(0,0,0,0.1);
            }
            
            .typing-indicator span {
                width: 8px;
                height: 8px;
                border-radius: 50%;
                background: #6c757d;
                animation: typing 1.4s infinite ease-in-out;
            }
            
            .typing-indicator span:nth-child(1) { animation-delay: -0.32s; }
            .typing-indicator span:nth-child(2) { animation-delay: -0.16s; }
            
            @keyframes typing {
                0%, 80%, 100% { transform: scale(0.8); opacity: 0.5; }
                40% { transform: scale(1); opacity: 1; }
            }
            
            .chatbot-footer {
                padding: 15px 20px;
                background: white;
                border-top: 1px solid #e9ecef;
            }
            
            .chatbot-input-group {
                display: flex;
                gap: 10px;
                margin-bottom: 8px;
            }
            
            .chatbot-input {
                flex: 1;
                border: 1px solid #dee2e6;
                border-radius: 20px;
                padding: 10px 16px;
                font-size: 14px;
                outline: none;
                transition: border-color 0.2s;
            }
            
            .chatbot-input:focus {
                border-color: #667eea;
                box-shadow: 0 0 0 2px rgba(102, 126, 234, 0.1);
            }
            
            .chatbot-send {
                width: 40px;
                height: 40px;
                border: none;
                border-radius: 50%;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                cursor: pointer;
                display: flex;
                align-items: center;
                justify-content: center;
                transition: all 0.2s;
            }
            
            .chatbot-send:hover {
                transform: scale(1.05);
            }
            
            .chatbot-send:disabled {
                opacity: 0.5;
                cursor: not-allowed;
                transform: none;
            }
            
            .chatbot-footer-text {
                text-align: center;
            }
            
            /* Responsive */
            @media (max-width: 480px) {
                .chatbot-window {
                    width: calc(100vw - 40px);
                    right: -10px;
                }
            }
            </style>
        `;
        
        document.head.insertAdjacentHTML('beforeend', styles);
    }
    
    bindEvents() {
        // Toggle chat window
        document.getElementById('chatbot-button').addEventListener('click', () => {
            this.toggle();
        });
        
        // Send message on Enter
        document.getElementById('chatbot-input').addEventListener('keypress', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.sendMessage();
            }
        });
        
        // Auto-resize input
        document.getElementById('chatbot-input').addEventListener('input', (e) => {
            e.target.style.height = 'auto';
            e.target.style.height = e.target.scrollHeight + 'px';
        });
    }
    
    toggle() {
        this.isOpen = !this.isOpen;
        const window = document.getElementById('chatbot-window');
        const button = document.getElementById('chatbot-button');
        
        if (this.isOpen) {
            window.style.display = 'flex';
            button.style.transform = 'scale(0.9)';
            document.getElementById('chatbot-input').focus();
            this.hideBadge();
        } else {
            window.style.display = 'none';
            button.style.transform = 'scale(1)';
        }
    }
    
    async sendMessage() {
        const input = document.getElementById('chatbot-input');
        const message = input.value.trim();
        
        if (!message || this.isTyping) return;
        
        // Add user message to chat
        this.addMessage(message, 'user');
        input.value = '';
        
        // Show typing indicator
        this.showTyping();
        
        try {
            // Send to backend
            const response = await fetch('/chat', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    message: message,
                    session_id: this.sessionId,
                    context: {
                        page: window.location.pathname,
                        timestamp: new Date().toISOString()
                    }
                })
            });
            
            const data = await response.json();
            
            // Hide typing indicator
            this.hideTyping();
            
            if (data.success) {
                this.addMessage(data.response, 'bot');
            } else {
                this.addMessage(data.response || 'Sorry, I encountered an error. Please try again.', 'bot');
            }
            
        } catch (error) {
            console.error('Chatbot error:', error);
            this.hideTyping();
            this.addMessage('Sorry, I\'m having trouble connecting. Please check your internet connection and try again.', 'bot');
        }
    }
    
    addMessage(text, sender) {
        const messagesContainer = document.getElementById('chatbot-messages');
        const messageDiv = document.createElement('div');
        messageDiv.className = `chatbot-message chatbot-message-${sender}`;
        
        const avatar = document.createElement('div');
        avatar.className = 'chatbot-avatar';
        avatar.innerHTML = sender === 'bot' ? '<i class="fas fa-robot"></i>' : '<i class="fas fa-user"></i>';
        
        const content = document.createElement('div');
        content.className = 'chatbot-content';
        
        const textDiv = document.createElement('div');
        textDiv.className = 'chatbot-text';
        textDiv.innerHTML = this.formatMessage(text);
        
        const timeDiv = document.createElement('div');
        timeDiv.className = 'chatbot-time';
        timeDiv.textContent = this.formatTime(new Date());
        
        content.appendChild(textDiv);
        content.appendChild(timeDiv);
        
        messageDiv.appendChild(avatar);
        messageDiv.appendChild(content);
        
        messagesContainer.appendChild(messageDiv);
        
        // Scroll to bottom
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
        
        // Save to history
        this.chatHistory.push({
            text: text,
            sender: sender,
            timestamp: new Date().toISOString()
        });
        this.saveChatHistory();
    }
    
    formatMessage(text) {
        // Convert line breaks to <br>
        return text.replace(/\n/g, '<br>');
    }
    
    formatTime(date) {
        return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    }
    
    showTyping() {
        this.isTyping = true;
        document.getElementById('chatbot-typing').style.display = 'flex';
        document.getElementById('chatbot-send').disabled = true;
        
        // Scroll to bottom
        const messagesContainer = document.getElementById('chatbot-messages');
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }
    
    hideTyping() {
        this.isTyping = false;
        document.getElementById('chatbot-typing').style.display = 'none';
        document.getElementById('chatbot-send').disabled = false;
    }
    
    clearChat() {
        if (confirm('Are you sure you want to clear the chat history?')) {
            document.getElementById('chatbot-messages').innerHTML = `
                <div class="chatbot-message chatbot-message-bot">
                    <div class="chatbot-avatar">
                        <i class="fas fa-robot"></i>
                    </div>
                    <div class="chatbot-content">
                        <div class="chatbot-text">
                            👋 Hi! I'm your Compliance Co-pilot. How can I help you today?
                        </div>
                        <div class="chatbot-time">${this.formatTime(new Date())}</div>
                    </div>
                </div>
            `;
            
            this.chatHistory = [];
            this.saveChatHistory();
        }
    }
    
    showBadge() {
        document.getElementById('chatbot-badge').style.display = 'flex';
    }
    
    hideBadge() {
        document.getElementById('chatbot-badge').style.display = 'none';
    }
    
    async checkServiceStatus() {
        try {
            const response = await fetch('/api/chatbot/status');
            const data = await response.json();
            
            const statusElement = document.getElementById('chatbot-status');
            if (data.available) {
                statusElement.innerHTML = '<i class="fas fa-circle text-success"></i>';
                statusElement.title = `Connected to ${data.model}`;
            } else {
                statusElement.innerHTML = '<i class="fas fa-circle text-warning"></i>';
                statusElement.title = 'Using mock responses (API not configured)';
            }
        } catch (error) {
            console.error('Failed to check chatbot status:', error);
        }
    }
    
    loadChatHistory() {
        try {
            const history = localStorage.getItem('chatbot_history_' + this.sessionId);
            return history ? JSON.parse(history) : [];
        } catch (error) {
            console.error('Failed to load chat history:', error);
            return [];
        }
    }
    
    saveChatHistory() {
        try {
            // Keep only last 50 messages
            const recentHistory = this.chatHistory.slice(-50);
            localStorage.setItem('chatbot_history_' + this.sessionId, JSON.stringify(recentHistory));
        } catch (error) {
            console.error('Failed to save chat history:', error);
        }
    }
}

// Initialize chatbot when page loads
let chatbot;
document.addEventListener('DOMContentLoaded', function() {
    chatbot = new ChatbotWidget();
});

// Global functions for HTML onclick handlers
window.chatbot = {
    toggle: () => chatbot.toggle(),
    sendMessage: () => chatbot.sendMessage(),
    clearChat: () => chatbot.clearChat()
};
