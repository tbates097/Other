import pandas as pd
import logging
import os
import tkinter as tk
from tkinter import filedialog, ttk, messagebox
from datetime import datetime, timedelta, time

# Function to get output directory
def get_output_directory(subfolder=""):
    """
    Get the output directory path in the user's profile folder and create it if it doesn't exist.
    
    Args:
        subfolder (str): Optional subfolder to create within the main output directory
        
    Returns:
        str: Path to the output directory
    """
    # Get user profile directory
    user_profile = os.environ.get('USERPROFILE')
    
    # Create main output directory
    output_dir = os.path.join(user_profile, "MetrologyDatabaseTool")
    os.makedirs(output_dir, exist_ok=True)
    
    # If subfolder is specified, create it within the main directory
    if subfolder:
        output_dir = os.path.join(output_dir, subfolder)
        os.makedirs(output_dir, exist_ok=True)
    
    return output_dir

# Configure logging
def configure_logging():
    """Configure logging to output messages to both a log file and console."""
    # Create Logs directory if it doesn't exist
    logs_dir = get_output_directory("Logs")
    
    # Create a unique log file name based on current date and time
    log_filename = os.path.join(logs_dir, f"user_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
    
    # Configure file handler
    file_handler = logging.FileHandler(log_filename)
    file_handler.setLevel(logging.INFO)
    
    # Configure console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    
    # Create formatter and add it to the handlers
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)
    
    # Get the root logger and set its level
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    
    # Remove any existing handlers and add our new ones
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)
    
    logging.info("=== Single User Analysis Tool Log ===")
    logging.info(f"Log file: {log_filename}")
    logging.info(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    return log_filename

def load_and_prepare_data(file_path):
    """Load and prepare data from CSV file."""
    logging.info(f"Loading data from {file_path}...")
    
    try:
        # Read the CSV file
        data = pd.read_csv(file_path, encoding='utf-8')
        
        # Convert date columns to datetime
        data['Test Date Time'] = pd.to_datetime(data['Test Date Time'], format="%m/%d/%Y %H:%M", errors='coerce')
        
        # Sort by Test Date Time
        data = data.sort_values('Test Date Time')
        
        # Create Part Number Prefix column if it doesn't exist
        if 'Part Number Prefix' not in data.columns:
            data['Part Number Prefix'] = data['Part Number'].str.split('-').str[0]
        
        # Handle Sales Order Number - use Custom Identifier if Sales Order Number is empty
        data['Effective SO'] = data['Sales Order Number'].copy()
        mask = data['Effective SO'].isna() | (data['Effective SO'] == '')
        if 'Custom Identifier' in data.columns:
            data.loc[mask, 'Effective SO'] = data.loc[mask, 'Custom Identifier']
            logging.info(f"Used Custom Identifier for {mask.sum()} records with empty Sales Order Number")
        
        # Create Sales Order Prefix column
        data['Sales Order Prefix'] = data['Effective SO'].str[:6]
        
        # Normalize User Names - create a standardized version for internal use
        data['User Name Lower'] = data['User Name'].str.lower()
        
        # Count unique users after normalization
        original_user_count = data['User Name'].nunique()
        normalized_user_count = data['User Name Lower'].nunique()
        
        if original_user_count > normalized_user_count:
            logging.info(f"Normalized {original_user_count} usernames to {normalized_user_count} unique users")
        
        logging.info(f"Successfully loaded {len(data)} records")
        return data
    
    except Exception as e:
        logging.error(f"Error loading data: {str(e)}")
        raise

def calculate_business_hours(start, end, business_start=time(7, 0), business_end=time(15, 0)):
    """Calculate business hours between two datetime objects."""
    total_time = timedelta(0)
    current = start
    
    while current.date() <= end.date():
        if current.weekday() >= 5:  # Skip weekends
            current = pd.Timestamp.combine(current.date() + pd.Timedelta(days=1), business_start)
            continue
        
        business_start_datetime = pd.Timestamp.combine(current.date(), business_start)
        business_end_datetime = pd.Timestamp.combine(current.date(), business_end)
        
        overlap_start = max(current, business_start_datetime)
        overlap_end = min(end, business_end_datetime)
        
        if overlap_start < overlap_end:
            total_time += overlap_end - overlap_start
        
        # Move to next day
        current = pd.Timestamp.combine(current.date() + pd.Timedelta(days=1), business_start)
    
    return total_time

def calculate_retests(user_data):
    """
    Calculate retests for a user's data based on application type.
    
    For Linear Calibrator:
    - First occurrence of each test type (accuracy, flatness, straightness) = first test
    - Any subsequent occurrence of these test types = retest
    
    For Linear Calibrator 6D:
    - All tests with same Test Date Time = 1 test
    - Subsequent occurrences of these test groups = retests
    
    For Linear Calibrator 2D:
    - First occurrence of both Accuracy-1DXY and Straightness-1DXY = first tests
    - First occurrence of Repeat2D = first test
    - Any subsequent occurrences of these test names = retests
    - Accuracy-2DXY is treated same as Accuracy-1DXY
    """
    # Initialize dictionary to store retests by stage
    retests_by_stage = {}
    
    # Define test types for Linear Calibrator
    lc_test_types = ['accuracy', 'flatness', 'straightness']
    
    # Define test types for Linear Calibrator 2D
    lc2d_test_types = {
        'basic': ['accuracy-1dxy', 'accuracy-2dxy', 'straightness-1dxy'],
        'repeat': ['repeat2d']
    }
    
    # Track application type counts
    app_counts = {
        'Linear Calibrator': 0,
        'Linear Calibrator 2D': 0,
        'Linear Calibrator 6D': 0,
        'Other': 0
    }
    
    # Track total retests by application type
    total_retests_by_app = {
        'Linear Calibrator': 0,
        'Linear Calibrator 2D': 0,
        'Linear Calibrator 6D': 0,
        'Other': 0
    }
    
    # Process each stage separately
    for stage, stage_data in user_data.groupby('Stage Serial Number'):
        # Handle Linear Calibrator 2D
        lc2d_data = stage_data[stage_data['Application Name'] == 'Linear Calibrator 2D']
        if not lc2d_data.empty:
            app_counts['Linear Calibrator 2D'] += 1
            # Sort by Test Date Time to ensure chronological order
            lc2d_data = lc2d_data.sort_values('Test Date Time')
            
            # Track first occurrences of test types
            first_occurrences = {'basic': False, 'repeat': False}
            retests = 0
            
            # Process each test chronologically
            for _, test in lc2d_data.iterrows():
                test_name = test['Test Name'].lower()
                
                # Check if it's a basic test type
                if test_name in lc2d_test_types['basic']:
                    if not first_occurrences['basic']:
                        # First occurrence of a basic test
                        first_occurrences['basic'] = True
                    else:
                        # This is a retest
                        retests += 1
                
                # Check if it's a repeat test
                elif test_name in lc2d_test_types['repeat']:
                    if not first_occurrences['repeat']:
                        # First occurrence of a repeat test
                        first_occurrences['repeat'] = True
                    else:
                        # This is a retest
                        retests += 1
            
            retests_by_stage[stage] = retests
            total_retests_by_app['Linear Calibrator 2D'] += retests
            continue
            
        # Handle Linear Calibrator
        lc_data = stage_data[stage_data['Application Name'] == 'Linear Calibrator']
        if not lc_data.empty:
            app_counts['Linear Calibrator'] += 1
            # Sort by Test Date Time to ensure chronological order
            lc_data = lc_data.sort_values('Test Date Time')
            
            # Track first occurrence of each test type
            first_occurrences = {}
            retests = 0
            
            # Process each test chronologically
            for _, test in lc_data.iterrows():
                test_name = test['Test Name'].lower()
                if test_name in lc_test_types:
                    if test_name not in first_occurrences:
                        # First occurrence of this test type
                        first_occurrences[test_name] = test['Test Date Time']
                    else:
                        # This is a retest
                        retests += 1
            
            retests_by_stage[stage] = retests
            total_retests_by_app['Linear Calibrator'] += retests
            continue
            
        # Handle Linear Calibrator 6D
        lcd_data = stage_data[stage_data['Application Name'] == 'Linear Calibrator 6D']
        if not lcd_data.empty:
            app_counts['Linear Calibrator 6D'] += 1
            # Get unique Test Date Times for this stage's LCD tests
            unique_test_times = lcd_data['Test Date Time'].unique()
            # First occurrence is a test, rest are retests
            retests = len(unique_test_times) - 1
            retests_by_stage[stage] = retests
            total_retests_by_app['Linear Calibrator 6D'] += retests
            continue
            
        # Handle other application types
        app_counts['Other'] += 1
    
    # Convert dictionary to Series
    retests_series = pd.Series(retests_by_stage)
    
    # Calculate total retests
    total_retests = sum(retests_series)
    
    return retests_series, app_counts, total_retests_by_app, total_retests

def analyze_user(data, username):
    """Perform comprehensive analysis for a single user."""
    # Normalize username to lowercase for comparison
    username_lower = username.lower()
    
    # Filter data for the specified user (case-insensitive)
    user_data = data[data['User Name'].str.lower() == username_lower]
    
    if user_data.empty:
        logging.error(f"No data found for user: {username}")
        return None
    
    # Get the actual user name with correct case from the data
    actual_username = user_data['User Name'].iloc[0]
    
    logging.info(f"\n=== Analysis for User: {actual_username} ===")
    logging.info(f"Note: User name normalized to '{username_lower}' for analysis")
    
    # Basic metrics
    total_tests = len(user_data)
    unique_stages = user_data['Stage Serial Number'].nunique()
    unique_sos = user_data['Effective SO'].nunique()
    first_test = user_data['Test Date Time'].min()
    last_test = user_data['Test Date Time'].max()
    time_span_days = (last_test - first_test).days
    
    logging.info(f"Time span: {first_test.date()} to {last_test.date()} ({time_span_days} days)")
    logging.info(f"Total tests: {total_tests}")
    logging.info(f"Unique stages: {unique_stages}")
    logging.info(f"Unique sales orders: {unique_sos}")
    
    # Calculate business hours
    total_business_hours = calculate_business_hours(first_test, last_test).total_seconds() / 3600
    logging.info(f"Total business hours in date range: {total_business_hours:.1f} hours")
    
    # Calculate retests
    retests_series, app_counts, retests_by_app, total_retests = calculate_retests(user_data)
    
    # Retest metrics
    retest_rate = total_retests / total_tests if total_tests > 0 else 0
    retests_per_stage = total_retests / unique_stages if unique_stages > 0 else 0
    
    logging.info(f"\nRetest Analysis:")
    logging.info(f"Total retests: {total_retests} ({retest_rate:.1%} of all tests)")
    logging.info(f"Retests per stage: {retests_per_stage:.2f}")
    
    # Application type breakdown
    logging.info(f"\nApplication Type Breakdown:")
    for app_type, count in app_counts.items():
        if count > 0:
            app_data = user_data[user_data['Application Name'] == app_type]
            app_tests = len(app_data)
            app_retests = retests_by_app[app_type]
            app_retest_rate = app_retests / app_tests if app_tests > 0 else 0
            logging.info(f"  {app_type}: {count} stages, {app_tests} tests, {app_retests} retests ({app_retest_rate:.1%})")
    
    # Top 5 stages with most retests
    if len(retests_series) > 0:
        logging.info(f"\nTop 5 Stages with Most Retests:")
        top_stages = retests_series.nlargest(5)
        for stage, retest_count in top_stages.items():
            stage_data = user_data[user_data['Stage Serial Number'] == stage]
            app_name = stage_data['Application Name'].iloc[0]
            total_stage_tests = len(stage_data)
            stage_retest_rate = retest_count / total_stage_tests if total_stage_tests > 0 else 0
            logging.info(f"  Stage {stage} ({app_name}): {retest_count} retests out of {total_stage_tests} tests ({stage_retest_rate:.1%})")
    
    # Time analysis
    logging.info(f"\nTime Analysis:")
    
    # Tests per day
    days_with_tests = user_data['Test Date Time'].dt.date.nunique()
    tests_per_day = total_tests / days_with_tests if days_with_tests > 0 else 0
    logging.info(f"Days with tests: {days_with_tests}")
    logging.info(f"Average tests per day: {tests_per_day:.2f}")
    
    # Tests per week
    user_data['Week'] = user_data['Test Date Time'].dt.to_period('W')
    tests_per_week = user_data.groupby('Week').size()
    avg_tests_per_week = tests_per_week.mean()
    logging.info(f"Average tests per week: {avg_tests_per_week:.2f}")
    
    # Sales orders per week
    sos_per_week = user_data.groupby('Week')['Effective SO'].nunique()
    avg_sos_per_week = sos_per_week.mean()
    logging.info(f"Average sales orders per week: {avg_sos_per_week:.2f}")
    
    # Time between tests
    user_data_sorted = user_data.sort_values('Test Date Time')
    time_diffs = user_data_sorted['Test Date Time'].diff().dropna()
    avg_time_between_tests = time_diffs.mean().total_seconds() / 60  # in minutes
    logging.info(f"Average time between tests: {avg_time_between_tests:.2f} minutes")
    
    # Part number analysis
    logging.info(f"\nPart Number Analysis:")
    part_counts = user_data['Part Number Prefix'].value_counts().head(10)
    for part, count in part_counts.items():
        logging.info(f"  {part}: {count} tests ({count/total_tests:.1%})")
    
    # Test name analysis
    logging.info(f"\nTest Name Analysis:")
    test_counts = user_data['Test Name'].value_counts().head(10)
    for test, count in test_counts.items():
        logging.info(f"  {test}: {count} tests ({count/total_tests:.1%})")
    
    # ENHANCED SALES ORDER ANALYSIS
    logging.info(f"\n=== SALES ORDER ANALYSIS ===")
    
    # Filter sales orders to only include those starting with '6'
    valid_so_mask = user_data['Effective SO'].astype(str).str.startswith('6')
    filtered_so_data = user_data[valid_so_mask]
    
    # Log filtering information
    total_sos = user_data['Effective SO'].nunique()
    filtered_sos = filtered_so_data['Effective SO'].nunique()
    logging.info(f"Filtering: Only including Sales Orders starting with '6'")
    logging.info(f"Found {filtered_sos} out of {total_sos} unique Sales Orders starting with '6' ({filtered_sos/total_sos:.1%})")
    logging.info(f"This represents {len(filtered_so_data)} out of {len(user_data)} tests ({len(filtered_so_data)/len(user_data):.1%})")
    
    if filtered_so_data.empty:
        logging.warning("No Sales Orders found that start with '6'. Skipping detailed Sales Order analysis.")
    else:
        # Top sales orders by test count
        so_test_counts = filtered_so_data['Effective SO'].value_counts()
        logging.info(f"\nTop 10 Sales Orders by Test Count (starting with '6'):")
        for so, count in so_test_counts.head(10).items():
            so_data = filtered_so_data[filtered_so_data['Effective SO'] == so]
            first_so_test = so_data['Test Date Time'].min()
            last_so_test = so_data['Test Date Time'].max()
            so_duration = (last_so_test - first_so_test).total_seconds() / 3600  # hours
            unique_stages_in_so = so_data['Stage Serial Number'].nunique()
            
            # Get part numbers for this SO
            so_parts = so_data['Part Number'].unique()
            parts_str = ', '.join(so_parts[:3])
            if len(so_parts) > 3:
                parts_str += f" and {len(so_parts) - 3} more"
                
            logging.info(f"  SO: {so}")
            logging.info(f"    Tests: {count} ({count/len(filtered_so_data):.1%} of filtered tests)")
            logging.info(f"    Unique stages: {unique_stages_in_so}")
            logging.info(f"    First test: {first_so_test}")
            logging.info(f"    Last test: {last_so_test}")
            logging.info(f"    Duration: {so_duration:.1f} hours")
            logging.info(f"    Parts: {parts_str}")
            
            # Calculate retests for this SO
            so_retests_series, _, _, so_total_retests = calculate_retests(so_data)
            so_retest_rate = so_total_retests / count if count > 0 else 0
            logging.info(f"    Retests: {so_total_retests} ({so_retest_rate:.1%})")
        
        # Sales order prefixes (first 6 chars)
        so_prefix_counts = filtered_so_data['Sales Order Prefix'].value_counts()
        logging.info(f"\nSales Order Prefix Distribution (for SOs starting with '6'):")
        for prefix, count in so_prefix_counts.head(10).items():
            if pd.notna(prefix) and prefix != '':
                logging.info(f"  {prefix}: {count} tests ({count/len(filtered_so_data):.1%})")
        
        # Sales orders by month
        filtered_so_data['Month'] = filtered_so_data['Test Date Time'].dt.to_period('M')
        monthly_so_counts = filtered_so_data.groupby('Month')['Effective SO'].nunique()
        logging.info(f"\nSales Orders by Month (for SOs starting with '6'):")
        for month, count in monthly_so_counts.items():
            month_tests = len(filtered_so_data[filtered_so_data['Month'] == month])
            logging.info(f"  {month}: {count} sales orders, {month_tests} tests")
        
        # Sales order completion time analysis
        logging.info(f"\nSales Order Completion Time Analysis (for SOs starting with '6'):")
        so_completion_times = []
        
        for so, so_data in filtered_so_data.groupby('Effective SO'):
            if len(so_data) >= 2:  # Only analyze SOs with at least 2 tests
                first_test = so_data['Test Date Time'].min()
                last_test = so_data['Test Date Time'].max()
                completion_time = (last_test - first_test).total_seconds() / 3600  # hours
                so_completion_times.append({
                    'SO': so,
                    'First Test': first_test,
                    'Last Test': last_test,
                    'Completion Time (hours)': completion_time,
                    'Tests': len(so_data),
                    'Unique Stages': so_data['Stage Serial Number'].nunique()
                })
        
        # Convert to DataFrame for analysis
        if so_completion_times:
            so_times_df = pd.DataFrame(so_completion_times)
            
            # Calculate statistics
            avg_completion_time = so_times_df['Completion Time (hours)'].mean()
            median_completion_time = so_times_df['Completion Time (hours)'].median()
            max_completion_time = so_times_df['Completion Time (hours)'].max()
            min_completion_time = so_times_df['Completion Time (hours)'].min()
            
            logging.info(f"  Average SO completion time: {avg_completion_time:.1f} hours")
            logging.info(f"  Median SO completion time: {median_completion_time:.1f} hours")
            logging.info(f"  Shortest SO completion time: {min_completion_time:.1f} hours")
            logging.info(f"  Longest SO completion time: {max_completion_time:.1f} hours")
            
            # Fastest completed SOs (with at least 2 tests)
            logging.info(f"\nFastest Completed Sales Orders (with at least 2 tests, starting with '6'):")
            fastest_sos = so_times_df.sort_values('Completion Time (hours)').head(5)
            for _, row in fastest_sos.iterrows():
                logging.info(f"  SO: {row['SO']}")
                logging.info(f"    Completion time: {row['Completion Time (hours)']:.1f} hours")
                logging.info(f"    Tests: {row['Tests']}")
                logging.info(f"    Unique stages: {row['Unique Stages']}")
                logging.info(f"    First test: {row['First Test']}")
                logging.info(f"    Last test: {row['Last Test']}")
            
            # Slowest completed SOs
            logging.info(f"\nSlowest Completed Sales Orders (starting with '6'):")
            slowest_sos = so_times_df.sort_values('Completion Time (hours)', ascending=False).head(5)
            for _, row in slowest_sos.iterrows():
                logging.info(f"  SO: {row['SO']}")
                logging.info(f"    Completion time: {row['Completion Time (hours)']:.1f} hours")
                logging.info(f"    Tests: {row['Tests']}")
                logging.info(f"    Unique stages: {row['Unique Stages']}")
                logging.info(f"    First test: {row['First Test']}")
                logging.info(f"    Last test: {row['Last Test']}")
        
        # Sales orders with most stages
        so_stage_counts = filtered_so_data.groupby('Effective SO')['Stage Serial Number'].nunique()
        logging.info(f"\nSales Orders with Most Stages (starting with '6'):")
        for so, count in so_stage_counts.nlargest(5).items():
            so_data = filtered_so_data[filtered_so_data['Effective SO'] == so]
            so_tests = len(so_data)
            first_so_test = so_data['Test Date Time'].min()
            last_so_test = so_data['Test Date Time'].max()
            so_duration = (last_so_test - first_so_test).total_seconds() / 3600  # hours
            
            logging.info(f"  SO: {so}")
            logging.info(f"    Unique stages: {count}")
            logging.info(f"    Tests: {so_tests}")
            logging.info(f"    Duration: {so_duration:.1f} hours")
    
    # Return analysis results with both filtered and unfiltered data
    return {
        'username': actual_username,
        'total_tests': total_tests,
        'unique_stages': unique_stages,
        'unique_sos': unique_sos,
        'first_test': first_test,
        'last_test': last_test,
        'time_span_days': time_span_days,
        'total_retests': total_retests,
        'retest_rate': retest_rate,
        'retests_per_stage': retests_per_stage,
        'app_counts': app_counts,
        'retests_by_app': retests_by_app,
        'tests_per_day': tests_per_day,
        'avg_tests_per_week': avg_tests_per_week,
        'avg_sos_per_week': avg_sos_per_week,
        'avg_time_between_tests': avg_time_between_tests,
        'part_counts': part_counts,
        'test_counts': test_counts,
        'all_so_test_counts': user_data['Effective SO'].value_counts(),
        'filtered_so_test_counts': so_test_counts if 'so_test_counts' in locals() else None,
        'filtered_so_prefix_counts': so_prefix_counts if 'so_prefix_counts' in locals() else None,
        'filtered_monthly_so_counts': monthly_so_counts if 'monthly_so_counts' in locals() else None,
        'filtered_so_completion_times': so_completion_times if 'so_completion_times' in locals() else None
    }

def create_gui():
    """Create the GUI for the user analysis tool."""
    root = tk.Tk()
    root.title("Single User Analysis Tool")
    root.geometry("600x400")
    
    # Configure styles
    style = ttk.Style()
    style.configure("TLabel", font=("Segoe UI", 11))
    style.configure("TButton", font=("Segoe UI", 11))
    style.configure("TEntry", font=("Segoe UI", 11))
    
    # Create main frame
    main_frame = ttk.Frame(root, padding=20)
    main_frame.pack(fill=tk.BOTH, expand=True)
    
    # File selection
    file_frame = ttk.Frame(main_frame)
    file_frame.pack(fill=tk.X, pady=10)
    
    file_label = ttk.Label(file_frame, text="CSV File:")
    file_label.pack(side=tk.LEFT, padx=5)
    
    file_path_var = tk.StringVar()
    file_entry = ttk.Entry(file_frame, textvariable=file_path_var, width=40)
    file_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
    
    def browse_file():
        filename = filedialog.askopenfilename(
            title="Select CSV File",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        if filename:
            file_path_var.set(filename)
    
    browse_button = ttk.Button(file_frame, text="Browse", command=browse_file)
    browse_button.pack(side=tk.LEFT, padx=5)
    
    # User selection
    user_frame = ttk.Frame(main_frame)
    user_frame.pack(fill=tk.X, pady=10)
    
    user_label = ttk.Label(user_frame, text="User Name:")
    user_label.pack(side=tk.LEFT, padx=5)
    
    user_var = tk.StringVar()
    user_entry = ttk.Entry(user_frame, textvariable=user_var, width=30)
    user_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
    
    # Available users dropdown (populated after file is loaded)
    users_var = tk.StringVar()
    users_dropdown = ttk.Combobox(user_frame, textvariable=users_var, state="readonly", width=30)
    users_dropdown.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
    users_dropdown.pack_forget()  # Hide initially
    
    # Load data button
    data_cache = {}  # Cache for loaded data
    
    def load_data():
        file_path = file_path_var.get()
        if not file_path:
            messagebox.showerror("Error", "Please select a CSV file")
            return None
        
        try:
            # Check if data is already loaded
            if file_path in data_cache:
                data = data_cache[file_path]
                status_var.set(f"Using cached data: {len(data)} records")
            else:
                # Configure logging
                log_file = configure_logging()
                status_var.set(f"Logging to: {log_file}")
                
                # Load data
                data = load_and_prepare_data(file_path)
                data_cache[file_path] = data
            
            # Get unique users - use a representative version of each normalized name
            # Group by lowercase name and take the first occurrence of each
            user_name_mapping = {}
            for _, row in data[['User Name', 'User Name Lower']].drop_duplicates().iterrows():
                if row['User Name Lower'] not in user_name_mapping:
                    user_name_mapping[row['User Name Lower']] = row['User Name']
            
            # Use the representative names for the dropdown
            unique_users = sorted(user_name_mapping.values())
            
            # Update dropdown
            users_dropdown['values'] = unique_users
            if unique_users:
                users_dropdown.current(0)
                user_var.set(users_var.get())
            
            # Show dropdown
            users_dropdown.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
            
            # Update user entry when dropdown changes
            def on_user_select(event):
                user_var.set(users_var.get())
            
            users_dropdown.bind("<<ComboboxSelected>>", on_user_select)
            
            # Enable analyze button
            analyze_button.config(state=tk.NORMAL)
            
            # Log normalized user count
            normalized_user_count = len(user_name_mapping)
            logging.info(f"Loaded {len(data)} records with {normalized_user_count} unique users")
            
            messagebox.showinfo("Success", f"Loaded {len(data)} records with {normalized_user_count} unique users")
            
            return data
        
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load data: {str(e)}")
            return None
    
    load_button = ttk.Button(main_frame, text="Load Data", command=load_data)
    load_button.pack(pady=10)
    
    # Analyze button
    def run_analysis():
        file_path = file_path_var.get()
        username = user_var.get()
        
        if not file_path:
            messagebox.showerror("Error", "Please select a CSV file")
            return
        
        if not username:
            messagebox.showerror("Error", "Please enter a user name")
            return
        
        try:
            # Load data if not already loaded
            data = None
            if file_path in data_cache:
                data = data_cache[file_path]
            else:
                data = load_data()
            
            if data is None:
                return
            
            # Configure new log file for this analysis
            log_file = configure_logging()
            status_var.set(f"Analyzing user: {username}. Logging to: {log_file}")
            
            # Analyze user (will use normalized username internally)
            results = analyze_user(data, username)
            
            if results is None:
                messagebox.showerror("Error", f"No data found for user: {username}")
                return
            
            # Show results
            messagebox.showinfo("Analysis Complete", 
                               f"Analysis for {results['username']} completed successfully.\n\n"
                               f"Total Tests: {results['total_tests']}\n"
                               f"Unique Stages: {results['unique_stages']}\n"
                               f"Retest Rate: {results['retest_rate']:.1%}\n\n"
                               f"See log file for full details:\n{log_file}")
            
            # Open log file
            os.startfile(log_file) if os.name == 'nt' else os.system(f"open {log_file}")
            
        except Exception as e:
            messagebox.showerror("Error", f"Analysis failed: {str(e)}")
    
    analyze_button = ttk.Button(main_frame, text="Analyze User", command=run_analysis, state=tk.DISABLED)
    analyze_button.pack(pady=10)
    
    # Status label
    status_var = tk.StringVar(value="Ready")
    status_label = ttk.Label(root, textvariable=status_var, relief=tk.SUNKEN, anchor=tk.W)
    status_label.pack(side=tk.BOTTOM, fill=tk.X)
    
    return root

if __name__ == "__main__":
    root = create_gui()
    root.mainloop() 