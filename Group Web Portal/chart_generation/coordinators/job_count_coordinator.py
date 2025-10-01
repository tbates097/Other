"""
Job Count Chart Coordinator

Handles job count analysis chart generation for departments and employees.
"""

import logging
from .base_coordinator import BaseCoordinator


class JobCountCoordinator(BaseCoordinator):
    """
    Coordinator for job count analysis charts.
    
    Handles both department-wide and employee-specific job count analysis
    with proper data preparation and chart generation.
    """
    
    def prepare_data(self, all_data, department_id, username=None, **kwargs):
        """
        Prepare data for job count analysis.
        
        Args:
            all_data (dict): All loaded data from DataManager
            department_id (str): Department identifier
            username (str, optional): Username for employee-specific analysis
            
        Returns:
            DataFrame: Processed job count data ready for visualization
        """
        raw_data = all_data.get('default')
        if raw_data is None or raw_data.empty:
            raise ValueError("No default data available for job count analysis")
        
        # Import the data preparation function from processors
        from chart_generation.processors import prepare_job_count_data
        
        return prepare_job_count_data(raw_data, department_id, username)
    
    def generate_chart(self, data, department_id, username=None, **kwargs):
        """
        Generate job count chart using the visualization module.
        
        Args:
            data: Prepared job count data
            department_id (str): Department identifier
            username (str, optional): Username for employee-specific chart
            
        Returns:
            Plotly figure: Generated job count chart
        """
        from visualizations.job_count_plots import plot_job_count_analysis
        
        # Get frequency from kwargs, default to Weekly
        frequency = kwargs.get('frequency', 'Weekly')
        
        return plot_job_count_analysis(
            data=data,
            department_id=department_id,
            user_name=username,
            frequency=frequency
        )
    
    def _get_widget_title(self, username=None, **kwargs):
        """Get appropriate widget title"""
        if username:
            return "Job Count Analysis"
        else:
            return "Job Count Analysis"
    
    def _get_default_height(self):
        """Job count charts are typically tall for good trend visibility"""
        return 1000 