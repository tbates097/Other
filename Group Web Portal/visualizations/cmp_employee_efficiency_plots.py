import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import numpy as np
import os
from plotly.subplots import make_subplots

def plot_employee_efficiency(df, target_name):
    """
    Create efficiency ratio bar charts for a specific employee.
    
    Args:
        df: DataFrame containing the CMP data
        target_name: Name of the employee to analyze
        
    Returns:
        dict: Dictionary containing plotly figures
    """
    # Filter for the target employee
    df_user = df[df['Name'] == target_name].copy()
    if df_user.empty:
        return None
    
    # Add WeekStart to the full dataframe first
    df['WeekStart'] = pd.to_datetime(df['StartDate']).dt.to_period('W').dt.start_time
    
    # --- NEW Chart 0: Weekly Efficiency Trend ---
    # Calculate efficiency at Job-Operation level first
    df_job_op_weekly = df_user.groupby(['JobNum', 'OprSeq', 'StartDate']).agg({
        'LaborHrs': 'sum',
        'ProdStandard': 'first',
        'ProdQty': 'first'
    }).reset_index()
    
    # Calculate efficiency ratios
    df_job_op_weekly['HrsPerUnit'] = np.where(df_job_op_weekly['ProdQty'] > 0,
                                      df_job_op_weekly['LaborHrs'] / df_job_op_weekly['ProdQty'],
                                      np.nan)
    df_job_op_weekly['EfficiencyRatio'] = np.where(df_job_op_weekly['ProdStandard'] > 0,
                                           df_job_op_weekly['HrsPerUnit'] / df_job_op_weekly['ProdStandard'],
                                           np.nan)
    
    # Add week start date
    df_job_op_weekly['WeekStart'] = pd.to_datetime(df_job_op_weekly['StartDate']).dt.to_period('W').dt.start_time
    
    # Calculate weekly metrics with confidence intervals
    weekly_metrics = df_job_op_weekly.groupby('WeekStart').agg({
        'JobNum': 'nunique',
        'OprSeq': 'nunique',
        'EfficiencyRatio': ['mean', 'std', 'count', 'sem'],
        'ProdStandard': 'mean'
    }).reset_index()
    
    # Flatten the multi-level columns first
    weekly_metrics.columns = ['WeekStart', 'UniqueJobs', 'UniqueOperations', 
                            'AvgEfficiency', 'StdDevEfficiency', 'SampleSize',
                            'StdError', 'AvgProdStandard']
    
    # Calculate group average production standard for each week
    group_weekly_metrics = df.groupby('WeekStart').agg({
        'ProdStandard': 'mean'
    }).reset_index()
    group_weekly_metrics.columns = ['WeekStart', 'GroupAvgProdStandard']

    # Now merge the flattened dataframes
    weekly_metrics = weekly_metrics.merge(group_weekly_metrics, on='WeekStart', how='left')
    
    # Calculate 95% confidence intervals
    confidence_level = 0.95
    z_score = 1.96  # z-score for 95% confidence level
    weekly_metrics['CI_Lower'] = weekly_metrics['AvgEfficiency'] - (z_score * weekly_metrics['StdError'])
    weekly_metrics['CI_Upper'] = weekly_metrics['AvgEfficiency'] + (z_score * weekly_metrics['StdError'])
    
    # Only create the plot if we have data
    if not weekly_metrics.empty and weekly_metrics['AvgEfficiency'].notna().any():
        # Make sure weekly metrics is sorted by date
        weekly_metrics = weekly_metrics.sort_values('WeekStart')
        
        # Calculate 4-week moving average if we have enough data
        if len(weekly_metrics) >= 4:
            weekly_metrics['MovingAvgEfficiency'] = weekly_metrics['AvgEfficiency'].rolling(window=4, min_periods=1).mean()
        else:
            weekly_metrics['MovingAvgEfficiency'] = weekly_metrics['AvgEfficiency']
        
        # Create two subplots with shared x-axis
        fig_0 = make_subplots(rows=2, cols=1, shared_xaxes=True, 
                             vertical_spacing=0.1, 
                             row_heights=[0.7, 0.3],
                             subplot_titles=(f'Weekly Efficiency Trend for {target_name}', 'Job Complexity'))
        
        # Add the efficiency line to top subplot
        fig_0.add_trace(go.Scatter(
            x=weekly_metrics['WeekStart'],
            y=weekly_metrics['AvgEfficiency'],
            name='Weekly Efficiency',
            mode='markers+lines',
            marker=dict(size=8),
            line=dict(width=1, color='rgb(31, 119, 180)'),
        ), row=1, col=1)
        
        # Add moving average line to top subplot
        fig_0.add_trace(go.Scatter(
            x=weekly_metrics['WeekStart'],
            y=weekly_metrics['MovingAvgEfficiency'],
            name='4-Week Moving Average',
            mode='lines',
            line=dict(width=3, color='rgb(31, 119, 180)', dash='solid')
        ), row=1, col=1)
        
        # Add reference line to top subplot
        fig_0.add_shape(
            type="line",
            x0=weekly_metrics['WeekStart'].min(),
            x1=weekly_metrics['WeekStart'].max(),
            y0=1.0,
            y1=1.0,
            line=dict(color="red", width=2, dash="dash"),
            row=1, col=1
        )
        
        # Add the production standard as a bar chart in bottom subplot
        fig_0.add_trace(go.Bar(
            x=weekly_metrics['WeekStart'],
            y=weekly_metrics['AvgProdStandard'],
            name='Employee Standard Hours',
            marker_color='rgba(255, 127, 14, 0.7)',
        ), row=2, col=1)
        
        # Calculate and add 4-week moving average for group standard hours
        weekly_metrics['GroupAvgMovingAvg'] = weekly_metrics['GroupAvgProdStandard'].rolling(
            window=4, min_periods=1).mean()
            
        # Add the smoothed group average as a line
        fig_0.add_trace(go.Scatter(
            x=weekly_metrics['WeekStart'],
            y=weekly_metrics['GroupAvgMovingAvg'],
            name='Group Average (4-Week Moving)',
            mode='lines',
            line=dict(width=2, color='rgb(44, 160, 44)'),
            showlegend=True
        ), row=2, col=1)

        # Update layout
        fig_0.update_layout(
            height=900,  # Increase height to fill more of the frame
            autosize=True,  # Allow the plot to resize with container
            margin=dict(l=50, r=50, t=60, b=50),  # Maintain reasonable margins
            showlegend=True,
            hovermode='x unified',
            hoverlabel=dict(namelength=-1),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            plot_bgcolor='rgba(240, 240, 250, 0.8)',  # Lighter background
        )
        
        # Update axis labels
        fig_0.update_yaxes(title_text="Efficiency Ratio", row=1, col=1)
        fig_0.update_yaxes(title_text="Std Hours Per Part", row=2, col=1)
        fig_0.update_xaxes(title_text="Week Starting", row=2, col=1)
        
        # Add a custom hover template for weekly data points
        fig_0.update_traces(
            selector=dict(name='Weekly Efficiency'),
            hovertemplate="Week: %{x}<br>" +
                         "Efficiency: %{y:.2f}<br>" +
                         "Jobs: " + weekly_metrics['UniqueJobs'].astype(str) + "<br>" +
                         "Operations: " + weekly_metrics['UniqueOperations'].astype(str) + "<br>" +
                         "Sample Size: " + weekly_metrics['SampleSize'].astype(str)
        )
        
        # Update hover template for the standard hours bar chart
        fig_0.update_traces(
            selector=dict(name='Employee Standard Hours'),
            hovertemplate="Week: %{x}<br>" +
                         "Employee Standard Hours: %{y:.3f}<br>"
        )
        
        # Update hover template for the moving average
        fig_0.update_traces(
            selector=dict(name='Group Average (4-Week Moving)'),
            hovertemplate="Week: %{x}<br>" +
                         "Group Average (4-Week Moving): %{y:.3f}<br>"
        )
        
        # Add a reference annotation
        fig_0.add_annotation(
            x=weekly_metrics['WeekStart'].min(),
            y=1.0,
            text="Target",
            showarrow=False,
            xshift=-40,
            font=dict(color="red"),
            row=1, col=1
        )
    else:
        # Create empty figure with a message if no data
        fig_0 = go.Figure()
        fig_0.add_annotation(
            text="No weekly data available for this employee",
            xref="paper", yref="paper",
            x=0.5, y=0.5,
            showarrow=False,
            font=dict(size=16)
        )
    
    # --- Chart 1: Efficiency Ratio per Job/Operation ---
    # Group by Job/Op for the selected user
    df_job_op = df_user.groupby(['JobNum', 'OprSeq'], as_index=False).agg(
        SumTotalLaborHrs=('LaborHrs', 'sum'),
        ProdStandard=('ProdStandard', 'first'), # Assumes ProdStd constant per Job/Op
        ProdQty=('ProdQty', 'first'),           # Assumes ProdQty constant per JobNum
        BasePartNum=('BasePartNum', 'first'),   # **** Added BasePartNum to aggregation ****
        PartDescription=('PartDescription', 'first') # Added for clarity
    )
    
    # Calculate HrsPerUnit
    df_job_op['HrsPerUnit'] = np.where(df_job_op['ProdQty'] > 0,
                                       df_job_op['SumTotalLaborHrs'] / df_job_op['ProdQty'],
                                       np.nan)
    # Calculate Ratio and Difference
    df_job_op['EfficiencyRatio'] = np.where(df_job_op['ProdStandard'] > 0,
                                            df_job_op['HrsPerUnit'] / df_job_op['ProdStandard'],
                                            np.nan)
    df_job_op['TimeDifference'] = df_job_op['HrsPerUnit'] - df_job_op['ProdStandard']

    # Keep only rows with a valid ratio to plot
    df_job_op.dropna(subset=['EfficiencyRatio'], inplace=True)

    if df_job_op.empty:
        return None
        
    # Create combined Job-Op identifier for unique axis labels
    df_job_op['OprSeq'] = df_job_op['OprSeq'].astype(str) # Ensure OprSeq is string
    df_job_op['JobOp'] = df_job_op['JobNum'].astype(str) + '-' + df_job_op['OprSeq']

    # Create the figure
    fig_1 = px.bar(df_job_op.sort_values('JobOp'), 
                   x='JobOp', y='EfficiencyRatio',
                   title=f"Job/Operation Efficiency Ratio for {target_name}",
                   labels={'EfficiencyRatio': 'Efficiency Ratio (Actual/Standard)', 'JobOp': 'Job-Operation'},
                   hover_data={'BasePartNum': True,
                              'PartDescription': True,
                              'TimeDifference': ':.2f', 'HrsPerUnit': ':.2f',
                              'ProdStandard': ':.2f', 'SumTotalLaborHrs':':.2f', 'ProdQty':':.0f'}
                  )
    
    # Add horizontal line at y=1 (Standard efficiency)
    fig_1.add_trace(
        go.Scatter(
            x=[None],
            y=[None],
            mode='lines',
            name='Standard (Target)',
            line=dict(color='red', dash='dash'),
            showlegend=True
        )
    )
    fig_1.add_hline(
        y=1.0, 
        line_dash="dash", 
        line_color="red",
        annotation=None  # Remove the annotation but keep the line
    )

    fig_1.update_layout(
        legend=dict(
            orientation="h",       # Horizontal orientation
            yanchor="bottom",      # Anchor point
            y=1.02,                # Position just above the plot area
            xanchor="right",       # Anchor to right
            x=1,                   # All the way to the right
            bgcolor="rgba(255,255,255,0.8)"  # Semi-transparent background
        ),
        legend_title_text='',      # No legend title
        margin=dict(t=80)          # Add some extra space at the top for the legend
    )

    fig_1.update_xaxes(tickangle=45, type='category')
    
    # --- Chart 2: Avg Efficiency Ratio per Part/Operation ---
    # Group the JOB/OP level data by BasePart/Op
    df_part_op = df_job_op.groupby(['BasePartNum', 'OprSeq'], as_index=False).agg(
        # Calculate Avg of the NORMALIZED HrsPerUnit for this Part/Op across jobs
        AvgHrsPerUnit=('HrsPerUnit', 'mean'),
        # Calculate Avg standard if it varies for same BasePart/Op across different jobs
        AvgProdStandard=('ProdStandard', 'mean'),
        # Count how many unique Job/Op instances contribute to this Part/Op average
        JobOpInstanceCount=('JobNum', 'nunique'), # Count distinct jobs for this part/op
        PartDescription=('PartDescription', 'first') # Added for clarity
    )
    
    # Calculate Avg Ratio and Difference
    df_part_op['AvgEfficiencyRatio'] = np.where(df_part_op['AvgProdStandard'] > 0,
                                               df_part_op['AvgHrsPerUnit'] / df_part_op['AvgProdStandard'],
                                               np.nan)
    df_part_op['AvgTimeDifference'] = df_part_op['AvgHrsPerUnit'] - df_part_op['AvgProdStandard']

    # Keep only rows with a valid ratio
    df_part_op.dropna(subset=['AvgEfficiencyRatio'], inplace=True)

    # Skip chart 2 if no valid data
    fig_2 = None
    if not df_part_op.empty:
        # Create combined Part-Op identifier
        df_part_op['OprSeq'] = df_part_op['OprSeq'].astype(str) # Ensure OprSeq is string
        df_part_op['PartOp'] = df_part_op['BasePartNum'].astype(str) + '-' + df_part_op['OprSeq']

        fig_2 = px.bar(df_part_op.sort_values('PartOp'), # Sort for consistent axis
                       x='PartOp', y='AvgEfficiencyRatio',
                       title=f"Part/Operation Average Efficiency Ratio for {target_name}",
                       labels={'AvgEfficiencyRatio': 'Avg Efficiency Ratio (NormHrs/Std)', 'PartOp': 'BasePart-Operation'},
                       # Include Difference and original Avg values in hover
                       hover_data={'PartDescription': True, 'AvgTimeDifference': ':.2f', 'AvgHrsPerUnit': ':.3f',
                                  'AvgProdStandard': ':.3f', 'JobOpInstanceCount': True}
                      )
        
        # Add horizontal line at y=1
        fig_2.add_trace(
            go.Scatter(
                x=[None],
                y=[None],
                mode='lines',
                name='Standard (Target)',
                line=dict(color='red', dash='dash'),
                showlegend=True
            )
        )
        fig_2.add_hline(
            y=1.0, 
            line_dash="dash", 
            line_color="red",
            annotation=None  # Remove the annotation but keep the line
        )

        fig_2.update_layout(
            legend=dict(
                orientation="h",
                yanchor="bottom", 
                y=1.02,
                xanchor="right",
                x=1,
                bgcolor="rgba(255,255,255,0.8)"
            ),
            legend_title_text='',
            margin=dict(t=80)
        )

        fig_2.update_xaxes(tickangle=45, type='category')
    
    # Return all figures with weekly trend first
    return {
        'weekly_trend_figure': fig_0,
        'job_op_figure': fig_1,
        'part_op_figure': fig_2
    } 