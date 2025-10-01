import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
import logging
import requests
import json
from datetime import datetime, timedelta
import sys
import os

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from data.department_config import get_training_names_list
from urllib.parse import urlencode

def map_training_names(group_names):
    """
    Map group file names to training spreadsheet names to handle discrepancies.
    
    Args:
        group_names (list): List of names from group file
        
    Returns:
        list: List of names that match what's in the training spreadsheet
    """
    name_mapping = {
        'Nicholas Guy': 'Nick Guy'
        # Add more mappings as needed
    }
    
    mapped_names = []
    for name in group_names:
        # Use mapped name if exists, otherwise use original name
        mapped_name = name_mapping.get(name, name)
        mapped_names.append(mapped_name)
    
    return mapped_names

def fetch_training_data_from_apps_script(apps_script_url, department_id):
    """
    Fetch training data from Google Apps Script.
    
    Args:
        apps_script_url (str): URL of the Google Apps Script
        department_id (str): Department ID (e.g., 'MET', 'CMP')
        
    Returns:
        dict: Training data for the department
    """
    
    if not apps_script_url:
        logging.error("Apps Script URL not provided")
        return {
            'status': 'error',
            'message': 'Apps Script URL not configured',
            'data': {'skills': [], 'employees': {}}
        }
    
    try:
        department_skills = 'Metrology Technician' if department_id == 'MET' else None
        if department_skills == None:

            return
        # Get employee names for the department
        employee_names = get_training_names_list(department_id)
        
        # Map names to handle discrepancies between group file and training spreadsheet
        mapped_employee_names = map_training_names(employee_names)
        
        if not mapped_employee_names:
            logging.warning(f"No employees found for department {department_id}")
            return {
                'status': 'error',
                'message': 'No employees found for department',
                'data': {'skills': [], 'employees': {}}
            }
        
        # Prepare parameters for Apps Script
        params = {
            'employees': ','.join(mapped_employee_names),
            'skillSet': department_skills
        }
        
        # Make request to Apps Script
        url = f"{apps_script_url}?{urlencode(params)}"
        
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        
        result = response.json()
        
        # Write result to text file for examination
        with open('training_data_result.txt', 'w', encoding='utf-8') as f:
            f.write(f"=== TRAINING DATA RESULT ===\n\n")
            f.write(f"Result type: {type(result)}\n")
            f.write(f"Result keys: {list(result.keys()) if isinstance(result, dict) else 'Not a dict'}\n\n")
            f.write(f"Full result content:\n")
            import json
            f.write(json.dumps(result, indent=2, ensure_ascii=False))
        
        if result.get('status') == 'success':
            return result
        else:
            logging.error(f"Apps Script returned error: {result.get('message', 'Unknown error')}")
            return result
            
    except requests.RequestException as e:
        logging.error(f"HTTP request error: {str(e)}")
        return {
            'status': 'error',
            'message': f'Request failed: {str(e)}',
            'data': {'skills': [], 'employees': {}}
        }
    except json.JSONDecodeError as e:
        logging.error(f"JSON decode error: {str(e)}")
        return {
            'status': 'error',
            'message': f'Invalid JSON response: {str(e)}',
            'data': {'skills': [], 'employees': {}}
        }
    except Exception as e:
        logging.error(f"Unexpected error fetching training data: {str(e)}")
        return {
            'status': 'error',
            'message': f'Unexpected error: {str(e)}',
            'data': {'skills': [], 'employees': {}}
                 }

def plot_training_summary_by_skill_level(training_data, department_id=None, employee_name=None):
    """
    Generate a summary bar chart of completion by skill level.
    If employee_name is provided, generate for that employee only; else for department.
    Returns HTML string.
    """
    employees_data = training_data.get('employees', {})
    skill_details = training_data.get('skillDetails', [])
    if employee_name:
        # Individual
        relevant_employees = [employee_name]
    else:
        # Department
        from data.department_config import get_training_names_list
        group_users = get_training_names_list(department_id)
        from visualizations.training_plots import map_training_names
        relevant_employees = map_training_names(group_users)
    # Build skill level map
    skill_level_map = {str(detail['code']): detail.get('skillLevel', None) for detail in skill_details}
    skill_levels = sorted(set(l for l in skill_level_map.values() if l is not None), key=lambda x: (str(x)))
    
    # For each skill level, count total skills and completed skills
    level_stats = {}
    for level in skill_levels:
        skills_at_level = [code for code, lvl in skill_level_map.items() if lvl == level]
        
        total = len(skills_at_level)
        completed = 0
        for code in skills_at_level:
            # A skill is "complete" if all relevant employees have status > 1 (Trained or better)
            statuses = [employees_data.get(emp, {}).get(str(code), {}).get('status', '') for emp in relevant_employees]
            
            if all(
                status not in ('', None, 'Not Trained', 1)
                for status in statuses
            ):
                completed += 1
        percent = (completed / total * 100) if total else 0
        level_stats[level] = {'total': total, 'completed': completed, 'percent': percent}
    # Overall completion: all skill-employee pairs
    total_pairs = 0
    completed_pairs = 0
    for emp in relevant_employees:
        for code in skill_level_map:
            total_pairs += 1
            status = employees_data.get(emp, {}).get(str(code), {}).get('status', '')
           
            if status not in ('', None, 'Not Trained', 1):
                completed_pairs += 1
    overall_percent = (completed_pairs / total_pairs * 100) if total_pairs else 0
    
    # Create summary chart
    summary_fig = go.Figure()
    summary_fig.add_trace(go.Bar(
        x=[str(l) for l in level_stats.keys()],
        y=[level_stats[l]['percent'] for l in level_stats],
        text=[f"{level_stats[l]['completed']}/{level_stats[l]['total']}" for l in level_stats],
        textposition='auto',
        name='Completion %'
    ))
    summary_fig.update_layout(
        title="Skill Completion by Skill Level",
        xaxis_title="Skill Level",
        yaxis_title="Percent Complete",
        yaxis=dict(range=[0, 100]),
        margin=dict(t=80)
    )
    summary_fig.add_annotation(
        text=f"Overall Completion: {overall_percent:.1f}%",
        xref="paper", yref="paper", x=0.5, y=1.15, showarrow=False, font=dict(size=16)
    )
    summary_html = summary_fig.to_html(full_html=False, include_plotlyjs='cdn')
    return summary_html

def plot_skill_completion_by_category(training_data, department_id):
    """
    Create separate skills matrix tables for each skill category.
    Each category gets its own professionally styled HTML table like the main skills matrix.
    
    Args:
        training_data (dict): Training data from Apps Script  
        department_id (str): Department ID
        
    Returns:
        dict: Dictionary containing HTML content for each category matrix
    """
    try:
        if not training_data:
            logging.error("No training data provided")
            return None
            
        employees_data = training_data.get('employees', {})
        skill_details = training_data.get('skillDetails', [])
        
        # Get department members in the correct format (First Last)
        group_users = get_training_names_list(department_id)
        
        # Map names to handle discrepancies between group file and training spreadsheet
        mapped_group_users = map_training_names(group_users)
        
        # Generate and save summary chart
        summary_html = plot_training_summary_by_skill_level(training_data, department_id=department_id)
        # Save summary chart as department-level file
        charts_dir = os.path.join(os.path.dirname(__file__), '..', 'server', 'static', 'charts', department_id.lower())
        os.makedirs(charts_dir, exist_ok=True)
        summary_path = os.path.join(charts_dir, 'DEPARTMENT_TRAINING_SUMMARY_latest.html')
        with open(summary_path, 'w', encoding='utf-8') as f:
            f.write(summary_html)

        # Group skills by category
        categories = {}
        for detail in skill_details:
            category = detail.get('category', 'General')
            if category not in categories:
                categories[category] = []
            categories[category].append(detail)
        
        # Convert training statuses to numeric scores (1-4 scale)
        def status_to_score(status):
            status_mapping = {
                'Proficient': 4,        # Best - Dark Green
                'Self Sufficient': 3,   # Good - Light Green  
                'Trained': 2,          # Basic - Orange
                '': 1,                 # Not Trained - Red
                None: 1,               # Not Trained - Red
                'Not Trained': 1       # Not Trained - Red
            }
            return status_mapping.get(status, 1)

        # Green to red color gradient
        def get_color_for_score(score):
            colors = {
                1: '#D32F2F',   # Red - Not Trained
                2: '#FF9800',   # Orange - Trained
                3: '#66BB6A',   # Light Green - Self Sufficient
                4: '#2E7D32'    # Dark Green - Proficient
            }
            return colors.get(score, '#F0F0F0')

        # Create a matrix for each category
        category_matrices = {}
        
        # Insert summary at the top
        category_matrices['SUMMARY'] = summary_html

        for category_name, category_skills in categories.items():
            skills_list = [detail['code'] for detail in category_skills]
            skill_descriptions = {str(detail['code']): detail['description'] for detail in category_skills}
            
            # Build matrix data for this category
            matrix_data = {}
            skill_totals = {skill: 0 for skill in skills_list}
            
            for employee in mapped_group_users:
                matrix_data[employee] = {}
                emp_data = employees_data.get(employee, {})
                
                for skill in skills_list:
                    skill_data = emp_data.get(str(skill), {})
                    status = skill_data.get('status', '')
                    score = status_to_score(status)
                    matrix_data[employee][skill] = score
                    skill_totals[skill] += score

            # Calculate statistics
            num_employees = len(mapped_group_users)
            skill_averages = {skill: round(total / num_employees) if num_employees > 0 else 0 for skill, total in skill_totals.items()}

            # Break skills into smaller groups with smart logic
            skills_per_table = 10
            total_skills = len(skills_list)

            # Smart grouping logic
            if total_skills <= 6:
                # If 6 or fewer skills, keep them all in one table
                skill_groups = [skills_list]
            else:
                # Split into groups, but avoid orphan tables with just 1 skill
                skill_groups = []
                i = 0
                while i < total_skills:
                    group = skills_list[i:i + skills_per_table]
                    remaining_after_this_group = total_skills - (i + len(group))
                    
                    if remaining_after_this_group == 1:
                        # If only 1 skill would be left, add it to current group (making a group of 6)
                        group.append(skills_list[i + len(group)])
                        skill_groups.append(group)
                        break
                    else:
                        skill_groups.append(group)
                        i += skills_per_table

            # Generate HTML for this category
            html = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <title>{department_id} Skills Matrix - {category_name}</title>
                <style>
                    @import url('https://fonts.googleapis.com/css2?family=Barlow:wght@400;600;700&family=Proxima+Nova:wght@400;700&display=swap');
                    
                    body {{
                        font-family: 'Helvetica', 'Arial', sans-serif;
                        margin: 0;
                        padding: 20px;
                        background-color: white;
                        color: #3D4543; /* PMS 446 */
                    }}
                    .container {{
                        max-width: 2000px;
                        max-height: {'1200' if category_name == 'Tool Skills' else '800'}px;
                        margin: 0 auto;
                        background-color: white;
                        border-radius: 8px;
                        overflow-y: auto;
                        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
                        border: 2px solid #54565A; /* PMS COOL GRAY 11 */
                    }}
                    .header {{
                        background: linear-gradient(135deg, #006298 0%, #00ADEF 100%); /* Aerotech Blues */
                        color: white;
                        padding: 20px;
                        text-align: left;
                    }}
                    .header h1 {{
                        margin: 0;
                        font-family: 'Barlow', 'D-Din', sans-serif;
                        font-size: 32px;
                        font-weight: 700;
                        text-transform: uppercase;
                        letter-spacing: 2px;
                    }}
                    .header h2 {{
                        margin: 10px 0 0 0;
                        font-family: 'Barlow', 'D-Din', sans-serif;
                        font-size: 24px;
                        font-weight: 400;
                        opacity: 0.95;
                    }}
                    .table-section {{
                        margin: 20px;
                        margin-top: 30px;
                    }}
                    .table-title {{
                        font-family: 'Gotham', 'Helvetica', sans-serif;
                        font-size: 18px;
                        font-weight: bold;
                        color: #006298; /* PMS 7691 */
                        margin-bottom: 10px;
                        padding: 12px;
                        background-color: #F5F5F5;
                        border-left: 4px solid #00ADEF; /* PMS PROCESS BLUE */
                        border-radius: 5px;
                    }}
                    .skills-matrix {{
                        width: 100%;
                        border-collapse: collapse;
                        background-color: white;
                        margin-bottom: 30px;
                        border: 1px solid #A7A8A9; /* PMS COOL GRAY 6 */
                    }}
                    .skills-matrix th {{
                        background: linear-gradient(135deg, #006298 0%, #00ADEF 100%); /* Aerotech Blues */
                        color: white;
                        padding: 12px 8px;
                        text-align: center;
                        font-family: 'Gotham', 'Helvetica', sans-serif;
                        font-weight: bold;
                        font-size: 12px;
                        border: 1px solid #54565A; /* PMS COOL GRAY 11 */
                        word-wrap: break-word;
                    }}
                    .skills-matrix .employee-header {{
                        background: linear-gradient(135deg, #006298 0%, #00ADEF 100%); /* Aerotech Blues */
                        color: white;
                        text-align: center;
                        font-family: 'Gotham', 'Helvetica', sans-serif;
                        font-weight: bold;
                        font-size: 14px;
                        padding: 12px;
                        border: 1px solid #54565A; /* PMS COOL GRAY 11 */
                        width: 180px;
                    }}
                    .skills-matrix td {{
                        padding: 10px 8px;
                        text-align: center;
                        font-family: 'Proxima Nova', 'Helvetica', sans-serif;
                        font-weight: bold;
                        font-size: 14px;
                        border: 1px solid #A7A8A9; /* PMS COOL GRAY 6 */
                    }}
                    .skills-matrix .employee-name {{
                        background-color: #E8F4FD; /* Light version of Process Blue */
                        color: #006298; /* PMS 7691 */
                        text-align: left;
                        font-family: 'Helvetica', sans-serif;
                        font-weight: bold;
                        padding: 10px 12px;
                        border: 1px solid #A7A8A9; /* PMS COOL GRAY 6 */
                        width: 180px;
                    }}
                    .skills-matrix .totals-row {{
                        background-color: #54565A; /* PMS COOL GRAY 11 */
                        color: white;
                        font-family: 'Proxima Nova', 'Helvetica', sans-serif;
                        font-weight: bold;
                    }}
                    .skills-matrix .averages-row {{
                        background-color: #3D4543; /* PMS 446 */
                        color: white;
                        font-family: 'Proxima Nova', 'Helvetica', sans-serif;
                        font-weight: bold;
                    }}
                    .legend {{
                        padding: 20px;
                        background-color: #F8F9FA;
                        border-top: 2px solid #00ADEF; /* PMS PROCESS BLUE */
                    }}
                    .legend-title {{
                        font-family: 'Gotham', 'Helvetica', sans-serif;
                        font-size: 16px;
                        font-weight: bold;
                        margin-bottom: 15px;
                        color: #006298; /* PMS 7691 */
                    }}
                    .legend-items {{
                        display: flex;
                        flex-wrap: wrap;
                        gap: 20px;
                        justify-content: center;
                    }}
                    .legend-item {{
                        display: flex;
                        align-items: center;
                        gap: 8px;
                    }}
                    .legend-color {{
                        width: 20px;
                        height: 20px;
                        border-radius: 3px;
                        border: 1px solid #A7A8A9; /* PMS COOL GRAY 6 */
                    }}
                    .legend-text {{
                        font-family: 'Helvetica', sans-serif;
                        font-size: 14px;
                        font-weight: 500;
                        color: #3D4543; /* PMS 446 */
                    }}
                    .legend-number {{
                        font-family: 'Proxima Nova', 'Helvetica', sans-serif;
                        font-weight: bold;
                        font-size: 14px;
                        color: #006298; /* PMS 7691 */
                    }}
                </style>
            </head>
            <body>
                <div class="container">
                    <div class="header">
                        <h1>SKILLS MATRIX</h1>
                        <h2>{category_name} - {department_id} Department</h2>
                    </div>
            """

            # Generate multiple smaller tables
            for group_idx, skill_group in enumerate(skill_groups):
                table_title = f"Skills {group_idx * skills_per_table + 1}-{group_idx * skills_per_table + len(skill_group)}"
                
                html += f"""
                    <div class="table-section">
                        <div class="table-title">{table_title}</div>
                        <table class="skills-matrix">
                            <thead>
                                <tr>
                                    <th class="employee-header">Employees</th>
                """
                
                # Add skill headers for this group
                for skill in skill_group:
                    skill_desc = skill_descriptions.get(str(skill), f"Skill {skill}")
                    # Use full descriptions now that we have space
                    display_desc = skill_desc if len(skill_desc) <= 25 else skill_desc[:22] + "..."
                    html += f'<th title="{skill_desc}">{display_desc}</th>'

                html += """
                                </tr>
                            </thead>
                            <tbody>
                """

                # Add employee rows for this skill group
                for employee in mapped_group_users:
                    html += f'<tr><td class="employee-name">{employee}</td>'
                    
                    for skill in skill_group:
                        score = matrix_data[employee].get(skill, 1)
                        color = get_color_for_score(score)
                        html += f'<td style="background-color: {color}; color: white;">{score}</td>'
                    
                    html += '</tr>'

                # Add totals row for this group
                html += '<tr class="totals-row"><td>Total</td>'
                for skill in skill_group:
                    total = skill_totals[skill]
                    html += f'<td>{total}</td>'
                html += '</tr>'

                # Add averages row for this group
                html += '<tr class="averages-row"><td>Skills Average</td>'
                for skill in skill_group:
                    avg = skill_averages[skill]
                    html += f'<td>{avg}</td>'
                html += '</tr>'

                html += """
                            </tbody>
                        </table>
                    </div>
                """

            # Add legend at the bottom
            html += """
                    <div class="legend">
                        <div class="legend-title">Skill Level Legend</div>
                        <div class="legend-items">
                            <div class="legend-item">
                                <div class="legend-color" style="background-color: #D32F2F;"></div>
                                <div class="legend-number">1</div>
                                <span class="legend-text">Not Trained</span>
                            </div>
                            <div class="legend-item">
                                <div class="legend-color" style="background-color: #FF9800;"></div>
                                <div class="legend-number">2</div>
                                <span class="legend-text">Trained</span>
                            </div>
                            <div class="legend-item">
                                <div class="legend-color" style="background-color: #66BB6A;"></div>
                                <div class="legend-number">3</div>
                                <span class="legend-text">Self Sufficient</span>
                            </div>
                            <div class="legend-item">
                                <div class="legend-color" style="background-color: #2E7D32;"></div>
                                <div class="legend-number">4</div>
                                <span class="legend-text">Proficient</span>
                            </div>
                        </div>
                    </div>
                </div>
            </body>
            </html>
            """
            
            category_matrices[category_name] = html
            
        return category_matrices
        
    except Exception as e:
        logging.error(f"Error generating category skills matrices: {str(e)}")
        return None 

def plot_employee_skill_completion_by_category(training_data, employee_name, department_id):
    """
    Create separate skills matrix tables for each skill category for a single employee.
    Each category gets its own professionally styled HTML table showing just the selected employee's skills.
    
    Args:
        training_data (dict): Training data from Apps Script  
        employee_name (str): Name of the employee to create matrices for
        department_id (str): Department ID
        
    Returns:
        dict: Dictionary containing HTML content for each category matrix
    """
    try:
        if not training_data:
            logging.error("No training data provided")
            return None
            
        employees_data = training_data.get('employees', {})
        skill_details = training_data.get('skillDetails', [])
        
        # Check if the employee exists in the data
        if employee_name not in employees_data:
            logging.error(f"Employee '{employee_name}' not found in training data")
            return None
            
        employee_data = employees_data[employee_name]
        
        # Generate and save summary chart
        summary_html = plot_training_summary_by_skill_level(training_data, employee_name=employee_name)
        charts_dir = os.path.join(os.path.dirname(__file__), '..', 'server', 'static', 'charts', department_id.lower(), 'users', employee_name.replace(' ', '').lower())
        os.makedirs(charts_dir, exist_ok=True)
        summary_path = os.path.join(charts_dir, 'INDIVIDUAL_TRAINING_SUMMARY_latest.html')
        with open(summary_path, 'w', encoding='utf-8') as f:
            f.write(summary_html)

        # Group skills by category
        categories = {}
        for detail in skill_details:
            category = detail.get('category', 'General')
            if category not in categories:
                categories[category] = []
            categories[category].append(detail)
        
        # Convert training statuses to numeric scores (1-4 scale)
        def status_to_score(status):
            status_mapping = {
                'Proficient': 4,        # Best - Dark Green
                'Self Sufficient': 3,   # Good - Light Green  
                'Trained': 2,          # Basic - Orange
                '': 1,                 # Not Trained - Red
                None: 1,               # Not Trained - Red
                'Not Trained': 1       # Not Trained - Red
            }
            return status_mapping.get(status, 1)

        # Green to red color gradient
        def get_color_for_score(score):
            colors = {
                1: '#D32F2F',   # Red - Not Trained
                2: '#FF9800',   # Orange - Trained
                3: '#66BB6A',   # Light Green - Self Sufficient
                4: '#2E7D32'    # Dark Green - Proficient
            }
            return colors.get(score, '#F0F0F0')

        # Create a matrix for each category
        category_matrices = {}
        
        # Insert summary at the top
        category_matrices['SUMMARY'] = summary_html

        for category_name, category_skills in categories.items():
            skills_list = [detail['code'] for detail in category_skills]
            skill_descriptions = {str(detail['code']): detail['description'] for detail in category_skills}
            
            # Build matrix data for this category (single employee)
            employee_skills = {}
            for skill in skills_list:
                skill_data = employee_data.get(str(skill), {})
                status = skill_data.get('status', '')
                score = status_to_score(status)
                date = skill_data.get('date', '')
                employee_skills[skill] = {'score': score, 'status': status, 'date': date}

            # Break skills into smaller groups with smart logic
            skills_per_table = 10
            total_skills = len(skills_list)

            # Smart grouping logic
            if total_skills <= 6:
                # If 6 or fewer skills, keep them all in one table
                skill_groups = [skills_list]
            else:
                # Split into groups, but avoid orphan tables with just 1 skill
                skill_groups = []
                i = 0
                while i < total_skills:
                    group = skills_list[i:i + skills_per_table]
                    remaining_after_this_group = total_skills - (i + len(group))
                    
                    if remaining_after_this_group == 1:
                        # If only 1 skill would be left, add it to current group (making a group of 6)
                        group.append(skills_list[i + len(group)])
                        skill_groups.append(group)
                        break
                    else:
                        skill_groups.append(group)
                        i += skills_per_table

            # Generate HTML for this category
            html = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <title>{employee_name} Skills Matrix - {category_name}</title>
                <style>
                    @import url('https://fonts.googleapis.com/css2?family=Barlow:wght@400;600;700&family=Proxima+Nova:wght@400;700&display=swap');
                    
                    body {{
                        font-family: 'Helvetica', 'Arial', sans-serif;
                        margin: 0;
                        padding: 20px;
                        background-color: white;
                        color: #3D4543; /* PMS 446 */
                    }}
                    .container {{
                        max-width: 2000px;
                        max-height: {'900' if category_name == 'Tool Skills' else '600'}px;
                        margin: 0 auto;
                        background-color: white;
                        border-radius: 8px;
                        overflow-y: auto;
                        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
                        border: 2px solid #54565A; /* PMS COOL GRAY 11 */
                    }}
                    .header {{
                        background: linear-gradient(135deg, #006298 0%, #00ADEF 100%); /* Aerotech Blues */
                        color: white;
                        padding: 20px;
                        text-align: left;
                    }}
                    .header h1 {{
                        margin: 0;
                        font-family: 'Barlow', 'D-Din', sans-serif;
                        font-size: 32px;
                        font-weight: 700;
                        text-transform: uppercase;
                        letter-spacing: 2px;
                    }}
                    .header h2 {{
                        margin: 10px 0 0 0;
                        font-family: 'Barlow', 'D-Din', sans-serif;
                        font-size: 24px;
                        font-weight: 400;
                        opacity: 0.95;
                    }}
                    .header h3 {{
                        margin: 5px 0 0 0;
                        font-family: 'Helvetica', sans-serif;
                        font-size: 18px;
                        font-weight: 400;
                        opacity: 0.9;
                    }}
                    .table-section {{
                        margin: 20px;
                        margin-top: 30px;
                    }}
                    .table-title {{
                        font-family: 'Gotham', 'Helvetica', sans-serif;
                        font-size: 18px;
                        font-weight: bold;
                        color: #006298; /* PMS 7691 */
                        margin-bottom: 10px;
                        padding: 12px;
                        background-color: #F5F5F5;
                        border-left: 4px solid #00ADEF; /* PMS PROCESS BLUE */
                        border-radius: 5px;
                    }}
                    .skills-matrix {{
                        width: 100%;
                        border-collapse: collapse;
                        background-color: white;
                        margin-bottom: 30px;
                        border: 1px solid #A7A8A9; /* PMS COOL GRAY 6 */
                    }}
                    .skills-matrix th {{
                        background: linear-gradient(135deg, #006298 0%, #00ADEF 100%); /* Aerotech Blues */
                        color: white;
                        padding: 12px 8px;
                        text-align: center;
                        font-family: 'Gotham', 'Helvetica', sans-serif;
                        font-weight: bold;
                        font-size: 12px;
                        border: 1px solid #54565A; /* PMS COOL GRAY 11 */
                        word-wrap: break-word;
                    }}
                    .skills-matrix td {{
                        padding: 10px 8px;
                        text-align: center;
                        font-family: 'Proxima Nova', 'Helvetica', sans-serif;
                        font-weight: bold;
                        font-size: 14px;
                        border: 1px solid #A7A8A9; /* PMS COOL GRAY 6 */
                    }}
                    .skill-score {{
                        padding: 15px;
                        text-align: center;
                        font-family: 'Proxima Nova', 'Helvetica', sans-serif;
                        font-weight: bold;
                        font-size: 18px;
                        color: white;
                        border-radius: 4px;
                    }}
                    .legend {{
                        padding: 20px;
                        background-color: #F8F9FA;
                        border-top: 2px solid #00ADEF; /* PMS PROCESS BLUE */
                    }}
                    .legend-title {{
                        font-family: 'Gotham', 'Helvetica', sans-serif;
                        font-size: 16px;
                        font-weight: bold;
                        margin-bottom: 15px;
                        color: #006298; /* PMS 7691 */
                    }}
                    .legend-items {{
                        display: flex;
                        flex-wrap: wrap;
                        gap: 20px;
                        justify-content: center;
                    }}
                    .legend-item {{
                        display: flex;
                        align-items: center;
                        gap: 8px;
                    }}
                    .legend-color {{
                        width: 20px;
                        height: 20px;
                        border-radius: 3px;
                        border: 1px solid #A7A8A9; /* PMS COOL GRAY 6 */
                    }}
                    .legend-text {{
                        font-family: 'Helvetica', sans-serif;
                        font-size: 14px;
                        font-weight: 500;
                        color: #3D4543; /* PMS 446 */
                    }}
                    .legend-number {{
                        font-family: 'Proxima Nova', 'Helvetica', sans-serif;
                        font-weight: bold;
                        font-size: 14px;
                        color: #006298; /* PMS 7691 */
                    }}
                </style>
            </head>
            <body>
                <div class="container">
                    <div class="header">
                        <h1>INDIVIDUAL SKILLS MATRIX</h1>
                        <h2>{category_name}</h2>
                        <h3>{employee_name} - {department_id} Department</h3>
                    </div>
            """

            # Generate multiple smaller tables
            for group_idx, skill_group in enumerate(skill_groups):
                table_title = f"Skills {group_idx * skills_per_table + 1}-{group_idx * skills_per_table + len(skill_group)}"
                
                html += f"""
                    <div class="table-section">
                        <div class="table-title">{table_title}</div>
                        <table class="skills-matrix">
                            <thead>
                                <tr>
                """
                
                # Add skill headers for this group
                for skill in skill_group:
                    skill_desc = skill_descriptions.get(str(skill), f"Skill {skill}")
                    # Use full descriptions now that we have space
                    display_desc = skill_desc if len(skill_desc) <= 25 else skill_desc[:22] + "..."
                    html += f'<th title="{skill_desc}">{display_desc}</th>'

                html += """
                                </tr>
                            </thead>
                            <tbody>
                                <tr>
                """

                # Add skill scores for this group
                for skill in skill_group:
                    skill_info = employee_skills.get(skill, {'score': 1, 'status': '', 'date': ''})
                    score = skill_info['score']
                    status = skill_info['status'] or 'Not Trained'
                    date = skill_info['date'] or 'N/A'
                    color = get_color_for_score(score)
                    
                    html += f'<td class="skill-score" style="background-color: {color};" title="Status: {status}&#10;Date: {date}">{score}</td>'

                html += """
                                </tr>
                            </tbody>
                        </table>
                    </div>
                """

            # Add legend at the bottom
            html += """
                    <div class="legend">
                        <div class="legend-title">Skill Level Legend</div>
                        <div class="legend-items">
                            <div class="legend-item">
                                <div class="legend-color" style="background-color: #D32F2F;"></div>
                                <div class="legend-number">1</div>
                                <span class="legend-text">Not Trained</span>
                            </div>
                            <div class="legend-item">
                                <div class="legend-color" style="background-color: #FF9800;"></div>
                                <div class="legend-number">2</div>
                                <span class="legend-text">Trained</span>
                            </div>
                            <div class="legend-item">
                                <div class="legend-color" style="background-color: #66BB6A;"></div>
                                <div class="legend-number">3</div>
                                <span class="legend-text">Self Sufficient</span>
                            </div>
                            <div class="legend-item">
                                <div class="legend-color" style="background-color: #2E7D32;"></div>
                                <div class="legend-number">4</div>
                                <span class="legend-text">Proficient</span>
                            </div>
                        </div>
                    </div>
                </div>
            </body>
            </html>
            """
            
            category_matrices[category_name] = html
        
        return category_matrices
        
    except Exception as e:
        logging.error(f"Error generating individual employee category skills matrices: {str(e)}")
        return None 