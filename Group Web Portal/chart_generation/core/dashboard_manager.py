"""
Dashboard Manager

Clean, focused dashboard configuration management without chart generation dependencies.
"""

import json
import logging
from pathlib import Path
from datetime import datetime


class DashboardManager:
    """
    Manages dashboard configuration files for employees and supervisors.
    
    Handles only dashboard JSON structure and widget configuration,
    without any chart generation logic or dependencies.
    """
    
    def __init__(self, department_id):
        self.department_id = department_id
        
    def update_user_dashboard(self, username, is_supervisor=False, is_employee=True):
        """
        Update dashboard configuration for a user.
        
        Args:
            username (str): Username
            is_supervisor (bool): Whether user is supervisor
            is_employee (bool): Whether user is current employee
        """
        try:
            dashboard_file = self._get_dashboard_file_path(username)
            
            # Load or create dashboard config
            if dashboard_file.exists():
                with open(dashboard_file, 'r') as f:
                    dashboard_config = json.load(f)
            else:
                dashboard_config = self._create_base_dashboard_config()
            
            # Update widget URLs
            self._update_widget_urls(dashboard_config, username, is_supervisor, is_employee)
            
            # Add missing widgets
            self._add_missing_widgets(dashboard_config, username, is_supervisor, is_employee)
            
            # Clean up inappropriate widgets
            self._cleanup_widgets(dashboard_config, is_supervisor, is_employee)
            
            # Sort widgets
            self._sort_widgets(dashboard_config)
            
            # Save updated config
            dashboard_file.parent.mkdir(parents=True, exist_ok=True)
            with open(dashboard_file, 'w') as f:
                json.dump(dashboard_config, f, indent=2)
                
            logging.info(f"Updated dashboard for {username}")
            
        except Exception as e:
            logging.error(f"Error updating dashboard for {username}: {e}")
    
    def _get_dashboard_file_path(self, username):
        """Get dashboard file path for user"""
        import os
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        return Path(project_root) / "server" / "content" / self.department_id / "users" / username / "dashboard.json"
    
    def _create_base_dashboard_config(self):
        """Create base dashboard configuration"""
        from data.department_config import DEPARTMENT_CONFIG
        dept_config = DEPARTMENT_CONFIG.get(self.department_id, {})
        
        return {
            "title": f"{dept_config.get('name', self.department_id)} Department Dashboard",
            "description": f"This dashboard contains metrics and information for the {dept_config.get('name', self.department_id)} department.",
            "tabs": {
                "metrics": {"title": "Metrics", "widgets": []},
                "quality": {"title": "Quality", "widgets": []},
                "reports": {"title": "Reports", "widgets": []},
                "training": {"title": "Training", "widgets": []}
            }
        }
    
    def _update_widget_urls(self, dashboard_config, username, is_supervisor, is_employee):
        """Update existing widget URLs"""
        from chart_generation.utils import get_chart_url
        
        for tab_name, tab_data in dashboard_config.get('tabs', {}).items():
            for widget in tab_data.get('widgets', []):
                if widget.get('type') == 'plotly-chart':
                    title = widget.get('title', '')
                    widget['_isNetworkPath'] = False
                    
                    # Update URLs based on chart type and user role
                    if 'Job Count Analysis' in title:
                        if is_supervisor and not is_employee:
                            widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/job_count_analysis_latest.html")
                        else:
                            widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/users/{username}/job_count_analysis_latest.html")
                        widget['height'] = 1000
                        
                    elif 'Efficiency Analysis' in title:
                        widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/users/{username}/{'efficiency_analysis_latest.html' if is_supervisor else 'efficiency_analysis_anonymized_latest.html'}")
                        widget['height'] = 800
                        
                    elif 'Serial Number Analysis' in title and 'Time' not in title and 'Moving' not in title:
                        if is_supervisor and not is_employee:
                            widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/serial_number_analysis_latest.html")
                        else:
                            widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/users/{username}/serial_number_analysis_latest.html")
                        widget['height'] = 800
                        
                    elif 'Serial Number Time Analysis' in title:
                        if is_supervisor and not is_employee:
                            widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/serial_number_time_latest.html")
                        else:
                            widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/users/{username}/serial_number_time_latest.html")
                        widget['height'] = 800
                        
                    elif 'Serial Number Moving Average' in title:
                        if is_supervisor and not is_employee:
                            widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/serial_number_moving_avg_latest.html")
                        else:
                            widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/users/{username}/serial_number_moving_avg_latest.html")
                        widget['height'] = 800
                        
                    elif 'Indirect Hours Analysis' in title:
                        if is_supervisor and not is_employee:
                            widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/indirect_hours_latest.html")
                        else:
                            widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/users/{username}/indirect_hours_latest.html")
                        widget['height'] = 600
                        
                    # Quality widgets
                    elif 'OOB Records' in title and 'All Employees' not in title:
                        widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/users/{username}/oob_analysis_latest.html")
                        widget['height'] = 400
                        
                    elif 'PRD Records' in title and 'All Employees' not in title:
                        widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/users/{username}/prd_analysis_latest.html")
                        widget['height'] = 400
                        
                    elif 'Card Access Analysis' in title and 'All Employees' not in title:
                        widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/users/{username}/emp_card_data_latest.html")
                        widget['height'] = 400
                        
                    # Supervisor-specific widgets
                    elif 'PRD Trend Analysis' in title:
                        widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/users/{username}/prd_trend_analysis_latest.html")
                        widget['height'] = 1000
                        
                    elif 'OOB Trend Analysis' in title:
                        widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/users/{username}/oob_trend_analysis_latest.html")
                        widget['height'] = 1000
                        
                    elif 'All Employees OOB Records' in title:
                        widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/users/{username}/dep_oob_latest.html")
                        widget['height'] = 600
                        
                    elif 'All Employees PRD Records' in title:
                        widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/users/{username}/dep_prd_latest.html")
                        widget['height'] = 600
                        
                    elif 'All Employees Card Access' in title:
                        widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/users/{username}/card_data_latest.html")
                        widget['height'] = 600
                        
                    # Training widgets
                    elif 'Individual Training Progress' in title:
                        category = title.replace('Individual Training Progress - ', '')
                        safe_category = category.replace(' ', '_').replace('&', 'and')
                        widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/users/{username}/INDIVIDUAL_{safe_category}_latest.html")
                        widget['height'] = 700 if "Tool Skills" in category else 500
                        
                    elif 'Department Skills Matrix' in title:
                        category = title.replace('Department Skills Matrix - ', '')
                        safe_category = category.replace(' ', '_').replace('&', 'and')
                        widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/users/{username}/DEPARTMENT_{safe_category}_latest.html")
                        widget['height'] = 1150 if "Tool Skills" in category else 750
    
    def _add_missing_widgets(self, dashboard_config, username, is_supervisor, is_employee):
        """Add missing widgets based on user role"""
        existing_titles = self._get_existing_widget_titles(dashboard_config)
        
        # Base widgets for all users who are employees
        if is_employee:
            self._add_employee_widgets(dashboard_config, existing_titles, username)
        
        # Department widgets for non-employee supervisors
        if is_supervisor and not is_employee:
            self._add_department_widgets(dashboard_config, existing_titles)
        
        # Supervisor-specific widgets
        if is_supervisor:
            self._add_supervisor_widgets(dashboard_config, existing_titles)
    
    def _get_existing_widget_titles(self, dashboard_config):
        """Get list of existing widget titles"""
        titles = []
        for tab_data in dashboard_config.get('tabs', {}).values():
            titles.extend([widget.get('title', '') for widget in tab_data.get('widgets', [])])
        return titles
    
    def _add_employee_widgets(self, dashboard_config, existing_titles, username):
        """Add widgets for employees"""
        employee_widgets = [
            {"title": "Job Count Analysis", "tab": "metrics", "height": 1000},
            {"title": "Serial Number Analysis", "tab": "metrics", "height": 800},
            {"title": "Serial Number Time Analysis", "tab": "metrics", "height": 800},
            {"title": "Serial Number Moving Average", "tab": "metrics", "height": 800},
            {"title": "Efficiency Analysis", "tab": "reports", "height": 800},
            {"title": "Indirect Hours Analysis", "tab": "reports", "height": 600},
            {"title": "OOB Records", "tab": "quality", "height": 400},
            {"title": "PRD Records", "tab": "quality", "height": 400},
            {"title": "Card Access Analysis", "tab": "reports", "height": 400},
        ]
        
        for widget_def in employee_widgets:
            if widget_def["title"] not in existing_titles:
                self._add_widget_to_tab(dashboard_config, widget_def, username)
    
    def _add_department_widgets(self, dashboard_config, existing_titles):
        """Add department-level widgets for non-employee supervisors"""
        dept_widgets = [
            {"title": "Job Count Analysis", "tab": "metrics", "height": 1000},
            {"title": "Serial Number Analysis", "tab": "metrics", "height": 800},
            {"title": "Serial Number Time Analysis", "tab": "metrics", "height": 800},
            {"title": "Serial Number Moving Average", "tab": "metrics", "height": 800},
            {"title": "Indirect Hours Analysis", "tab": "reports", "height": 600},
        ]
        
        for widget_def in dept_widgets:
            if widget_def["title"] not in existing_titles:
                self._add_widget_to_tab(dashboard_config, widget_def, None)  # None for department-level
    
    def _add_supervisor_widgets(self, dashboard_config, existing_titles):
        """Add supervisor-specific widgets"""
        supervisor_widgets = [
            {"title": "PRD Trend Analysis", "tab": "quality", "height": 1000},
            {"title": "OOB Trend Analysis", "tab": "quality", "height": 1000},
            {"title": "All Employees OOB Records", "tab": "quality", "height": 600},
            {"title": "All Employees PRD Records", "tab": "quality", "height": 600},
            {"title": "All Employees Card Access", "tab": "reports", "height": 600},
        ]
        
        for widget_def in supervisor_widgets:
            if widget_def["title"] not in existing_titles:
                self._add_widget_to_tab(dashboard_config, widget_def, "supervisor")
    
    def _add_widget_to_tab(self, dashboard_config, widget_def, username_or_type):
        """Add a widget to the appropriate tab"""
        from chart_generation.utils import get_chart_url
        
        tab_name = widget_def['tab']
        
        if 'tabs' not in dashboard_config:
            dashboard_config['tabs'] = {}
        if tab_name not in dashboard_config['tabs']:
            dashboard_config['tabs'][tab_name] = {"title": tab_name.capitalize(), "widgets": []}
        
        # Determine chart URL based on widget and user type
        chart_url = self._get_widget_chart_url(widget_def, username_or_type)
        
        widget = {
            "type": "plotly-chart",
            "id": f"widget-{int(datetime.now().timestamp() * 1000)}",
            "title": widget_def['title'],
            "chartUrl": chart_url,
            "height": widget_def['height'],
            "code": "",
            "_isNetworkPath": False
        }
        
        dashboard_config['tabs'][tab_name]['widgets'].append(widget)
    
    def _get_widget_chart_url(self, widget_def, username_or_type):
        """Get chart URL for widget based on user type"""
        from chart_generation.utils import get_chart_url
        
        title = widget_def['title']
        
        if username_or_type is None:  # Department-level
            url_mapping = {
                "Job Count Analysis": f"/static/charts/{self.department_id.lower()}/job_count_analysis_latest.html",
                "Serial Number Analysis": f"/static/charts/{self.department_id.lower()}/serial_number_analysis_latest.html",
                "Serial Number Time Analysis": f"/static/charts/{self.department_id.lower()}/serial_number_time_latest.html",
                "Serial Number Moving Average": f"/static/charts/{self.department_id.lower()}/serial_number_moving_avg_latest.html",
                "Indirect Hours Analysis": f"/static/charts/{self.department_id.lower()}/indirect_hours_latest.html",
            }
        elif username_or_type == "supervisor":  # Supervisor-specific
            url_mapping = {
                "PRD Trend Analysis": f"/static/charts/{self.department_id.lower()}/users/USERNAME/prd_trend_analysis_latest.html",
                "OOB Trend Analysis": f"/static/charts/{self.department_id.lower()}/users/USERNAME/oob_trend_analysis_latest.html",
                "All Employees OOB Records": f"/static/charts/{self.department_id.lower()}/users/USERNAME/dep_oob_latest.html",
                "All Employees PRD Records": f"/static/charts/{self.department_id.lower()}/users/USERNAME/dep_prd_latest.html",
                "All Employees Card Access": f"/static/charts/{self.department_id.lower()}/users/USERNAME/card_data_latest.html",
            }
        else:  # Employee-specific
            username = username_or_type
            url_mapping = {
                "Job Count Analysis": f"/static/charts/{self.department_id.lower()}/users/{username}/job_count_analysis_latest.html",
                "Serial Number Analysis": f"/static/charts/{self.department_id.lower()}/users/{username}/serial_number_analysis_latest.html",
                "Serial Number Time Analysis": f"/static/charts/{self.department_id.lower()}/users/{username}/serial_number_time_latest.html",
                "Serial Number Moving Average": f"/static/charts/{self.department_id.lower()}/users/{username}/serial_number_moving_avg_latest.html",
                "Efficiency Analysis": f"/static/charts/{self.department_id.lower()}/users/{username}/efficiency_analysis_latest.html",
                "Indirect Hours Analysis": f"/static/charts/{self.department_id.lower()}/users/{username}/indirect_hours_latest.html",
                "OOB Records": f"/static/charts/{self.department_id.lower()}/users/{username}/oob_analysis_latest.html",
                "PRD Records": f"/static/charts/{self.department_id.lower()}/users/{username}/prd_analysis_latest.html",
                "Card Access Analysis": f"/static/charts/{self.department_id.lower()}/users/{username}/emp_card_data_latest.html",
            }
        
        url = url_mapping.get(title, f"/static/charts/{self.department_id.lower()}/placeholder.html")
        return get_chart_url(url)
    
    def _cleanup_widgets(self, dashboard_config, is_supervisor, is_employee):
        """Remove inappropriate widgets based on user role"""
        # Define which widgets each role should have
        employee_allowed = {
            "Job Count Analysis", "Serial Number Analysis", "Serial Number Time Analysis",
            "Serial Number Moving Average", "Efficiency Analysis", "Indirect Hours Analysis",
            "OOB Records", "PRD Records", "Card Access Analysis"
        }
        
        supervisor_only = {
            "PRD Trend Analysis", "OOB Trend Analysis", "All Employees OOB Records",
            "All Employees PRD Records", "All Employees Card Access"
        }
        
        # Determine allowed widgets for this user
        if is_supervisor:
            allowed = employee_allowed.union(supervisor_only) if is_employee else supervisor_only
        else:
            allowed = employee_allowed
        
        # Remove widgets not allowed for this role
        for tab_name, tab_data in dashboard_config.get('tabs', {}).items():
            if 'widgets' in tab_data:
                tab_data['widgets'] = [
                    widget for widget in tab_data['widgets']
                    if widget.get('title') in allowed or 'Training' in widget.get('title', '')
                ]
    
    def _sort_widgets(self, dashboard_config):
        """Sort widgets within each tab"""
        tab_widget_order = {
            "metrics": [
                "Job Count Analysis", "Serial Number Analysis",
                "Serial Number Time Analysis", "Serial Number Moving Average"
            ],
            "reports": [
                "Efficiency Analysis", "Indirect Hours Analysis", "Card Access Analysis",
                "All Employees Card Access"
            ],
            "quality": [
                "OOB Records", "PRD Records", "OOB Trend Analysis", "PRD Trend Analysis",
                "All Employees OOB Records", "All Employees PRD Records"
            ],
            "training": []  # Training widgets sorted dynamically
        }
        
        for tab_name, tab_data in dashboard_config.get('tabs', {}).items():
            if 'widgets' in tab_data and tab_name in tab_widget_order:
                sorted_widgets = []
                unsorted_widgets = []
                
                for widget in tab_data['widgets']:
                    widget_title = widget.get('title')
                    if widget_title in tab_widget_order[tab_name]:
                        sorted_widgets.append((tab_widget_order[tab_name].index(widget_title), widget))
                    else:
                        unsorted_widgets.append(widget)
                
                sorted_widgets.sort(key=lambda x: x[0])
                tab_data['widgets'] = [widget for _, widget in sorted_widgets] + unsorted_widgets 