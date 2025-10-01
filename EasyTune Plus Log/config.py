# Configuration Template for Performance Plot Analysis Tool
# Copy this file to config.py and update the values below

# Network drive path where SO folders are located
# Examples:
# Windows: r"\\server-name\share-name\path"
# Windows mapped drive: r"Z:\path\to\so\folders"
# Linux/Mac: "/mnt/network-drive/path"
NETWORK_DRIVE_PATH = r"\\aerofile\Files\USA\Order Information"

# Centralized log file location
# This log contains ALL analysis results from ALL SO numbers
# Can be relative to app.py or an absolute path
LOG_FILE = "so_analysis_log.json"

# Alternative examples for different centralized locations:
# LOG_FILE = r"C:\EasyTune_Logs\so_analysis_log.json"  # Windows absolute path
# LOG_FILE = r"\\server\shared\logs\so_analysis_log.json"  # Network location
# LOG_FILE = "logs/so_analysis_log.json"  # Subdirectory

# Server configuration
DEBUG = False
HOST = '0.0.0.0'  # Listen on all interfaces for network access
PORT = 8086

# HTTPS Configuration for Windows Service deployment
USE_HTTPS = False  # Set to False to disable HTTPS
SSL_CERT_FILE = None  # Path to SSL certificate file (None = self-signed)
SSL_KEY_FILE = None   # Path to SSL private key file (None = self-signed)

# GUI Automation settings
GUI_AUTOMATION_TIMEOUT = 30  # Seconds to wait for Automation1 Studio window
CLICK_DELAY = 0.5           # Delay between GUI clicks (seconds)
FILE_OPEN_DELAY = 2         # Delay after opening each file (seconds)

# Safety settings
PYAUTOGUI_FAILSAFE = True   # Enable PyAutoGUI failsafe (move mouse to corner to stop)

# Email notification settings
EMAIL_NOTIFICATIONS_ENABLED = True  # Set to False to disable email notifications
GOOGLE_APPS_SCRIPT_WEBHOOK_URL = "https://script.google.com/macros/s/AKfycbwLHkUmKOY4IBGG68__NCF2B15LLahdY5YY_u_mV4ENojdsZ6fjwvLCQrtic1ewK-Sf/exec"  # Add your Google Apps Script webhook URL here
# Systems Checkout email recipients
SUPERVISOR_EMAIL = "tbates@aerotech.com"  # Primary recipient
SUPERVISOR_CC = "supervisor2@aerotech.com, manager@aerotech.com"  # CC recipients (optional)
SUPERVISOR_BCC = ""  # BCC recipients (optional, for silent copies)

# Expected folder structure:
# NETWORK_DRIVE_PATH/
# ├── 123456_CustomerName/       (Folder starting with 6-digit SO number, may include customer name)
# │   └── EngOnly/
# │       └── SO_123456/         (SO folder - may have variations like SO123456, SO_123456, etc.)
# │           └── Performance Analysis/
# │               ├── plot1.html
# │               ├── plot2.html
# │               └── ...
#
# Note: Main folder starts with SO number but may contain additional info like:
# - "123456_ACME_Corp"
# - "123456 - Customer Name" 
# - "123456_ProjectName"
