"""
Web API Functions for Chart Generation

Contains functions for fetching data from external sources:
- Google Apps Script web apps
- Local group report files
"""

import json
import logging
import requests
from pathlib import Path
import os
from data.department_config import normalize_username


# Web app URLs
WEB_APP_URL = "https://script.google.com/macros/s/AKfycby-r7DrzyLXEEIt8nOQD6JO1qNxDZ_EkXPVDW1vVUPl0ywx4x2xuk_10aiGfpZNjQ7J/exec"
TRAINING_WEB_APP_URL = "https://script.google.com/macros/s/AKfycbyjgbV8VzACc-7C9VeVitph5qSd6gCU3qIw8KkOGPjO8J5NpSwspC_yQQ0ARb9iFyh5/exec"


def fetch_employee_data_post(url):
    """Fetches data from the Google Apps Script web app using POST."""
    try:
        # Define a payload. Even if not strictly used by the script now,
        # POST requests usually have a body.
        payload = {"action": "get_late_arrival_data"}  # Example payload
        # Or an empty one: payload = {}

        print(f"Sending POST request to: {url} with payload: {json.dumps(payload)}")
        response = requests.post(url, json=payload, timeout=30)  # Send payload as JSON
        response.raise_for_status()
        
        response_json = response.json()
        print("Data fetched successfully via POST.")
        # The actual employee data is expected in response_json['data']
        # based on the Apps Script response structure.
        if response_json.get("status") == "success":
            return response_json.get("data")
        else:
            print(f"Error from Apps Script: {response_json.get('message')}")
            return None

    except requests.exceptions.Timeout:
        print(f"Error: Request timed out for URL: {url}")
        return None
    except requests.exceptions.HTTPError as http_err:
        print(f"HTTP error occurred: {http_err} - Status: {response.status_code}")
        print(f"Response content: {response.text}")
        return None
    except requests.exceptions.RequestException as e:
        print(f"Error fetching data via POST: {e}")
        return None
    except json.JSONDecodeError:
        print(f"Error decoding JSON from response. Text: {response.text[:500]}")
        return None


def get_current_employees(department_id):
    """
    Get the list of current employees from the group reports.
    Returns a list of normalized employee usernames.
    """
    # Get project root
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    group_reports_dir = Path(project_root) / "data" / "group_reports"
    metrology_file = group_reports_dir / "Mechanical_Metrology_data.json"
    
    if not metrology_file.exists():
        logging.error("Metrology group data file not found. Please run Group Generator.py first.")
        return []
    
    try:
        with open(metrology_file, 'r') as f:
            group_data = json.load(f)
        
        # Get current employees from the fullTimeMembersInfo
        ft_data = group_data.get('fullTimeMembersInfo', {})
        if 'fullTimeMembersInGroup' in ft_data:
            # Normalize each full name to username format
            normalized_users = [normalize_username(name) for name in ft_data['fullTimeMembersInGroup']]
            # Filter out any None values from failed normalizations
            normalized_users = [user for user in normalized_users if user is not None]
            return normalized_users
        else:
            logging.error(f"Could not find current employees in group data: {ft_data.get('message', 'Unknown error')}")
            return []
            
    except Exception as e:
        logging.error(f"Error reading group data: {str(e)}")
        return []
