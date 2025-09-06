from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
import os
import pandas as pd
from datetime import datetime, timezone
import plotly.express as px
import plotly.utils
import json
from werkzeug.utils import secure_filename
import uuid
import logging

# Import enhanced modules
from models import Invoice, Vendor, FraudType, InvoiceStatus, ApprovalStatus, Config
from validator import FraudDetector, InvoiceValidator
from auth_utils import SecurityManager, RoleBasedAccessControl
from approval import ApprovalWorkflow
from tasks import process_invoice_async, process_invoice_sync, get_job_status, get_queue_stats, ocr_queue, redis_conn
from audit_utils import AuditLogger, AuditLogViewer
from chatbot_service import ChatbotService

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Get the absolute path to the templates directory
template_dir = os.path.abspath('templates')
static_dir = os.path.abspath('static')

print(f"Template directory: {template_dir}")
print(f"Static directory: {static_dir}")

# Initialize Flask app with absolute paths
app = Flask(__name__, 
            template_folder=template_dir, 
            static_folder=static_dir)
app.secret_key = os.environ.get('SECRET_KEY', 'finsight_ai_secret_key_dev_only')
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['ALLOWED_EXTENSIONS'] = {'csv', 'pdf', 'png', 'jpg', 'jpeg', 'tiff', 'bmp'}
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Create uploads directory if it doesn't exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Initialize enhanced components
security_manager = SecurityManager()
rbac = RoleBasedAccessControl()
approval_workflow = ApprovalWorkflow()
audit_logger = AuditLogger()
audit_viewer = AuditLogViewer(audit_logger)
chatbot_service = ChatbotService()

# Load vendor database
vendors_db = {}
try:
    with open('data/vendors_master.json', 'r') as f:
        vendors_data = json.load(f)
        for vendor_data in vendors_data:
            vendor = Vendor.from_dict(vendor_data)
            vendors_db[vendor.vendor_id.lower()] = vendor
    logger.info(f"Loaded {len(vendors_db)} vendors from database")
except FileNotFoundError:
    logger.warning("Vendor database not found, creating sample data")
    # Create sample vendors
    sample_vendors = [
        {
            "vendor_id": "VENDOR001",
            "name": "Office Supply Co",
            "tax_id": "12-3456789",
            "address": {"street": "123 Business St", "city": "New York", "state": "NY", "zip": "10001"},
            "contact_info": {"phone": "555-0123", "email": "contact@officesupply.com"},
            "region": "US-East",
            "currency": "USD",
            "trust_score": 0.95,
            "is_verified": True
        },
        {
            "vendor_id": "VENDOR002", 
            "name": "Cloud Hosting Inc",
            "tax_id": "98-7654321",
            "address": {"street": "456 Tech Ave", "city": "San Francisco", "state": "CA", "zip": "94105"},
            "contact_info": {"phone": "555-0456", "email": "support@cloudhosting.com"},
            "region": "US-West",
            "currency": "USD",
            "trust_score": 0.90,
            "is_verified": True
        }
    ]
    
    for vendor_data in sample_vendors:
        vendor = Vendor.from_dict(vendor_data)
        vendors_db[vendor.vendor_id.lower()] = vendor

# Initialize fraud detector
fraud_detector = FraudDetector(vendors_db, [])

# Test route to verify the app is working
@app.route('/test')
def test():
    return "Flask is working!"

# Simple test template route
@app.route('/test_template')
def test_template():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Test Page</title>
    </head>
    <body>
        <h1>Test Page</h1>
        <p>If you can see this, Flask is serving HTML correctly.</p>
    </body>
    </html>
    """

# Main index route
@app.route('/')
def index():
    try:
        # List all files in the templates directory for debugging
        template_files = os.listdir(template_dir)
        print(f"Available templates: {template_files}")
        
        # Try rendering the actual template
        return render_template('index.html')
    except Exception as e:
        import traceback
        error_msg = f"""
        <div class="container mt-5">
            <h1>Error Rendering Template</h1>
            <div class="alert alert-danger">
                <h4>Error Details:</h4>
                <pre>{str(e)}</pre>
                <h4>Traceback:</h4>
                <pre>{traceback.format_exc()}</pre>
                <h4>Template Directory:</h4>
                <pre>{template_dir}</pre>
                <h4>Available Templates:</h4>
                <pre>\n{chr(10).join(template_files)}</pre>
            </div>
        </div>
        """
        return error_msg

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

# Sample data (in a real app, this would come from a database)
sample_data = {
    'Date': pd.date_range(start='2023-01-01', periods=5, freq='ME').strftime('%Y-%m-%d').tolist(),
    'Vendor': ['Vendor A', 'Vendor B', 'Vendor C', 'Vendor A', 'Vendor B'],
    'Category': ['Marketing', 'Office', 'Travel', 'Software', 'Office'],
    'Amount': [1000, 500, 1500, 800, 2000]
}

# Function to process data for charts
def process_data(data):
    try:
        df = pd.DataFrame(data)
        
        # Convert Date to datetime and sort
        df['Date'] = pd.to_datetime(df['Date'])
        df = df.sort_values('Date')
        
        # Prepare data for charts
        monthly_data = df.groupby(df['Date'].dt.to_period('M'))['Amount'].sum().reset_index()
        monthly_data['Date'] = monthly_data['Date'].astype(str)
        
        category_data = df.groupby('Category', as_index=False)['Amount'].sum()
        
        return df, monthly_data, category_data
    except Exception as e:
        flash(f'Error generating dashboard: {str(e)}', 'danger')
        return None, None, None

@app.route('/dashboard')
def dashboard():
    try:
        # Process the data using our helper function
        df, monthly_data, category_data = process_data(sample_data)
        
        # Create visualizations
        fig1 = px.line(monthly_data, 
                      x='Date', 
                      y='Amount',
                      title='Monthly Spending Trend',
                      labels={'Date': 'Month', 'Amount': 'Total Amount ($)'},
                      markers=True)
        
        # Add some styling to the line chart
        fig1.update_traces(
            line=dict(width=3),
            marker=dict(size=8, line=dict(width=2, color='DarkSlateGrey')),
            selector=dict(mode='lines+markers')
        )
        
        # Create pie chart
        fig2 = px.pie(category_data, 
                     values='Amount', 
                     names='Category',
                     title='Spending by Category',
                     hole=0.4,
                     color_discrete_sequence=px.colors.sequential.RdBu)
        
        # Update layout for better visualization
        fig1.update_layout(
            xaxis_title='Month',
            yaxis_title='Amount ($)',
            hovermode='x unified',
            plot_bgcolor='rgba(0,0,0,0.02)',
            paper_bgcolor='white',
            margin=dict(l=20, r=20, t=40, b=20)
        )
        
        # Convert figures to JSON
        graph1JSON = json.dumps(fig1, cls=plotly.utils.PlotlyJSONEncoder)
        graph2JSON = json.dumps(fig2, cls=plotly.utils.PlotlyJSONEncoder)
        
        # Calculate KPIs
        total_spend = df['Amount'].sum()
        avg_spend = df['Amount'].mean()
        
        # Get recent transactions (last 5) and format dates
        recent_transactions = df.sort_values('Date', ascending=False).head(5).copy()
        recent_transactions['Date'] = recent_transactions['Date'].dt.strftime('%Y-%m-%d')
        
        return render_template('dashboard.html', 
                             graph1JSON=graph1JSON,
                             graph2JSON=graph2JSON,
                             total_spend=total_spend,
                             avg_spend=avg_spend,
                             recent_transactions=recent_transactions.to_dict('records'),
                             sample_data=sample_data)
    except Exception as e:
        flash(f'Error generating dashboard: {str(e)}', 'danger')
        return render_template('dashboard.html', 
                             graph1JSON='{}', 
                             graph2JSON='{}',
                             total_spend=0,
                             avg_spend=0,
                             recent_transactions=[],
                             sample_data={'Date': [], 'Vendor': [], 'Category': [], 'Amount': []})

@app.route('/upload', methods=['GET', 'POST'])
def upload_file():
    global sample_data  # Use the global sample_data variable
    
    if request.method == 'POST':
        # Check if the post request has the file part
        if 'file' not in request.files:
            flash('No file part', 'danger')
            return redirect(request.url)
            
        file = request.files['file']
        
        # If user does not select file, browser also
        # submit an empty part without filename
        if file.filename == '':
            flash('No file selected', 'warning')
            return redirect(request.url)
            
        if file and allowed_file(file.filename):
            try:
                # Read the uploaded CSV file
                df = pd.read_csv(file)
                
                # Check if required columns exist (case insensitive)
                required_columns = ['date', 'vendor', 'category', 'amount']
                df_columns = [col.lower() for col in df.columns]
                
                if not all(col in df_columns for col in required_columns):
                    flash('CSV file must contain Date, Vendor, Category, and Amount columns', 'danger')
                    return redirect(request.url)
                
                # Standardize column names
                column_mapping = {
                    df_columns[df_columns.index('date')]: 'Date',
                    df_columns[df_columns.index('vendor')]: 'Vendor',
                    df_columns[df_columns.index('category')]: 'Category',
                    df_columns[df_columns.index('amount')]: 'Amount'
                }
                df = df.rename(columns=column_mapping)
                
                # Convert Amount to numeric, coercing errors to NaN
                df['Amount'] = pd.to_numeric(df['Amount'], errors='coerce')
                
                # Drop rows with invalid amounts
                df = df.dropna(subset=['Amount'])
                
                # Convert the dataframe to the format expected by our app
                sample_data = {
                    'Date': df['Date'].astype(str).tolist(),
                    'Vendor': df['Vendor'].astype(str).tolist(),
                    'Category': df['Category'].astype(str).tolist(),
                    'Amount': df['Amount'].astype(float).tolist()
                }
                
                # Save the file
                filename = 'transactions_' + datetime.now().strftime('%Y%m%d_%H%M%S') + '.csv'
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                df.to_csv(filepath, index=False)
                
                flash('File successfully uploaded and processed!', 'success')
                return redirect(url_for('dashboard'))
                
            except Exception as e:
                import traceback
                print(f"Error processing file: {str(e)}\n{traceback.format_exc()}")
                flash(f'Error processing file: {str(e)}', 'danger')
                return redirect(request.url)
    
    return render_template('upload.html')

@app.route('/insights')
def insights():
    # Sample AI-generated insights
    ai_insights = [
        "Your marketing spend has increased by 15% compared to last month.",
        "You're on track with your budget for office supplies.",
        "Consider negotiating with vendors for better rates on recurring expenses."
    ]
    return render_template('insights.html', insights=ai_insights)

# Enhanced routes for fraud detection and approval workflow

@app.route('/fraud-dashboard')
def fraud_dashboard():
    """Enhanced fraud detection dashboard"""
    try:
        # Get fraud statistics
        fraud_stats = {
            'total_invoices': 0,
            'flagged_invoices': 0,
            'ghost_vendors': 0,
            'duplicate_invoices': 0,
            'bill_splitting_cases': 0,
            'pending_approvals': 0
        }
        
        # Get pending approvals
        pending_approvals = approval_workflow.get_pending_approvals()
        
        # Get recent audit logs
        recent_audit_logs = audit_logger.get_audit_logs(limit=10)
        
        return render_template('fraud_dashboard.html', 
                             fraud_stats=fraud_stats,
                             pending_approvals=pending_approvals,
                             recent_audit_logs=[log.to_dict() for log in recent_audit_logs])
    except Exception as e:
        logger.error(f"Error loading fraud dashboard: {e}")
        flash(f'Error loading fraud dashboard: {str(e)}', 'danger')
        return render_template('fraud_dashboard.html', 
                             fraud_stats={},
                             pending_approvals=[],
                             recent_audit_logs=[])

@app.route('/upload-enhanced', methods=['GET', 'POST'])
def upload_enhanced():
    """Enhanced invoice upload with fraud detection"""
    if request.method == 'POST':
        # Check if file is present
        if 'file' not in request.files:
            flash('No file part', 'danger')
            return redirect(request.url)
        
        file = request.files['file']
        if file.filename == '':
            flash('No file selected', 'warning')
            return redirect(request.url)
        
        if file and allowed_file(file.filename):
            try:
                # Generate unique invoice ID
                invoice_id = str(uuid.uuid4())
                
                # Save file
                filename = f"{invoice_id}_{secure_filename(file.filename)}"
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
                
                # Get user info (mock for demo)
                user_id = session.get('user_id', 'demo_user')
                user_role = session.get('user_role', 'employee')
                
                # Start processing (async if Redis available, sync otherwise)
                if redis_conn and ocr_queue:
                    # Async processing with Redis
                    job = ocr_queue.enqueue(process_invoice_async, invoice_id, filepath, user_id, user_role)
                    
                    # Create audit log
                    audit_log = audit_logger.create_audit_log(
                        action='invoice_uploaded',
                        resource_type='invoice',
                        resource_id=invoice_id,
                        details={
                            'filename': filename,
                            'file_size': os.path.getsize(filepath),
                            'job_id': job.id,
                            'processing_mode': 'async'
                        },
                        user_id=user_id,
                        ip_address=request.remote_addr,
                        user_agent=request.headers.get('User-Agent'),
                        status='success'
                    )
                    
                    flash(f'Invoice uploaded successfully! <a href="{url_for("processing_status", job_id=job.id)}" class="alert-link">View processing status</a>. Processing job ID: {job.id}', 'success')
                    return redirect(url_for('upload_enhanced'))
                else:
                    # Synchronous processing (Redis not available)
                    logger.info("Redis not available, using synchronous processing")
                    result = process_invoice_sync(invoice_id, filepath, user_id, user_role)
                    
                    # Create audit log
                    audit_log = audit_logger.create_audit_log(
                        action='invoice_uploaded',
                        resource_type='invoice',
                        resource_id=invoice_id,
                        details={
                            'filename': filename,
                            'file_size': os.path.getsize(filepath),
                            'processing_mode': 'sync',
                            'processing_result': result.get('success', False)
                        },
                        user_id=user_id,
                        ip_address=request.remote_addr,
                        user_agent=request.headers.get('User-Agent'),
                        status='success' if result.get('success', False) else 'error'
                    )
                    
                    if result.get('success', False):
                        flash(f'Invoice processed successfully! Status: {result.get("status", "Unknown")}', 'success')
                    else:
                        flash(f'Invoice processing failed: {result.get("error", "Unknown error")}', 'danger')
                    
                    return redirect(url_for('upload_enhanced'))
                
            except Exception as e:
                logger.error(f"Error processing file: {e}")
                flash(f'Error processing file: {str(e)}', 'danger')
                return redirect(request.url)
    
    return render_template('upload_enhanced.html')

@app.route('/processing-status/<job_id>')
def processing_status(job_id):
    """Show processing status for uploaded invoice"""
    try:
        job_status = get_job_status(job_id)
        return render_template('processing_status.html', job_status=job_status)
    except Exception as e:
        flash(f'Error getting job status: {str(e)}', 'danger')
        return redirect(url_for('fraud_dashboard'))

@app.route('/approvals')
def approvals():
    """Approval management interface"""
    try:
        # Get pending approvals
        pending_approvals = approval_workflow.get_pending_approvals()

        # Get approval history from audit logs (persisted)
        audit_logs = audit_logger.get_audit_logs(limit=1000)
        approval_history = []
        for log in audit_logs:
            if log.action in ('invoice_approved', 'invoice_rejected'):
                details = log.details if isinstance(log.details, dict) else {}
                # Try to get vendor_name, currency, comments from details, fallback to N/A
                vendor_name = details.get('vendor_name') or details.get('vendor') or 'N/A'
                currency = details.get('currency') or 'USD'
                comments = details.get('comments') or details.get('reason') or ''
                approval_history.append({
                    'request_id': details.get('request_id', 'N/A'),
                    'invoice_id': log.resource_id,
                    'vendor_name': vendor_name,
                    'amount': details.get('amount', 0.0),
                    'currency': currency,
                    'status': 'approved' if log.action == 'invoice_approved' else 'rejected',
                    'approver_id': details.get('approver_id', 'N/A'),
                    'approved_at': log.timestamp.isoformat() if log.timestamp else 'N/A',
                    'comments': comments
                })

        return render_template('approvals.html',
                             pending_approvals=pending_approvals,
                             approval_history=approval_history)
    except Exception as e:
        logger.error(f"Error loading approvals: {e}")
        flash(f'Error loading approvals: {str(e)}', 'danger')
        return render_template('approvals.html',
                             pending_approvals=[],
                             approval_history=[])

@app.route('/approve/<request_id>', methods=['POST'])
def approve_invoice(request_id):
    """Approve an invoice"""
    try:
        approver_id = session.get('user_id', 'demo_approver')
        comments = request.form.get('comments', '')
        
        result = approval_workflow.approve_invoice(request_id, approver_id, comments)
        
        if result['success']:
            flash('Invoice approved successfully!', 'success')
        else:
            flash(f'Error approving invoice: {result["error"]}', 'danger')
        
        return redirect(url_for('approvals'))
    except Exception as e:
        logger.error(f"Error approving invoice: {e}")
        flash(f'Error approving invoice: {str(e)}', 'danger')
        return redirect(url_for('approvals'))

@app.route('/reject/<request_id>', methods=['POST'])
def reject_invoice(request_id):
    """Reject an invoice"""
    try:
        approver_id = session.get('user_id', 'demo_approver')
        reason = request.form.get('reason', '')
        
        result = approval_workflow.reject_invoice(request_id, approver_id, reason)
        
        if result['success']:
            flash('Invoice rejected successfully!', 'success')
        else:
            flash(f'Error rejecting invoice: {result["error"]}', 'danger')
        
        return redirect(url_for('approvals'))
    except Exception as e:
        logger.error(f"Error rejecting invoice: {e}")
        flash(f'Error rejecting invoice: {str(e)}', 'danger')
        return redirect(url_for('approvals'))

@app.route('/audit-logs')
def audit_logs():
    """Audit logs interface"""
    try:
        # Get audit logs with filters
        resource_type = request.args.get('resource_type')
        user_id = request.args.get('user_id')
        action = request.args.get('action')
        limit = int(request.args.get('limit', 100))
        
        audit_logs = audit_logger.get_audit_logs(
            resource_type=resource_type,
            user_id=user_id,
            action=action,
            limit=limit
        )
        
        # Get audit statistics
        audit_stats = audit_logger.get_audit_statistics()
        
        # Convert audit logs to dict format with proper timestamp handling
        audit_logs_dict = []
        for log in audit_logs:
            log_dict = log.to_dict()
            # Convert timestamp string back to datetime for template
            if isinstance(log_dict.get('timestamp'), str):
                try:
                    log_dict['timestamp'] = datetime.fromisoformat(log_dict['timestamp'].replace('Z', '+00:00'))
                except:
                    # If conversion fails, keep as string
                    pass
            audit_logs_dict.append(log_dict)
        
        return render_template('audit_logs.html',
                             audit_logs=audit_logs_dict,
                             audit_stats=audit_stats)
    except Exception as e:
        logger.error(f"Error loading audit logs: {e}")
        flash(f'Error loading audit logs: {str(e)}', 'danger')
        return render_template('audit_logs.html',
                             audit_logs=[],
                             audit_stats={})

@app.route('/api/queue-stats')
def api_queue_stats():
    """API endpoint for queue statistics"""
    try:
        if redis_conn:
            stats = get_queue_stats()
            return jsonify(stats)
        else:
            return jsonify({
                'redis_available': False,
                'message': 'Redis not available - using synchronous processing',
                'queues': {
                    'ocr_processing': {'pending': 0, 'failed': 0, 'completed': 0},
                    'fraud_detection': {'pending': 0, 'failed': 0, 'completed': 0},
                    'approval_processing': {'pending': 0, 'failed': 0, 'completed': 0},
                    'notifications': {'pending': 0, 'failed': 0, 'completed': 0}
                }
            })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/job-status/<job_id>')
def api_job_status(job_id):
    """API endpoint for job status"""
    try:
        status = get_job_status(job_id)
        return jsonify(status)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/chat', methods=['POST'])
def chat():
    """Chatbot endpoint for AI assistance"""
    try:
        data = request.get_json()
        message = data.get('message', '').strip()
        session_id = data.get('session_id', 'default')
        page_context = data.get('context', {})
        
        if not message:
            return jsonify({
                'success': False,
                'error': 'Message is required'
            }), 400
        
        # Add current page context
        page_context['page'] = request.referrer or 'unknown'
        
        # Get recent invoices for context (if available)
        try:
            recent_invoices = audit_logger.get_recent_invoices(limit=3)
            page_context['recent_invoices'] = recent_invoices
        except:
            pass
        
        # Get fraud stats for context
        try:
            fraud_stats = audit_logger.get_fraud_statistics()
            page_context['fraud_stats'] = fraud_stats
        except:
            pass
        
        # Process message with chatbot service
        response = chatbot_service.process_message(message, session_id, page_context)
        
        # Log the chat interaction
        try:
            audit_logger.create_audit_log(
                action='chatbot_interaction',
                resource_type='chat',
                resource_id=session_id,
                details={
                    'user_message': message[:100],  # Truncate for privacy
                    'response_length': len(response.get('response', '')),
                    'model_used': response.get('model', 'unknown')
                },
                user_id=session.get('user_id', 'anonymous'),
                ip_address=request.remote_addr,
                user_agent=request.headers.get('User-Agent', ''),
                status='success' if response.get('success', False) else 'error'
            )
        except Exception as e:
            logger.warning(f"Failed to log chat interaction: {e}")
        
        return jsonify(response)
        
    except Exception as e:
        logger.error(f"Error in chat endpoint: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error',
            'response': "I'm sorry, I'm experiencing technical difficulties. Please try again later."
        }), 500

@app.route('/api/chatbot/status')
def chatbot_status():
    """Check chatbot service status"""
    return jsonify({
        'available': chatbot_service.is_available(),
        'model': chatbot_service.model_name if chatbot_service.is_available() else 'mock'
    })

@app.route('/api/audit-logs/<log_id>')
def api_get_audit_log(log_id):
    """API endpoint to fetch audit log details by log_id"""
    try:
        logs = audit_logger.get_audit_logs(limit=1000)  # Adjust limit as needed
        for log in logs:
            if log.log_id == log_id:
                return jsonify(log.to_dict())
        return jsonify({'error': 'Log not found'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True)
