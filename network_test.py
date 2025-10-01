import socket
import requests
import logging
from flask import current_app

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def check_network_status():
    """Diagnostic check for network configuration"""
    # Get host information
    hostname = socket.gethostname()
    local_ip = socket.gethostbyname(hostname)
    
    logger.info(f"Hostname: {hostname}")
    logger.info(f"Local IP: {local_ip}")
    
    # Get all network interfaces
    addresses = socket.getaddrinfo(hostname, None)
    logger.info("\nNetwork Interfaces:")
    for addr in addresses:
        logger.info(f"Family: {addr[0]}, Type: {addr[1]}, Protocol: {addr[2]}, Address: {addr[4]}")
    
    # Check port availability
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind((local_ip, 5000))
        logger.info("\nPort 5000 is available")
    except socket.error:
        logger.warning("\nPort 5000 is in use")
    finally:
        sock.close()
    
    # Try DNS resolution
    try:
        server_ip = socket.gethostbyname('smsdatabasetool.aerotech.com')
        logger.info(f"\nDNS Resolution: smsdatabasetool.aerotech.com -> {server_ip}")
    except socket.gaierror:
        logger.error("\nDNS Resolution failed for smsdatabasetool.aerotech.com")

if __name__ == '__main__':
    check_network_status()