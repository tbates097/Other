"""
Employee Chart Generator

Generates all charts for a specific employee using coordinators.
"""

import logging
from pathlib import Path
from datetime import datetime

from chart_generation.core import DataManager
from chart_generation.coordinators import (
    EfficiencyCoordinator,
    JobCountCoordinator,
    SerialNumberCoordinator,
    QualityCoordinator,
    IndirectHoursCoordinator
)
from chart_generation.utils import cleanup_old_charts


class EmployeeGenerator:
    """
    Generates all charts for a specific employee.
    
    Uses coordinators to handle individual chart types and centralizes
    the generation process for easy maintenance and extension.
    """
    
    def __init__(self, department_id):
        self.department_id = department_id
        self.data_manager = DataManager(department_id)
        
        # Initialize coordinators for employee charts
        self.coordinators = [
            EfficiencyCoordinator(),
            JobCountCoordinator(),
            SerialNumberCoordinator(),
            QualityCoordinator(),
            IndirectHoursCoordinator()
        ]
    
    def generate_charts_for_employee(self, username):
        """
        Generate all charts for a specific employee.
        
        Args:
            username (str): Employee username
            
        Returns:
            bool: Success status
        """
        try:
            logging.info(f"Generating charts for employee: {username}")
            
            # Set up employee-specific directory
            employee_charts_dir = self._get_employee_charts_dir(username)
            employee_charts_dir.mkdir(parents=True, exist_ok=True)
            
            # Clean up old charts before generating new ones
            cleanup_old_charts(employee_charts_dir)
            
            # Load all data once
            all_data = self.data_manager.load_all_data()
            
            # Get employee role information
            is_supervisor = self._is_supervisor(username)
            
            # Generate timestamp for this session
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Generate each chart type
            success_count = 0
            for coordinator in self.coordinators:
                try:
                    success = self._generate_chart_with_coordinator(
                        coordinator=coordinator,
                        all_data=all_data,
                        username=username,
                        output_dir=employee_charts_dir,
                        timestamp=timestamp,
                        is_supervisor=is_supervisor
                    )
                    if success:
                        success_count += 1
                        
                except Exception as e:
                    logging.error(f"Failed to generate {coordinator.__class__.__name__} for {username}: {e}")
            
            # Update dashboard after generating charts
            self._update_dashboard(username)
            
            logging.info(f"Generated {success_count}/{len(self.coordinators)} charts for {username}")
            return success_count > 0
            
        except Exception as e:
            logging.error(f"Error generating charts for {username}: {e}")
            return False
    
    def generate_charts_for_employee_with_data(self, username, all_data):
        """
        Generate all charts for a specific employee using pre-loaded data.
        
        Args:
            username (str): Employee username
            all_data (dict): Pre-loaded data from DataManager
            
        Returns:
            bool: Success status
        """
        try:
            logging.info(f"Generating charts for employee: {username} (using shared data)")
            
            # Set up employee-specific directory
            employee_charts_dir = self._get_employee_charts_dir(username)
            employee_charts_dir.mkdir(parents=True, exist_ok=True)
            
            # Clean up old charts before generating new ones
            cleanup_old_charts(employee_charts_dir)
            
            # Use the provided data instead of loading it again
            # all_data = self.data_manager.load_all_data()  # <-- SKIP THIS!
            
            # Get employee role information
            is_supervisor = self._is_supervisor(username)
            
            # Generate timestamp for this session
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Generate each chart type
            success_count = 0
            for coordinator in self.coordinators:
                try:
                    success = self._generate_chart_with_coordinator(
                        coordinator=coordinator,
                        all_data=all_data,
                        username=username,
                        output_dir=employee_charts_dir,
                        timestamp=timestamp,
                        is_supervisor=is_supervisor
                    )
                    if success:
                        success_count += 1
                        
                except Exception as e:
                    logging.error(f"Failed to generate {coordinator.__class__.__name__} for {username}: {e}")
            
            # Update dashboard after generating charts
            self._update_dashboard(username)
            
            logging.info(f"Generated {success_count}/{len(self.coordinators)} charts for {username}")
            return success_count > 0
            
        except Exception as e:
            logging.error(f"Error generating charts for {username}: {e}")
            return False
    
    def _generate_chart_with_coordinator(self, coordinator, all_data, username, output_dir, timestamp, is_supervisor):
        """Generate a chart using a specific coordinator"""
        try:
            # Handle different chart types with coordinator
            if isinstance(coordinator, EfficiencyCoordinator):
                data = coordinator.prepare_data(all_data, self.department_id, username)
                figure = coordinator.generate_chart(data, self.department_id, username)
                coordinator.save_chart(
                    figure=figure,
                    output_dir=output_dir,
                    timestamp=timestamp,
                    username=username,
                    is_supervisor=is_supervisor
                )
                
            elif isinstance(coordinator, QualityCoordinator):
                # Generate individual OOB and PRD tables for employee
                for chart_type in ['oob_table', 'prd_table']:
                    try:
                        data = coordinator.prepare_data(all_data, self.department_id, username, chart_type=chart_type)
                        if data is not None and not data.empty:
                            figure = coordinator.generate_chart(data, self.department_id, username, chart_type=chart_type)
                            if figure and chart_type in figure:
                                coordinator.save_chart(
                                    figure=figure[chart_type],
                                    output_dir=output_dir,
                                    timestamp=timestamp,
                                    chart_type=chart_type
                                )
                    except Exception as e:
                        logging.warning(f"No {chart_type} data for {username}: {e}")
                        
            elif isinstance(coordinator, IndirectHoursCoordinator):
                # Handle indirect hours coordinator (returns dict with 'indirect_hours' key)
                try:
                    data = coordinator.prepare_data(all_data, self.department_id, username)
                    figure = coordinator.generate_chart(data, self.department_id, username)
                    coordinator.save_chart(
                        figure=figure,
                        output_dir=output_dir,
                        timestamp=timestamp
                    )
                except Exception as e:
                    logging.warning(f"No indirect hours data for {username}: {e}")
                        
            else:
                # Standard coordinator flow
                data = coordinator.prepare_data(all_data, self.department_id, username)
                figure = coordinator.generate_chart(data, self.department_id, username)
                coordinator.save_chart(
                    figure=figure,
                    output_dir=output_dir,
                    timestamp=timestamp
                )
            
            return True
            
        except Exception as e:
            logging.error(f"Failed with {coordinator.__class__.__name__}: {e}")
            return False
    
    def _get_employee_charts_dir(self, username):
        """Get the charts directory for a specific employee"""
        import os
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        return Path(project_root) / "server" / "static" / "charts" / self.department_id.lower() / "users" / username
    
    def _is_supervisor(self, username):
        """Check if employee is a supervisor"""
        try:
            from data.department_config import is_group_supervisor
            return is_group_supervisor(username, self.department_id)
        except Exception as e:
            logging.error(f"Error checking supervisor status for {username}: {e}")
            return False
    
    def _update_dashboard(self, username):
        """Update the dashboard for the employee using clean DashboardManager"""
        try:
            from chart_generation.core.dashboard_manager import DashboardManager
            
            dashboard_manager = DashboardManager(self.department_id)
            is_supervisor = self._is_supervisor(username)
            is_employee = True  # This is called from EmployeeGenerator
            
            dashboard_manager.update_user_dashboard(username, is_supervisor, is_employee)
        except Exception as e:
            logging.error(f"Error updating dashboard for {username}: {e}") 