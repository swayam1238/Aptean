"""
AI Expense & Compliance Auditor - Streamlit Dashboard
A comprehensive frontend for invoice processing, fraud detection, and compliance management.
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import json
import os
from datetime import datetime, timedelta
import base64
from PIL import Image
import io

# Import the backend system
from auditor_backend import ExpenseAuditorSystem

# Configure Streamlit page
st.set_page_config(
    page_title="AI Expense & Compliance Auditor",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
<style>
    .main-header {
        font-size: 3rem;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
        text-shadow: 2px 2px 4px rgba(0,0,0,0.1);
    }
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1rem;
        border-radius: 10px;
        color: white;
        text-align: center;
        margin: 0.5rem 0;
    }
    .risk-low { color: #28a745; font-weight: bold; }
    .risk-medium { color: #ffc107; font-weight: bold; }
    .risk-high { color: #fd7e14; font-weight: bold; }
    .risk-critical { color: #dc3545; font-weight: bold; }
    .status-approved { color: #28a745; font-weight: bold; }
    .status-pending { color: #ffc107; font-weight: bold; }
    .status-flagged { color: #fd7e14; font-weight: bold; }
    .status-rejected { color: #dc3545; font-weight: bold; }
    .sidebar .sidebar-content {
        background: linear-gradient(180deg, #667eea 0%, #764ba2 100%);
    }
</style>
""", unsafe_allow_html=True)

@st.cache_resource
def initialize_system():
    """Initialize the auditor system with caching."""
    try:
        return ExpenseAuditorSystem()
    except Exception as e:
        st.error(f"Failed to initialize system: {e}")
        return None

def get_risk_class(risk_score):
    """Get risk classification based on score."""
    if risk_score < 20:
        return "Low", "risk-low"
    elif risk_score < 40:
        return "Medium", "risk-medium"
    elif risk_score < 70:
        return "High", "risk-high"
    else:
        return "Critical", "risk-critical"

def get_status_class(status):
    """Get status CSS class."""
    return f"status-{status}"

def display_metric_card(title, value, delta=None, delta_color="normal"):
    """Display a metric card with optional delta."""
    delta_html = ""
    if delta is not None:
        color = "green" if delta_color == "inverse" else "red"
        delta_html = f'<div style="font-size: 0.8rem; color: {color};">{delta}</div>'
    
    st.markdown(f"""
    <div class="metric-card">
        <div style="font-size: 0.9rem; opacity: 0.9;">{title}</div>
        <div style="font-size: 2rem; font-weight: bold;">{value}</div>
        {delta_html}
    </div>
    """, unsafe_allow_html=True)

def main():
    """Main application function."""
    # Header
    st.markdown('<h1 class="main-header">🔍 AI Expense & Compliance Auditor</h1>', unsafe_allow_html=True)
    st.markdown("---")
    
    # Initialize system
    system = initialize_system()
    if not system:
        st.error("System initialization failed. Please check your database connection.")
        return
    
    # Sidebar navigation
    st.sidebar.title("Navigation")
    page = st.sidebar.selectbox(
        "Choose a page",
        ["📊 Dashboard", "📄 Upload Invoice", "🔍 Invoice Details", "👥 Vendor Management", "📋 Audit Logs"]
    )
    
    if page == "📊 Dashboard":
        show_dashboard(system)
    elif page == "📄 Upload Invoice":
        show_upload_page(system)
    elif page == "🔍 Invoice Details":
        show_invoice_details(system)
    elif page == "👥 Vendor Management":
        show_vendor_management(system)
    elif page == "📋 Audit Logs":
        show_audit_logs(system)

def show_dashboard(system):
    """Display the main dashboard."""
    st.header("📊 Dashboard Overview")
    
    # Get dashboard data
    with st.spinner("Loading dashboard data..."):
        data = system.get_dashboard_data()
    
    if 'error' in data:
        st.error(f"Error loading dashboard: {data['error']}")
        return
    
    stats = data['statistics']
    
    # Key metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        display_metric_card("Total Invoices", stats['total_invoices'])
    
    with col2:
        avg_risk = stats['avg_risk_score'] or 0
        display_metric_card("Avg Risk Score", f"{avg_risk:.1f}")
    
    with col3:
        approval_rate = (stats['approved_count'] / stats['total_invoices'] * 100) if stats['total_invoices'] > 0 else 0
        display_metric_card("Approval Rate", f"{approval_rate:.1f}%")
    
    with col4:
        flagged_count = stats['flagged_count']
        display_metric_card("Flagged Invoices", flagged_count)
    
    st.markdown("---")
    
    # Charts section
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📈 Invoice Status Distribution")
        status_data = {
            'Approved': stats['approved_count'],
            'Pending': stats['pending_count'],
            'Flagged': stats['flagged_count'],
            'Rejected': stats['rejected_count']
        }
        
        fig_pie = px.pie(
            values=list(status_data.values()),
            names=list(status_data.keys()),
            color_discrete_sequence=px.colors.qualitative.Set3
        )
        fig_pie.update_layout(height=400)
        st.plotly_chart(fig_pie, use_container_width=True)
    
    with col2:
        st.subheader("⚠️ Risk Score Distribution")
        risk_dist = data['risk_distribution']
        if risk_dist:
            risk_df = pd.DataFrame(risk_dist)
            fig_bar = px.bar(
                risk_df,
                x='risk_category',
                y='count',
                color='risk_category',
                color_discrete_sequence=px.colors.qualitative.Set2
            )
            fig_bar.update_layout(height=400, xaxis_title="Risk Category", yaxis_title="Count")
            st.plotly_chart(fig_bar, use_container_width=True)
    
    # Recent invoices table
    st.subheader("📋 Recent Invoices")
    recent_invoices = data['recent_invoices']
    if recent_invoices:
        df_recent = pd.DataFrame(recent_invoices)
        
        # Format the dataframe for display
        df_display = df_recent[['id', 'invoice_number', 'amount', 'risk_score', 'status', 'created_at']].copy()
        df_display['amount'] = df_display['amount'].apply(lambda x: f"${x:,.2f}" if x else "N/A")
        df_display['risk_score'] = df_display['risk_score'].apply(lambda x: f"{x:.1f}" if x else "N/A")
        df_display['created_at'] = pd.to_datetime(df_display['created_at']).dt.strftime('%Y-%m-%d %H:%M')
        
        # Add risk classification
        df_display['risk_class'] = df_display['risk_score'].apply(
            lambda x: get_risk_class(float(x) if x != "N/A" else 0)[0] if x != "N/A" else "Unknown"
        )
        
        st.dataframe(
            df_display,
            use_container_width=True,
            hide_index=True,
            column_config={
                "id": "Invoice ID",
                "invoice_number": "Invoice #",
                "amount": "Amount",
                "risk_score": "Risk Score",
                "status": "Status",
                "created_at": "Created",
                "risk_class": "Risk Level"
            }
        )
    else:
        st.info("No invoices found. Upload some invoices to get started!")

def show_upload_page(system):
    """Display the invoice upload page."""
    st.header("📄 Upload Invoice")
    
    # File upload
    uploaded_file = st.file_uploader(
        "Choose an invoice file",
        type=['pdf', 'png', 'jpg', 'jpeg'],
        help="Supported formats: PDF, PNG, JPG, JPEG"
    )
    
    if uploaded_file is not None:
        # Display file info
        st.success(f"File uploaded: {uploaded_file.name}")
        st.info(f"File size: {uploaded_file.size:,} bytes")
        
        # Save uploaded file temporarily
        temp_path = f"temp_{uploaded_file.name}"
        with open(temp_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        
        # Process button
        if st.button("🔍 Process Invoice", type="primary"):
            with st.spinner("Processing invoice... This may take a few moments."):
                result = system.process_invoice(temp_path)
            
            if result['success']:
                st.success("✅ Invoice processed successfully!")
                
                # Display results
                col1, col2 = st.columns(2)
                
                with col1:
                    st.subheader("📋 Extracted Data")
                    extracted = result['extracted_data']
                    
                    # Create a nice display of extracted data
                    data_display = {
                        "Invoice Number": extracted.get('invoice_number', 'Not found'),
                        "Amount": f"${extracted.get('amount', 0):,.2f}" if extracted.get('amount') else 'Not found',
                        "Date": str(extracted.get('date', 'Not found')),
                        "Vendor Name": extracted.get('vendor_name', 'Not found'),
                        "Tax ID": extracted.get('tax_id', 'Not found'),
                        "Bank Account": extracted.get('bank_account', 'Not found')
                    }
                    
                    for key, value in data_display.items():
                        st.write(f"**{key}:** {value}")
                
                with col2:
                    st.subheader("🔍 Analysis Results")
                    
                    # Risk score with color coding
                    risk_score = result['final_risk_score']
                    risk_class, risk_css = get_risk_class(risk_score)
                    
                    st.markdown(f"**Risk Score:** <span class='{risk_css}'>{risk_score:.1f} ({risk_class})</span>", unsafe_allow_html=True)
                    
                    # Status
                    status = result['status']
                    status_css = get_status_class(status)
                    st.markdown(f"**Status:** <span class='{status_css}'>{status.title()}</span>", unsafe_allow_html=True)
                    
                    # Validation results
                    validation = result['validation']
                    if validation['errors']:
                        st.error("❌ Validation Errors:")
                        for error in validation['errors']:
                            st.write(f"• {error}")
                    
                    if validation['warnings']:
                        st.warning("⚠️ Warnings:")
                        for warning in validation['warnings']:
                            st.write(f"• {warning}")
                    
                    # Fraud detection flags
                    fraud_flags = result['fraud_detection']['flags']
                    if fraud_flags:
                        st.error("🚨 Fraud Detection Flags:")
                        for flag in fraud_flags:
                            st.write(f"• {flag}")
                    else:
                        st.success("✅ No fraud indicators detected")
                
                # Show raw extracted text
                with st.expander("📄 Raw Extracted Text"):
                    st.text(extracted.get('raw_text', 'No text extracted'))
            
            else:
                st.error(f"❌ Processing failed: {result.get('message', 'Unknown error')}")
            
            # Clean up temp file
            if os.path.exists(temp_path):
                os.remove(temp_path)

def show_invoice_details(system):
    """Display invoice details page."""
    st.header("🔍 Invoice Details")
    
    # Get invoice ID from user
    invoice_id = st.number_input("Enter Invoice ID", min_value=1, value=1)
    
    if st.button("🔍 Get Invoice Details"):
        with st.spinner("Loading invoice details..."):
            invoice = system.get_invoice_details(invoice_id)
        
        if 'error' in invoice:
            st.error(f"Error: {invoice['error']}")
        else:
            # Display invoice details
            col1, col2 = st.columns(2)
            
            with col1:
                st.subheader("📋 Basic Information")
                st.write(f"**Invoice ID:** {invoice['id']}")
                st.write(f"**Invoice Number:** {invoice['invoice_number'] or 'N/A'}")
                st.write(f"**Amount:** ${invoice['amount']:,.2f}" if invoice['amount'] else "**Amount:** N/A")
                st.write(f"**Date:** {invoice['invoice_date'] or 'N/A'}")
                st.write(f"**Status:** {invoice['status'].title()}")
                st.write(f"**Risk Score:** {invoice['risk_score']:.1f}")
                st.write(f"**Created:** {invoice['created_at']}")
            
            with col2:
                st.subheader("🏢 Vendor Information")
                st.write(f"**Vendor:** {invoice['vendor_name'] or 'N/A'}")
                st.write(f"**Trust Score:** {invoice['trust_score'] or 'N/A'}")
                
                # Risk and status indicators
                risk_score = invoice['risk_score']
                risk_class, risk_css = get_risk_class(risk_score)
                st.markdown(f"**Risk Level:** <span class='{risk_css}'>{risk_class}</span>", unsafe_allow_html=True)
                
                status = invoice['status']
                status_css = get_status_class(status)
                st.markdown(f"**Status:** <span class='{status_css}'>{status.title()}</span>", unsafe_allow_html=True)
            
            # Extracted data
            if invoice.get('extracted_data'):
                st.subheader("📄 Extracted Data")
                extracted = invoice['extracted_data']
                
                col1, col2 = st.columns(2)
                with col1:
                    st.write(f"**Vendor Name:** {extracted.get('vendor_name', 'N/A')}")
                    st.write(f"**Tax ID:** {extracted.get('tax_id', 'N/A')}")
                    st.write(f"**Bank Account:** {extracted.get('bank_account', 'N/A')}")
                
                with col2:
                    st.write(f"**Invoice Number:** {extracted.get('invoice_number', 'N/A')}")
                    st.write(f"**Amount:** ${extracted.get('amount', 0):,.2f}" if extracted.get('amount') else "**Amount:** N/A")
                    st.write(f"**Date:** {extracted.get('date', 'N/A')}")
            
            # Raw text
            if invoice.get('extracted_data', {}).get('raw_text'):
                with st.expander("📄 Raw Extracted Text"):
                    st.text(invoice['extracted_data']['raw_text'])

def show_vendor_management(system):
    """Display vendor management page."""
    st.header("👥 Vendor Management")
    
    # Get vendor data
    with st.spinner("Loading vendor data..."):
        data = system.get_dashboard_data()
    
    if 'error' in data:
        st.error(f"Error loading vendor data: {data['error']}")
        return
    
    vendors = data['vendors']
    
    if vendors:
        st.subheader("📊 Vendor Trust Scores")
        
        # Create vendor dataframe
        df_vendors = pd.DataFrame(vendors)
        df_vendors = df_vendors.sort_values('trust_score', ascending=False)
        
        # Display vendor table
        st.dataframe(
            df_vendors,
            use_container_width=True,
            hide_index=True,
            column_config={
                "name": "Vendor Name",
                "trust_score": "Trust Score",
                "invoice_count": "Invoice Count"
            }
        )
        
        # Trust score visualization
        fig = px.bar(
            df_vendors.head(10),
            x='name',
            y='trust_score',
            title="Top 10 Vendors by Trust Score",
            color='trust_score',
            color_continuous_scale='RdYlGn'
        )
        fig.update_layout(
            xaxis_title="Vendor",
            yaxis_title="Trust Score",
            height=500
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No vendors found in the system.")

def show_audit_logs(system):
    """Display audit logs page."""
    st.header("📋 Audit Logs")
    
    # Get audit logs
    try:
        query = """
            SELECT al.*, u.name as user_name, i.invoice_number
            FROM audit_logs al
            LEFT JOIN users u ON al.user_id = u.id
            LEFT JOIN invoices i ON al.invoice_id = i.id
            ORDER BY al.timestamp DESC
            LIMIT 100
        """
        logs = system.db.execute_query(query, fetch=True)
        
        if logs:
            st.subheader("🔍 Recent Audit Activities")
            
            # Create logs dataframe
            df_logs = pd.DataFrame(logs)
            df_logs['timestamp'] = pd.to_datetime(df_logs['timestamp']).dt.strftime('%Y-%m-%d %H:%M:%S')
            
            # Display logs table
            st.dataframe(
                df_logs[['timestamp', 'action', 'user_name', 'invoice_number', 'hash_signature']],
                use_container_width=True,
                hide_index=True,
                column_config={
                    "timestamp": "Timestamp",
                    "action": "Action",
                    "user_name": "User",
                    "invoice_number": "Invoice #",
                    "hash_signature": "Hash Signature"
                }
            )
            
            # Audit integrity check
            st.subheader("🔒 Audit Integrity Check")
            if st.button("Verify Audit Log Integrity"):
                with st.spinner("Verifying audit log integrity..."):
                    is_valid = system.compliance.verify_audit_integrity()
                
                if is_valid:
                    st.success("✅ Audit log integrity verified - no tampering detected")
                else:
                    st.error("❌ Audit log integrity check failed - potential tampering detected")
        else:
            st.info("No audit logs found.")
    
    except Exception as e:
        st.error(f"Error loading audit logs: {e}")

if __name__ == "__main__":
    main()

