from google.cloud import bigquery
import pandas as pd

def query_bigquery(project_id, query):
    """
    Executes a BigQuery query and returns the results as a pandas DataFrame.
    Uses Application Default Credentials (your user account).

    Args:
        project_id: The ID of your Google Cloud project.
        query: The SQL query to execute.

    Returns:
        A pandas DataFrame containing the query results.
        Returns None on error.
    """
    try:
        print("Initializing BigQuery client...")
        client = bigquery.Client(project=project_id)
        
        print("Executing query...")
        query_job = client.query(query)
        
        # Wait for query to complete
        results = query_job.result()
        
        # Convert to pandas DataFrame
        df = results.to_dataframe()
        
        return df

    except Exception as e:
        print(f"An error occurred: {e}")
        return None

def test_bigquery_connection():
    """Test basic BigQuery connectivity and querying"""
    project_id = "manufacturing-393214"  # Your project ID
    
    # Your specific query
    query = """
    SELECT DISTINCT
t1.Company,
t1.JobNum,
t1.OrderNum,
t2.InvoiceAmt,
t3.OprSeq,
t3.ResourceID,
t3.EmployeeNum,
t3.ResourceGrpID,
t3.ChangedBy
FROM `warehouse-363320.Epicor10Replication.JobProd` AS t1
JOIN `warehouse-363320.Epicor10Replication.InvcHead` AS t2 
  ON t1.Company = t2.Company
  AND t1.OrderNum = t2.OrderNum
JOIN `warehouse-363320.Epicor10Replication.LaborDtl` AS t3
  ON t1.Company = t3.Company
  AND t1.JobNum = t3.JobNum
WHERE t2.OrderNum = 641494
  AND t3.ResourceGrpID = 'M-ME'
  AND t3.ChangedBy = 'atempalski'

LIMIT 1000
    """
    
    df = query_bigquery(project_id, query)
    
    if df is not None:
        print("\nQuery Results:")
        print(df)
        
        print("\nBasic Stats:")
        print(f"Total number of records: {len(df)}")
        print(f"Unique reporters: {df['reporter'].nunique()}")
        print(f"Unique assignees: {df['assignee'].nunique()}")
        return True
    else:
        return False

if __name__ == "__main__":
    print("Testing BigQuery Connection...")
    success = test_bigquery_connection()
    
    if success:
        print("\nBigQuery connection test successful!")
    else:
        print("\nBigQuery connection test failed!")