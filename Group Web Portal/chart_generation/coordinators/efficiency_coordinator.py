"""
Efficiency Chart Coordinator

Handles efficiency chart generation for both department and employee levels.
"""

import logging
from .base_coordinator import BaseCoordinator


class EfficiencyCoordinator(BaseCoordinator):
    """
    Coordinator for efficiency analysis charts.
    
    Handles both department-wide and employee-specific efficiency charts
    with different access levels (supervisor vs anonymized).
    """
    
    def prepare_data(self, all_data, department_id, username=None, **kwargs):
        """
        Prepare data for efficiency analysis.
        
        Args:
            all_data (dict): All loaded data from DataManager
            department_id (str): Department identifier
            username (str, optional): Username for employee-specific analysis
            
        Returns:
            DataFrame: Processed data ready for efficiency analysis
        """
        raw_data = all_data.get('default')
        if raw_data is None or raw_data.empty:
            raise ValueError("No default data available for efficiency analysis")
        
        # Import the data preparation function from processors
        from chart_generation.processors import prepare_efficiency_data
        
        return prepare_efficiency_data(raw_data, department_id)
    
    def generate_chart(self, data, department_id, username=None, **kwargs):
        """
        Generate efficiency chart using the visualization module.
        
        Args:
            data: Prepared efficiency data
            department_id (str): Department identifier
            username (str, optional): Username for employee-specific chart
            
        Returns:
            Plotly figure: Generated efficiency chart
        """
        if username:
            # Employee-specific efficiency chart
            from visualizations.user_efficiency_plots import generate_employee_efficiency_chart
            return generate_employee_efficiency_chart(data, department_id, username)
        else:
            # Department-wide efficiency chart  
            from visualizations.user_efficiency_plots import plot_user_efficiency_analysis
            return plot_user_efficiency_analysis(data, department_id)
    
    def save_chart(self, figure, output_dir, timestamp=None, username=None, is_supervisor=False, **kwargs):
        """
        Save efficiency chart with appropriate naming based on user role.
        
        Args:
            figure: Plotly figure to save
            output_dir (Path): Directory to save chart
            timestamp (str, optional): Timestamp for filename  
            username (str, optional): Username for employee charts
            is_supervisor (bool): Whether user is supervisor (affects filename)
        """
        if username:
            # Employee-specific chart - use different naming for supervisors vs employees
            suffix = "latest" if is_supervisor else "anonymized_latest"
            filename_base = "efficiency_analysis"
        else:
            # Department chart
            suffix = "latest"
            filename_base = "efficiency_analysis"
            
        super().save_chart(
            figure=figure,
            output_dir=output_dir, 
            timestamp=timestamp,
            filename_suffix=suffix,
            **kwargs
        )
    
    def _get_widget_title(self, username=None, **kwargs):
        """Get appropriate widget title"""
        if username:
            return "Efficiency Analysis"
        else:
            return "Department Efficiency Analysis"
    
    def _get_default_height(self):
        """Efficiency charts are typically taller"""
        return 800 