from src.worker.worker import MetricsWorker


def test_apply_batch_analytics_adds_running_average_and_anomaly():
    worker = MetricsWorker.__new__(MetricsWorker)
    metrics = [
        {'server_id': 'server-1', 'metric_type': 'cpu_usage', 'value': 50},
        {'server_id': 'server-1', 'metric_type': 'cpu_usage', 'value': 51},
        {'server_id': 'server-1', 'metric_type': 'cpu_usage', 'value': 49},
        {'server_id': 'server-1', 'metric_type': 'cpu_usage', 'value': 52},
        {'server_id': 'server-1', 'metric_type': 'cpu_usage', 'value': 1000},
    ]

    processed = worker._apply_batch_analytics(metrics)

    assert len(processed) == 5
    assert processed[0]['running_average'] == 50.0
    assert processed[-1]['anomaly_detected'] is True
    assert processed[-1]['batch_bucket_stats']


def test_anomaly_alert_has_high_severity_without_threshold_breach():
    worker = MetricsWorker.__new__(MetricsWorker)

    severity = worker._calculate_severity(
        value=80,
        threshold=90,
        anomaly_detected=True
    )

    assert severity == 'high'
