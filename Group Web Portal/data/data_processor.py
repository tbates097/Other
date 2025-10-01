import pandas as pd
from datetime import datetime
import logging
import traceback
import os
import numpy as np
import json
import re

# Import your clients
from data.bigquery_client import BigQueryClient
from data.runlog_processor import RunLogProcessor
from data.department_config import normalize_username



PRODUCT_SPECS_FILE = 'Product Specs_CMP.json'

def load_part_mapping(filepath):
    """Load and create part number mapping dictionary"""
    try:
        with open(filepath, 'r') as f:
            specs = json.load(f)
            
        # Create mapping dictionary based on base models
        part_mapping = {}
        for base_model in specs.keys():
            # Create regex pattern to match base model at start of part number
            pattern = f"^{base_model}.*"
            part_mapping[pattern] = base_model
            
        return part_mapping

    except Exception as e:
        print(f"Error loading part mapping: {e}")
        return None

def map_part_number(part_num, mapping, part_desc=None):
    """
    Map a part number to its base model
    Special handling for PM100 parts - uses first 8 chars of part description
    """
    # Special handling for PM100 parts
    if part_num.startswith('PM100') and part_desc:
        return part_desc[:8]  # Return first 8 characters of description
        
    # Standard mapping for other parts
    for pattern, base_model in mapping.items():
        if re.match(pattern, part_num):
            return base_model
    return None

def load_and_prepare_data(start_date, end_date, department='MET', query_type='default', bq_client=None):
    """
    Load and prepare data based on department.
    Returns the appropriate dataset for the department dashboard.
    """
    try:
        
        # Call the appropriate processing function based on department
        if department == 'CMP':
            return load_and_prepare_cmp_data(start_date, end_date, query_type, bq_client)
        else:  # MET
            return load_and_prepare_metrology_data(start_date, end_date, query_type, bq_client)
    
    except Exception as e:
        logging.error(f"Error loading shared data: {str(e)}\n{traceback.format_exc()}")
        return None

def load_and_prepare_metrology_data(start_date, end_date, query_type='default', bq_client=None):
    """
    Load and prepare data from BigQuery and RunLog sources for Metrology.
    
    Args:
        start_date (str): Start date in YYYY-MM-DD format
        end_date (str): End date in YYYY-MM-DD format
        query_type (str): Type of query to execute ('default', 'indirect', 'oob', 'prd')
    """
    try:
        # Format dates consistently for BigQuery
        formatted_start = start_date.strftime('%Y-%m-%d') if isinstance(start_date, datetime) else start_date
        formatted_end = end_date.strftime('%Y-%m-%d') if isinstance(end_date, datetime) else end_date
        
        # Get data from BigQuery
        bigquery_data = pd.DataFrame(bq_client.get_query_results(
            start_date=formatted_start,
            end_date=formatted_end
        ))
        
        # Handle special query types
        if query_type in ['indirect', 'oob', 'prd', 'dep_oob', 'dep_prd']:
            if bigquery_data.empty:
                logging.warning(f"No {query_type} data found in the selected date range")
                return None
            
            # Define required columns based on query type
            if query_type == 'indirect':
                required_cols = ['LaborMonth', 'Name', 'IndividualMonthlyTotalHours', 'GroupAverageMonthlyHours']
            elif query_type == 'prd':  # Both OOB and PRD use the same column structure
                required_cols = ['created', 'issue', 'Jobs', 'ResponsibleEmpName', 'description']
            elif query_type == 'oob':
                required_cols = ['created', 'issue', 'SalesOrderNos', 'ResponsibleEmpName', 'description']
            elif query_type =='dep_oob':
                required_cols = ['created', 'issue', 'ResponsibleDept', 'ResponsibleEmpName', 'description']
            elif query_type == 'dep_prd':
                required_cols = ['created', 'issue', 'Jobs', 'ResponsibleEmpName', 'component', 'description']
            # Validate columns
            missing_cols = [col for col in required_cols if col not in bigquery_data.columns]
            if missing_cols:
                logging.error(f"Missing required columns for {query_type} data: {missing_cols}")
                return None
            
            # Process based on query type
            if query_type == 'indirect':
                # Convert LaborMonth to datetime if it's not already
                if not pd.api.types.is_datetime64_any_dtype(bigquery_data['LaborMonth']):
                    bigquery_data['LaborMonth'] = pd.to_datetime(bigquery_data['LaborMonth'])
                    
                # Ensure numeric columns
                numeric_cols = ['IndividualMonthlyTotalHours', 'GroupAverageMonthlyHours']
                for col in numeric_cols:
                    bigquery_data[col] = pd.to_numeric(bigquery_data[col], errors='coerce').fillna(0)
            else:  # oob or prd
                # Convert created to datetime if it's not already
                if not pd.api.types.is_datetime64_any_dtype(bigquery_data['created']):
                    bigquery_data['created'] = pd.to_datetime(bigquery_data['created'])
                    
                # Normalize employee names to match other data
                bigquery_data['ResponsibleEmpName'] = bigquery_data['ResponsibleEmpName'].apply(normalize_username)
            
            return bigquery_data
            
        # For default query type, continue with existing logic
        runlog_processor = RunLogProcessor(use_local_file=True)
        runlog_data = runlog_processor.process_data(start_date, end_date)
        
        # Check if we have data to process
        if bigquery_data.empty:
            logging.warning("No data found in the selected date range")
            return None
            
        # Check for required columns
        if 'StageSerialNumber' not in bigquery_data.columns:
            logging.error("Required column 'StageSerialNumber' not found in data")
            return None
            
        # Merge the data by adding TotalTests and Retests for matching StageSerialNumbers
        bigquery_data.set_index('StageSerialNumber', inplace=True)
        
        # Only process RunLog data if it's not empty and has required columns
        if not runlog_data.empty and 'StageSerialNumber' in runlog_data.columns:
            runlog_data.set_index('StageSerialNumber', inplace=True)

        # Add TotalTests and Retests from RunLog to BigQuery data if the columns exist
        for col in ['TotalTests', 'Retests']:
            if col in bigquery_data.columns and col in runlog_data.columns:
               
                # Convert to numeric if needed
                if not pd.api.types.is_numeric_dtype(bigquery_data[col]):
                    bigquery_data[col] = pd.to_numeric(bigquery_data[col], errors='coerce')
                if not pd.api.types.is_numeric_dtype(runlog_data[col]):
                    runlog_data[col] = pd.to_numeric(runlog_data[col], errors='coerce')
                
                # Fill any NaN values with 0
                bigquery_data[col] = bigquery_data[col].fillna(0)
                runlog_data[col] = runlog_data[col].fillna(0)
                
                # FIXED: Use update() instead of direct addition to preserve values
                # First create a copy of the column to preserve the original values
                orig_values = bigquery_data[col].copy()
                
                # Add the RunLog values where indexes match
                shared_indexes = bigquery_data.index.intersection(runlog_data.index)
                if not shared_indexes.empty:
                    for idx in shared_indexes:
                        bigquery_data.loc[idx, col] = bigquery_data.loc[idx, col] + runlog_data.loc[idx, col]
                
                # Verify we didn't lose values for indexes that weren't in RunLog
                for idx in bigquery_data.index.difference(shared_indexes):
                    if pd.isna(bigquery_data.loc[idx, col]) and not pd.isna(orig_values.loc[idx]):
                        bigquery_data.loc[idx, col] = orig_values.loc[idx]
                
        # Reset index to get StageSerialNumber back as a column
        combined_data = bigquery_data.reset_index()
        
        # Normalize usernames and part numbers immediately after merging
        combined_data['NormalizedUserName'] = combined_data['UserName'].apply(normalize_username)
        if 'PartNumber' in combined_data.columns:
            combined_data['NormalizedPartNumber'] = combined_data['PartNumber'].apply(normalize_part_number)
        
        # Add Date column from FirstTestDateTime if it exists
        if 'FirstTestDateTime' in combined_data.columns:
            combined_data['Date'] = pd.to_datetime(combined_data['FirstTestDateTime']).dt.date
        
        # Convert InvoiceAmount to numeric if it exists
        if 'InvoiceAmount' in combined_data.columns:
            combined_data['InvoiceAmount'] = pd.to_numeric(combined_data['InvoiceAmount'], errors='coerce').fillna(0)
        
        return combined_data
    
    except Exception as e:
        logging.error(f"Error loading metrology data: {str(e)}\n{traceback.format_exc()}")
        return None

def load_and_prepare_cmp_data(start_date, end_date, query_type='default', bq_client=None):
    """
    Load and prepare data from BigQuery for CMP department.
    """
    try:
        # Get data from BigQuery
        bigquery_data = pd.DataFrame(bq_client.get_query_results(
            start_date=start_date.strftime('%Y-%m-%d'),
            end_date=end_date.strftime('%Y-%m-%d')
        ))
        
        # Check if we have data to process
        if bigquery_data.empty:
            logging.warning("No CMP data found in the selected date range")
            return None
            
        # Process CMP-specific data
        # Expected columns from the new base query
        expected_cols = ['Name', 'JobNum', 'OprSeq', 'BasePartNum', 'PartDescription',
                         'ProdStandard', 'ProdQty', 'LaborHrs', 'StartDate', 'OpDesc']
        # Include FullPartNum if selected in SQL
        if 'FullPartNum' in bigquery_data.columns: expected_cols.append('FullPartNum')
        # Include LaborDate if selected in SQL
        if 'LaborDate' in bigquery_data.columns: expected_cols.append('LaborDate')

        numeric_cols = ['OprSeq', 'ProdStandard', 'ProdQty', 'LaborHrs']

        # Basic Cleaning Example (adapt as needed)
        missing_cols = [col for col in expected_cols if col not in bigquery_data.columns]
        if missing_cols:
            print(f"Warning: Missing expected columns: {missing_cols}")

        bigquery_data.replace(["", "NULL", "None", "null"], np.nan, inplace=True)
        for col in numeric_cols:
             if col in bigquery_data.columns:
                bigquery_data[col] = pd.to_numeric(bigquery_data[col], errors='coerce')

        # Drop rows essential for analysis if null after conversion
        essential_cols = ['Name', 'JobNum', 'OprSeq', 'BasePartNum', 'PartDescription',
                          'ProdStandard', 'ProdQty', 'LaborHrs', 'StartDate']
        original_rows = len(bigquery_data)
        bigquery_data.dropna(subset=essential_cols, inplace=True)
        if len(bigquery_data) < original_rows:
             print(f"Dropped {original_rows - len(bigquery_data)} rows with missing essential data.")

        # Further filtering based on SQL WHERE clauses (redundant but safe)
        bigquery_data = bigquery_data[bigquery_data['ProdQty'] > 0]
        bigquery_data = bigquery_data[bigquery_data['ProdStandard'] > 0]
        bigquery_data = bigquery_data[bigquery_data['LaborHrs'] >= 0] # Allow zero hours reported, but filter negative

        # Ensure correct types for keys / categorical data AFTER cleaning/dropping
        if not bigquery_data.empty:
            bigquery_data['OprSeq'] = bigquery_data['OprSeq'].astype(int).astype(str)
            bigquery_data['JobNum'] = bigquery_data['JobNum'].astype(str)
            bigquery_data['BasePartNum'] = bigquery_data['BasePartNum'].astype(str)
            bigquery_data['PartDescription'] = bigquery_data['PartDescription'].astype(str)
            bigquery_data['Name'] = bigquery_data['Name'].astype(str)
            bigquery_data['StartDate'] = pd.to_datetime(bigquery_data['StartDate'], errors='coerce')
        else:
             print("DataFrame became empty after cleaning/dropping rows.")
             return None

        try:
            # Load part mapping
            part_mapping = load_part_mapping(PRODUCT_SPECS_FILE)
            if part_mapping:
                # Add normalized part numbers column using the mapping function with part description
                bigquery_data['NormalizedPartNum'] = bigquery_data.apply(
                    lambda row: map_part_number(
                        row['BasePartNum'], 
                        part_mapping, 
                        row['PartDescription']
                    ), 
                    axis=1
                )
                # Calculate stats before filtering
                total_rows = len(bigquery_data)
                mapped_count = bigquery_data['NormalizedPartNum'].notna().sum()
                unmapped_count = total_rows - mapped_count
                
                # Get unmapped parts with their descriptions and Job/Op info
                unmapped_df = bigquery_data[bigquery_data['NormalizedPartNum'].isna()][
                    ['BasePartNum', 'PartDescription', 'JobNum', 'OprSeq', 'OpDesc', 'ProdQty']
                ].drop_duplicates()
                
                # Write unmapped parts to log file
                log_file = 'unmapped_parts.log'
                with open(log_file, 'w') as f:
                    f.write(f"Unmapped Part Numbers Report\n")
                    f.write(f"Generated on: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write(f"\nTotal Parts: {total_rows}")
                    f.write(f"\nMapped Parts: {mapped_count}")
                    f.write(f"\nUnmapped Parts: {unmapped_count}\n")
                    f.write("\nUnique Unmapped Part Numbers:\n")
                    f.write("=" * 140 + "\n")  # Increased width for new column
                    f.write("Part Number\tDescription\tJob Number\tOperation\tOp Description\tQuantity\n")
                    f.write("-" * 140 + "\n")  # Increased width for new column
                    for _, row in unmapped_df.iterrows():
                        f.write(f"{row['BasePartNum']}\t{row['PartDescription']}\t{row['JobNum']}\t{row['OprSeq']}\t{row['OpDesc']}\t{int(row['ProdQty'])}\n")
                
        except Exception as e:
            print(f"Error applying part number mapping: {e}")
            return None

        bigquery_data.info()
        return bigquery_data
    
    except Exception as e:
        logging.error(f"Error loading CMP data: {str(e)}\n{traceback.format_exc()}")
        return None

def normalize_part_number(part_number):
    """Normalize a part number to standard format"""
    if part_number is None:
        return None
    try:
        # Convert to string first to handle any non-string inputs
        part_number_str = str(part_number)
        # Remove special characters and convert to uppercase
        return re.sub(r'[^A-Za-z0-9]', '', part_number_str).upper()
    except Exception:
        return None