"""
Serial Number Chart Coordinator

Handles serial number analysis chart generation including tests, time, and moving average charts.
"""

import logging
from .base_coordinator import BaseCoordinator


class SerialNumberCoordinator(BaseCoordinator):
    """
    Coordinator for serial number analysis charts.
    
    Generates multiple related charts:
    - Main tests analysis
    - Time analysis (if available) 
    - Moving average analysis
    """
    
    def prepare_data(self, all_data, department_id, username=None, **kwargs):
        """
        Prepare data for serial number analysis.
        
        Args:
            all_data (dict): All loaded data from DataManager
            department_id (str): Department identifier
            username (str, optional): Username for employee-specific analysis
            
        Returns:
            DataFrame: Processed serial number data ready for visualization
        """
        raw_data = all_data.get('default')
        if raw_data is None or raw_data.empty:
            raise ValueError("No default data available for serial number analysis")
        
        # Import the data preparation function from processors
        from chart_generation.processors import prepare_serial_number_data
        
        # Determine filter type based on whether this is employee-specific
        if username:
            filter_type = 'User Name'
            filter_value = username
        else:
            filter_type = 'Group Name'
            filter_value = department_id
        
        return prepare_serial_number_data(
            df=raw_data,
            department_id=department_id,
            filter_type=filter_type,
            filter_value=filter_value
        )
    
    def generate_chart(self, data, department_id, username=None, **kwargs):
        """
        Generate serial number charts using the visualization module.
        
        Args:
            data: Prepared serial number data
            department_id (str): Department identifier
            username (str, optional): Username for employee-specific chart
            
        Returns:
            dict: Dictionary containing multiple figures (tests_figure, time_figure, moving_avg_figure)
        """
        from visualizations.serial_number_plots import plot_bar_graph_with_trendline_and_line
        from data.department_config import DEPARTMENT_CONFIG
        
        # Determine title and filter parameters
        if username:
            title = f"Total Tests By Serial Number - {username}"
            filter_type = 'User Name'
            filter_value = username
        else:
            dept_config = DEPARTMENT_CONFIG.get(department_id, {})
            dept_name = dept_config.get('name', department_id)
            title = f"Total Tests By Serial Number - {dept_name}"
            filter_type = 'Group Name'
            filter_value = department_id
        
        return plot_bar_graph_with_trendline_and_line(
            results=data,
            title=title,
            filter_type=filter_type,
            filter_value=filter_value,
            department_id=department_id
        )
    
    def save_chart(self, figure, output_dir, timestamp=None, **kwargs):
        """
        Save serial number charts (multiple figures).
        
        Args:
            figure (dict): Dictionary containing multiple figures (from generate_chart)
            output_dir (Path): Directory to save charts
            timestamp (str, optional): Timestamp for filename
        """
        if not isinstance(figure, dict):
            logging.error("Serial number coordinator expects a dict of figures")
            return
        
        # Rename for clarity - this is actually a dict of figures
        figures = figure
        
        # Save each figure with appropriate naming
        figure_mappings = {
            'tests_figure': 'serial_number_analysis',
            'time_figure': 'serial_number_time', 
            'moving_avg_figure': 'serial_number_moving_avg'
        }
        
        for figure_key, base_filename in figure_mappings.items():
            figure = figures.get(figure_key)
            if figure is not None:
                # Override the chart_type for proper filename generation
                original_chart_type = self.chart_type
                self.chart_type = base_filename
                
                super().save_chart(
                    figure=figure,
                    output_dir=output_dir,
                    timestamp=timestamp,
                    **kwargs
                )
                
                # Restore original chart_type
                self.chart_type = original_chart_type
    
    def _get_widget_title(self, figure_type=None, username=None, **kwargs):
        """Get appropriate widget title based on figure type"""
        if figure_type == 'time':
            return "Serial Number Time Analysis"
        elif figure_type == 'moving_avg':
            return "Serial Number Moving Average"
        else:
            return "Serial Number Analysis"
    
    def _get_default_height(self):
        """Serial number charts need good height for visibility"""
        return 800 