"""
Immutable Audit Logging System
"""
import json
import hashlib
import sqlite3
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from pathlib import Path
import threading
import logging

from models import AuditLog

logger = logging.getLogger(__name__)


class AuditLogger:
    """Immutable audit logging system"""
    
    def __init__(self, db_path: str = "audit_logs.db", backup_path: str = "audit_backups"):
        self.db_path = db_path
        self.backup_path = Path(backup_path)
        self.backup_path.mkdir(exist_ok=True)
        self.lock = threading.Lock()
        
        # Initialize database
        self._init_database()
    
    def _init_database(self):
        """Initialize SQLite database for audit logs"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS audit_logs (
                    log_id TEXT PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    user_id TEXT,
                    action TEXT NOT NULL,
                    resource_type TEXT NOT NULL,
                    resource_id TEXT NOT NULL,
                    details TEXT NOT NULL,
                    ip_address TEXT,
                    user_agent TEXT,
                    digital_signature TEXT,
                    status TEXT DEFAULT 'success',
                    created_at TEXT NOT NULL
                )
            ''')
            
            # Add status column if it doesn't exist (migration for existing databases)
            try:
                conn.execute('ALTER TABLE audit_logs ADD COLUMN status TEXT DEFAULT "success"')
            except sqlite3.OperationalError:
                # Column already exists, ignore
                pass
            
            # Create indexes for better performance
            conn.execute('CREATE INDEX IF NOT EXISTS idx_timestamp ON audit_logs(timestamp)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_user_id ON audit_logs(user_id)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_action ON audit_logs(action)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_resource ON audit_logs(resource_type, resource_id)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_status ON audit_logs(status)')
            
            conn.commit()
    
    def create_audit_log(self, action: str, resource_type: str, resource_id: str, 
                        details: Dict[str, Any], user_id: Optional[str] = None,
                        ip_address: Optional[str] = None, user_agent: Optional[str] = None,
                        status: str = 'success') -> AuditLog:
        """Create and store audit log entry"""
        with self.lock:
            # Create audit log object
            audit_log = AuditLog(
                log_id=None,  # Will be auto-generated
                timestamp=datetime.now(timezone.utc),
                user_id=user_id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                details=details,
                ip_address=ip_address,
                user_agent=user_agent,
                status=status
            )
            
            # Generate digital signature
            audit_log.digital_signature = self._generate_signature(audit_log)
            
            # Store in database
            self._store_audit_log(audit_log)
            
            # Create backup
            self._create_backup(audit_log)
            
            logger.info(f"Audit log created: {audit_log.log_id} - {action}")
            return audit_log
    
    def _generate_signature(self, audit_log: AuditLog) -> str:
        """Generate digital signature for audit log"""
        # Create signature data
        signature_data = {
            'log_id': audit_log.log_id,
            'timestamp': audit_log.timestamp.isoformat(),
            'action': audit_log.action,
            'resource_type': audit_log.resource_type,
            'resource_id': audit_log.resource_id,
            'details': audit_log.details
        }
        
        # Convert to JSON string and hash
        data_string = json.dumps(signature_data, sort_keys=True)
        return hashlib.sha256(data_string.encode()).hexdigest()
    
    def _store_audit_log(self, audit_log: AuditLog):
        """Store audit log in database"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute('''
                INSERT INTO audit_logs (
                    log_id, timestamp, user_id, action, resource_type, resource_id,
                    details, ip_address, user_agent, digital_signature, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                audit_log.log_id,
                audit_log.timestamp.isoformat(),
                audit_log.user_id,
                audit_log.action,
                audit_log.resource_type,
                audit_log.resource_id,
                json.dumps(audit_log.details),
                audit_log.ip_address,
                audit_log.user_agent,
                audit_log.digital_signature,
                audit_log.status,
                datetime.now(timezone.utc).isoformat()
            ))
            conn.commit()
    
    def _create_backup(self, audit_log: AuditLog):
        """Create immutable backup of audit log"""
        # Create daily backup files
        date_str = audit_log.timestamp.strftime('%Y-%m-%d')
        backup_file = self.backup_path / f"audit_logs_{date_str}.jsonl"
        
        # Append to backup file
        with open(backup_file, 'a') as f:
            f.write(json.dumps(audit_log.to_dict()) + '\n')
    
    def get_audit_logs(self, resource_type: Optional[str] = None, 
                      resource_id: Optional[str] = None,
                      user_id: Optional[str] = None,
                      action: Optional[str] = None,
                      start_date: Optional[datetime] = None,
                      end_date: Optional[datetime] = None,
                      limit: int = 100) -> List[AuditLog]:
        """Retrieve audit logs with filters"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            
            # Build query
            query = "SELECT * FROM audit_logs WHERE 1=1"
            params = []
            
            if resource_type:
                query += " AND resource_type = ?"
                params.append(resource_type)
            
            if resource_id:
                query += " AND resource_id = ?"
                params.append(resource_id)
            
            if user_id:
                query += " AND user_id = ?"
                params.append(user_id)
            
            if action:
                query += " AND action = ?"
                params.append(action)
            
            if start_date:
                query += " AND timestamp >= ?"
                params.append(start_date.isoformat())
            
            if end_date:
                query += " AND timestamp <= ?"
                params.append(end_date.isoformat())
            
            query += " ORDER BY timestamp DESC LIMIT ?"
            params.append(limit)
            
            cursor = conn.execute(query, params)
            rows = cursor.fetchall()
            
            # Convert to AuditLog objects
            audit_logs = []
            for row in rows:
                audit_log = AuditLog(
                    log_id=row['log_id'],
                    timestamp=datetime.fromisoformat(row['timestamp']),
                    user_id=row['user_id'],
                    action=row['action'],
                    resource_type=row['resource_type'],
                    resource_id=row['resource_id'],
                    details=json.loads(row['details']),
                    ip_address=row['ip_address'],
                    user_agent=row['user_agent'],
                    digital_signature=row['digital_signature'],
                    status=row['status'] if 'status' in row.keys() else 'success'  # Default to 'success' for existing records
                )
                audit_logs.append(audit_log)
            
            return audit_logs
    
    def verify_audit_log(self, audit_log: AuditLog) -> bool:
        """Verify digital signature of audit log"""
        expected_signature = self._generate_signature(audit_log)
        return audit_log.digital_signature == expected_signature
    
    def get_audit_trail(self, resource_type: str, resource_id: str) -> List[AuditLog]:
        """Get complete audit trail for a resource"""
        return self.get_audit_logs(
            resource_type=resource_type,
            resource_id=resource_id,
            limit=1000
        )
    
    def export_audit_logs(self, start_date: datetime, end_date: datetime, 
                         output_file: str) -> bool:
        """Export audit logs to file"""
        try:
            audit_logs = self.get_audit_logs(
                start_date=start_date,
                end_date=end_date,
                limit=10000
            )
            
            with open(output_file, 'w') as f:
                for audit_log in audit_logs:
                    f.write(json.dumps(audit_log.to_dict()) + '\n')
            
            logger.info(f"Exported {len(audit_logs)} audit logs to {output_file}")
            return True
            
        except Exception as e:
            logger.error(f"Error exporting audit logs: {e}")
            return False
    
    def get_audit_statistics(self, start_date: Optional[datetime] = None, 
                           end_date: Optional[datetime] = None) -> Dict[str, Any]:
        """Get audit log statistics"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            
            # Base query
            base_query = "FROM audit_logs"
            params = []
            
            if start_date or end_date:
                base_query += " WHERE"
                conditions = []
                
                if start_date:
                    conditions.append("timestamp >= ?")
                    params.append(start_date.isoformat())
                
                if end_date:
                    conditions.append("timestamp <= ?")
                    params.append(end_date.isoformat())
                
                base_query += " " + " AND ".join(conditions)
            
            # Total count
            total_query = f"SELECT COUNT(*) as total {base_query}"
            total_result = conn.execute(total_query, params).fetchone()
            total_count = total_result['total']
            
            # Actions breakdown
            actions_query = f"""
                SELECT action, COUNT(*) as count 
                {base_query}
                GROUP BY action 
                ORDER BY count DESC
            """
            actions_result = conn.execute(actions_query, params).fetchall()
            actions_breakdown = {row['action']: row['count'] for row in actions_result}
            
            # Users breakdown
            users_query = f"""
                SELECT user_id, COUNT(*) as count 
                {base_query}
                WHERE user_id IS NOT NULL
                GROUP BY user_id 
                ORDER BY count DESC
                LIMIT 10
            """
            users_result = conn.execute(users_query, params).fetchall()
            users_breakdown = {row['user_id']: row['count'] for row in users_result}
            
            # Resource types breakdown
            resources_query = f"""
                SELECT resource_type, COUNT(*) as count 
                {base_query}
                GROUP BY resource_type 
                ORDER BY count DESC
            """
            resources_result = conn.execute(resources_query, params).fetchall()
            resources_breakdown = {row['resource_type']: row['count'] for row in resources_result}
            
            return {
                'total_logs': total_count,
                'actions_breakdown': actions_breakdown,
                'top_users': users_breakdown,
                'resource_types': resources_breakdown,
                'date_range': {
                    'start': start_date.isoformat() if start_date else None,
                    'end': end_date.isoformat() if end_date else None
                }
            }
    
    def cleanup_old_logs(self, days_to_keep: int = 365):
        """Clean up old audit logs (but keep backups)"""
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=days_to_keep)
        
        with sqlite3.connect(self.db_path) as conn:
            # Count logs to be deleted
            count_query = "SELECT COUNT(*) as count FROM audit_logs WHERE timestamp < ?"
            count_result = conn.execute(count_query, (cutoff_date.isoformat(),)).fetchone()
            logs_to_delete = count_result['count']
            
            # Delete old logs
            delete_query = "DELETE FROM audit_logs WHERE timestamp < ?"
            conn.execute(delete_query, (cutoff_date.isoformat(),))
            conn.commit()
            
            logger.info(f"Cleaned up {logs_to_delete} audit logs older than {days_to_keep} days")
    
    def get_integrity_report(self) -> Dict[str, Any]:
        """Generate integrity report for audit logs"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            
            # Get all logs
            cursor = conn.execute("SELECT * FROM audit_logs ORDER BY timestamp")
            rows = cursor.fetchall()
            
            total_logs = len(rows)
            verified_logs = 0
            failed_verifications = []
            
            for row in rows:
                audit_log = AuditLog(
                    log_id=row['log_id'],
                    timestamp=datetime.fromisoformat(row['timestamp']),
                    user_id=row['user_id'],
                    action=row['action'],
                    resource_type=row['resource_type'],
                    resource_id=row['resource_id'],
                    details=json.loads(row['details']),
                    ip_address=row['ip_address'],
                    user_agent=row['user_agent'],
                    digital_signature=row['digital_signature'],
                    status=row.get('status', 'success')  # Default to 'success' for existing records
                )
                
                if self.verify_audit_log(audit_log):
                    verified_logs += 1
                else:
                    failed_verifications.append({
                        'log_id': audit_log.log_id,
                        'timestamp': audit_log.timestamp.isoformat(),
                        'action': audit_log.action
                    })
            
            integrity_percentage = (verified_logs / total_logs * 100) if total_logs > 0 else 100
            
            return {
                'total_logs': total_logs,
                'verified_logs': verified_logs,
                'failed_verifications': len(failed_verifications),
                'integrity_percentage': integrity_percentage,
                'failed_logs': failed_verifications
            }


class AuditLogViewer:
    """Audit log viewing and reporting interface"""
    
    def __init__(self, audit_logger: AuditLogger):
        self.audit_logger = audit_logger
    
    def get_dashboard_data(self) -> Dict[str, Any]:
        """Get data for audit dashboard"""
        # Get statistics for last 30 days
        end_date = datetime.now(timezone.utc)
        start_date = end_date - timedelta(days=30)
        
        stats = self.audit_logger.get_audit_statistics(start_date, end_date)
        
        # Get recent activity
        recent_logs = self.audit_logger.get_audit_logs(limit=10)
        
        # Get integrity report
        integrity_report = self.audit_logger.get_integrity_report()
        
        return {
            'statistics': stats,
            'recent_activity': [log.to_dict() for log in recent_logs],
            'integrity_report': integrity_report
        }
    
    def search_audit_logs(self, search_params: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Search audit logs with various parameters"""
        audit_logs = self.audit_logger.get_audit_logs(
            resource_type=search_params.get('resource_type'),
            resource_id=search_params.get('resource_id'),
            user_id=search_params.get('user_id'),
            action=search_params.get('action'),
            start_date=search_params.get('start_date'),
            end_date=search_params.get('end_date'),
            limit=search_params.get('limit', 100)
        )
        
        return [log.to_dict() for log in audit_logs]
    
    def generate_compliance_report(self, start_date: datetime, end_date: datetime) -> Dict[str, Any]:
        """Generate compliance report for audit period"""
        stats = self.audit_logger.get_audit_statistics(start_date, end_date)
        
        # Get all logs for the period
        audit_logs = self.audit_logger.get_audit_logs(
            start_date=start_date,
            end_date=end_date,
            limit=10000
        )
        
        # Analyze compliance metrics
        compliance_metrics = self._analyze_compliance_metrics(audit_logs)
        
        return {
            'period': {
                'start': start_date.isoformat(),
                'end': end_date.isoformat()
            },
            'statistics': stats,
            'compliance_metrics': compliance_metrics,
            'total_audit_events': len(audit_logs)
        }
    
    def _analyze_compliance_metrics(self, audit_logs: List[AuditLog]) -> Dict[str, Any]:
        """Analyze compliance metrics from audit logs"""
        # Count different types of actions
        action_counts = {}
        user_activity = {}
        resource_activity = {}
        
        for log in audit_logs:
            # Action counts
            action_counts[log.action] = action_counts.get(log.action, 0) + 1
            
            # User activity
            if log.user_id:
                user_activity[log.user_id] = user_activity.get(log.user_id, 0) + 1
            
            # Resource activity
            resource_key = f"{log.resource_type}:{log.resource_id}"
            resource_activity[resource_key] = resource_activity.get(resource_key, 0) + 1
        
        return {
            'action_distribution': action_counts,
            'user_activity': user_activity,
            'resource_activity': resource_activity,
            'unique_users': len(user_activity),
            'unique_resources': len(resource_activity)
        }
