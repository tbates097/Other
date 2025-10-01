import pandas as pd
import plotly.graph_objects as go
import numpy as np

def plot_department_analysis(df):
    """
    Create department-wide weekly efficiency analysis charts.
    
    Args:
        df: DataFrame containing the CMP data
        
    Returns:
        dict: Dictionary containing plotly figures
    """
    # Calculate efficiency at Job-Operation level first
    df_job_op = df.groupby(['JobNum', 'OprSeq', 'StartDate']).agg({
        'LaborHrs': 'sum',
        'ProdStandard': 'first',
        'ProdQty': 'first'
    }).reset_index()
    
    # Calculate efficiency ratios
    df_job_op['HrsPerUnit'] = np.where(df_job_op['ProdQty'] > 0,
                                      df_job_op['LaborHrs'] / df_job_op['ProdQty'],
                                      np.nan)
    df_job_op['EfficiencyRatio'] = np.where(df_job_op['ProdStandard'] > 0,
                                           df_job_op['HrsPerUnit'] / df_job_op['ProdStandard'],
                                           np.nan)
    
    # Add week start date
    df_job_op['WeekStart'] = pd.to_datetime(df_job_op['StartDate']).dt.to_period('W').dt.start_time
    
    # Calculate weekly metrics with confidence intervals
    weekly_metrics = df_job_op.groupby('WeekStart').agg({
        'JobNum': 'nunique',
        'OprSeq': 'nunique',
        'EfficiencyRatio': ['mean', 'std', 'count', 'sem'],
        'ProdStandard': 'mean'
    }).reset_index()
    
    # Flatten column names and calculate confidence intervals
    weekly_metrics.columns = ['WeekStart', 'UniqueJobs', 'UniqueOperations', 
                            'AvgEfficiency', 'StdDevEfficiency', 'SampleSize',
                            'StdError', 'AvgProdStandard']
    
    # Calculate 95% confidence intervals
    confidence_level = 0.95
    z_score = 1.28  # z-score for 95% confidence level
    weekly_metrics['CI_Lower'] = weekly_metrics['AvgEfficiency'] - (z_score * weekly_metrics['StdError'])
    weekly_metrics['CI_Upper'] = weekly_metrics['AvgEfficiency'] + (z_score * weekly_metrics['StdError'])
    
    # After calculating weekly metrics, create a month column
    weekly_metrics['Month'] = pd.to_datetime(weekly_metrics['WeekStart']).dt.to_period('M')

    # Calculate monthly aggregates for confidence intervals
    monthly_metrics = weekly_metrics.groupby('Month').agg({
        'UniqueJobs': 'sum',
        'UniqueOperations': 'sum',
        'AvgEfficiency': lambda x: np.average(x, weights=weekly_metrics.loc[x.index, 'SampleSize']),
        'StdDevEfficiency': 'mean',  # This is an approximation
        'SampleSize': 'sum',
        'StdError': lambda x: np.sqrt(np.sum(x**2)) / len(x)  # Combined standard error
    }).reset_index()

    # Calculate confidence intervals at monthly level
    monthly_metrics['CI_Lower'] = monthly_metrics['AvgEfficiency'] - (1.28 * monthly_metrics['StdError'])
    monthly_metrics['CI_Upper'] = monthly_metrics['AvgEfficiency'] + (1.28 * monthly_metrics['StdError'])

    # Create a mapping from weeks to their corresponding monthly CI values
    ci_mapping = {}
    for _, week_row in weekly_metrics.iterrows():
        month = week_row['Month']
        monthly_rows = monthly_metrics[monthly_metrics['Month'] == month]
        if not monthly_rows.empty:
            monthly_row = monthly_rows.iloc[0]
            ci_mapping[week_row['WeekStart']] = {
                'CI_Lower': monthly_row['CI_Lower'],
                'CI_Upper': monthly_row['CI_Upper']
            }
        else:
            ci_mapping[week_row['WeekStart']] = {
                'CI_Lower': week_row['CI_Lower'],
                'CI_Upper': week_row['CI_Upper']
            }

    # Update the weekly_metrics with monthly CI values
    weekly_metrics['CI_Lower_Monthly'] = weekly_metrics['WeekStart'].map(lambda x: ci_mapping.get(x, {'CI_Lower': None})['CI_Lower'])
    weekly_metrics['CI_Upper_Monthly'] = weekly_metrics['WeekStart'].map(lambda x: ci_mapping.get(x, {'CI_Upper': None})['CI_Upper'])
    
    # Create bar chart with confidence intervals
    fig = go.Figure()
    
    # Add the main line for average efficiency
    fig.add_trace(go.Scatter(
        x=weekly_metrics['WeekStart'],
        y=weekly_metrics['AvgEfficiency'],
        name='Weekly Efficiency',
        mode='lines+markers',
        line=dict(width=1.5, color='rgb(31, 119, 180)'),
        marker=dict(size=6)
    ))

    # Add reference line to legend first (invisible trace)
    fig.add_trace(
        go.Scatter(
            x=[None],
            y=[None],
            mode='lines',
            name='Standard (Target)',
            line=dict(color='red', dash='dash'),
            showlegend=True
        )
    )
    
    # Add the actual line without annotation
    fig.add_hline(
        y=1.0,
        line_dash="dash",
        line_color="red",
        annotation=None
    )
    
    # Now use these monthly-based CIs in your visualization
    fig.add_trace(go.Scatter(
        x=weekly_metrics['WeekStart'].tolist() + weekly_metrics['WeekStart'].tolist()[::-1],
        y=weekly_metrics['CI_Upper_Monthly'].tolist() + weekly_metrics['CI_Lower_Monthly'].tolist()[::-1],
        fill='toself',
        fillcolor='rgba(31, 119, 180, 0.2)',
        line=dict(color='rgba(255, 255, 255, 0)'),
        hoverinfo='skip',
        showlegend=False,
        name='Monthly Confidence Interval'
    ))
    
    # After creating the month column, calculate the 4-week moving average
    # Make sure weekly metrics is sorted by date first
    weekly_metrics = weekly_metrics.sort_values('WeekStart')

    # Calculate 4-week moving average
    if len(weekly_metrics) >= 4:
        weekly_metrics['MovingAvgEfficiency'] = weekly_metrics['AvgEfficiency'].rolling(window=4, min_periods=1).mean()
    else:
        weekly_metrics['MovingAvgEfficiency'] = weekly_metrics['AvgEfficiency']

    # Now add the moving average line to the plot (after adding main efficiency line)
    fig.add_trace(go.Scatter(
        x=weekly_metrics['WeekStart'],
        y=weekly_metrics['MovingAvgEfficiency'],
        name='4-Week Moving Average',
        mode='lines',
        line=dict(width=3, color='rgb(0, 90, 150)')  # Darker blue for the trend line
    ))
    
    # Update layout
    fig.update_layout(
        title='Department Weekly Efficiency Ratio',
        xaxis_title="Week Starting",
        yaxis_title="Average Efficiency Ratio",
        showlegend=True,
        hovermode='x unified',
        hoverlabel=dict(namelength=-1),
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
    
    # Add hover template
    fig.update_traces(
        hovertemplate="Week: %{x}<br>" +
                     "Efficiency: %{y:.2f}<br>" +
                     "Jobs: " + weekly_metrics['UniqueJobs'].astype(str) + "<br>" +
                     "Operations: " + weekly_metrics['UniqueOperations'].astype(str) + "<br>" +
                     "Sample Size: " + weekly_metrics['SampleSize'].astype(str)
    )
    
    return {'weekly_efficiency': fig} 