import pandas as pd
import numpy as np
import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)


class MetricsAnalytics:
    """Analytics engine for metrics processing using Pandas and NumPy"""
    
    @staticmethod
    def compute_running_average(metrics: List[Dict[Any, Any]], 
                               window_size: int = 10) -> List[float]:
        """Compute running average of a metric"""
        try:
            df = pd.DataFrame(metrics)
            if 'value' not in df.columns:
                logger.warning('No "value" column in metrics data')
                return []
            
            running_avg = df['value'].rolling(window=window_size, min_periods=1).mean()
            return running_avg.tolist()
        except Exception as e:
            logger.error(f'Error computing running average: {str(e)}')
            return []
    
    @staticmethod
    def compute_percentile(metrics: List[Dict[Any, Any]], 
                          percentile: float = 95) -> float:
        """Compute percentile of metric values"""
        try:
            df = pd.DataFrame(metrics)
            if 'value' not in df.columns:
                return 0.0
            
            return float(np.percentile(df['value'].values, percentile, method='lower'))
        except Exception as e:
            logger.error(f'Error computing percentile: {str(e)}')
            return 0.0
    
    @staticmethod
    def detect_anomalies(metrics: List[Dict[Any, Any]], 
                        threshold_std: float = 2.0) -> List[bool]:
        """Detect anomalies using standard deviation"""
        try:
            df = pd.DataFrame(metrics)
            if 'value' not in df.columns:
                return [False] * len(metrics)
            
            values = df['value'].values
            median = np.median(values)
            absolute_deviation = np.abs(values - median)
            mad = np.median(absolute_deviation)
            if mad > 0:
                modified_z_scores = 0.6745 * absolute_deviation / mad
                return (modified_z_scores > 3.5).tolist()
            
            mean = np.mean(values)
            std = np.std(values)
            if std == 0:
                return [False] * len(metrics)
            
            # Fallback for very small or uniform datasets.
            anomalies = np.abs(values - mean) > (threshold_std * std)
            return anomalies.tolist()
        except Exception as e:
            logger.error(f'Error detecting anomalies: {str(e)}')
            return [False] * len(metrics)
    
    @staticmethod
    def aggregate_by_time_bucket(metrics: List[Dict[Any, Any]], 
                                bucket_minutes: int = 5) -> Dict[str, Any]:
        """Aggregate metrics by time buckets"""
        try:
            df = pd.DataFrame(metrics)
            if 'timestamp' not in df.columns or 'value' not in df.columns:
                return {}
            
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            grouped = df.set_index('timestamp').resample(f'{bucket_minutes}min').agg({
                'value': ['mean', 'min', 'max', 'std', 'count']
            })
            
            result = {}
            for timestamp, row in grouped.iterrows():
                bucket_key = timestamp.isoformat()
                result[bucket_key] = {
                    f'{metric}_{stat}': None if pd.isna(value) else float(value)
                    for (metric, stat), value in row.items()
                }
            return result
        except Exception as e:
            logger.error(f'Error aggregating by time bucket: {str(e)}')
            return {}
    
    @staticmethod
    def compute_statistics(metrics: List[Dict[Any, Any]]) -> Dict[str, float]:
        """Compute comprehensive statistics for metrics"""
        try:
            df = pd.DataFrame(metrics)
            if 'value' not in df.columns:
                return {}
            
            values = df['value'].values
            
            return {
                'mean': float(np.mean(values)),
                'median': float(np.median(values)),
                'std_dev': float(np.std(values)),
                'min': float(np.min(values)),
                'max': float(np.max(values)),
                'q25': float(np.percentile(values, 25)),
                'q75': float(np.percentile(values, 75)),
                'count': int(len(values))
            }
        except Exception as e:
            logger.error(f'Error computing statistics: {str(e)}')
            return {}
    
    @staticmethod
    def trigger_alert(value: float, threshold: float) -> bool:
        """Check if metric value exceeds threshold"""
        return value > threshold
