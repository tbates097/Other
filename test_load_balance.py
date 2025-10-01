import requests
import logging
from concurrent.futures import ThreadPoolExecutor
import time

logging.basicConfig(level=logging.INFO)

def make_request():
    """Make request to website"""
    try:
        response = requests.get('http://smsdatabasetool.aerotech.com')
        return response.headers.get('server', 'unknown')
    except requests.exceptions.RequestException as e:
        return f'Error: {str(e)}'

def test_load_balancing():
    """Test load balancing with multiple concurrent requests"""
    with ThreadPoolExecutor(max_workers=10) as executor:
        results = list(executor.map(lambda _: make_request(), range(20)))
    
    for i, server in enumerate(results, 1):
        logging.info(f'Request {i}: Served by {server}')

if __name__ == '__main__':
    test_load_balancing()