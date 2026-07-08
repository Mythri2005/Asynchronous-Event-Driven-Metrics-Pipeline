import json
import logging
import time
import threading
from typing import Any
from datetime import datetime
import pika
from pymongo import MongoClient
from src.config import get_config
from src.models import MetricModel, AlertModel
from src.utils import RabbitMQConnection, MetricsAnalytics, setup_logger

logger = setup_logger(__name__)


class MetricsWorker:
    """Worker process for consuming and processing metrics from RabbitMQ"""
    
    def __init__(self):
        self.config = get_config()
        self.batch = []
        self.batch_size = self.config.WORKER_BATCH_SIZE
        self.last_batch_time = time.time()
        self.batch_timeout = 5  # Process batch every 5 seconds if not full
        self.running = True
        self.lock = threading.Lock()
        
        # Initialize MongoDB
        mongodb_uri = f'mongodb://{self.config.MONGODB_HOST}:{self.config.MONGODB_PORT}'
        if self.config.MONGODB_USER:
            mongodb_uri = f'mongodb://{self.config.MONGODB_USER}:{self.config.MONGODB_PASSWORD}@{self.config.MONGODB_HOST}:{self.config.MONGODB_PORT}'
        
        self.mongo_client = MongoClient(mongodb_uri)
        self.db = self.mongo_client[self.config.MONGODB_DATABASE]
        self.metric_model = MetricModel(self.db)
        self.alert_model = AlertModel(self.db)
        
        # Initialize RabbitMQ
        self.rabbitmq = RabbitMQConnection(
            host=self.config.RABBITMQ_HOST,
            port=self.config.RABBITMQ_PORT,
            user=self.config.RABBITMQ_USER,
            password=self.config.RABBITMQ_PASSWORD,
            vhost=self.config.RABBITMQ_VHOST
        )
        
        logger.info('MetricsWorker initialized')
    
    def message_callback(self, ch, method, properties, body):
        """Callback function for processing RabbitMQ messages"""
        try:
            message = json.loads(body)
            logger.debug(f'Received message: {message}')
            
            # Add to batch with thread safety
            with self.lock:
                self.batch.append(message)
                self.last_batch_time = time.time()
                
                # Check if batch is full
                if len(self.batch) >= self.batch_size:
                    self._process_batch_locked()
            
            # Acknowledge message
            ch.basic_ack(delivery_tag=method.delivery_tag)
            logger.debug(f'Batch size: {len(self.batch)}/{self.batch_size}')
            
        except Exception as e:
            logger.error(f'Error processing message: {str(e)}')
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
    
    def process_batch(self):
        """Process accumulated batch of metrics"""
        with self.lock:
            self._process_batch_locked()
    
    def _periodic_batch_flush(self):
        """Periodically flush batch if timeout exceeded"""
        while self.running:
            time.sleep(2)  # Check every 2 seconds
            
            with self.lock:
                if self.batch and (time.time() - self.last_batch_time) > self.batch_timeout:
                    logger.info(f'Timeout flush: processing {len(self.batch)} pending metrics')
                    self._process_batch_locked()
    
    def _process_batch_locked(self):
        """Process batch without acquiring the lock again."""
        if not self.batch:
            return
        
        try:
            batch_size = len(self.batch)
            logger.info(f'Processing batch of {batch_size} metrics')
            processed_metrics = self._apply_batch_analytics(self.batch)
            self.metric_model.insert_many_metrics(processed_metrics)
            
            for metric in processed_metrics:
                self._check_alert(metric)
            
            # Reset batch
            self.batch = []
            self.last_batch_time = time.time()
            logger.info('Batch processed and stored successfully')
            
        except Exception as e:
            logger.error(f'Error processing batch: {str(e)}')
    
    def _apply_batch_analytics(self, metrics):
        """Compute per-batch analytics before storage and alert checks."""
        processed = []
        current_time = datetime.utcnow()
        
        groups = {}
        for index, metric in enumerate(metrics):
            metric_copy = metric.copy()
            metric_copy.setdefault('timestamp', current_time)
            key = (metric_copy.get('server_id'), metric_copy.get('metric_type'))
            groups.setdefault(key, []).append((index, metric_copy))
            processed.append(metric_copy)
        
        for group_items in groups.values():
            group_metrics = [item[1] for item in group_items]
            running_averages = MetricsAnalytics.compute_running_average(group_metrics)
            anomalies = MetricsAnalytics.detect_anomalies(group_metrics)
            time_bucket_stats = MetricsAnalytics.aggregate_by_time_bucket(group_metrics)
            
            for position, (metric_index, metric) in enumerate(group_items):
                processed[metric_index]['running_average'] = running_averages[position]
                processed[metric_index]['anomaly_detected'] = anomalies[position]
                processed[metric_index]['batch_bucket_stats'] = time_bucket_stats
        
        return processed
    
    def _check_alert(self, metric: dict):
        """Check if metric triggers an alert"""
        try:
            value = metric.get('value', 0)
            threshold = self.config.ALERT_THRESHOLD
            threshold_alert = MetricsAnalytics.trigger_alert(value, threshold)
            anomaly_alert = metric.get('anomaly_detected', False)
            
            if threshold_alert or anomaly_alert:
                alert_data = {
                    'server_id': metric.get('server_id'),
                    'metric_type': metric.get('metric_type'),
                    'value': value,
                    'threshold': threshold,
                    'running_average': metric.get('running_average'),
                    'anomaly_detected': anomaly_alert,
                    'severity': self._calculate_severity(value, threshold, anomaly_alert),
                    'message': self._build_alert_message(metric, threshold_alert, anomaly_alert)
                }
                
                alert_id = self.alert_model.create_alert(alert_data)
                
                # Publish alert to RabbitMQ
                alert_data['alert_id'] = alert_id
                self.rabbitmq.publish_message(
                    self.config.ALERTS_QUEUE,
                    alert_data
                )
                
                logger.warning(f'Alert created: {alert_id}')
                
        except Exception as e:
            logger.error(f'Error checking alert: {str(e)}')
    
    def _build_alert_message(self, metric: dict, threshold_alert: bool, anomaly_alert: bool) -> str:
        """Build a readable alert message for threshold and anomaly alerts."""
        metric_type = metric.get('metric_type')
        if threshold_alert and anomaly_alert:
            return f'Alert: {metric_type} exceeded threshold and appears anomalous'
        if anomaly_alert:
            return f'Alert: {metric_type} appears anomalous'
        return f'Alert: {metric_type} exceeded threshold'
    
    def _calculate_severity(self, value: float, threshold: float, anomaly_detected: bool = False) -> str:
        """Calculate alert severity based on value"""
        if anomaly_detected and value <= threshold:
            return 'high'
        
        excess_percent = ((value - threshold) / threshold) * 100
        
        if excess_percent > 50:
            return 'critical'
        elif excess_percent > 25:
            return 'high'
        else:
            return 'medium'
    
    def run(self):
        """Start the worker"""
        try:
            logger.info('Starting MetricsWorker...')
            
            if not self.rabbitmq.connect():
                logger.error('Failed to connect to RabbitMQ')
                return
            
            self.rabbitmq.declare_queue(self.config.METRICS_QUEUE)
            self.rabbitmq.declare_queue(self.config.ALERTS_QUEUE)
            
            # Set QoS
            self.rabbitmq.channel.basic_qos(prefetch_count=10)
            
            # Start background batch flush thread
            flush_thread = threading.Thread(target=self._periodic_batch_flush, daemon=True)
            flush_thread.start()
            logger.info('Background batch flush thread started')
            
            logger.info('Started consuming metrics...')
            self.rabbitmq.consume_messages(
                self.config.METRICS_QUEUE,
                self.message_callback
            )
            
        except KeyboardInterrupt:
            logger.info('Worker interrupted')
            self.shutdown()
        except Exception as e:
            logger.error(f'Worker error: {str(e)}')
            self.shutdown()
    
    def shutdown(self):
        """Shutdown worker gracefully"""
        logger.info('Shutting down MetricsWorker...')
        self.running = False
        self.process_batch()  # Process remaining batch
        time.sleep(1)  # Give flush thread time to complete
        self.rabbitmq.close()
        self.mongo_client.close()
        logger.info('MetricsWorker stopped')


if __name__ == '__main__':
    worker = MetricsWorker()
    worker.run()
