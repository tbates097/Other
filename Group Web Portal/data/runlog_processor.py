import pandas as pd
import logging
from datetime import datetime, time
import os
import inspect
import numpy as np

class RunLogProcessor:
    def __init__(self, file_path=None, use_local_file=False):
        """
        Initialize the RunLogProcessor with the path to RunLog.csv
        Args:
            file_path (str, optional): Custom path to RunLog.csv
            use_local_file (bool): If True, use the local RunLog.csv in the project directory
                                 If False, use the default path on Z: drive
        """
        self.z_drive_path = r"Z:\Aerotech USA\03. Aerotech USA\4. Manufacturing\METROLOGY\RunLog.csv"
        self.local_path = os.path.join(os.path.dirname(__file__), "RunLog.csv")
        
        if file_path:
            self.file_path = file_path
        elif use_local_file:
            self.file_path = self.local_path
        else:
            self.file_path = self.z_drive_path
            
        self.data = None
        self.processed_data = None
        
    def load_data(self):
        """
        Load the RunLog.csv file into a pandas DataFrame
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            if not os.path.exists(self.file_path):
                logging.error(f"RunLog.csv not found at {self.file_path}")
                return False
                
            self.data = pd.read_csv(self.file_path)

            return True
            
        except Exception as e:
            logging.error(f"Error loading RunLog.csv: {str(e)}")
            return False
            
    def filter_by_date_range(self, start_date, end_date):
        """Filter data by date range"""
        try:
            
            # Convert date columns to datetime with specific format if not already done
            if 'Test Date Time' in self.data.columns and not pd.api.types.is_datetime64_any_dtype(self.data['Test Date Time']):
                self.data['Test Date Time'] = pd.to_datetime(self.data['Test Date Time'], format="%m/%d/%Y %I:%M:%S %p", errors='coerce')
            
            # Ensure start_date and end_date are datetime objects and at month boundaries
            if isinstance(start_date, str):
                start_date = pd.to_datetime(start_date)
            if isinstance(end_date, str):
                end_date = pd.to_datetime(end_date)
            
            # Ensure start date is at the beginning of a month
            start_date = start_date.replace(day=1)
            
            # If start date is mid-month, move to the first of the next month
            if start_date.day > 1:
                start_date = (start_date + pd.DateOffset(months=1)).replace(day=1)
            
            # Create datetime objects with specific times
            start_datetime = datetime.combine(start_date, time(0, 0, 0))  # Start of day
            end_datetime = datetime.combine(end_date, time(23, 59, 59, 999999))  # End of day
            
            # Filter data
            filtered_data = self.data[(self.data['Test Date Time'] >= start_datetime) & 
                                     (self.data['Test Date Time'] <= end_datetime)]
            
            # Log the date range in the filtered data
            if not filtered_data.empty:
                min_date = filtered_data['Test Date Time'].min()
                max_date = filtered_data['Test Date Time'].max()
            else:
                logging.warning("No data after date filtering")
            
            self.data = filtered_data
            return filtered_data
            
        except Exception as e:
            logging.error(f"Error filtering data by date range: {str(e)}")
            self.data = pd.DataFrame()  # Set to empty dataframe on error
            return pd.DataFrame()
        
    def process_data(self, start_date=None, end_date=None):
        """
        Process the RunLog data and calculate total tests and retests
        """
        try:
            
            # Load the data
            success = self.load_data()
            if not success:
                logging.warning("No data loaded from RunLog.csv, returning empty DataFrame")
                return pd.DataFrame()
            
            if self.data is None or self.data.empty:
                logging.warning("No data loaded from RunLog.csv")
                return pd.DataFrame()
                
            
            # Filter by date range if provided
            if start_date and end_date:
                filtered_data = self.filter_by_date_range(start_date, end_date)
                if filtered_data.empty:
                    logging.warning("No data after date filtering")
                    return pd.DataFrame()
                df = filtered_data
            else:
                df = self.data.copy()
            
            # Calculate retests
            df = self.calculate_retests(df)
            
            # Group by StageSerialNumber and calculate totals
            grouped_data = df.groupby('Stage Serial Number').agg({
                'Total Tests': 'sum',
                'Retests': 'sum',
                'Test Date Time': ['min', 'max'],
                'User Name': 'first',
                'Part Number': 'first',
                'Sales Order Number': 'first'
            }).reset_index()
            
            # Flatten column names
            grouped_data.columns = ['StageSerialNumber', 'TotalTests', 'Retests', 
                                  'FirstTestDateTime', 'LastTestDateTime', 'UserName', 
                                  'PartNumber', 'SalesOrderNumber']
            
            return grouped_data
            
        except Exception as e:
            logging.error(f"Error processing RunLog data: {str(e)}")
            return pd.DataFrame()
            
    def calculate_retests(self, df):
        """
        Calculate retests based on chronological appearance of test names
        This matches the logic in BigQuery SQL:
        - First time a test name appears for a stage = not a retest
        - Any subsequent instances of that test name for that stage = retests
        - All tests with identical Test Date Time are counted as a single retest
        """
        try:
            
            # Initialize Total Tests and Retests columns
            df['Total Tests'] = 1  # Each row represents one test
            df['Retests'] = 0
            
            # Check if we have the necessary columns - FIXED STATEMENT TO AVOID SERIES AMBIGUITY
            required_cols = ['Stage Serial Number', 'Test Name', 'Test Date Time']
            if all(col in df.columns for col in required_cols):
                # Convert Test Date Time to datetime if not already
                df['Test Date Time'] = pd.to_datetime(df['Test Date Time'])
                
                # Process each stage separately
                all_stages = df['Stage Serial Number'].unique()
                
                # For tracking progress on large datasets
                total_retests = 0
                
                for stage in all_stages:
                    # Get data for this stage
                    stage_data = df[df['Stage Serial Number'] == stage].copy()
                    
                    # Sort by test date time
                    stage_data = stage_data.sort_values('Test Date Time')
                    
                    # Find first occurrence of each test name for this stage
                    test_first_occurrence = {}
                    
                    # Track unique retest timestamps to match COUNT(DISTINCT) logic
                    retest_timestamps = set()
                    
                    for idx, row in stage_data.iterrows():
                        test_name = row['Test Name']
                        test_time = row['Test Date Time']
                        
                        if test_name not in test_first_occurrence:
                            # First time seeing this test name
                            test_first_occurrence[test_name] = test_time
                            # Not a retest
                            df.loc[idx, 'Retests'] = 0
                        else:
                            # We've seen this test name before
                            # It's a retest if it happened after the first occurrence
                            if test_time > test_first_occurrence[test_name]:
                                df.loc[idx, 'Retests'] = 1
                                # Add the timestamp to our set of retest timestamps
                                retest_timestamps.add(test_time)
                    
                    # Count unique timestamps as retests (matching COUNT DISTINCT in SQL)
                    stage_retests = len(retest_timestamps)
                    total_retests += stage_retests
                    
            else:
                missing_cols = []
                for col in required_cols:
                    if col not in df.columns:
                        missing_cols.append(col)
                logging.warning(f"Missing required columns for retest calculation: {', '.join(missing_cols)}")
            
            return df
            
        except Exception as e:
            logging.error(f"Error calculating retests: {str(e)}")
            return df 