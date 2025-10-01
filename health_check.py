import requests
import logging
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    filename='health_check.log'
)

def check_servers():
    """Check health of both Waitress servers"""
    servers = [
        ('http://localhost:8080', 'Server 1'),
        ('http://localhost:8081', 'Server 2')
    ]
    
    for url, name in servers:
        try:
            response = requests.get(url)
            status = 'UP' if response.status_code == 200 else 'DOWN'
            logging.info(f'{name} ({url}): {status} - Response time: {response.elapsed.total_seconds()}s')
        except requests.exceptions.RequestException as e:
            logging.error(f'{name} ({url}): ERROR - {str(e)}')

if __name__ == '__main__':
    check_servers()