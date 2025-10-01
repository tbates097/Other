"""
Department Chart Generator

Generates all department-level charts using coordinators.
"""

import logging
from pathlib import Path
from datetime import datetime
import json

from chart_generation.core import DataManager
from chart_generation.coordinators import (
    JobCountCoordinator,
    SerialNumberCoordinator,
    QualityCoordinator,
    TrainingCoordinator
)
from chart_generation.utils import cleanup_old_charts, get_chart_url


class DepartmentGenerator:
    """
    Generates all charts for a department.
    
    Uses coordinators to handle individual chart types and manages
    department-level dashboard configuration.
    """
    
    def __init__(self, department_id):
        self.department_id = department_id
        self.data_manager = DataManager(department_id)
        
        # Initialize coordinators for department charts
        self.coordinators = [
            JobCountCoordinator(),
            SerialNumberCoordinator(),
            QualityCoordinator(),
            TrainingCoordinator()
        ]
    
    def generate_department_charts(self):
        """
        Generate all department-level charts.
        
        Returns:
            bool: Success status
        """
        try:
            logging.info(f"Generating department charts for: {self.department_id}")
            
            # Set up department charts directory
            charts_dir = self._get_department_charts_dir()
            charts_dir.mkdir(parents=True, exist_ok=True)
            
            # Clean up old charts before generating new ones
            cleanup_old_charts(charts_dir)
            
            # Load all data once
            all_data = self.data_manager.load_all_data()
            
            # Get employee/supervisor lists for training coordinator
            current_employees = self.data_manager.get_current_employees()
            current_supervisors = self.data_manager.get_supervisors()
            
            # Generate timestamp for this session
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Generate each chart type
            success_count = 0
            for coordinator in self.coordinators:
                try:
                    success = self._generate_chart_with_coordinator(
                        coordinator=coordinator,
                        all_data=all_data,
                        output_dir=charts_dir,
                        timestamp=timestamp,
                        current_employees=current_employees,
                        current_supervisors=current_supervisors
                    )
                    if success:
                        success_count += 1
                        
                except Exception as e:
                    logging.error(f"Failed to generate {coordinator.__class__.__name__} for department: {e}")
            
            # Generate additional department-specific charts
            self._generate_indirect_hours_chart(all_data, charts_dir, timestamp)
            
            # Update department dashboard
            self._update_department_dashboard()
            
            logging.info(f"Generated {success_count}/{len(self.coordinators)} coordinator charts for department")
            return success_count > 0
            
        except Exception as e:
            logging.error(f"Error generating department charts: {e}")
            return False
    
    def generate_department_charts_with_data(self, all_data, current_employees, current_supervisors):
        """
        Generate all department-level charts using pre-loaded data.
        
        Args:
            all_data (dict): Pre-loaded data from DataManager  
            current_employees (list): List of current employee usernames
            current_supervisors (list): List of current supervisor usernames
            
        Returns:
            bool: Success status
        """
        try:
            logging.info(f"Generating department charts for: {self.department_id} (using shared data)")
            
            # Set up department charts directory
            charts_dir = self._get_department_charts_dir()
            charts_dir.mkdir(parents=True, exist_ok=True)
            
            # Clean up old charts before generating new ones
            cleanup_old_charts(charts_dir)
            
            # Use the provided data instead of loading it again
            # all_data = self.data_manager.load_all_data()  # <-- SKIP THIS!
            
            # Generate timestamp for this session
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Generate each chart type
            success_count = 0
            for coordinator in self.coordinators:
                try:
                    success = self._generate_chart_with_coordinator(
                        coordinator=coordinator,
                        all_data=all_data,
                        output_dir=charts_dir,
                        timestamp=timestamp,
                        current_employees=current_employees,
                        current_supervisors=current_supervisors
                    )
                    if success:
                        success_count += 1
                        
                except Exception as e:
                    logging.error(f"Failed to generate {coordinator.__class__.__name__} for department: {e}")
            
            # Generate additional department-specific charts
            self._generate_indirect_hours_chart(all_data, charts_dir, timestamp)
            
            # Update department dashboard
            self._update_department_dashboard()
            
            logging.info(f"Generated {success_count}/{len(self.coordinators)} coordinator charts for department")
            return success_count > 0
            
        except Exception as e:
            logging.error(f"Error generating department charts: {e}")
            return False
    
    def _generate_chart_with_coordinator(self, coordinator, all_data, output_dir, timestamp, current_employees, current_supervisors):
        """Generate a chart using a specific coordinator"""
        try:
            if isinstance(coordinator, QualityCoordinator):
                # Generate department quality metrics
                data = coordinator.prepare_data(all_data, self.department_id, chart_type='department_metrics')
                figure = coordinator.generate_chart(data, self.department_id, chart_type='department_metrics')
                if figure and 'quality_metrics' in figure:
                    coordinator.save_chart(
                        figure=figure['quality_metrics'],
                        output_dir=output_dir,
                        timestamp=timestamp,
                        chart_type='department_metrics'
                    )
                
            elif isinstance(coordinator, TrainingCoordinator):
                # Generate all training matrices (department + individual + supervisor copies)
                coordinator.generate_and_save_all_matrices(
                    all_data=all_data,
                    department_id=self.department_id,
                    output_dir=output_dir,
                    current_employees=current_employees,
                    current_supervisors=current_supervisors
                )
                
            else:
                # Standard coordinator flow for department-level charts
                data = coordinator.prepare_data(all_data, self.department_id)
                figure = coordinator.generate_chart(data, self.department_id)
                coordinator.save_chart(
                    figure=figure,
                    output_dir=output_dir,
                    timestamp=timestamp
                )
            
            return True
            
        except Exception as e:
            logging.error(f"Failed with {coordinator.__class__.__name__}: {e}")
            return False
    
    def _generate_indirect_hours_chart(self, all_data, output_dir, timestamp):
        """Generate department indirect hours chart"""
        try:
            indirect_data = all_data.get('indirect')
            if indirect_data is not None and not indirect_data.empty:
                from visualizations.indirect_hours_plots import plot_indirect_hours_analysis
                
                indirect_hours_fig = plot_indirect_hours_analysis(
                    data=indirect_data,
                    title="Department Indirect Hours Analysis",
                    is_employee=False
                )
                
                if indirect_hours_fig and 'indirect_hours' in indirect_hours_fig:
                    from chart_generation.utils import create_latest_symlink
                    
                    indirect_file = output_dir / f"indirect_hours_{timestamp}.html"
                    indirect_hours_fig['indirect_hours'].write_html(str(indirect_file))
                    create_latest_symlink(indirect_file, "indirect_hours_latest.html")
                    
                    logging.info("Generated department indirect hours chart")
                    
        except Exception as e:
            logging.error(f"Failed to generate indirect hours chart: {e}")
    
    def _get_department_charts_dir(self):
        """Get the charts directory for the department"""
        from data.department_config import get_charts_dir
        return Path(get_charts_dir(self.department_id))
    
    def _update_department_dashboard(self):
        """Update the department dashboard configuration"""
        try:
            from data.department_config import get_dashboard_path, DEPARTMENT_CONFIG
            
            dashboard_file = get_dashboard_path(self.department_id)
            dept_config = DEPARTMENT_CONFIG.get(self.department_id, {})
            
            if dashboard_file.exists():
                with open(dashboard_file, 'r') as f:
                    dashboard_config = json.load(f)
            else:
                # Create new dashboard configuration
                dashboard_config = {
                    "title": f"{dept_config.get('name', self.department_id)} Department Dashboard",
                    "description": f"This dashboard contains metrics and information for the {dept_config.get('name', self.department_id)} department.",
                    "tabs": {
                        "metrics": {"title": "Metrics", "widgets": []},
                        "quality": {"title": "Quality", "widgets": []},
                        "reports": {"title": "Reports", "widgets": []},
                        "training": {"title": "Training", "widgets": []}
                    }
                }
            
            # Update chart URLs in widgets for each tab
            self._update_widget_urls(dashboard_config)
            
            # Add missing widgets
            self._add_missing_widgets(dashboard_config)
            
            # Clean up unwanted widgets
            self._cleanup_dashboard_widgets(dashboard_config)
            
            # Sort widgets within tabs
            self._sort_dashboard_widgets(dashboard_config)
            
            # Save updated configuration
            dashboard_file.parent.mkdir(parents=True, exist_ok=True)
            with open(dashboard_file, 'w') as f:
                json.dump(dashboard_config, f, indent=2)
                
            logging.info(f"Updated department dashboard configuration")
            
        except Exception as e:
            logging.error(f"Error updating department dashboard: {e}")
    
    def _update_widget_urls(self, dashboard_config):
        """Update existing widget URLs"""
        for tab_name, tab_data in dashboard_config.get('tabs', {}).items():
            for widget in tab_data.get('widgets', []):
                if widget.get('type') == 'plotly-chart':
                    title = widget.get('title', '')
                    
                    if 'Job Count Analysis' in title:
                        widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/job_count_analysis_latest.html")
                        widget['height'] = 1000
                    elif 'Serial Number Analysis' in title:
                        widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/serial_number_analysis_latest.html")
                        widget['height'] = 800
                    elif 'Serial Number Time Analysis' in title:
                        widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/serial_number_time_latest.html")
                        widget['height'] = 800
                    elif 'Serial Number Moving Average' in title:
                        widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/serial_number_moving_avg_latest.html")
                        widget['height'] = 800
                    elif 'Indirect Hours Analysis' in title:
                        widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/indirect_hours_latest.html")
                        widget['height'] = 600
                    elif 'Quality Metrics' in title:
                        widget['chartUrl'] = get_chart_url(f"/static/charts/{self.department_id.lower()}/quality_metrics_latest.html")
                        widget['height'] = 400
                    
                    widget['_isNetworkPath'] = False
    
    def _add_missing_widgets(self, dashboard_config):
        """Add missing widgets to dashboard"""
        # Get existing widget titles
        existing_titles = []
        for tab_data in dashboard_config.get('tabs', {}).values():
            existing_titles.extend([widget.get('title', '') for widget in tab_data.get('widgets', [])])
        
        # Define widgets to add
        widgets_to_add = [
            {
                'title': 'Job Count Analysis',
                'tab': 'metrics',
                'url': f"/static/charts/{self.department_id.lower()}/job_count_analysis_latest.html",
                'height': 1000
            },
            {
                'title': 'Serial Number Analysis',
                'tab': 'metrics',
                'url': f"/static/charts/{self.department_id.lower()}/serial_number_analysis_latest.html",
                'height': 800
            },
            {
                'title': 'Serial Number Time Analysis',
                'tab': 'metrics',
                'url': f"/static/charts/{self.department_id.lower()}/serial_number_time_latest.html",
                'height': 800
            },
            {
                'title': 'Serial Number Moving Average',
                'tab': 'metrics',
                'url': f"/static/charts/{self.department_id.lower()}/serial_number_moving_avg_latest.html",
                'height': 800
            },
            {
                'title': 'Indirect Hours Analysis',
                'tab': 'reports',
                'url': f"/static/charts/{self.department_id.lower()}/indirect_hours_latest.html",
                'height': 600
            },
            {
                'title': 'Quality Metrics',
                'tab': 'quality',
                'url': f"/static/charts/{self.department_id.lower()}/quality_metrics_latest.html",
                'height': 400
            }
        ]
        
        # Add missing widgets
        for widget_def in widgets_to_add:
            if widget_def['title'] not in existing_titles:
                self._add_widget_to_tab(dashboard_config, widget_def)
    
    def _add_widget_to_tab(self, dashboard_config, widget_def):
        """Add a widget to the appropriate tab"""
        tab_name = widget_def['tab']
        
        if 'tabs' not in dashboard_config:
            dashboard_config['tabs'] = {}
        if tab_name not in dashboard_config['tabs']:
            dashboard_config['tabs'][tab_name] = {"title": tab_name.capitalize(), "widgets": []}
        
        widget = {
            "type": "plotly-chart",
            "id": f"widget-{int(datetime.now().timestamp() * 1000)}",
            "title": widget_def['title'],
            "chartUrl": get_chart_url(widget_def['url']),
            "height": widget_def['height'],
            "code": "",
            "_isNetworkPath": False
        }
        
        dashboard_config['tabs'][tab_name]['widgets'].append(widget)
    
    def _cleanup_dashboard_widgets(self, dashboard_config):
        """Remove widgets that shouldn't be in department dashboard"""
        # Department dashboards should only have these widgets
        allowed_titles = [
            'Job Count Analysis',
            'Serial Number Analysis', 
            'Serial Number Time Analysis',
            'Serial Number Moving Average',
            'Indirect Hours Analysis',
            'Quality Metrics'
        ]
        
        for tab_name, tab_data in dashboard_config.get('tabs', {}).items():
            if 'widgets' in tab_data:
                tab_data['widgets'] = [
                    widget for widget in tab_data['widgets']
                    if widget.get('title') in allowed_titles
                ]
    
    def _sort_dashboard_widgets(self, dashboard_config):
        """Sort widgets within each tab"""
        tab_widget_order = {
            "metrics": [
                "Job Count Analysis",
                "Serial Number Analysis",
                "Serial Number Time Analysis", 
                "Serial Number Moving Average"
            ],
            "reports": [
                "Indirect Hours Analysis"
            ],
            "quality": [
                "Quality Metrics"
            ]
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