"""
URL utilities for chart generation.

This module handles URL formatting and path construction for charts.
"""


def get_chart_url(path):
    """
    Helper function to ensure all chart URLs include the /dashboards/ prefix.
    
    Args:
        path (str): The chart path
        
    Returns:
        str: Properly formatted chart URL with /dashboards/ prefix
    """
    if path.startswith('/'):
        return f"/dashboards{path}"
    else:
        return f"/dashboards/{path}" 