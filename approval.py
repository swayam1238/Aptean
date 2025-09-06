"""
Threshold-based Approval Workflow System
"""
import json
import smtplib
import requests
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import asdict
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os

from models import Invoice, ApprovalRequest, ApprovalStatus, Config, AuditLog
from auth_utils import SecurityManager


class ApprovalWorkflow:
    """Main approval workflow engine"""
    
    def __init__(self):
        self.config = Config()
        self.security_manager = SecurityManager()
        self.pending_requests = {}
        self.approval_history = []
    
    def process_invoice_approval(self, invoice: Invoice, user_id: str, user_role: str) -> Dict[str, Any]:
        """Process invoice through approval workflow"""
        # Check if approval is required
        approval_required = self._requires_approval(invoice)
        
        if not approval_required:
            return {
                'status': 'auto_approved',
                'message': 'Invoice below approval threshold',
                'approval_required': False
            }
        
        # Create approval request
        approval_request = self._create_approval_request(invoice, user_id, user_role)
        
        # Determine approver
        approver = self._determine_approver(invoice, user_role)
        
        # Send approval notification
        notification_result = self._send_approval_notification(approval_request, approver)
        
        # Store pending request
        self.pending_requests[approval_request.request_id] = approval_request
        
        return {
            'status': 'pending_approval',
            'approval_request_id': approval_request.request_id,
            'approver': approver,
            'notification_sent': notification_result['success'],
            'approval_required': True
        }
    
    def approve_invoice(self, request_id: str, approver_id: str, comments: Optional[str] = None) -> Dict[str, Any]:
        """Approve an invoice"""
        if request_id not in self.pending_requests:
            return {
                'success': False,
                'error': 'Approval request not found'
            }
        
        approval_request = self.pending_requests[request_id]
        
        # Update approval request
        approval_request.status = ApprovalStatus.APPROVED
        approval_request.approved_at = datetime.now(timezone.utc)
        approval_request.comments = comments
        
        # Move to history
        self.approval_history.append(approval_request)
        del self.pending_requests[request_id]
        
        # Create audit log
        audit_log = self.security_manager.create_secure_audit_log(
            action='invoice_approved',
            resource_type='invoice',
            resource_id=approval_request.invoice_id,
            details={
                'request_id': request_id,
                'approver_id': approver_id,
                'amount': approval_request.amount,
                'comments': comments
            },
            user_id=approver_id
        )
        
        return {
            'success': True,
            'message': 'Invoice approved successfully',
            'approval_request': approval_request.to_dict(),
            'audit_log_id': audit_log.log_id
        }
    
    def reject_invoice(self, request_id: str, approver_id: str, reason: str) -> Dict[str, Any]:
        """Reject an invoice"""
        if request_id not in self.pending_requests:
            return {
                'success': False,
                'error': 'Approval request not found'
            }
        
        approval_request = self.pending_requests[request_id]
        
        # Update approval request
        approval_request.status = ApprovalStatus.REJECTED
        approval_request.approved_at = datetime.now(timezone.utc)
        approval_request.comments = reason
        
        # Move to history
        self.approval_history.append(approval_request)
        del self.pending_requests[request_id]
        
        # Create audit log
        audit_log = self.security_manager.create_secure_audit_log(
            action='invoice_rejected',
            resource_type='invoice',
            resource_id=approval_request.invoice_id,
            details={
                'request_id': request_id,
                'approver_id': approver_id,
                'amount': approval_request.amount,
                'reason': reason
            },
            user_id=approver_id
        )
        
        return {
            'success': True,
            'message': 'Invoice rejected',
            'approval_request': approval_request.to_dict(),
            'audit_log_id': audit_log.log_id
        }
    
    def escalate_approval(self, request_id: str, current_approver_id: str, reason: str) -> Dict[str, Any]:
        """Escalate approval to higher authority"""
        if request_id not in self.pending_requests:
            return {
                'success': False,
                'error': 'Approval request not found'
            }
        
        approval_request = self.pending_requests[request_id]
        
        # Determine next level approver
        next_approver = self._get_next_level_approver(approval_request)
        
        if not next_approver:
            return {
                'success': False,
                'error': 'No higher authority available for escalation'
            }
        
        # Update escalation level
        approval_request.escalation_level += 1
        approval_request.approver_id = next_approver['user_id']
        approval_request.comments = f"Escalated: {reason}"
        
        # Send escalation notification
        notification_result = self._send_escalation_notification(approval_request, next_approver)
        
        # Create audit log
        audit_log = self.security_manager.create_secure_audit_log(
            action='approval_escalated',
            resource_type='invoice',
            resource_id=approval_request.invoice_id,
            details={
                'request_id': request_id,
                'from_approver': current_approver_id,
                'to_approver': next_approver['user_id'],
                'escalation_level': approval_request.escalation_level,
                'reason': reason
            },
            user_id=current_approver_id
        )
        
        return {
            'success': True,
            'message': 'Approval escalated successfully',
            'new_approver': next_approver,
            'notification_sent': notification_result['success'],
            'audit_log_id': audit_log.log_id
        }
    
    def get_pending_approvals(self, approver_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get pending approval requests"""
        if approver_id:
            return [
                req.to_dict() for req in self.pending_requests.values()
                if req.approver_id == approver_id
            ]
        return [req.to_dict() for req in self.pending_requests.values()]
    
    def get_approval_history(self, invoice_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get approval history"""
        if invoice_id:
            return [
                req.to_dict() for req in self.approval_history
                if req.invoice_id == invoice_id
            ]
        return [req.to_dict() for req in self.approval_history]
    
    def _requires_approval(self, invoice: Invoice) -> bool:
        """Check if invoice requires approval based on threshold"""
        thresholds = self.config.APPROVAL_THRESHOLDS.get(invoice.region, {})
        threshold = thresholds.get(invoice.currency, 10000)  # Default threshold
        
        return invoice.total_amount > threshold
    
    def _create_approval_request(self, invoice: Invoice, user_id: str, user_role: str) -> ApprovalRequest:
        """Create approval request"""
        return ApprovalRequest(
            request_id=None,  # Auto-generated
            invoice_id=invoice.invoice_id,
            amount=invoice.total_amount,
            currency=invoice.currency,
            vendor_name=invoice.vendor_name,
            region=invoice.region,
            requested_by=user_id,
            requested_at=datetime.now(timezone.utc),
            approver_id="",  # Will be determined
            status=ApprovalStatus.PENDING
        )
    
    def _determine_approver(self, invoice: Invoice, user_role: str) -> Dict[str, Any]:
        """Determine appropriate approver based on amount and region"""
        amount = invoice.total_amount
        region = invoice.region
        
        # Get approval hierarchy for region
        approvers = self._get_region_approvers(region)
        
        # Find appropriate approver level
        for approver in approvers:
            if amount <= approver['approval_limit']:
                return approver
        
        # If no approver found, use highest level
        return approvers[-1] if approvers else self._get_default_approver()
    
    def _get_region_approvers(self, region: str) -> List[Dict[str, Any]]:
        """Get approvers for specific region"""
        # Mock approver data - in production, this would come from database
        approvers_db = {
            "US-East": [
                {"user_id": "manager_us_east", "name": "John Smith", "role": "manager", "approval_limit": 10000, "email": "john.smith@aptean.com"},
                {"user_id": "director_us_east", "name": "Sarah Johnson", "role": "director", "approval_limit": 100000, "email": "sarah.johnson@aptean.com"},
                {"user_id": "cfo", "name": "Michael Brown", "role": "cfo", "approval_limit": float('inf'), "email": "michael.brown@aptean.com"}
            ],
            "US-West": [
                {"user_id": "manager_us_west", "name": "David Wilson", "role": "manager", "approval_limit": 10000, "email": "david.wilson@aptean.com"},
                {"user_id": "director_us_west", "name": "Lisa Davis", "role": "director", "approval_limit": 100000, "email": "lisa.davis@aptean.com"},
                {"user_id": "cfo", "name": "Michael Brown", "role": "cfo", "approval_limit": float('inf'), "email": "michael.brown@aptean.com"}
            ],
            "EU-West": [
                {"user_id": "manager_eu_west", "name": "Emma Thompson", "role": "manager", "approval_limit": 8500, "email": "emma.thompson@aptean.com"},
                {"user_id": "director_eu_west", "name": "James Wilson", "role": "director", "approval_limit": 85000, "email": "james.wilson@aptean.com"},
                {"user_id": "cfo", "name": "Michael Brown", "role": "cfo", "approval_limit": float('inf'), "email": "michael.brown@aptean.com"}
            ]
        }
        
        return approvers_db.get(region, approvers_db["US-East"])
    
    def _get_default_approver(self) -> Dict[str, Any]:
        """Get default approver when region-specific approvers not found"""
        return {
            "user_id": "default_manager",
            "name": "Default Manager",
            "role": "manager",
            "approval_limit": 10000,
            "email": "default.manager@aptean.com"
        }
    
    def _get_next_level_approver(self, approval_request: ApprovalRequest) -> Optional[Dict[str, Any]]:
        """Get next level approver for escalation"""
        approvers = self._get_region_approvers(approval_request.region)
        current_level = approval_request.escalation_level
        
        if current_level < len(approvers):
            return approvers[current_level]
        
        return None
    
    def _send_approval_notification(self, approval_request: ApprovalRequest, approver: Dict[str, Any]) -> Dict[str, Any]:
        """Send approval notification to approver"""
        try:
            # Update approval request with approver
            approval_request.approver_id = approver['user_id']
            
            # Send email notification
            email_result = self._send_email_notification(approval_request, approver)
            
            # Send Slack notification (if configured)
            slack_result = self._send_slack_notification(approval_request, approver)
            
            return {
                'success': True,
                'email_sent': email_result['success'],
                'slack_sent': slack_result['success']
            }
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    def _send_escalation_notification(self, approval_request: ApprovalRequest, approver: Dict[str, Any]) -> Dict[str, Any]:
        """Send escalation notification"""
        try:
            # Send email notification
            email_result = self._send_email_notification(approval_request, approver, is_escalation=True)
            
            # Send Slack notification
            slack_result = self._send_slack_notification(approval_request, approver, is_escalation=True)
            
            return {
                'success': True,
                'email_sent': email_result['success'],
                'slack_sent': slack_result['success']
            }
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    def _send_email_notification(self, approval_request: ApprovalRequest, approver: Dict[str, Any], is_escalation: bool = False) -> Dict[str, Any]:
        """Send email notification"""
        try:
            # Email configuration
            smtp_server = os.environ.get('SMTP_SERVER', 'smtp.gmail.com')
            smtp_port = int(os.environ.get('SMTP_PORT', '587'))
            email_user = os.environ.get('EMAIL_USER', 'noreply@aptean.com')
            email_password = os.environ.get('EMAIL_PASSWORD', '')
            
            # Create message
            msg = MIMEMultipart()
            msg['From'] = email_user
            msg['To'] = approver['email']
            
            if is_escalation:
                msg['Subject'] = f"URGENT: Escalated Invoice Approval Required - {approval_request.invoice_id}"
                body = self._create_escalation_email_body(approval_request, approver)
            else:
                msg['Subject'] = f"Invoice Approval Required - {approval_request.invoice_id}"
                body = self._create_approval_email_body(approval_request, approver)
            
            msg.attach(MIMEText(body, 'html'))
            
            # Send email
            server = smtplib.SMTP(smtp_server, smtp_port)
            server.starttls()
            if email_password:
                server.login(email_user, email_password)
            
            text = msg.as_string()
            server.sendmail(email_user, approver['email'], text)
            server.quit()
            
            return {'success': True}
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def _send_slack_notification(self, approval_request: ApprovalRequest, approver: Dict[str, Any], is_escalation: bool = False) -> Dict[str, Any]:
        """Send Slack notification"""
        try:
            webhook_url = os.environ.get('SLACK_WEBHOOK_URL', '')
            if not webhook_url:
                return {'success': False, 'error': 'Slack webhook not configured'}
            
            # Create Slack message
            if is_escalation:
                title = f"🚨 URGENT: Escalated Invoice Approval Required"
                color = "danger"
            else:
                title = f"📋 Invoice Approval Required"
                color = "warning"
            
            message = {
                "attachments": [
                    {
                        "color": color,
                        "title": title,
                        "fields": [
                            {"title": "Invoice ID", "value": approval_request.invoice_id, "short": True},
                            {"title": "Vendor", "value": approval_request.vendor_name, "short": True},
                            {"title": "Amount", "value": f"{approval_request.currency} {approval_request.amount:,.2f}", "short": True},
                            {"title": "Region", "value": approval_request.region, "short": True},
                            {"title": "Requested By", "value": approval_request.requested_by, "short": True},
                            {"title": "Request ID", "value": approval_request.request_id, "short": True}
                        ],
                        "actions": [
                            {
                                "type": "button",
                                "text": "Approve",
                                "url": f"https://aptean-fraud-detection.com/approve/{approval_request.request_id}",
                                "style": "primary"
                            },
                            {
                                "type": "button",
                                "text": "Reject",
                                "url": f"https://aptean-fraud-detection.com/reject/{approval_request.request_id}",
                                "style": "danger"
                            }
                        ]
                    }
                ]
            }
            
            response = requests.post(webhook_url, json=message, timeout=10)
            return {'success': response.status_code == 200}
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def _create_approval_email_body(self, approval_request: ApprovalRequest, approver: Dict[str, Any]) -> str:
        """Create HTML email body for approval request"""
        return f"""
        <html>
        <body>
            <h2>Invoice Approval Required</h2>
            <p>Dear {approver['name']},</p>
            <p>You have a new invoice approval request:</p>
            <table border="1" cellpadding="5" cellspacing="0">
                <tr><td><strong>Invoice ID:</strong></td><td>{approval_request.invoice_id}</td></tr>
                <tr><td><strong>Vendor:</strong></td><td>{approval_request.vendor_name}</td></tr>
                <tr><td><strong>Amount:</strong></td><td>{approval_request.currency} {approval_request.amount:,.2f}</td></tr>
                <tr><td><strong>Region:</strong></td><td>{approval_request.region}</td></tr>
                <tr><td><strong>Requested By:</strong></td><td>{approval_request.requested_by}</td></tr>
                <tr><td><strong>Request ID:</strong></td><td>{approval_request.request_id}</td></tr>
            </table>
            <p>
                <a href="https://aptean-fraud-detection.com/approve/{approval_request.request_id}" 
                   style="background-color: #4CAF50; color: white; padding: 10px 20px; text-decoration: none; border-radius: 4px;">
                    Approve Invoice
                </a>
                <a href="https://aptean-fraud-detection.com/reject/{approval_request.request_id}" 
                   style="background-color: #f44336; color: white; padding: 10px 20px; text-decoration: none; border-radius: 4px; margin-left: 10px;">
                    Reject Invoice
                </a>
            </p>
            <p>Please review and take action within 24 hours.</p>
            <p>Best regards,<br>FinSight AI System</p>
        </body>
        </html>
        """
    
    def _create_escalation_email_body(self, approval_request: ApprovalRequest, approver: Dict[str, Any]) -> str:
        """Create HTML email body for escalation"""
        return f"""
        <html>
        <body>
            <h2 style="color: red;">🚨 URGENT: Escalated Invoice Approval Required</h2>
            <p>Dear {approver['name']},</p>
            <p>This invoice approval has been escalated to your level:</p>
            <table border="1" cellpadding="5" cellspacing="0">
                <tr><td><strong>Invoice ID:</strong></td><td>{approval_request.invoice_id}</td></tr>
                <tr><td><strong>Vendor:</strong></td><td>{approval_request.vendor_name}</td></tr>
                <tr><td><strong>Amount:</strong></td><td>{approval_request.currency} {approval_request.amount:,.2f}</td></tr>
                <tr><td><strong>Region:</strong></td><td>{approval_request.region}</td></tr>
                <tr><td><strong>Escalation Level:</strong></td><td>{approval_request.escalation_level}</td></tr>
                <tr><td><strong>Request ID:</strong></td><td>{approval_request.request_id}</td></tr>
            </table>
            <p><strong>Comments:</strong> {approval_request.comments}</p>
            <p>
                <a href="https://aptean-fraud-detection.com/approve/{approval_request.request_id}" 
                   style="background-color: #4CAF50; color: white; padding: 10px 20px; text-decoration: none; border-radius: 4px;">
                    Approve Invoice
                </a>
                <a href="https://aptean-fraud-detection.com/reject/{approval_request.request_id}" 
                   style="background-color: #f44336; color: white; padding: 10px 20px; text-decoration: none; border-radius: 4px; margin-left: 10px;">
                    Reject Invoice
                </a>
            </p>
            <p style="color: red;"><strong>URGENT: Please review and take action immediately.</strong></p>
            <p>Best regards,<br>FinSight AI System</p>
        </body>
        </html>
        """
