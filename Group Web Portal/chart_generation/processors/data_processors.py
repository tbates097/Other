"""
Data Processors for Chart Generation

Contains all data preparation functions that were previously in generate_department_charts.py.
These functions handle specific data transformations needed for different chart types.
"""

import logging
import pandas as pd
import traceback
from data.department_config import (
    DEPARTMENT_CONFIG, 
    get_group_members, 
    normalize_username
)


def prepare_job_count_data(df, department_id, user_name=None):
    """
    Prepare data specifically for job count analysis.
    """
    try:
        # Convert Date back to datetime if it exists
        if 'Date' in df.columns and isinstance(df['Date'].iloc[0], str):
            df['Date'] = pd.to_datetime(df['Date']).dt.date
            
        # Get department config
        dept_config = DEPARTMENT_CONFIG.get(department_id)
        if not dept_config:
            logging.error(f"Unknown department: {department_id}")
            return None
            
        # Ensure NormalizedUserName exists
        if 'NormalizedUserName' not in df.columns:
            df['NormalizedUserName'] = df['UserName'].apply(normalize_username)
            
        # Get group members
        group_list = get_group_members(department_id)
        group_users = [x.strip("' ") for x in group_list.strip('()').split(',')]
        
        # Filter by group members
        before_filter = len(df)
        df = df[df['NormalizedUserName'].isin(group_users)]
        
        # Apply user filter if provided
        if user_name:
            df = df[df['NormalizedUserName'] == normalize_username(user_name)]
            
        # Check if we have data after filtering
        if df.empty:
            logging.error(f"No data found for {department_id} department{' and ' + user_name if user_name else ''}")
            return None
            
        # Prepare job count data
        if 'InvoiceAmount' in df.columns:
            # First group by Date and SalesOrderNumber to get unique invoice amounts
            invoice_data = df.groupby(['Date', 'SalesOrderNumber'])['InvoiceAmount'].first().reset_index()
            # Then sum by Date
            invoice_data = invoice_data.groupby('Date')['InvoiceAmount'].sum().reset_index()
            
            job_count_data = df.groupby('Date')['SalesOrderNumber'].nunique().reset_index()
            job_count_data.columns = ['Date', 'Unique Jobs']
            
            # Merge job count data with invoice amount data
            job_count_data = pd.merge(job_count_data, invoice_data, on='Date', how='left')
            job_count_data['InvoiceAmount'] = job_count_data['InvoiceAmount'].fillna(0)
        else:
            # Original behavior if InvoiceAmount isn't available
            job_count_data = df.groupby('Date')['SalesOrderNumber'].nunique().reset_index()
            job_count_data.columns = ['Date', 'Unique Jobs']
            
        return job_count_data
        
    except Exception as e:
        logging.error(f"Error in prepare_job_count_data: {str(e)}\n{traceback.format_exc()}")
        return None


def prepare_efficiency_data(df, department_id):
    """
    Minimal data preparation before sending to plot_user_efficiency_analysis.
    The data is already department-specific from BigQuery.
    """
    try:
        if df is None or df.empty:
            logging.error("No data provided to prepare_efficiency_data")
            return None
            
        # Get department config for the name
        dept_config = DEPARTMENT_CONFIG.get(department_id)
        if not dept_config:
            logging.error(f"Unknown department: {department_id}")
            return None
            
        # Ensure NormalizedUserName exists
        if 'NormalizedUserName' not in df.columns:
            df['NormalizedUserName'] = df['UserName'].apply(normalize_username)
            
        # Get group members
        group_list = get_group_members(department_id)
        group_users = [x.strip("' ") for x in group_list.strip('()').split(',')]
        
        # Filter by group members
        before_filter = len(df)
        df = df[df['NormalizedUserName'].isin(group_users)]
        
        return df
        
    except Exception as e:
        logging.error(f"Error in prepare_efficiency_data: {str(e)}\n{traceback.format_exc()}")
        return None


def prepare_serial_number_data(df, department_id=None, filter_type='None', filter_value=''):
    """
    Prepare data specifically for serial number analysis.
    
    Args:
        df: DataFrame containing the data
        department_id: Optional department ID for filtering
        filter_type: Type of filter to apply ('None', 'Part Number', 'User Name', 'Group Name')
        filter_value: Value to filter by
    """
    try:
        # Make a copy to avoid modifying original
        df = df.copy()
        
        # Always filter out unknown values first
        df = df[df['StageSerialNumber'] != 'Unknown']
        df = df[df['StageSerialNumber'].notna()]
        
        # Log column detection
        serial_cols = [col for col in df.columns if 'serial' in col.lower()]
            
        test_cols = [col for col in df.columns if 'test' in col.lower()]
            
        # Handle serial number column
        if 'StageSerialNumber' not in df.columns:
            if 'SerialNumber' in df.columns:
                df = df.rename(columns={'SerialNumber': 'StageSerialNumber'})
            else:
                serial_cols = [col for col in df.columns if 'serial' in col.lower()]
                if serial_cols:
                    df = df.rename(columns={serial_cols[0]: 'StageSerialNumber'})
                else:
                    df['StageSerialNumber'] = [f"Item_{i}" for i in range(len(df))]

        # Handle Total Tests column
        if 'Total Tests' not in df.columns:
            if 'TotalTests' in df.columns:
                df = df.rename(columns={'TotalTests': 'Total Tests'})
            else:
                test_count_cols = [col for col in df.columns if 'test' in col.lower() and df[col].dtype in [int, float, 'int64', 'float64']]
                if test_count_cols:
                    df = df.rename(columns={test_count_cols[0]: 'Total Tests'})
                else:
                    df['Total Tests'] = 1
        
        # Log sample data for debugging
        if len(df) > 0:
            sample_cols = ['StageSerialNumber', 'Total Tests'] + [c for c in df.columns if c not in ['StageSerialNumber', 'Total Tests']][:5]
            
        # Apply filters based on filter_type
        if filter_type != 'None' and filter_value:
            
            if filter_type == 'User Name':
                # Add NormalizedUserName field if needed
                if 'NormalizedUserName' not in df.columns:
                    df['NormalizedUserName'] = df['UserName'].apply(normalize_username)
                    
                # Filter by specific user name (exact match)
                df = df[df['NormalizedUserName'] == normalize_username(filter_value)]
            
            elif filter_type == 'Group Name' and filter_value:
                # Get department config
                dept_config = DEPARTMENT_CONFIG.get(department_id)
                if not dept_config:
                    logging.error(f"Unknown department: {department_id}")
                    return None
                    
                # Add NormalizedUserName if needed
                if 'NormalizedUserName' not in df.columns:
                    df['NormalizedUserName'] = df['UserName'].apply(normalize_username)
                    
                # Get group members
                group_list = get_group_members(department_id)
                group_users = [x.strip("' ") for x in group_list.strip('()').split(',')]
                
                # Filter by group members
                before_filter = len(df)
                df = df[df['NormalizedUserName'].isin(group_users)]
        
        # Check if we have any data after filtering
        if df.empty:
            logging.error("No data found matching the selected filters")
            return None

        return df

    except Exception as e:
        logging.error(f"Error in prepare_serial_number_data: {str(e)}\n{traceback.format_exc()}")
        return None
