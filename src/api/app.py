from flask import Flask, request, jsonify
from flask_cors import CORS
from pymongo import MongoClient
import logging
from src.config import get_config
from src.models import MetricModel, AlertModel
from src.utils import RabbitMQConnection, setup_logger

logger = setup_logger(__name__)


def create_app(config=None):
    """Application factory"""
    app = Flask(__name__)
    
    # Load configuration
    if config is None:
        config = get_config()
    app.config.from_object(config)
    
    # Enable CORS
    CORS(app)
    
    # Initialize MongoDB connection
    try:
        mongodb_uri = f'mongodb://{config.MONGODB_HOST}:{config.MONGODB_PORT}'
        if config.MONGODB_USER:
            mongodb_uri = f'mongodb://{config.MONGODB_USER}:{config.MONGODB_PASSWORD}@{config.MONGODB_HOST}:{config.MONGODB_PORT}'
        
        mongo_client = MongoClient(mongodb_uri)
        db = mongo_client[config.MONGODB_DATABASE]
        app.db = db
        app.metric_model = MetricModel(db)
        app.alert_model = AlertModel(db)
        logger.info('MongoDB connection established')
    except Exception as e:
        logger.error(f'Failed to connect to MongoDB: {str(e)}')
        raise
    
    # Initialize RabbitMQ connection
    try:
        app.rabbitmq = RabbitMQConnection(
            host=config.RABBITMQ_HOST,
            port=config.RABBITMQ_PORT,
            user=config.RABBITMQ_USER,
            password=config.RABBITMQ_PASSWORD,
            vhost=config.RABBITMQ_VHOST
        )
        if app.rabbitmq.connect():
            app.rabbitmq.declare_queue(config.METRICS_QUEUE)
            app.rabbitmq.declare_queue(config.ALERTS_QUEUE)
            logger.info('RabbitMQ connection established')
        else:
            logger.warning('RabbitMQ connection failed, continuing without message broker')
    except Exception as e:
        logger.warning(f'RabbitMQ initialization failed: {str(e)}')
    
    # Register blueprints
    from src.api.routes import metrics_bp, alerts_bp, health_bp
    app.register_blueprint(health_bp)
    app.register_blueprint(metrics_bp)
    app.register_blueprint(alerts_bp)
    
    @app.teardown_appcontext
    def cleanup(error):
        """Cleanup on application teardown"""
        if hasattr(app, 'rabbitmq') and app.rabbitmq:
            app.rabbitmq.close()
    
    return app


if __name__ == '__main__':
    app = create_app()
    config = get_config()
    app.run(host=config.API_HOST, port=config.API_PORT, debug=config.DEBUG)
