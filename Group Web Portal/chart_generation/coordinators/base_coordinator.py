"""
Base Coordinator for Chart Generation

Defines the common interface that all chart coordinators must implement.
"""

from abc import ABC, abstractmethod
import logging
from pathlib import Path
from datetime import datetime
from chart_generation.utils import create_latest_symlink


class BaseCoordinator(ABC):
    """
    Abstract base class for chart coordinators.
    
    Each coordinator handles one type of chart and is responsible for:
    1. Data preparation specific to that chart type
    2. Calling the appropriate visualization function
    3. Saving the chart with proper naming conventions
    """
    
    def __init__(self):
        self.chart_type = self.__class__.__name__.replace('Coordinator', '').lower()
    
    @abstractmethod
    def prepare_data(self, all_data, department_id, username=None, **kwargs):
        """
        Prepare data specifically for this chart type.
        
        Args:
            all_data (dict): All loaded data from DataManager
            department_id (str): Department identifier
            username (str, optional): Username for user-specific charts
            **kwargs: Additional chart-specific parameters
            
        Returns:
            Data prepared for chart generation
        """
        pass
    
    @abstractmethod
    def generate_chart(self, data, department_id, username=None, **kwargs):
        """
        Generate the chart using the appropriate visualization function.
        
        Args:
            data: Prepared data from prepare_data()
            department_id (str): Department identifier  
            username (str, optional): Username for user-specific charts
            **kwargs: Additional chart-specific parameters
            
        Returns:
            Plotly figure or dict of figures
        """
        pass
    
    def save_chart(self, figure, output_dir, timestamp=None, filename_suffix="", **kwargs):
        """
        Save the chart with proper naming conventions.
        
        Args:
            figure: Plotly figure or dict of figures to save
            output_dir (Path): Directory to save charts
            timestamp (str, optional): Timestamp for filename
            filename_suffix (str): Additional suffix for filename
            **kwargs: Additional save parameters
        """
        if timestamp is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        try:
            if isinstance(figure, dict):
                # Handle multiple figures (e.g., serial number analysis)
                self._save_multiple_figures(figure, output_dir, timestamp, filename_suffix)
            else:
                # Handle single figure
                self._save_single_figure(figure, output_dir, timestamp, filename_suffix)
                
        except Exception as e:
            logging.error(f"Failed to save {self.chart_type} chart: {e}")
    
    def _save_single_figure(self, figure, output_dir, timestamp, filename_suffix):
        """Save a single figure"""
        base_name = f"{self.chart_type}_{timestamp}"
        if filename_suffix:
            base_name += f"_{filename_suffix}"
            
        chart_file = output_dir / f"{base_name}.html"
        latest_file = f"{self.chart_type}_latest.html"
        
        if filename_suffix:
            latest_file = f"{self.chart_type}_{filename_suffix}_latest.html"
        
        figure.write_html(str(chart_file))
        create_latest_symlink(chart_file, latest_file)
        
        logging.info(f"Saved {self.chart_type} chart: {chart_file}")
    
    def _save_multiple_figures(self, figures, output_dir, timestamp, filename_suffix):
        """Save multiple figures from a dict"""
        for figure_key, figure in figures.items():
            if figure is not None:
                suffix = f"{filename_suffix}_{figure_key}" if filename_suffix else figure_key
                self._save_single_figure(figure, output_dir, timestamp, suffix)
    
    def get_widget_config(self, chart_url, **kwargs):
        """
        Get dashboard widget configuration for this chart type.
        
        Args:
            chart_url (str): URL to the chart
            **kwargs: Additional widget parameters
            
        Returns:
            dict: Widget configuration for dashboard
        """
        return {
            "type": "plotly-chart",
            "id": f"widget-{int(datetime.now().timestamp() * 1000)}",
            "title": self._get_widget_title(**kwargs),
            "chartUrl": chart_url,
            "height": self._get_default_height(),
            "code": "",
            "_isNetworkPath": False
        }
    
    def _get_widget_title(self, **kwargs):
        """Get the title for dashboard widget"""
        return f"{self.chart_type.replace('_', ' ').title()} Analysis"
    
    def _get_default_height(self):
        """Get default height for this chart type"""
        return 600 