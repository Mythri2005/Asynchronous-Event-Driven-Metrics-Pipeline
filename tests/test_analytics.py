import pytest
from src.utils import MetricsAnalytics


class TestMetricsAnalytics:
    """Test suite for analytics engine"""
    
    def test_compute_running_average(self):
        """Test running average computation"""
        metrics = [
            {'value': 10},
            {'value': 20},
            {'value': 30},
            {'value': 40},
            {'value': 50},
        ]
        
        result = MetricsAnalytics.compute_running_average(metrics, window_size=2)
        assert len(result) == 5
        assert result[0] == 10.0  # First value
        assert result[1] == 15.0  # Average of 10, 20
    
    def test_compute_percentile(self):
        """Test percentile computation"""
        metrics = [{'value': i} for i in range(1, 101)]
        
        p95 = MetricsAnalytics.compute_percentile(metrics, percentile=95)
        assert 94 < p95 <= 95
    
    def test_detect_anomalies(self):
        """Test anomaly detection"""
        metrics = [
            {'value': 50},
            {'value': 51},
            {'value': 49},
            {'value': 52},
            {'value': 1000},  # Anomaly
        ]
        
        anomalies = MetricsAnalytics.detect_anomalies(metrics, threshold_std=2.0)
        assert len(anomalies) == 5
        assert anomalies[-1] is True  # Last value is anomaly
    
    def test_compute_statistics(self):
        """Test statistics computation"""
        metrics = [{'value': i * 10} for i in range(1, 11)]
        
        stats = MetricsAnalytics.compute_statistics(metrics)
        assert 'mean' in stats
        assert 'median' in stats
        assert 'std_dev' in stats
        assert 'min' in stats
        assert 'max' in stats
        assert stats['min'] == 10
        assert stats['max'] == 100
    
    def test_trigger_alert(self):
        """Test alert triggering"""
        assert MetricsAnalytics.trigger_alert(95, 90) is True
        assert MetricsAnalytics.trigger_alert(85, 90) is False
        assert MetricsAnalytics.trigger_alert(90, 90) is False
