from datetime import datetime
from pymongo import MongoClient
from bson import ObjectId
import os


class MetricModel:
    """MongoDB model for metrics"""
    
    def __init__(self, db):
        self.db = db
        self.collection = db.metrics
        self._ensure_indexes()
    
    def _ensure_indexes(self):
        """Create necessary indexes for optimal query performance"""
        self.collection.create_index([('timestamp', -1)])
        self.collection.create_index([('server_id', 1), ('timestamp', -1)])
        self.collection.create_index([('metric_type', 1), ('timestamp', -1)])
        self.collection.create_index([('alert_triggered', 1), ('timestamp', -1)])
    
    def insert_metric(self, metric_data):
        """Insert a new metric into the database"""
        metric_data = metric_data.copy()
        if '_id' in metric_data and isinstance(metric_data['_id'], str):
            metric_data['_id'] = ObjectId(metric_data['_id'])
        metric_data.setdefault('timestamp', datetime.utcnow())
        metric_data.setdefault('alert_triggered', False)
        result = self.collection.insert_one(metric_data)
        return str(result.inserted_id)
    
    def insert_many_metrics(self, metrics_data):
        """Batch insert multiple metrics"""
        prepared_metrics = []
        for metric in metrics_data:
            prepared_metric = metric.copy()
            if '_id' in prepared_metric and isinstance(prepared_metric['_id'], str):
                prepared_metric['_id'] = ObjectId(prepared_metric['_id'])
            prepared_metric.setdefault('timestamp', datetime.utcnow())
            prepared_metric.setdefault('alert_triggered', False)
            prepared_metrics.append(prepared_metric)
        
        result = self.collection.insert_many(prepared_metrics)
        return [str(id) for id in result.inserted_ids]
    
    def get_metric(self, metric_id):
        """Retrieve a single metric by ID"""
        try:
            return self.collection.find_one({'_id': ObjectId(metric_id)})
        except Exception:
            return None
    
    def get_recent_metrics(self, server_id=None, limit=100, offset=0):
        """Get recent metrics, optionally filtered by server_id"""
        query = {} if not server_id else {'server_id': server_id}
        return list(self.collection.find(query)
                   .sort('timestamp', -1)
                   .limit(limit)
                   .skip(offset))
    
    def get_metrics_by_type(self, metric_type, limit=100):
        """Get recent metrics by type"""
        return list(self.collection.find({'metric_type': metric_type})
                   .sort('timestamp', -1)
                   .limit(limit))
    
    def update_alert_status(self, metric_id, alert_triggered):
        """Update alert status for a metric"""
        try:
            self.collection.update_one(
                {'_id': ObjectId(metric_id)},
                {'$set': {'alert_triggered': alert_triggered}}
            )
            return True
        except Exception:
            return False
    
    def get_aggregated_metrics(self, server_id, hours=1):
        """Get aggregated metrics using pandas-ready format"""
        pipeline = [
            {'$match': {'server_id': server_id}},
            {'$sort': {'timestamp': -1}},
            {'$limit': 1000}
        ]
        return list(self.collection.aggregate(pipeline))
    
    def cleanup_old_metrics(self, days_to_keep=30):
        """Delete metrics older than specified days (cleanup operation)"""
        from datetime import datetime, timedelta
        cutoff_date = datetime.utcnow() - timedelta(days=days_to_keep)
        result = self.collection.delete_many({'timestamp': {'$lt': cutoff_date}})
        return result.deleted_count
    
    def get_collection_stats(self):
        """Get collection statistics"""
        return {
            'total_metrics': self.collection.count_documents({}),
            'indexes': self.collection.list_indexes()
        }


class AlertModel:
    """MongoDB model for alerts"""
    
    def __init__(self, db):
        self.db = db
        self.collection = db.alerts
        self._ensure_indexes()
    
    def _ensure_indexes(self):
        """Create necessary indexes"""
        self.collection.create_index([('timestamp', -1)])
        self.collection.create_index([('server_id', 1), ('timestamp', -1)])
        self.collection.create_index([('severity', 1)])
    
    def create_alert(self, alert_data):
        """Create a new alert"""
        alert_data['timestamp'] = datetime.utcnow()
        alert_data['resolved'] = False
        result = self.collection.insert_one(alert_data)
        return str(result.inserted_id)
    
    def get_recent_alerts(self, limit=50):
        """Get recent alerts"""
        return list(self.collection.find()
                   .sort('timestamp', -1)
                   .limit(limit))
    
    def get_unresolved_alerts(self, server_id=None):
        """Get unresolved alerts"""
        query = {'resolved': False}
        if server_id:
            query['server_id'] = server_id
        
        return list(self.collection.find(query)
                   .sort('timestamp', -1))
    
    def resolve_alert(self, alert_id):
        """Mark an alert as resolved"""
        try:
            self.collection.update_one(
                {'_id': ObjectId(alert_id)},
                {'$set': {'resolved': True, 'resolved_at': datetime.utcnow()}}
            )
            return True
        except Exception:
            return False
    
    def get_alert_statistics(self, days=7):
        """Get alert statistics for the past N days"""
        from datetime import datetime, timedelta
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        pipeline = [
            {'$match': {'timestamp': {'$gte': cutoff_date}}},
            {'$group': {
                '_id': '$severity',
                'count': {'$sum': 1}
            }},
            {'$sort': {'_id': 1}}
        ]
        return list(self.collection.aggregate(pipeline))
