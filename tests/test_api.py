def test_health_check(client):
    """Test health check endpoint"""
    response = client.get('/api/health')
    assert response.status_code == 200
    data = response.get_json()
    assert data['status'] == 'healthy'
    assert 'timestamp' in data


def test_metric_ingestion(client):
    """Test metric ingestion"""
    metric_data = {
        'server_id': 'server-1',
        'metric_type': 'cpu_usage',
        'value': 75.5,
        'unit': 'percent'
    }
    
    response = client.post('/api/metrics', json=metric_data)
    assert response.status_code == 202
    data = response.get_json()
    assert 'id' in data
    assert data['message'] == 'Metric queued for asynchronous processing'


def test_metric_ingestion_missing_fields(client):
    """Test metric ingestion with missing fields"""
    metric_data = {
        'server_id': 'server-1',
        'metric_type': 'cpu_usage'
        # Missing 'value' field
    }
    
    response = client.post('/api/metrics', json=metric_data)
    assert response.status_code == 400


def test_get_metrics_list(client):
    """Test retrieving metrics list"""
    response = client.get('/api/metrics')
    assert response.status_code == 200
    data = response.get_json()
    assert 'metrics' in data
    assert 'count' in data


def test_get_metrics_by_type(client):
    """Test retrieving metrics by type"""
    response = client.get('/api/metrics/type/cpu_usage')
    assert response.status_code == 200
    data = response.get_json()
    assert 'metric_type' in data
    assert data['metric_type'] == 'cpu_usage'


def test_list_alerts(client):
    """Test listing alerts"""
    response = client.get('/api/alerts')
    assert response.status_code == 200
    data = response.get_json()
    assert 'alerts' in data
    assert 'count' in data


def test_get_unresolved_alerts(client):
    """Test retrieving unresolved alerts"""
    response = client.get('/api/alerts/unresolved')
    assert response.status_code == 200
    data = response.get_json()
    assert 'alerts' in data
