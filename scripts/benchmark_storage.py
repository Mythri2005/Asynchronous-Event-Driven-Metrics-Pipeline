import argparse
import os
import sys
import time
from datetime import datetime

from pymongo import MongoClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.models import MetricModel


def build_metric(index):
    return {
        'server_id': f'server-{index % 10}',
        'metric_type': 'cpu_usage',
        'value': float(index % 100),
        'unit': 'percent',
        'payload': {
            'region': 'us-east',
            'host_tags': ['api', 'linux'],
            'sample_index': index
        }
    }


def benchmark_individual_writes(collection, metrics):
    collection.delete_many({})
    start_time = time.perf_counter()
    for metric in metrics:
        metric_data = metric.copy()
        metric_data['timestamp'] = datetime.utcnow()
        metric_data['alert_triggered'] = False
        collection.insert_one(metric_data)
    return time.perf_counter() - start_time


def benchmark_batch_writes(model, collection, metrics, batch_size):
    collection.delete_many({})
    start_time = time.perf_counter()
    for start in range(0, len(metrics), batch_size):
        model.insert_many_metrics(metrics[start:start + batch_size])
    return time.perf_counter() - start_time


def main():
    parser = argparse.ArgumentParser(description='Benchmark MongoDB metric write throughput.')
    parser.add_argument('--mongo-uri', default='mongodb://localhost:27017')
    parser.add_argument('--database', default='metrics_benchmark_db')
    parser.add_argument('--count', type=int, default=10000)
    parser.add_argument('--batch-size', type=int, default=100)
    args = parser.parse_args()

    client = MongoClient(args.mongo_uri)
    db = client[args.database]
    model = MetricModel(db)
    metrics = [build_metric(index) for index in range(args.count)]

    individual_seconds = benchmark_individual_writes(model.collection, metrics)
    batch_seconds = benchmark_batch_writes(model, model.collection, metrics, args.batch_size)
    improvement = ((individual_seconds - batch_seconds) / individual_seconds) * 100

    print(f'Individual writes: {individual_seconds:.3f}s')
    print(f'Batch writes:      {batch_seconds:.3f}s')
    print(f'Improvement:       {improvement:.2f}%')

    client.drop_database(args.database)
    client.close()


if __name__ == '__main__':
    main()
