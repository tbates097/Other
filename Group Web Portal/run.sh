#!/bin/bash
# Run script for Group Web Portal on macOS and Linux

echo "Group Web Portal Runner"
echo "======================"

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "Python 3 not found. Please install Python 3 and try again."
    exit 1
fi

# Default values
PORT=5000
USE_HTTPS=""
USE_BROWSER=""
USE_TUNNEL=""
SUBDOMAIN=""
COPY_WEBHOOK=""

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --https)
            USE_HTTPS="--https"
            shift
            ;;
        --browser)
            USE_BROWSER="--browser"
            shift
            ;;
        --tunnel)
            USE_TUNNEL="--tunnel"
            shift
            ;;
        --copy-webhook)
            COPY_WEBHOOK="--copy-webhook"
            shift
            ;;
        --port)
            PORT="$2"
            shift 2
            ;;
        --subdomain)
            SUBDOMAIN="--subdomain $2"
            shift 2
            ;;
        *)
            echo "Unknown option: $1"
            shift
            ;;
    esac
done

echo "Starting the web portal..."

# Display tunnel setup info if requested
if [[ -n "$USE_TUNNEL" ]]; then
    echo ""
    echo "Setting up tunnel for Google Apps Script integration..."
    echo ""
    echo "NOTE: If this is your first time using localtunnel, install it with:"
    echo "npm install -g localtunnel"
    echo ""
fi

# Make script executable if it isn't already
chmod +x run.py

# Call the Python script with the collected arguments
python3 run.py $USE_HTTPS $USE_BROWSER $USE_TUNNEL $COPY_WEBHOOK $SUBDOMAIN --port $PORT

exit 0 