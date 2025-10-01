"""
API functions for external data sources.
"""

from .web_apps import (
    fetch_employee_data_post,
    get_current_employees,
    WEB_APP_URL,
    TRAINING_WEB_APP_URL
)

__all__ = [
    'fetch_employee_data_post',
    'get_current_employees',
    'WEB_APP_URL',
    'TRAINING_WEB_APP_URL'
]
