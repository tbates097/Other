import pandas as pd
import numpy as np
import plotly.graph_objects as go
import logging
import traceback
from datetime import datetime
import os
from data.department_config import DEPARTMENT_CONFIG, normalize_username, get_group_members


def plot_bar_graph_with_trendline_and_line(results, title, filter_type=None, filter_value=None, department_id=None):
    """
    Create a Plotly bar graph with a trendline, a line graph, and a moving average for total tests by serial number.
    Dynamically adjust bar width based on detected screen size.
    
    Args:
        results (pd.DataFrame): DataFrame containing the test data with StageSerialNumber and Total Tests columns
        title (str): Title for the plot
        filter_type (str): Type of filter applied (Part Number, User Name, Group Name)
        filter_value (str): Value used for filtering
        department_id (str): Optional department ID for department-specific filtering
        
    Returns:
        dict: A Plotly figure object for the bar graph with trendline
    """
    
    results_df = results.copy()
    
    # Handle date columns
    if 'FirstTestDateTime' in results_df.columns:
        # First localize to UTC if naive, then convert to UTC
        results_df['FirstTestDateTime'] = pd.to_datetime(results_df['FirstTestDateTime'])
        if results_df['FirstTestDateTime'].dt.tz is None:
            results_df['FirstTestDateTime'] = results_df['FirstTestDateTime'].dt.tz_localize('UTC')
        else:
            results_df['FirstTestDateTime'] = results_df['FirstTestDateTime'].dt.tz_convert('UTC')
    
    # Always filter out unknown values
    results_df = results_df[results_df['StageSerialNumber'] != 'Unknown']
    results_df = results_df[results_df['StageSerialNumber'].notna()]

    # Ensure date columns are in datetime format
    for date_col in ['Date', 'FirstTestDateTime', 'Condition_TestDateTime']:
        if date_col in results_df.columns:
            results_df[date_col] = pd.to_datetime(results_df[date_col], errors='coerce')

    # Sort the data by FirstTestDateTime to match the "Test Date" shown in hover
    if 'FirstTestDateTime' in results_df.columns:
        results_df = results_df.sort_values('FirstTestDateTime')
    elif 'Date' in results_df.columns:
        results_df = results_df.sort_values('Date')
    
    # Apply filters based on filter_type
    if filter_type != 'None' and filter_value:
        
        if filter_type == 'User Name':
            # Add NormalizedUserName field if needed
            if 'NormalizedUserName' not in results_df.columns:
                results_df['NormalizedUserName'] = results_df['UserName'].apply(normalize_username)
                
            # Filter by specific user name (exact match)
            results_df = results_df[results_df['NormalizedUserName'] == normalize_username(filter_value)]
        
        elif filter_type == 'Group Name' and filter_value and department_id:
            # Get department config
            dept_config = DEPARTMENT_CONFIG.get(department_id)
            if not dept_config:
                logging.error(f"Unknown department: {department_id}")
                return None
                
            # Add NormalizedUserName if needed
            if 'NormalizedUserName' not in results_df.columns:
                results_df['NormalizedUserName'] = results_df['UserName'].apply(normalize_username)
                
            # Get group members
            group_list = get_group_members(department_id)
            group_users = [x.strip("' ") for x in group_list.strip('()').split(',')]
            
            # Filter by group members
            before_filter = len(results_df)
            results_df = results_df[results_df['NormalizedUserName'].isin(group_users)]
    
    # Check if we have any data after filtering
    if results_df.empty:
        logging.error("No data found matching the selected filters")
        return None
        
    # Preserve the date-sorted order of StageSerialNumbers
    ordered_serials = results_df['StageSerialNumber'].tolist()
    
    # Set global date variables for window size calculation
    date_col = next((col for col in ['Condition_TestDateTime', 'FirstTestDateTime', 'Date'] 
                     if col in results_df.columns), None)
    if date_col:
        total_start_date = results_df[date_col].min()
        total_end_date = results_df[date_col].max()
        total_date_range = (total_end_date - total_start_date).days if total_start_date is not None and total_end_date is not None else 30
    else:
        total_date_range = 30  # Default if no date columns
        
    # Convert all time-related columns to numeric type
    time_columns = ['TotalTestMinutes', 'BusinessHourGapMinutes']
    for col in time_columns:
        if col in results_df.columns:
            # Convert to numeric, coercing errors to NaN
            results_df[col] = pd.to_numeric(results_df[col], errors='coerce')
            # Replace NaN or inf values with 0
            results_df[col] = results_df[col].replace([np.inf, -np.inf], np.nan).fillna(0)
            # Convert to int64
            results_df[col] = results_df[col].astype('int64')
    
    # Create test duration text for hover info
    if 'TotalTestMinutes' in results_df.columns:
        test_duration_hours = results_df['TotalTestMinutes'] // 60
        test_duration_minutes = results_df['TotalTestMinutes'] % 60
        test_duration_text = [f"{int(hours)}h {int(minutes)}m" for hours, minutes in zip(test_duration_hours, test_duration_minutes)]
    else:
        test_duration_text = ["N/A"] * len(results_df)

    # Prepare hover data
    hover_data = {
        'serial_numbers': results_df['StageSerialNumber'].astype(str),
        'user_names': results_df['NormalizedUserName'].astype(str) if 'NormalizedUserName' in results_df.columns else 
                     results_df['UserName'].astype(str) if 'UserName' in results_df.columns else 
                     ['N/A'] * len(results_df),
        'dates': results_df['Date'].dt.strftime('%Y-%m-%d').astype(str) if 'Date' in results_df.columns else 
                ['N/A'] * len(results_df),
        'sales_orders': results_df['SalesOrderNumber'].astype(str) if 'SalesOrderNumber' in results_df.columns else 
                       ['N/A'] * len(results_df),
        'test_duration': test_duration_text,
        'total_tests': results_df['Total Tests'].fillna('N/A').astype(str) if 'Total Tests' in results_df.columns else
                     ['N/A'] * len(results_df)
    }

    # Keep numeric data for calculations
    numeric_data = {
        'total_tests': pd.to_numeric(results_df['Total Tests'] if 'Total Tests' in results_df.columns else 0, 
                                    errors='coerce').fillna(0),
        'labor_hours': pd.to_numeric(results_df['TotalLaborHours'] if 'TotalLaborHours' in results_df.columns else 0, 
                                    errors='coerce').fillna(0)
    }

    # Custom data for hover
    customdata = np.array([
        hover_data['sales_orders'],
        hover_data['test_duration'],
        hover_data['total_tests'],
        hover_data['user_names'],
        hover_data['dates']
    ]).T

    # Define dynamic window size rules based on date range
    if total_date_range <= 7:  # 1 week or less
        window_size = 1
    elif total_date_range <= 30:  # 1 month or less
        window_size = 7
    elif total_date_range <= 90:  # 3 months or less
        window_size = 12
    elif total_date_range <= 180:  # 6 months or less
        window_size = 17
    elif total_date_range <= 365:  # 1 year or less
        window_size = 30
    else:  # More than a year
        window_size = 90
    
    # Calculate minimum periods based on window size to avoid erratic behavior at the start
    min_periods = max(window_size // 2, 1)
    
    # Calculate rolling statistics with a minimum window size of 3
    window_size = max(window_size, 3)  # Ensure window size is at least 3 for std calculation

    # Calculate rolling statistics
    rolling_stats = pd.DataFrame({
        'mean': numeric_data['total_tests'].rolling(
            window=window_size, 
            min_periods=min_periods, 
            center=True
        ).mean(),
        'std': numeric_data['total_tests'].rolling(
            window=window_size, 
            min_periods=min_periods, 
            center=True
        ).std(),
        'median': numeric_data['total_tests'].rolling(
            window=window_size, 
            min_periods=min_periods, 
            center=True
        ).median()
    })

    # Add confidence interval (±2 standard deviations = ~95% confidence)
    moving_fig = go.Figure()
    moving_fig.add_trace(go.Scatter(
        x=results_df['StageSerialNumber'].tolist() + results_df['StageSerialNumber'].tolist()[::-1],
        y=(rolling_stats['mean'] + (1.4 * rolling_stats['std'])).tolist() + 
          (rolling_stats['mean'] - (1.4 * rolling_stats['std'])).clip(lower=0).tolist()[::-1],
        fill='toself',
        fillcolor='rgba(68, 119, 170, 0.2)',  # Light blue
        line=dict(color='rgba(255,255,255,0)'),
        name='85% Confidence Interval',
        hoverinfo='skip'
    ))

    # Add the median line
    moving_fig.add_trace(go.Scatter(
        x=results_df['StageSerialNumber'],
        y=rolling_stats['median'],
        mode='lines',
        name=f'{window_size}-Test Moving Median',
        line=dict(color='rgba(68, 119, 170, 0.5)', width=1.5, dash='dot'),  # Less prominent, dotted line
        hovertemplate="<b>Moving Median:</b> %{y:.1f}<extra></extra>"
    ))

    # Add the mean line
    moving_fig.add_trace(go.Scatter(
        x=results_df['StageSerialNumber'],
        y=rolling_stats['mean'],
        mode='lines',
        name=f'{window_size}-Test Moving Average',
        line=dict(color='rgb(220, 53, 69)', width=3),  # More prominent, solid red line
        hovertemplate="<b>Moving Average:</b> %{y:.1f}<extra></extra>"
    ))

    # Calculate overall statistics for the annotation
    overall_stats = {
        'median': numeric_data['total_tests'].median(),
        'mean': numeric_data['total_tests'].mean(),
        'std': numeric_data['total_tests'].std()
    }

    # Add statistics annotation
    moving_fig.add_annotation(
        x=1.02,
        y=0.95,
        xref='paper',
        yref='paper',
        text=(f"<b>Overall Statistics:</b><br>" +
              f"Median: {overall_stats['median']:.1f}<br>" +
              f"Mean: {overall_stats['mean']:.1f}<br>" +
              f"Std Dev: {overall_stats['std']:.1f}<br>" +
              f"Window: {window_size} tests"),
        showarrow=False,
        font=dict(size=12),
        align='left',
        bgcolor='rgba(255, 255, 255, 0.8)',
        bordercolor='rgba(68, 119, 170, 0.3)',
        borderwidth=2
    )

    # Update layout
    moving_fig.update_layout(
        title=None,
        xaxis=dict(
            title="Serial Number",
            type="category",
            tickangle=45,
            showgrid=True,
            gridcolor='rgba(211, 211, 211, 0.5)'
        ),
        yaxis=dict(
            title="Number of Tests",
            showgrid=True,
            gridcolor='rgba(211, 211, 211, 0.5)',
            zeroline=True,
            zerolinecolor='rgba(211, 211, 211, 0.8)',
            zerolinewidth=2
        ),
        plot_bgcolor='white',
        paper_bgcolor='white',
        template='plotly_white',
        hovermode='x unified',
        showlegend=True,
        legend=dict(
            yanchor="top",
            y=0.99,
            xanchor="left",
            x=0.01,
            bgcolor='rgba(255, 255, 255, 0.8)'
        )
    )

    # Calculate overall statistics for annotations
    total_average = round(np.average(numeric_data['total_tests']), 2)

    # Calculate average test duration in hours and minutes
    if 'TotalTestMinutes' in results_df.columns:
        average_minutes = int(results_df['TotalTestMinutes'].mean())
        average_hours = average_minutes // 60
        average_minutes_remainder = average_minutes % 60
        average_display = f"{average_hours}h {average_minutes_remainder}m"
    else:
        average_display = "N/A"

    # Create the figures
    fig = go.Figure()
    time_fig = None

    # Add the bar graph
    fig.add_trace(go.Bar(
        x=results_df['StageSerialNumber'],
        y=numeric_data['total_tests'],
        name='Total Tests',
        marker=dict(color='blue'),
        yaxis="y",
        text=hover_data['serial_numbers'],
        customdata=customdata,
        hovertemplate="<b>Serial Number:</b> %{x}<br>" +
                      "<b>Total Tests:</b> %{customdata[2]}<br>" +
                      "<b>User Name:</b> %{customdata[3]}<br>" +
                      "<b>Sales Order Number:</b> %{customdata[0]}<br>" +
                      "<b>Test Date:</b> %{customdata[4]}<br>" +
                      "<b>Labor Hours:</b> %{customdata[1]}<extra></extra>"
    ))

    # Part Number filter has a different moving average implementation
    if filter_type != 'Part Number':
        # Add the moving average line
        fig.add_trace(go.Scatter(
            x=results_df['StageSerialNumber'],
            y=rolling_stats['mean'],
            mode='lines',
            name='Moving Average',
            yaxis="y",
            line=dict(color='red', width=2, dash='dash'),
            customdata=results_df['Date'].dt.strftime('%Y-%m-%d') if 'Date' in results_df.columns else None,
            hovertemplate="<b>Date:</b> %{customdata}<br><b>Moving Average:</b> %{y}<extra></extra>",
        ))

    # Add annotations for averages
    if filter_type != 'Part Number':
        fig.add_annotation(
            x=1.02,      # Place near the right edge (1.0 is the far edge in 'paper' coordinates)
            y=0.8,       # Near the top of the figure
            xref='paper',
            yref='paper',
            xanchor='left',     # Anchor the left edge of the text at x=0.97
            showarrow=False,
            text=f"<b>Avg # of Tests:<b> {total_average}",
            font=dict(size=12, color='black'),
            align='left'
        )

    if filter_type != 'Part Number' or (filter_value and 'es' in filter_value.lower()):
        fig.add_annotation(
            x=1.02,      # Place near the right edge (1.0 is the far edge in 'paper' coordinates)
            y=0.7,       # Near the top of the figure
            xref='paper',
            yref='paper',
            xanchor='left',     # Anchor the left edge of the text at x=0.97
            showarrow=False,
            text=f"<b>Average Time/SO:<b><br>{average_display}",
            font=dict(size=12, color='black'),
            align='left'
        )
    
    # Create time figure if needed and if not a Part Number filter
    if filter_type != 'Part Number' and 'TotalTestMinutes' in results_df.columns:
        time_fig = go.Figure()
        
        # Convert TotalTestMinutes to hours:minutes for bars
        test_duration_hours = results_df['TotalTestMinutes'] // 60
        test_duration_minutes = results_df['TotalTestMinutes'] % 60
        test_duration_text = [f"{int(hours)}h {int(minutes)}m" for hours, minutes in zip(test_duration_hours, test_duration_minutes)]
        
        time_fig.add_trace(go.Bar(
            x=results_df['StageSerialNumber'],
            y=results_df['TotalTestMinutes'] / 60,  # Convert to hours for plotting
            text=test_duration_text,
            textposition='auto',
            name='Total Test Duration',
            marker_color='#1f77b4',
            customdata=customdata,
            hovertemplate="<b>Serial Number:</b> %{x}<br>" +
                          "<b>Total Tests:</b> %{customdata[2]}<br>" +
                          "<b>User Name:</b> %{customdata[3]}<br>" +
                          "<b>Sales Order Number:</b> %{customdata[0]}<br>" +
                          "<b>Test Date:</b> %{customdata[4]}<br>" +
                          "<b>Test Duration:</b> %{text}<extra></extra>"
        ))

        # Calculate and add moving average line
        window_size = min(7, max(3, len(results_df) // 20))
        moving_avg = results_df['TotalTestMinutes'].rolling(window=window_size, center=True, min_periods=window_size//2).mean() / 60
        moving_avg_text = [f"{int(hours)}h {int(minutes)}m" for hours, minutes in 
                        zip((moving_avg * 60).astype(int) // 60, 
                            (moving_avg * 60).astype(int) % 60)]
        
        time_fig.add_trace(go.Scatter(
            x=results_df['StageSerialNumber'],
            y=moving_avg,
            mode='lines',
            name=f'{window_size}-Test Moving Average',
            line=dict(color='#ff7f0e', width=2),
            text=moving_avg_text,
            customdata=results_df['Date'].dt.strftime('%Y-%m-%d') if 'Date' in results_df.columns else None,
            hovertemplate="<b>Date:</b> %{customdata}<br>" +
                        "<b>Moving Average:</b> %{text}<extra></extra>"
        ))

        # Add the average line
        time_fig.add_trace(go.Scatter(
            x=results_df['StageSerialNumber'],
            y=[average_hours + (average_minutes_remainder / 60)] * len(results_df['StageSerialNumber']),
            mode='lines',
            name='Cumulative Average',
            line=dict(color='red', width=2, dash='dash'),
            text=[average_display] * len(results_df['StageSerialNumber']),
            customdata=results_df['Date'].dt.strftime('%Y-%m-%d') if 'Date' in results_df.columns else None,
            hovertemplate="<b>Date:</b> %{customdata}<br>" +
                        "<b>Cumulative Average:</b> %{text}<extra></extra>"
        ))

        # Update layout for time chart
        time_fig.update_layout(
            xaxis=dict(title="Serial Number",
            type="category",
            tickangle=45),
            yaxis=dict(title="Time (hours)"),
            plot_bgcolor='white',
            paper_bgcolor='white',
            template='plotly_white',
            xaxis_gridcolor='rgba(211, 211, 211, 0.5)',
            yaxis_gridcolor='rgba(211, 211, 211, 0.5)'
        )

    # Update layout for main chart
    fig.update_layout(
        xaxis=dict(
            title="Serial Number",
            type="category",
            tickangle=45
        ),
        yaxis=dict(title="Total Tests"),
        hovermode='closest',
        plot_bgcolor='white',
        paper_bgcolor='white',
        template='plotly_white',
        xaxis_gridcolor='rgba(211, 211, 211, 0.5)',
        yaxis_gridcolor='rgba(211, 211, 211, 0.5)'
    )
    
    # Return the figure objects in a dictionary
    return {
        'tests_figure': fig,
        'time_figure': time_fig,
        'moving_avg_figure': moving_fig
    }