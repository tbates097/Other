from pathlib import Path
import os
import json
import logging

# Add after imports
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DEPARTMENT_CONFIG = {
    'MET': {
        'name': 'Metrology',
        'queries': {
            'default': 'query.txt',
            'indirect': 'indirect_query.txt',
            'oob': 'OOB_query.txt',
            'prd': 'PRD_query.txt',
            'dep_oob': 'dep_OOB_query.txt',
            'dep_prd': 'dep_PRD_query.txt'
        },
        'group_file': 'Mechanical_Metrology_data.json',
        'charts': [
            'job_count',
            'efficiency',
            'serial_number',
            'indirect_hours',
            'oob',
            'prd',
            'dep_oob',
            'dep_prd'
        ]
    },
    'CMP': {
        'name': 'CMP',
        'queries': {
            'default': 'cmp_query.txt',
            'indirect': 'indirect_query.txt',
            'prd_oob': 'prd_oob_query.txt'
        },
        'group_file': 'Core_Mechatronics_Production_data.json',
        'charts': [
            'job_count',
            'efficiency',
            'serial_number',
            'indirect_hours'
        ]
    }
    # Add more departments as needed
}

def get_group_members(department_id, query_type='default'):
    """Get group members for a department from their JSON file"""
    try:
        json_path = Path(__file__).parent / 'group_reports' / DEPARTMENT_CONFIG[department_id]['group_file']
        with open(json_path, 'r') as f:
            data = json.load(f)
        
        # Extract names
        members = data.get('fullTimeMembersInfo', {}).get('fullTimeMembersInGroup', [])
        
        # For query.txt (default), normalize to usernames
        # For other queries (like indirect), keep full names
        if query_type == 'default':
            members = [normalize_username(member) for member in members]
        
        # Format for SQL query
        formatted_list = f"({', '.join([f"'{member}'" for member in members])})"
        return formatted_list
    except Exception as e:
        logging.error(f"Error loading {department_id} group members: {str(e)}")
        return "()"

def get_query_path(department_id, query_type='default'):
    """Get the path to the query file for a department"""
    try:
        query_file = DEPARTMENT_CONFIG[department_id]['queries'][query_type]
        return Path(__file__).parent / query_file
    except KeyError:
        logging.warning(f"No query file found for {department_id} and type {query_type}. Using default.")
        return Path(__file__).parent / DEPARTMENT_CONFIG[department_id]['queries']['default']

def get_charts_dir(department_id):
    """Get the charts directory for a department"""
    return Path(project_root) / "server" / "static" / "charts" / department_id.lower()

def get_dashboard_path(department_id):
    """Get the dashboard.json path for a department"""
    return Path(project_root) / "server" / "content" / department_id / "department" / "dashboard.json"

def normalize_username(full_name):
    """Convert full name (e.g. 'Mark Trozzi') to username format (e.g. 'mtrozzi')"""
    if not full_name:
        return None
    try:
        # Split the name and handle edge cases
        parts = full_name.strip().split()
        if len(parts) < 2:
            return full_name.lower()
            
        # Take first letter of first name + full last name
        first_initial = parts[0][0]
        last_name = parts[-1]
        
        # Combine and convert to lowercase
        return (first_initial + last_name).lower()
    except Exception as e:
        logging.error(f"Error normalizing username for '{full_name}': {str(e)}")
        return None

def get_group_supervisors(department_id):
    """Get supervisors for a department from their JSON file"""
    try:
        json_path = Path(__file__).parent / 'group_reports' / DEPARTMENT_CONFIG[department_id]['group_file']
        with open(json_path, 'r') as f:
            data = json.load(f)
        
        # Extract supervisor names and normalize them
        supervisors = data.get('supervisorInfo', {}).get('supervisors', [])
        supervisors = [normalize_username(supervisor) for supervisor in supervisors]
        
        return supervisors
    except Exception as e:
        logging.error(f"Error loading {department_id} group supervisors: {str(e)}")
        return []

def is_group_supervisor(username, department_id):
    """Check if a user is a supervisor in their group's JSON file"""
    try:
        
        json_path = Path(__file__).parent / 'group_reports' / DEPARTMENT_CONFIG[department_id]['group_file']
        
        with open(json_path, 'r') as f:
            data = json.load(f)
        
        raw_supervisors = data.get('supervisorInfo', {}).get('supervisors', [])
        
        supervisors = [normalize_username(name) for name in raw_supervisors]
        
        result = username in supervisors
        
        return result
        
    except Exception as e:
        logging.error(f"Error checking supervisor status: {str(e)}")
        return False

def get_user_full_name(username, department_id=None):
    """Get a user's full name from their username by searching through group reports"""
    try:
        # If department_id is provided, only search that department's file
        if department_id and department_id in DEPARTMENT_CONFIG:
            files_to_search = [DEPARTMENT_CONFIG[department_id]['group_file']]
        else:
            # Otherwise search all department files
            files_to_search = [config['group_file'] for config in DEPARTMENT_CONFIG.values()]
        
        # Search through each group file
        for group_file in files_to_search:
            json_path = Path(__file__).parent / 'group_reports' / group_file
            with open(json_path, 'r') as f:
                data = json.load(f)
            
            # Check in supervisors
            for full_name in data.get('supervisorInfo', {}).get('supervisors', []):
                if normalize_username(full_name) == username:
                    return full_name
            
            # Check in full time members
            for full_name in data.get('fullTimeMembersInfo', {}).get('fullTimeMembersInGroup', []):
                if normalize_username(full_name) == username:
                    return full_name
            
            # Check in all members
            for full_name in data.get('allMembersInfo', {}).get('allMembersInGroup', []):
                if normalize_username(full_name) == username:
                    return full_name
        
        # If no match found, return None
        return None
        
    except Exception as e:
        logging.error(f"Error getting full name for username {username}: {str(e)}")
        return None

def get_training_names_list(department_id):
    """Get list of names in 'First Last' format for training data lookup"""
    try:
        json_path = Path(__file__).parent / 'group_reports' / DEPARTMENT_CONFIG[department_id]['group_file']
        with open(json_path, 'r') as f:
            data = json.load(f)
        
        # Extract full names (not normalized)
        members = data.get('fullTimeMembersInfo', {}).get('fullTimeMembersInGroup', [])
        
        return members
    except Exception as e:
        logging.error(f"Error loading {department_id} training names: {str(e)}")
        return []