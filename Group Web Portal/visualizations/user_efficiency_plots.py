import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import numpy as np
import logging
from datetime import datetime
import os
from data.department_config import get_group_members, DEPARTMENT_CONFIG, normalize_username, is_group_supervisor
import traceback

# Aerotech color scheme
AEROTECH_BLUE = '#003087'
AEROTECH_LIGHT_BLUE = '#0066CC'
AEROTECH_ORANGE = '#EF7C00'
AEROTECH_DARK_ORANGE = '#C60'
AEROTECH_GREEN = '#8CC63F'
AEROTECH_RED = '#ED1C24'
AEROTECH_GOLD = '#F2C75C'
AEROTECH_SLATE = '#505A5F'
AEROTECH_LIGHT_GRAY = '#D3D3D3'

def plot_user_efficiency_analysis(data, department_name):
    """
    Create a scatter plot showing the relationship between SOs per time period and retests per stage
    
    Args:
        data: DataFrame containing the data
        department_name: Department name from DEPARTMENT_CONFIG (e.g. 'Metrology', 'CMP')
    """
    
    # Get department ID from name
    department_id = next((dept_id for dept_id, config in DEPARTMENT_CONFIG.items() 
                         if config['name'] == department_name), None)
    if not department_id:
        logging.error(f"Department name {department_name} not found in DEPARTMENT_CONFIG")
        return None

    # Get group members using department config
    group_list = get_group_members(department_id)
    # Convert from SQL format '('user1', 'user2')' to list
    all_group_users = [x.strip("' ") for x in group_list.strip('()').split(',')]
    
    if 'mechassy' in all_group_users:
        all_group_users.remove('mechassy')
    if 'mtrozzi' in all_group_users:
        all_group_users.remove('mtrozzi')

    if 'Retests' in data.columns:
        retest_stats = {
            'sum': data['Retests'].sum(),
            'mean': data['Retests'].mean(),
            'max': data['Retests'].max(),
            'non_zero_count': (data['Retests'] > 0).sum()
        }
    else:
        logging.warning("'Retests' column missing from input data!")
    
    # Create a copy of the data to avoid modifying the original
    filtered_data = data.copy()
    
    # Ensure dates are in datetime format
    filtered_data['FirstTestDateTime'] = pd.to_datetime(filtered_data['FirstTestDateTime'], errors='coerce')
    
    # Get the date range of the data
    min_date = filtered_data['FirstTestDateTime'].min()
    max_date = filtered_data['FirstTestDateTime'].max()
    date_range_days = (max_date - min_date).days
    
    # Ensure NormalizedUserName exists
    if 'NormalizedUserName' not in filtered_data.columns:
        filtered_data['NormalizedUserName'] = filtered_data['UserName'].apply(normalize_username)
    
    # Filter data to only include relevant users - case insensitive
    filtered_data = filtered_data[filtered_data['NormalizedUserName'].isin([name.lower() for name in all_group_users])]
    
    # Check if we have data after filtering - REMOVE FALLBACK LOGIC TO MATCH METROLOGYDATABASETOOL.PY
    if filtered_data.empty:
        logging.warning(f"No data found for users in {department_name} group. Plot will not be generated.")
        return None
    
    # Debug: Log retest values after initial filtering    
    if 'Retests' in filtered_data.columns:
        retest_stats = {
            'sum': filtered_data['Retests'].sum(),
            'mean': filtered_data['Retests'].mean(),
            'max': filtered_data['Retests'].max(), 
            'non_zero_count': (filtered_data['Retests'] > 0).sum()
        }
    
    # Log information about the user data
    unique_users = filtered_data['UserName'].unique().tolist()
    
    # Ensure numeric columns are actually numeric
    for col in ['TotalLaborHours', 'TotalTestMinutes', 'Retests']:
        if col in filtered_data.columns:
            filtered_data[col] = pd.to_numeric(filtered_data[col], errors='coerce').fillna(0)
    
    # Debug: Log retest values after numeric conversion
    if 'Retests' in filtered_data.columns:
        retest_stats = {
            'sum': filtered_data['Retests'].sum(),
            'mean': filtered_data['Retests'].mean(),
            'max': filtered_data['Retests'].max(),
            'non_zero_count': (filtered_data['Retests'] > 0).sum()
        }
    
    # Calculate preliminary metrics to identify users with sufficient sample size and time span
    user_metrics_prelim = filtered_data.groupby('NormalizedUserName').agg({
        'StageSerialNumber': 'nunique',  # Number of unique stages
        'FirstTestDateTime': ['count', 'min', 'max']  # Total tests and date range
    })
    
    # Flatten the column names
    user_metrics_prelim.columns = ['Unique_Stages', 'Total_Tests', 'First_Test', 'Last_Test']
    
    # Calculate the time span for each user (in days)
    user_metrics_prelim['Time_Span_Days'] = (user_metrics_prelim['Last_Test'] - user_metrics_prelim['First_Test']).dt.days
    
    # Define minimum thresholds for inclusion
    min_stages = 5  # Minimum number of stages
    min_tests = 15  # Minimum number of tests
    min_days = 30   # Minimum of 30 days (approximately a month) of test data
    
    # Filter users with sufficient sample size and time span
    qualified_users = user_metrics_prelim[
        (user_metrics_prelim['Unique_Stages'] >= min_stages) & 
        (user_metrics_prelim['Total_Tests'] >= min_tests) &
        (user_metrics_prelim['Time_Span_Days'] >= min_days)
    ].index.tolist()
    
    # Log users who were excluded due to insufficient time span
    excluded_due_to_timespan = user_metrics_prelim[
        (user_metrics_prelim['Unique_Stages'] >= min_stages) & 
        (user_metrics_prelim['Total_Tests'] >= min_tests) &
        (user_metrics_prelim['Time_Span_Days'] < min_days)
    ].index.tolist()
    
    # Log users who were excluded due to insufficient stages
    excluded_due_to_stages = user_metrics_prelim[
        (user_metrics_prelim['Unique_Stages'] < min_stages) & 
        (user_metrics_prelim['Total_Tests'] >= min_tests) &
        (user_metrics_prelim['Time_Span_Days'] >= min_days)
    ].index.tolist()
    
    # Log users who were excluded due to insufficient tests
    excluded_due_to_tests = user_metrics_prelim[
        (user_metrics_prelim['Unique_Stages'] >= min_stages) & 
        (user_metrics_prelim['Total_Tests'] < min_tests) &
        (user_metrics_prelim['Time_Span_Days'] >= min_days)
    ].index.tolist()
    
    # Final filtering of data
    filtered_data = filtered_data[filtered_data['NormalizedUserName'].isin(qualified_users)]
    
    # Debug: Log retest values after qualification filtering
    if 'Retests' in filtered_data.columns:
        retest_stats = {
            'sum': filtered_data['Retests'].sum(),
            'mean': filtered_data['Retests'].mean(),
            'max': filtered_data['Retests'].max(),
            'non_zero_count': (filtered_data['Retests'] > 0).sum()
        }
        
        # Log retest values per user
        user_retest_sums = filtered_data.groupby('NormalizedUserName')['Retests'].sum()
    
    # If no qualified users, log warning and return
    if len(qualified_users) == 0:
        logging.warning("No qualified users found for analysis. Plot will not be generated.")
        return None
        
    # Initialize user metrics
    user_metrics = pd.DataFrame()
    
    # Filter out any "Unknown" stage serial numbers
    filtered_data_no_unknown = filtered_data[filtered_data['StageSerialNumber'] != 'Unknown']
    
    # Create a dictionary to store user retest metrics
    user_retest_metrics = {}
    
    # Ensure Retests column is numeric
    filtered_data['Retests'] = pd.to_numeric(filtered_data['Retests'], errors='coerce').fillna(0)
    
    # For each user, calculate their retests per stage
    for user, user_data in filtered_data.groupby('NormalizedUserName'):
        # Get stages this user worked on
        user_stages = user_data['StageSerialNumber'].unique()
        
        # Calculate total retests for this user
        user_retests = user_data['Retests'].sum()
        
        # Store metrics for this user
        user_retest_metrics[user] = {
            'Unique_Stages': len(user_stages),
            'Total_Retests': user_retests,
            'Retests_per_Stage': user_retests / len(user_stages) if len(user_stages) > 0 else 0,
            'Total_Tests': len(user_data)
        }
    
    # Calculate labor hours metrics
    user_labor_metrics = {}
    user_invoice_metrics = {}  # New dictionary for invoice metrics

    for user, user_data in filtered_data.groupby('NormalizedUserName'):
        # Filter for Sales Orders starting with '6'
        valid_so_mask = user_data['SalesOrderNumber'].astype(str).str.startswith('6')
        user_data_filtered = user_data[valid_so_mask] if valid_so_mask.any() else user_data
        
        # Ensure labor hours are numeric
        user_data_filtered['TotalLaborHours'] = pd.to_numeric(user_data_filtered['TotalLaborHours'], errors='coerce').fillna(0)
        
        # Calculate total labor hours
        total_labor_hours = user_data_filtered['TotalLaborHours'].sum()
        
        # Calculate total test hours (convert minutes to hours)
        user_data_filtered['TotalTestMinutes'] = pd.to_numeric(user_data_filtered['TotalTestMinutes'], errors='coerce').fillna(0)
        total_test_hours = user_data_filtered['TotalTestMinutes'].sum() / 60
        
        # Count unique sales orders
        unique_sos = user_data_filtered['SalesOrderNumber'].nunique()
        
        # Process metrics at the SO level, matching MetrologyDatabaseTool.py
        agg_dict = {
            'TotalLaborHours': 'mean',    # Average labor hours per SO
            'TotalTestMinutes': 'sum',    # Sum test minutes across all stages per SO
            'BusinessHourGapMinutes': 'sum'  # Sum business hour gap minutes across all stages per SO
        }
        
        # Check if InvoiceAmount exists
        has_invoice = 'InvoiceAmount' in user_data_filtered.columns
        if has_invoice:
            agg_dict['InvoiceAmount'] = 'mean'
            user_data_filtered['InvoiceAmount'] = pd.to_numeric(user_data_filtered['InvoiceAmount'], errors='coerce').fillna(0)
        
        if unique_sos > 0:
            # Group by SalesOrderNumber to get per-SO metrics
            so_metrics = user_data_filtered.groupby('SalesOrderNumber').agg(agg_dict)
            
            # Calculate the average across all SOs for this user
            hours_per_so = so_metrics['TotalLaborHours'].mean() if len(so_metrics) > 0 else 0
            test_hours_per_so = (so_metrics['TotalTestMinutes'].mean() / 60) if len(so_metrics) > 0 else 0
            invoice_per_so = so_metrics['InvoiceAmount'].mean() if has_invoice and len(so_metrics) > 0 else 0
            
        else:
            hours_per_so = 0
            test_hours_per_so = 0
            invoice_per_so = 0
        
        user_labor_metrics[user] = {
            'Total_Labor_Hours': total_labor_hours,
            'TestHours_per_SO': test_hours_per_so,
            'Hours_per_SO': hours_per_so,
            'SO_Count': unique_sos,
            'Invoice_per_SO': invoice_per_so
        }
    
    # Calculate downtime metrics for each user
    user_downtime_metrics = {}
    
    
    for user, user_data in filtered_data.groupby('NormalizedUserName'):
        
        # Ensure BusinessHourGapMinutes is numeric
        user_data['BusinessHourGapMinutes'] = pd.to_numeric(user_data['BusinessHourGapMinutes'], errors='coerce').fillna(0)
        
        # Log the raw BusinessHourGapMinutes data
        gap_min = user_data['BusinessHourGapMinutes'].min()
        gap_max = user_data['BusinessHourGapMinutes'].max()
        gap_mean = user_data['BusinessHourGapMinutes'].mean()
        gap_median = user_data['BusinessHourGapMinutes'].median()
        
        # Check for extreme values
        extreme_gaps = user_data[user_data['BusinessHourGapMinutes'] > 480]  # Gaps more than 8 business hours
        
        # Filter out unreasonable gaps (more than 40 business hours or 2400 minutes)
        reasonable_gaps = user_data[user_data['BusinessHourGapMinutes'] < 2400]['BusinessHourGapMinutes']
        
        if len(reasonable_gaps) > 0:
            avg_gap_hours = reasonable_gaps.mean() / 60
            median_gap_hours = reasonable_gaps.median() / 60
            
            user_downtime_metrics[user] = {
                'Avg_Gap_Hours': avg_gap_hours,
                'Median_Gap_Hours': median_gap_hours
            }
            
            # Check if average gap is unusually high
            if avg_gap_hours > 4:
                logging.warning(f"    WARNING: Average business hour gap ({avg_gap_hours:.2f} hours) is very high!")
        else:
            user_downtime_metrics[user] = {
                'Avg_Gap_Hours': 0,
                'Median_Gap_Hours': 0
            }
    
    # Set the time frequency for SO analysis
    time_frequency = 'W'  # Weekly analysis
    
    # Group by NormalizedUserName and calculate productivity metrics
    user_metrics = filtered_data.groupby('NormalizedUserName').agg({
        'SalesOrderNumber': 'nunique',  # Count distinct SOs
        'StageSerialNumber': 'nunique', # Count distinct stages
        'TotalTests': 'sum',  # Sum TotalTests values - FIXED
        'FirstTestDateTime': ['min', 'max'],  # First and last test date
    })
    
    # Flatten column names
    user_metrics.columns = ['SO_Count', 'Unique_Stages', 'Total_Tests', 'First_Test', 'Last_Test']
    
    # Add NormalizedUserName as a column (from index)
    user_metrics.reset_index(inplace=True)
    
    # Calculate time span in days/months
    user_metrics['Time_Span_Days'] = (user_metrics['Last_Test'] - user_metrics['First_Test']).dt.days
    user_metrics['Time_Span_Months'] = user_metrics['Time_Span_Days'] / 30.44  # Average days per month
    
    # Set the column name for SOs per time frequency
    so_column = 'SOs_per_Week'  # Changed from 'SOs_per_Month'
    
    # Calculate SOs per time frequency for each user
    if time_frequency == 'W':
        user_metrics[so_column] = user_metrics['SO_Count'] / (user_metrics['Time_Span_Days'] / 7)
    elif time_frequency == 'D':
        user_metrics[so_column] = user_metrics['SO_Count'] / user_metrics['Time_Span_Days']
    elif time_frequency == 'Q':
        user_metrics[so_column] = user_metrics['SO_Count'] / (user_metrics['Time_Span_Months'] / 3)
    else:  # Default to monthly
        user_metrics[so_column] = user_metrics['SO_Count'] / user_metrics['Time_Span_Months']
    
    # Add retest metrics to the user_metrics DataFrame
    for user in user_metrics['NormalizedUserName']:
        if user in user_retest_metrics:
            user_metrics.loc[user_metrics['NormalizedUserName'] == user, 'Retests_per_Stage'] = user_retest_metrics[user]['Retests_per_Stage']
            user_metrics.loc[user_metrics['NormalizedUserName'] == user, 'Total_Retests'] = user_retest_metrics[user]['Total_Retests']
    
    # Add labor metrics to the user_metrics DataFrame
    for user in user_metrics['NormalizedUserName']:
        if user in user_labor_metrics:
            user_metrics.loc[user_metrics['NormalizedUserName'] == user, 'Hours_per_SO'] = user_labor_metrics[user]['Hours_per_SO']
            user_metrics.loc[user_metrics['NormalizedUserName'] == user, 'Total_Labor_Hours'] = user_labor_metrics[user]['Total_Labor_Hours']
            user_metrics.loc[user_metrics['NormalizedUserName'] == user, 'TestHours_per_SO'] = user_labor_metrics[user]['TestHours_per_SO']
            user_metrics.loc[user_metrics['NormalizedUserName'] == user, 'Invoice_per_SO'] = user_labor_metrics[user]['Invoice_per_SO']
    
    # Add downtime metrics to the user_metrics DataFrame
    for user in user_metrics['NormalizedUserName']:
        if user in user_downtime_metrics:
            user_metrics.loc[user_metrics['NormalizedUserName'] == user, 'Avg_Gap_Hours'] = user_downtime_metrics[user]['Avg_Gap_Hours']
            user_metrics.loc[user_metrics['NormalizedUserName'] == user, 'Median_Gap_Hours'] = user_downtime_metrics[user]['Median_Gap_Hours']
            
    # Calculate labor to test ratio
    user_metrics['Labor_Test_Ratio'] = user_metrics['Hours_per_SO'] / user_metrics['TestHours_per_SO'].replace(0, np.nan)
    user_metrics['Labor_Test_Ratio'] = user_metrics['Labor_Test_Ratio'].replace([np.inf, -np.inf], np.nan).fillna(0)
    
    # Create the scatter plot
    fig = go.Figure()
    
    # Calculate marker sizes - use invoice amount if available
    has_invoice_data = 'Invoice_per_SO' in user_metrics.columns and user_metrics['Invoice_per_SO'].sum() > 0

    if has_invoice_data:
        # Scale marker sizes based on invoice amounts
        min_invoice = user_metrics['Invoice_per_SO'].min()
        max_invoice = user_metrics['Invoice_per_SO'].max()
        
        # Use a more visible range for marker sizes (8 to 25)
        if max_invoice > min_invoice:
            marker_sizes = 8 + 17 * (user_metrics['Invoice_per_SO'] - min_invoice) / (max_invoice - min_invoice)
            # Ensure a minimum size so small values are still visible
            marker_sizes = marker_sizes.clip(lower=8)
        else:
            marker_sizes = [12] * len(user_metrics)  # Default size if all values are the same
            
    else:
        marker_sizes = [12] * len(user_metrics)

    # Add scatter points
    fig.add_trace(go.Scatter(
        x=user_metrics[so_column],
        y=user_metrics['Retests_per_Stage'],
        mode='markers+text',
        text=user_metrics['NormalizedUserName'],
        textposition='top center',
        marker=dict(
            size=marker_sizes,
            color=user_metrics['Hours_per_SO'],  # Color points based on hours per SO
            colorscale=[[0, 'green'], [0.5, 'yellow'], [1, 'red']],  # Green to red gradient
            showscale=True,
            colorbar=dict(title='Hours per Sales Order'),  # Lower values (green) are better
            # Add custom color scale range to better distribute colors
            cmin=user_metrics['Hours_per_SO'].min(),  # Set minimum value
            cmax=user_metrics['Hours_per_SO'].quantile(0.85),  # Use 85th percentile instead of max to handle outliers
        ),
        hovertemplate="<b>User:</b> %{text}<br>" +
                     "<b>SOs per " + time_frequency + ":</b> %{x:.2f}<br>" +
                     "<b>Retests per Stage:</b> %{y:.2f}<br>" +
                     "<b>Total Tests:</b> %{customdata[0]}<br>" +
                     "<b>Total Retests:</b> %{customdata[1]}<br>" +
                     "<b>Unique Stages:</b> %{customdata[2]}<br>" +
                     "<b>Labor Hours per SO:</b> %{customdata[3]:.1f}<br>" +
                     "<b>Test Hours per SO:</b> %{customdata[4]:.1f}<br>" +
                     "<b>Labor/Test Ratio:</b> %{customdata[5]:.1f}<br>" +
                     "<b>Total Labor Hours:</b> %{customdata[6]:.1f}<br>" +
                     "<b>Avg Time Between Tests (Business Hours):</b> %{customdata[7]:.1f} hrs<br>" +
                     ("<b>Invoice Amount per SO:</b> $%{customdata[8]:.2f}<br>" if has_invoice_data else "") +
                     "<b>First Test:</b> %{customdata[9]}<br>" +
                     "<b>Last Test:</b> %{customdata[10]}<extra></extra>",
        customdata=np.column_stack((
            user_metrics['Total_Tests'],
            user_metrics['Total_Retests'],
            user_metrics['Unique_Stages'],
            user_metrics['Hours_per_SO'],
            user_metrics['TestHours_per_SO'],
            user_metrics['Labor_Test_Ratio'],
            user_metrics['Total_Labor_Hours'],
            user_metrics['Avg_Gap_Hours'],
            user_metrics['Invoice_per_SO'] if has_invoice_data else np.zeros(len(user_metrics)),
            user_metrics['First_Test'].dt.strftime('%Y-%m-%d'),
            user_metrics['Last_Test'].dt.strftime('%Y-%m-%d')
        ))
    ))
    
    # Calculate and add average lines
    avg_sos_per_freq = user_metrics[so_column].mean()
    avg_retests_per_stage = user_metrics['Retests_per_Stage'].mean()
    
    # Add average lines
    fig.add_hline(y=avg_retests_per_stage, line_dash="dash", line_color=AEROTECH_LIGHT_GRAY)
    fig.add_vline(x=avg_sos_per_freq, line_dash="dash", line_color=AEROTECH_LIGHT_GRAY)
    
    # Add annotations for the average lines
    fig.add_annotation(
        text=f"Avg Retests: {avg_retests_per_stage:.2f}",
        font=dict(size=12),
        xref="x",
        yref="y",
        x=user_metrics[so_column].max(),
        y=avg_retests_per_stage,
        xanchor="left",
        yanchor="bottom",
        xshift=5,
        yshift=5,
        showarrow=False,
        align="left",
        bgcolor="rgba(255, 255, 255, 0.7)"
    )
    
    fig.add_annotation(
        text=f"Avg SOs: {avg_sos_per_freq:.2f}",
        font=dict(size=12),
        xref="paper",
        yref="paper",
        x=0.5,
        y=1.08,
        showarrow=False,
        align="center",
        bgcolor="rgba(255, 255, 255, 0.7)"
    )
    
    # Add efficiency direction indicators
    fig.add_annotation(
        text="← Lower Efficiency",
        font=dict(size=12),
        xref="paper",
        yref="paper",
        x=0.25,
        y=1.02,
        showarrow=False,
        align="center",
        bgcolor="rgba(255, 255, 255, 0.7)",
        bordercolor="red",
        borderwidth=1
    )
    
    fig.add_annotation(
        text="Higher Efficiency →",
        font=dict(size=12),
        xref="paper",
        yref="paper",
        x=0.75,
        y=1.02,
        showarrow=False,
        align="center",
        bgcolor="rgba(255, 255, 255, 0.7)",
        bordercolor="green",
        borderwidth=1
    )
    
    # Get frequency name for title
    freq_name = {
        'D': 'Day',
        'W': 'Week',
        'M': 'Month',
        'Q': 'Quarter'
    }.get(time_frequency, 'Week')  # Default to Week since we're using 'W'
    
    # Update layout with increased margins to accommodate annotations
    fig.update_layout(
        xaxis=dict(
            title=dict(
                text=f'Average Sales Orders per {freq_name}',
                font=dict(size=18)
            ),
            zeroline=True,
            showgrid=True,
            gridwidth=1,
            gridcolor='rgba(211, 211, 211, 0.5)',
            tickfont=dict(size=14)
        ),
        yaxis=dict(
            title=dict(
                text='Retests per Stage',
                font=dict(size=18)
            ),
            zeroline=True,
            showgrid=True,
            gridwidth=1,
            gridcolor='rgba(211, 211, 211, 0.5)',
            tickfont=dict(size=14)
        ),
        width=None,
        height=None,
        autosize=True,
        template='plotly_white',
        plot_bgcolor='white',
        paper_bgcolor='white',
        showlegend=False,
        margin=dict(r=100, t=120, l=80, b=80)
    )
    
    # Quadrant analysis - just count users in each quadrant
    high_so_high_retest = user_metrics[
        (user_metrics[so_column] > avg_sos_per_freq) & 
        (user_metrics['Retests_per_Stage'] > avg_retests_per_stage)
    ]['NormalizedUserName'].tolist()
    
    high_so_low_retest = user_metrics[
        (user_metrics[so_column] > avg_sos_per_freq) & 
        (user_metrics['Retests_per_Stage'] <= avg_retests_per_stage)
    ]['NormalizedUserName'].tolist()
    
    low_so_high_retest = user_metrics[
        (user_metrics[so_column] <= avg_sos_per_freq) & 
        (user_metrics['Retests_per_Stage'] > avg_retests_per_stage)
    ]['NormalizedUserName'].tolist()
    
    low_so_low_retest = user_metrics[
        (user_metrics[so_column] <= avg_sos_per_freq) & 
        (user_metrics['Retests_per_Stage'] <= avg_retests_per_stage)
    ]['NormalizedUserName'].tolist()
    
    
    # Log invoice metrics if available
    if has_invoice_data:
        min_invoice = user_metrics['Invoice_per_SO'].min()
        max_invoice = user_metrics['Invoice_per_SO'].max()
        median_invoice = user_metrics['Invoice_per_SO'].median()
    
    return fig 

def plot_user_efficiency_analysis_anonymized(data, department_name, employee_username):
    """
    Create a scatter plot showing the relationship between SOs per time period and retests per stage,
    with all usernames except the employee's own anonymized.
    """
    # Get the regular plot first
    fig = plot_user_efficiency_analysis(data, department_name)
    
    if fig is None:
        return None
        
    # Get the normalized version of the employee username
    employee_normalized = normalize_username(employee_username)
    
    # Update the scatter trace
    for trace in fig.data:
        if trace.type == 'scatter':
            # Modify the text labels - only show employee's name
            trace.text = [name if name == employee_normalized else '' for name in trace.text]
            
            # Update hover template to hide other usernames
            trace.hovertemplate = trace.hovertemplate.replace(
                "<b>User:</b> %{text}<br>",
                "<b>User:</b> " + "%{text}<br>" if "%{text}" == employee_normalized else "Team Member<br>"
            )
    
    # Update the title
    fig.update_layout(
        title=f"Your Efficiency Analysis - {department_name} Department"
    )
    
    return fig

def generate_employee_efficiency_chart(data, department_id, employee_username):
    """
    Generate an efficiency chart for an employee's dashboard.
    
    Args:
        data: DataFrame containing the data
        department_id: Department ID (e.g. 'MET', 'CMP')
        employee_username: The username of the employee
    """
    try:
        # Get department name from config
        dept_config = DEPARTMENT_CONFIG.get(department_id)
        if not dept_config:
            logging.error(f"Unknown department: {department_id}")
            return None
            
        # Check if user is a supervisor
        is_supervisor = is_group_supervisor(employee_username, department_id)
        
        # Generate either regular or anonymized plot based on supervisor status
        if is_supervisor:
            fig = plot_user_efficiency_analysis(data, dept_config['name'])
        else:
            fig = plot_user_efficiency_analysis_anonymized(data, dept_config['name'], employee_username)
        
        if fig is None:
            logging.warning(f"Could not generate efficiency chart for {employee_username}")
            return None
            
        return fig
        
    except Exception as e:
        logging.error(f"Error generating employee efficiency chart: {str(e)}\n{traceback.format_exc()}")
        return None 