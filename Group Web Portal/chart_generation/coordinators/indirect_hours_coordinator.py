"""
Indirect Hours Chart Coordinator

Handles indirect hours analysis chart generation for departments and employees.
"""

import logging
from .base_coordinator import BaseCoordinator


class IndirectHoursCoordinator(BaseCoordinator):
    """
    Coordinator for indirect hours analysis charts.
    
    Handles both department-wide and employee-specific indirect hours analysis.
    """
    
    def prepare_data(self, all_data, department_id, username=None, **kwargs):
        """
        Prepare data for indirect hours analysis.
        
        Args:
            all_data (dict): All loaded data from DataManager
            department_id (str): Department identifier
            username (str, optional): Username for employee-specific analysis
            
        Returns:
            DataFrame: Processed indirect hours data ready for visualization
        """
        indirect_data = all_data.get('indirect')
        if indirect_data is None or indirect_data.empty:
            raise ValueError("No indirect hours data available")
        
        if username:
            # Filter for specific employee
            from data.department_config import normalize_username
            
            # Normalize names in indirect data if not already done
            if 'NormalizedName' not in indirect_data.columns:
                indirect_data['NormalizedName'] = indirect_data['Name'].apply(normalize_username)
            
            # Filter for this specific employee
            employee_data = indirect_data[indirect_data['NormalizedName'] == username]
            
            if employee_data.empty:
                raise ValueError(f"No indirect hours data found for employee {username}")
            
            return employee_data
        else:
            # Return department-wide data
            return indirect_data
    
    def generate_chart(self, data, department_id, username=None, **kwargs):
        """
        Generate indirect hours chart using the visualization module.
        
        Args:
            data: Prepared indirect hours data
            department_id (str): Department identifier
            username (str, optional): Username for employee-specific chart
            
        Returns:
            dict: Dictionary containing the indirect hours figure
        """
        from visualizations.indirect_hours_plots import plot_indirect_hours_analysis
        
        if username:
            title = f"Indirect Hours Analysis - {username}"
            is_employee = True
        else:
            title = "Department Indirect Hours Analysis"
            is_employee = False
        
        return plot_indirect_hours_analysis(
            data=data,
            title=title,
            is_employee=is_employee
        )
    
    def save_chart(self, figure, output_dir, timestamp=None, **kwargs):
        """
        Save indirect hours chart.
        
        Args:
            figure: Figure dict from plot_indirect_hours_analysis
            output_dir (Path): Directory to save chart
            timestamp (str, optional): Timestamp for filename
        """
        if isinstance(figure, dict) and 'indirect_hours' in figure:
            # Save the indirect hours figure
            super().save_chart(
                figure=figure['indirect_hours'],
                output_dir=output_dir,
                timestamp=timestamp,
                filename_suffix="",
                **kwargs
            )
        else:
            logging.error("Expected indirect hours figure dict with 'indirect_hours' key")
    
    def _get_widget_title(self, username=None, **kwargs):
        """Get appropriate widget title"""
        if username:
            return "Indirect Hours Analysis"
        else:
            return "Department Indirect Hours Analysis"
    
    def _get_default_height(self):
        """Indirect hours charts are medium height"""
        return 600 