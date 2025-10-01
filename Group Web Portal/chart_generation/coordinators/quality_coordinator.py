"""
Quality Chart Coordinator

Handles OOB (Out of Box) and PRD (Production) quality metric chart generation.
"""

import logging
from .base_coordinator import BaseCoordinator


class QualityCoordinator(BaseCoordinator):
    """
    Coordinator for quality metrics charts.
    
    Handles OOB and PRD analysis including:
    - Individual employee quality tables
    - Department-wide quality metrics
    - Trend analysis for supervisors
    """
    
    def prepare_data(self, all_data, department_id, username=None, **kwargs):
        """
        Prepare data for quality analysis.
        
        Args:
            all_data (dict): All loaded data from DataManager
            department_id (str): Department identifier
            username (str, optional): Username for employee-specific analysis
            
        Returns:
            dict: Dictionary containing OOB and PRD data
        """
        chart_type = kwargs.get('chart_type', 'combined')
        
        if chart_type == 'department_metrics':
            # Department-wide quality metrics
            oob_data = all_data.get('oob')
            prd_data = all_data.get('prd')
            return {'oob': oob_data, 'prd': prd_data}
        
        elif chart_type in ['oob_table', 'prd_table']:
            # Individual or all-employee tables
            data_key = 'oob' if chart_type == 'oob_table' else 'prd'
            return all_data.get(data_key)
        
        elif chart_type in ['oob_trend', 'prd_trend']:
            # Trend analysis (supervisor view)
            data_key = 'dep_oob' if chart_type == 'oob_trend' else 'dep_prd'
            return all_data.get(data_key)
        
        else:
            # Default: return both OOB and PRD
            return {
                'oob': all_data.get('oob'),
                'prd': all_data.get('prd')
            }
    
    def generate_chart(self, data, department_id, username=None, **kwargs):
        """
        Generate quality chart using the appropriate visualization module.
        
        Args:
            data: Prepared quality data
            department_id (str): Department identifier
            username (str, optional): Username for employee-specific chart
            
        Returns:
            Plotly figure or dict: Generated quality chart(s)
        """
        chart_type = kwargs.get('chart_type', 'combined')
        
        if chart_type == 'department_metrics':
            # Department-wide quality metrics
            from visualizations.quality_metrics import plot_department_quality_metrics
            return plot_department_quality_metrics(data['oob'], data['prd'])
        
        elif chart_type == 'oob_table':
            if username:
                # Individual employee OOB table
                from visualizations.oob_plots import plot_employee_oob_table
                return plot_employee_oob_table(data, username)
            else:
                # All employees OOB table
                from visualizations.oob_plots import plot_all_employees_oob_table
                return plot_all_employees_oob_table(data)
        
        elif chart_type == 'prd_table':
            if username:
                # Individual employee PRD table
                from visualizations.prd_plots import plot_employee_prd_table
                return plot_employee_prd_table(data, username)
            else:
                # All employees PRD table
                from visualizations.prd_plots import plot_all_employees_prd_table
                return plot_all_employees_prd_table(data)
        
        elif chart_type == 'oob_trend':
            # OOB trend analysis
            from visualizations.oob_trend_analysis import plot_oob_trend_analysis
            return plot_oob_trend_analysis(data, department_id)
        
        elif chart_type == 'prd_trend':
            # PRD trend analysis
            from visualizations.prd_trend_analysis import plot_prd_trend_analysis
            return plot_prd_trend_analysis(data, department_id)
        
        else:
            # Default department quality metrics
            from visualizations.quality_metrics import plot_department_quality_metrics
            return plot_department_quality_metrics(data['oob'], data['prd'])
    
    def save_chart(self, figure, output_dir, timestamp=None, chart_type=None, **kwargs):
        """
        Save quality chart with appropriate naming.
        
        Args:
            figure: Plotly figure or dict to save
            output_dir (Path): Directory to save chart
            timestamp (str, optional): Timestamp for filename
            chart_type (str, optional): Specific chart type for naming
        """
        # Determine filename based on chart type
        filename_mappings = {
            'department_metrics': 'quality_metrics',
            'oob_table': 'oob_analysis',
            'prd_table': 'prd_analysis', 
            'oob_trend': 'oob_trend_analysis',
            'prd_trend': 'prd_trend_analysis',
            'dep_oob_latest': 'dep_oob_latest',
            'dep_prd_latest': 'dep_prd_latest'
        }
        
        if chart_type in filename_mappings:
            # Override chart_type for proper filename
            original_chart_type = self.chart_type
            self.chart_type = filename_mappings[chart_type]
            
            super().save_chart(
                figure=figure,
                output_dir=output_dir,
                timestamp=timestamp,
                **kwargs
            )
            
            # Restore original chart_type
            self.chart_type = original_chart_type
        else:
            # Use default saving
            super().save_chart(
                figure=figure,
                output_dir=output_dir,
                timestamp=timestamp,
                **kwargs
            )
    
    def _get_widget_title(self, chart_type=None, username=None, **kwargs):
        """Get appropriate widget title based on chart type"""
        title_mappings = {
            'department_metrics': 'Quality Metrics',
            'oob_table': 'All Employees OOB Records' if not username else 'OOB Records',
            'prd_table': 'All Employees PRD Records' if not username else 'PRD Records',
            'oob_trend': 'OOB Trend Analysis',
            'prd_trend': 'PRD Trend Analysis'
        }
        
        return title_mappings.get(chart_type, 'Quality Analysis')
    
    def _get_default_height(self):
        """Quality charts vary in height based on type"""
        return 600 