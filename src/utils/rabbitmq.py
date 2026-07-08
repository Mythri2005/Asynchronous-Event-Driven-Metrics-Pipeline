import pika
import json
import logging
from typing import Callable, Dict, Any

logger = logging.getLogger(__name__)


class RabbitMQConnection:
    """Manages RabbitMQ connection and channel"""
    
    def __init__(self, host: str, port: int, user: str, password: str, vhost: str = '/'):
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.vhost = vhost
        self.connection = None
        self.channel = None
    
    def connect(self):
        """Establish connection to RabbitMQ"""
        try:
            credentials = pika.PlainCredentials(self.user, self.password)
            parameters = pika.ConnectionParameters(
                host=self.host,
                port=self.port,
                virtual_host=self.vhost,
                credentials=credentials,
                heartbeat=600,
                blocked_connection_timeout=300
            )
            self.connection = pika.BlockingConnection(parameters)
            self.channel = self.connection.channel()
            logger.info(f'Connected to RabbitMQ at {self.host}:{self.port}')
            return True
        except Exception as e:
            logger.error(f'Failed to connect to RabbitMQ: {str(e)}')
            return False
    
    def declare_queue(self, queue_name: str, durable: bool = True):
        """Declare a queue"""
        try:
            self.channel.queue_declare(queue=queue_name, durable=durable)
            logger.info(f'Declared queue: {queue_name}')
        except Exception as e:
            logger.error(f'Failed to declare queue {queue_name}: {str(e)}')
    
    def publish_message(self, queue_name: str, message: Dict[Any, Any], durable: bool = True):
        """Publish a message to a queue"""
        try:
            self.channel.basic_publish(
                exchange='',
                routing_key=queue_name,
                body=json.dumps(message),
                properties=pika.BasicProperties(
                    delivery_mode=2 if durable else 1,  # 2 = persistent
                    content_type='application/json'
                )
            )
            logger.debug(f'Published message to {queue_name}')
            return True
        except Exception as e:
            logger.error(f'Failed to publish message: {str(e)}')
            return False
    
    def consume_messages(self, queue_name: str, callback: Callable, auto_ack: bool = False):
        """Start consuming messages from a queue"""
        try:
            self.channel.basic_consume(
                queue=queue_name,
                on_message_callback=callback,
                auto_ack=auto_ack
            )
            logger.info(f'Started consuming from {queue_name}')
            self.channel.start_consuming()
        except Exception as e:
            logger.error(f'Error consuming messages: {str(e)}')
    
    def close(self):
        """Close connection"""
        try:
            if self.connection and not self.connection.is_closed:
                self.connection.close()
                logger.info('RabbitMQ connection closed')
        except Exception as e:
            logger.error(f'Error closing connection: {str(e)}')
    
    def __enter__(self):
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
