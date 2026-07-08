from flask import Blueprint, request, jsonify, current_app
from datetime import datetime
from bson import ObjectId
import logging

logger = logging.getLogger(__name__)

health_bp = Blueprint('health', __name__, url_prefix='/api/health')
metrics_bp = Blueprint('metrics', __name__, url_prefix='/api/metrics')
alerts_bp = Blueprint('alerts', __name__, url_prefix='/api/alerts')


# Health Check Routes
@health_bp.route('', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat()
    }), 200


@health_bp.route('/ready', methods=['GET'])
def readiness_check():
    """Readiness check - verifies dependencies"""
    try:
        # Check MongoDB
        current_app.db.command('ping')
        # Check RabbitMQ
        if hasattr(current_app, 'rabbitmq') and current_app.rabbitmq and current_app.rabbitmq.connection:
            return jsonify({'status': 'ready'}), 200
        else:
            return jsonify({'status': 'not_ready', 'reason': 'RabbitMQ not connected'}), 503
    except Exception as e:
        logger.error(f'Readiness check failed: {str(e)}')
        return jsonify({'status': 'not_ready', 'reason': str(e)}), 503


# Metrics Routes
@metrics_bp.route('', methods=['POST'])
def ingest_metric():
    """Ingest a new metric"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({'error': 'No data provided'}), 400
        
        # Validate required fields
        required_fields = ['server_id', 'metric_type', 'value']
        if not all(field in data for field in required_fields):
            return jsonify({'error': f'Missing required fields: {required_fields}'}), 400
        
        metric_id = str(ObjectId())
        data['_id'] = metric_id
        data['ingested_at'] = datetime.utcnow().isoformat()
        
        if hasattr(current_app, 'rabbitmq') and current_app.rabbitmq and current_app.rabbitmq.channel:
            published = current_app.rabbitmq.publish_message(
                current_app.config['METRICS_QUEUE'],
                data
            )
            if not published:
                return jsonify({'error': 'Failed to enqueue metric'}), 503
        else:
            return jsonify({'error': 'RabbitMQ not connected'}), 503
        
        return jsonify({
            'id': metric_id,
            'message': 'Metric queued for asynchronous processing'
        }), 202
    
    except Exception as e:
        logger.error(f'Error ingesting metric: {str(e)}')
        return jsonify({'error': str(e)}), 500


@metrics_bp.route('/<metric_id>', methods=['GET'])
def get_metric(metric_id):
    """Get a specific metric"""
    try:
        metric = current_app.metric_model.get_metric(metric_id)
        if not metric:
            return jsonify({'error': 'Metric not found'}), 404
        
        metric['_id'] = str(metric['_id'])
        return jsonify(metric), 200
    except Exception as e:
        logger.error(f'Error retrieving metric: {str(e)}')
        return jsonify({'error': str(e)}), 500


@metrics_bp.route('', methods=['GET'])
def list_metrics():
    """List recent metrics"""
    try:
        server_id = request.args.get('server_id')
        limit = int(request.args.get('limit', 100))
        offset = int(request.args.get('offset', 0))
        
        metrics = current_app.metric_model.get_recent_metrics(
            server_id=server_id,
            limit=limit,
            offset=offset
        )
        
        # Convert ObjectId to string
        for metric in metrics:
            metric['_id'] = str(metric['_id'])
        
        return jsonify({
            'metrics': metrics,
            'count': len(metrics),
            'limit': limit,
            'offset': offset
        }), 200
    except Exception as e:
        logger.error(f'Error listing metrics: {str(e)}')
        return jsonify({'error': str(e)}), 500


@metrics_bp.route('/type/<metric_type>', methods=['GET'])
def get_metrics_by_type(metric_type):
    """Get metrics by type"""
    try:
        limit = int(request.args.get('limit', 100))
        metrics = current_app.metric_model.get_metrics_by_type(
            metric_type=metric_type,
            limit=limit
        )
        
        for metric in metrics:
            metric['_id'] = str(metric['_id'])
        
        return jsonify({
            'metric_type': metric_type,
            'metrics': metrics,
            'count': len(metrics)
        }), 200
    except Exception as e:
        logger.error(f'Error retrieving metrics by type: {str(e)}')
        return jsonify({'error': str(e)}), 500


# Alerts Routes
@alerts_bp.route('', methods=['GET'])
def list_alerts():
    """List recent alerts"""
    try:
        limit = int(request.args.get('limit', 50))
        alerts = current_app.alert_model.get_recent_alerts(limit=limit)
        
        for alert in alerts:
            alert['_id'] = str(alert['_id'])
        
        return jsonify({
            'alerts': alerts,
            'count': len(alerts)
        }), 200
    except Exception as e:
        logger.error(f'Error listing alerts: {str(e)}')
        return jsonify({'error': str(e)}), 500


@alerts_bp.route('/unresolved', methods=['GET'])
def get_unresolved_alerts():
    """Get unresolved alerts"""
    try:
        server_id = request.args.get('server_id')
        alerts = current_app.alert_model.get_unresolved_alerts(server_id=server_id)
        
        for alert in alerts:
            alert['_id'] = str(alert['_id'])
        
        return jsonify({
            'alerts': alerts,
            'count': len(alerts)
        }), 200
    except Exception as e:
        logger.error(f'Error retrieving unresolved alerts: {str(e)}')
        return jsonify({'error': str(e)}), 500


@alerts_bp.route('/<alert_id>/resolve', methods=['POST'])
def resolve_alert(alert_id):
    """Resolve an alert"""
    try:
        success = current_app.alert_model.resolve_alert(alert_id)
        if success:
            return jsonify({'message': 'Alert resolved'}), 200
        else:
            return jsonify({'error': 'Alert not found'}), 404
    except Exception as e:
        logger.error(f'Error resolving alert: {str(e)}')
        return jsonify({'error': str(e)}), 500


@alerts_bp.route('/statistics', methods=['GET'])
def alert_statistics():
    """Get alert statistics"""
    try:
        days = int(request.args.get('days', 7))
        stats = current_app.alert_model.get_alert_statistics(days=days)
        
        return jsonify({
            'period_days': days,
            'statistics': stats
        }), 200
    except Exception as e:
        logger.error(f'Error retrieving alert statistics: {str(e)}')
        return jsonify({'error': str(e)}), 500
