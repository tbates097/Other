from google.cloud import bigquery
import json
import logging
import os
from data.department_config import get_group_members, DEPARTMENT_CONFIG
from datetime import datetime

class BigQueryClient:
    def __init__(self, use_json=False, json_file_path=None, department='MET', query_type='default'):
        """
        Initialize BigQuery client.
        
        Args:
            use_json (bool): Whether to use JSON file instead of BigQuery
            json_file_path (str): Path to JSON file for fallback
            department (str): Department identifier ('MET' or 'CMP')
            query_type (str): Type of query to execute ('default', 'indirect', etc.)
        """
        self.use_json = use_json
        self.json_file_path = json_file_path or 'results.json'
        self.department = department
        self.query_type = query_type
        
        if not use_json:
            self.client = bigquery.Client()
            self.project_id = 'warehouse-363320'
            self.dataset_id = 'Metrology'
    
    def _get_query_file(self):
        """Get the appropriate query file based on department and query type."""
        try:
            return DEPARTMENT_CONFIG[self.department]['queries'][self.query_type]
        except KeyError:
            logging.warning(f"No query file found for department '{self.department}' and type '{self.query_type}'. Using default.")
            return DEPARTMENT_CONFIG[self.department]['queries']['default']
    
    def get_query_results(self, start_date=None, end_date=None, part_number=None, user_name=None, group_name=None):
        """
        Get results from either BigQuery or JSON file
        """
        if self.use_json:
            return self._load_from_json()
        else:
            return self._query_bigquery(start_date, end_date)
    
    def _query_bigquery(self, start_date, end_date):
        """Execute BigQuery query with date parameters."""
        try:
            # Get the appropriate query file
            query_filename = self._get_query_file()
            
            # Load query from file
            query_path = os.path.join(os.path.dirname(__file__), query_filename)
            with open(query_path, 'r') as f:
                query_template = f.read()
            
            # Format dates consistently and ensure they're at month boundaries
            if isinstance(start_date, str):
                start_date = datetime.strptime(start_date, '%Y-%m-%d')
            if isinstance(end_date, str):
                end_date = datetime.strptime(end_date, '%Y-%m-%d')
            
            # Ensure start date is at the beginning of a month
            start_date = start_date.replace(day=1)
            
            # If start date is mid-month, move to the first of the next month
            if start_date.day > 1:
                if start_date.month == 12:
                    start_date = start_date.replace(year=start_date.year + 1, month=1, day=1)
                else:
                    start_date = start_date.replace(month=start_date.month + 1, day=1)
                
            # Format dates for query
            formatted_start = start_date.strftime('%Y-%m-%d')
            formatted_end = end_date.strftime('%Y-%m-%d')
            
            # Replace date parameters
            query = query_template.replace("DATE '2025-01-01'", f"DATE '{formatted_start}'")
            query = query.replace("DATE '2025-03-31'", f"DATE '{formatted_end}'")
            
            # Get group members using department_config function with correct query type
            group_list = get_group_members(self.department, self.query_type)
            
            query = query.replace("@groupList", group_list)
            
            # Execute query
            query_job = self.client.query(query)
            results = query_job.result()
            
            # Convert to list of dictionaries
            data = [dict(row) for row in results]
            
            return data
            
        except Exception as e:
            logging.error(f"Error querying BigQuery: {str(e)}")
            logging.warning("Falling back to JSON file due to BigQuery error")
            return self._load_from_json()
    
    def _load_from_json(self):
        """Load results from JSON file"""
        try:
            with open(self.json_file_path, 'r') as f:
                data = json.load(f)
            
            return data
            
        except Exception as e:
            logging.error(f"Error loading JSON data: {str(e)}")
            return [] 