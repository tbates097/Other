"""
Data Manager for Chart Generation

Centralizes all data fetching operations including BigQuery queries and Apps Script calls.
This eliminates scattered data fetching throughout the codebase.
"""

import logging
from datetime import datetime
from chart_generation.utils import calculate_date_range


class DataManager:
    """
    Centralized data management for chart generation.
    
    Handles all external data sources:
    - BigQuery data (default, indirect, OOB, PRD, etc.)
    - Apps Script data (employee cards, training)
    """
    
    def __init__(self, department_id):
        self.department_id = department_id
        self._bq_client = None
        self._data_cache = {}
        
    @property
    def bq_client(self):
        """Lazy initialization of BigQuery client"""
        if self._bq_client is None:
            from data.bigquery_client import BigQueryClient
            self._bq_client = BigQueryClient(use_json=False, department=self.department_id)
        return self._bq_client
    
    def load_all_data(self):
        """
        Load all data types needed for chart generation.
        
        Returns:
            dict: Dictionary containing all loaded data types
        """
        logging.info(f"Loading all data for {self.department_id} department...")
        
        # Calculate date ranges once
        default_start, default_end = calculate_date_range(months_back=6)
        long_start, long_end = calculate_date_range(months_back=36)  # For PRD/OOB trends
        
        data = {
            # BigQuery data with different time ranges
            'default': self._load_bigquery_data('default', default_start, default_end),
            'indirect': self._load_bigquery_data('indirect', default_start, default_end),
            'oob': self._load_bigquery_data('oob', default_start, default_end),
            'prd': self._load_bigquery_data('prd', default_start, default_end),
            'dep_oob': self._load_bigquery_data('dep_oob', long_start, long_end),
            'dep_prd': self._load_bigquery_data('dep_prd', long_start, long_end),
            
            # Apps Script data
            'employee_card': self._load_employee_card_data(),
            'training': self._load_training_data()
        }
        
        logging.info(f"Data loading complete for {self.department_id}")
        return data
    
    def _load_bigquery_data(self, query_type, start_date, end_date):
        """
        Load data from BigQuery for specific query type.
        
        Args:
            query_type (str): Type of query ('default', 'indirect', 'oob', 'prd', etc.)
            start_date (datetime): Start date for query
            end_date (datetime): End date for query
            
        Returns:
            DataFrame or None: Loaded data or None if failed
        """
        try:
            from data.data_processor import load_and_prepare_data
            
            # Set query type on client
            self.bq_client.query_type = query_type
            
            data = load_and_prepare_data(
                start_date=start_date,
                end_date=end_date,
                department=self.department_id,
                query_type=query_type,
                bq_client=self.bq_client
            )
            
            if data is not None and not data.empty:
                logging.info(f"Loaded {len(data)} rows of {query_type} data")
            else:
                logging.warning(f"No {query_type} data found for {self.department_id}")
                
            return data
            
        except Exception as e:
            logging.error(f"Failed to load {query_type} data for {self.department_id}: {e}")
            return None
    
    def _load_employee_card_data(self):
        """
        Load employee card access data from Apps Script.
        
        Returns:
            dict or None: Employee card data or None if failed
        """
        try:
            from chart_generation.api import fetch_employee_data_post, WEB_APP_URL
            
            data = fetch_employee_data_post(WEB_APP_URL)
            if data:
                logging.info(f"Loaded employee card data")
            else:
                logging.warning("No employee card data received")
            return data
            
        except Exception as e:
            logging.error(f"Failed to load employee card data: {e}")
            return None
    
    def _load_training_data(self):
        """
        Load training data from Apps Script (MET department only).
        
        Returns:
            dict or None: Training data or None if failed or not MET department
        """
        if self.department_id != 'MET':
            logging.info(f"Training data not available for {self.department_id} department")
            return None
            
        try:
            from visualizations.training_plots import fetch_training_data_from_apps_script
            from chart_generation.api import TRAINING_WEB_APP_URL
            
            data = fetch_training_data_from_apps_script(TRAINING_WEB_APP_URL, self.department_id)
            if data and data.get('status') == 'success':
                logging.info(f"Loaded training data for {self.department_id}")
                return data
            else:
                logging.warning(f"Training data not available: {data.get('message', 'Unknown error') if data else 'No response'}")
                return None
                
        except Exception as e:
            logging.error(f"Failed to load training data for {self.department_id}: {e}")
            return None
    
    def get_current_employees(self):
        """
        Get list of current employees for the department.
        
        Returns:
            list: List of normalized employee usernames
        """
        try:
            from chart_generation.api import get_current_employees
            return get_current_employees(self.department_id)
        except Exception as e:
            logging.error(f"Failed to get current employees for {self.department_id}: {e}")
            return []
    
    def get_supervisors(self):
        """
        Get list of supervisors for the department.
        
        Returns:
            list: List of supervisor usernames
        """
        try:
            from data.department_config import get_group_supervisors
            return get_group_supervisors(self.department_id)
        except Exception as e:
            logging.error(f"Failed to get supervisors for {self.department_id}: {e}")
            return [] 