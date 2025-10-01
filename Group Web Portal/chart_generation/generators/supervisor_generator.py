"""
Supervisor Chart Generator

Generates all charts for supervisors including employee charts plus supervisor-specific analytics.
"""

import logging
from pathlib import Path
from datetime import datetime

from .employee_generator import EmployeeGenerator
from chart_generation.coordinators import QualityCoordinator
from chart_generation.utils import create_latest_symlink


class SupervisorGenerator(EmployeeGenerator):
    """
    Generates all charts for supervisors.
    
    Extends EmployeeGenerator to include supervisor-specific charts:
    - All employee charts (if supervisor is also an employee)
    - Trend analysis (OOB/PRD)
    - All employees tables
    - Department training matrices
    """
    
    def __init__(self, department_id):
        super().__init__(department_id)
        # Add quality coordinator for supervisor-specific charts
        self.quality_coordinator = QualityCoordinator()
    
    def generate_charts_for_supervisor(self, supervisor_username):
        """
        Generate all charts for a supervisor.
        
        Args:
            supervisor_username (str): Supervisor username
            
        Returns:
            bool: Success status
        """
        try:
            logging.info(f"Generating supervisor charts for: {supervisor_username}")
            
            # Set up supervisor-specific directory  
            supervisor_charts_dir = self._get_employee_charts_dir(supervisor_username)
            supervisor_charts_dir.mkdir(parents=True, exist_ok=True)
            
            # Clean up old charts
            from chart_generation.utils import cleanup_old_charts
            cleanup_old_charts(supervisor_charts_dir)
            
            # Load all data once
            all_data = self.data_manager.load_all_data()
            
            # Check if supervisor is also a current employee
            current_employees = self.data_manager.get_current_employees()
            is_also_employee = supervisor_username in current_employees
            
            # Generate timestamp for this session
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Generate employee charts if supervisor is also an employee
            if is_also_employee:
                success = self._generate_employee_charts(
                    all_data=all_data,
                    username=supervisor_username,
                    output_dir=supervisor_charts_dir,
                    timestamp=timestamp,
                    is_supervisor=True
                )
                if not success:
                    logging.warning(f"Failed to generate employee charts for supervisor {supervisor_username}")
            else:
                # For supervisors who aren't employees, still generate efficiency chart
                self._generate_supervisor_efficiency_chart(
                    all_data=all_data,
                    supervisor_username=supervisor_username,
                    output_dir=supervisor_charts_dir,
                    timestamp=timestamp
                )
            
            # Generate supervisor-specific charts
            self._generate_supervisor_specific_charts(
                all_data=all_data,
                supervisor_username=supervisor_username,
                output_dir=supervisor_charts_dir,
                timestamp=timestamp,
                is_also_employee=is_also_employee
            )
            
            # Update supervisor dashboard
            self._update_supervisor_dashboard(supervisor_username, is_also_employee)
            
            logging.info(f"Generated supervisor charts for {supervisor_username}")
            return True
            
        except Exception as e:
            logging.error(f"Error generating supervisor charts for {supervisor_username}: {e}")
            return False
    
    def generate_charts_for_supervisor_with_data(self, supervisor_username, all_data, is_also_employee):
        """
        Generate all charts for a supervisor using pre-loaded data.
        
        Args:
            supervisor_username (str): Supervisor username
            all_data (dict): Pre-loaded data from DataManager
            is_also_employee (bool): Whether supervisor is also a current employee
            
        Returns:
            bool: Success status
        """
        try:
            logging.info(f"Generating supervisor charts for: {supervisor_username} (using shared data)")
            
            # Set up supervisor-specific directory  
            supervisor_charts_dir = self._get_employee_charts_dir(supervisor_username)
            supervisor_charts_dir.mkdir(parents=True, exist_ok=True)
            
            # Clean up old charts
            from chart_generation.utils import cleanup_old_charts
            cleanup_old_charts(supervisor_charts_dir)
            
            # Use the provided data instead of loading it again
            # all_data = self.data_manager.load_all_data()  # <-- SKIP THIS!
            
            # Generate timestamp for this session
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Generate employee charts if supervisor is also an employee
            if is_also_employee:
                success = self._generate_employee_charts(
                    all_data=all_data,
                    username=supervisor_username,
                    output_dir=supervisor_charts_dir,
                    timestamp=timestamp,
                    is_supervisor=True
                )
                if not success:
                    logging.warning(f"Failed to generate employee charts for supervisor {supervisor_username}")
            else:
                # For supervisors who aren't employees, still generate efficiency chart
                self._generate_supervisor_efficiency_chart(
                    all_data=all_data,
                    supervisor_username=supervisor_username,
                    output_dir=supervisor_charts_dir,
                    timestamp=timestamp
                )
            
            # Generate supervisor-specific charts
            self._generate_supervisor_specific_charts(
                all_data=all_data,
                supervisor_username=supervisor_username,
                output_dir=supervisor_charts_dir,
                timestamp=timestamp,
                is_also_employee=is_also_employee
            )
            
            # Update supervisor dashboard
            self._update_supervisor_dashboard(supervisor_username, is_also_employee)
            
            logging.info(f"Generated supervisor charts for {supervisor_username}")
            return True
            
        except Exception as e:
            logging.error(f"Error generating supervisor charts for {supervisor_username}: {e}")
            return False
    
    def _generate_employee_charts(self, all_data, username, output_dir, timestamp, is_supervisor):
        """Generate standard employee charts for supervisors who are also employees"""
        try:
            success_count = 0
            
            # Use parent class coordinators to generate employee charts
            for coordinator in self.coordinators:
                try:
                    success = self._generate_chart_with_coordinator(
                        coordinator=coordinator,
                        all_data=all_data,
                        username=username,
                        output_dir=output_dir,
                        timestamp=timestamp,
                        is_supervisor=is_supervisor
                    )
                    if success:
                        success_count += 1
                        
                except Exception as e:
                    logging.error(f"Failed to generate {coordinator.__class__.__name__} for supervisor {username}: {e}")
            
            return success_count > 0
            
        except Exception as e:
            logging.error(f"Error generating employee charts for supervisor: {e}")
            return False
    
    def _generate_supervisor_efficiency_chart(self, all_data, supervisor_username, output_dir, timestamp):
        """Generate efficiency chart for supervisors who aren't employees"""
        try:
            from chart_generation.coordinators import EfficiencyCoordinator
            
            efficiency_coordinator = EfficiencyCoordinator()
            data = efficiency_coordinator.prepare_data(all_data, self.department_id)
            
            # Generate department-wide efficiency for non-employee supervisors
            from visualizations.user_efficiency_plots import generate_employee_efficiency_chart
            figure = generate_employee_efficiency_chart(data, self.department_id, supervisor_username)
            
            if figure:
                efficiency_coordinator.save_chart(
                    figure=figure,
                    output_dir=output_dir,
                    timestamp=timestamp,
                    username=supervisor_username,
                    is_supervisor=True
                )
                
        except Exception as e:
            logging.error(f"Error generating supervisor efficiency chart: {e}")
    
    def _generate_supervisor_specific_charts(self, all_data, supervisor_username, output_dir, timestamp, is_also_employee):
        """Generate charts specific to supervisors"""
        try:
            # Generate trend analysis charts
            self._generate_trend_analysis_charts(all_data, output_dir, timestamp)
            
            # Generate all-employees tables
            self._generate_all_employees_tables(all_data, output_dir, timestamp)
            
            # Generate all-employees card data chart
            self._generate_all_employees_card_chart(all_data, output_dir, timestamp)
            
        except Exception as e:
            logging.error(f"Error generating supervisor-specific charts: {e}")
    
    def _generate_trend_analysis_charts(self, all_data, output_dir, timestamp):
        """Generate PRD and OOB trend analysis charts"""
        try:
            # PRD trend analysis
            prd_trend_data = self.quality_coordinator.prepare_data(
                all_data, self.department_id, chart_type='prd_trend'
            )
            if prd_trend_data is not None and not prd_trend_data.empty:
                prd_trend_figure = self.quality_coordinator.generate_chart(
                    prd_trend_data, self.department_id, chart_type='prd_trend'
                )
                if prd_trend_figure and 'prd_trend' in prd_trend_figure:
                    self.quality_coordinator.save_chart(
                        figure=prd_trend_figure['prd_trend'],
                        output_dir=output_dir,
                        timestamp=timestamp,
                        chart_type='prd_trend'
                    )
            
            # OOB trend analysis
            oob_trend_data = self.quality_coordinator.prepare_data(
                all_data, self.department_id, chart_type='oob_trend'
            )
            if oob_trend_data is not None and not oob_trend_data.empty:
                oob_trend_figure = self.quality_coordinator.generate_chart(
                    oob_trend_data, self.department_id, chart_type='oob_trend'
                )
                if oob_trend_figure and 'oob_trend' in oob_trend_figure:
                    self.quality_coordinator.save_chart(
                        figure=oob_trend_figure['oob_trend'],
                        output_dir=output_dir,
                        timestamp=timestamp,
                        chart_type='oob_trend'
                    )
                    
        except Exception as e:
            logging.error(f"Error generating trend analysis charts: {e}")
    
    def _generate_all_employees_tables(self, all_data, output_dir, timestamp):
        """Generate all-employees PRD and OOB tables"""
        try:
            # All employees PRD table
            prd_data = self.quality_coordinator.prepare_data(
                all_data, self.department_id, chart_type='prd_table'
            )
            if prd_data is not None and not prd_data.empty:
                prd_table_figure = self.quality_coordinator.generate_chart(
                    prd_data, self.department_id, chart_type='prd_table'
                )
                if prd_table_figure and 'all_prd_table' in prd_table_figure:
                    # Custom save for all-employees tables with special naming
                    prd_file = output_dir / f"dep_prd_latest_{timestamp}.html"
                    prd_table_figure['all_prd_table'].write_html(str(prd_file))
                    create_latest_symlink(prd_file, "dep_prd_latest.html")
            
            # All employees OOB table
            oob_data = self.quality_coordinator.prepare_data(
                all_data, self.department_id, chart_type='oob_table'
            )
            if oob_data is not None and not oob_data.empty:
                oob_table_figure = self.quality_coordinator.generate_chart(
                    oob_data, self.department_id, chart_type='oob_table'
                )
                if oob_table_figure and 'all_oob_table' in oob_table_figure:
                    # Custom save for all-employees tables with special naming
                    oob_file = output_dir / f"dep_oob_latest_{timestamp}.html"
                    oob_table_figure['all_oob_table'].write_html(str(oob_file))
                    create_latest_symlink(oob_file, "dep_oob_latest.html")
                    
        except Exception as e:
            logging.error(f"Error generating all-employees tables: {e}")
    
    def _generate_all_employees_card_chart(self, all_data, output_dir, timestamp):
        """Generate all-employees card access chart"""
        try:
            employee_card_data = all_data.get('employee_card')
            if employee_card_data:
                from visualizations.employee_card_plots import plot_all_employees_card_data
                
                all_card_fig = plot_all_employees_card_data(employee_card_data)
                if all_card_fig and 'all_card_data' in all_card_fig:
                    card_file = output_dir / f"card_data_latest_{timestamp}.html"
                    all_card_fig['all_card_data'].write_html(str(card_file))
                    create_latest_symlink(card_file, "card_data_latest.html")
                    
        except Exception as e:
            logging.error(f"Error generating all-employees card chart: {e}")
    
    def _is_supervisor(self, username):
        """Override parent method - supervisors are always supervisors"""
        return True
    
    def _update_supervisor_dashboard(self, supervisor_username, is_also_employee):
        """Update dashboard for supervisor with proper role flags"""
        try:
            from chart_generation.core.dashboard_manager import DashboardManager
            
            dashboard_manager = DashboardManager(self.department_id)
            dashboard_manager.update_user_dashboard(
                username=supervisor_username,
                is_supervisor=True,
                is_employee=is_also_employee
            )
        except Exception as e:
            logging.error(f"Error updating supervisor dashboard for {supervisor_username}: {e}") 