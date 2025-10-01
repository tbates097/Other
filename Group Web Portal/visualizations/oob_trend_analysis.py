import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import numpy as np
from datetime import datetime, timedelta

def calculate_moving_average(data, window=3):
    """Calculate moving average for the data."""
    return data.rolling(window=window, min_periods=1).mean()

def plot_oob_trend_analysis(oob_data, department_id):
    """
    Create visualizations for OOB trend analysis including moving averages and trend identification.
    
    Args:
        oob_data (pd.DataFrame): DataFrame containing OOB data
        department_id (str): Department identifier
    
    Returns:
        dict: Dictionary containing the generated figures
    """
    try:
        # Ensure we have a Date column
        if 'created' not in oob_data.columns:
            raise ValueError("OOB data must contain a 'created' column")
            
        # Convert Date to datetime if it's not already
        oob_data['created'] = pd.to_datetime(oob_data['created'])
        
        # Group by month and count OOBs
        monthly_oobs = oob_data.groupby(oob_data['created'].dt.to_period('M')).size().reset_index()
        monthly_oobs.columns = ['created', 'OOB_Count']
        monthly_oobs['created'] = monthly_oobs['created'].dt.to_timestamp()
        
        # Calculate moving averages
        monthly_oobs['3_Month_MA'] = calculate_moving_average(monthly_oobs['OOB_Count'], window=3)
        monthly_oobs['6_Month_MA'] = calculate_moving_average(monthly_oobs['OOB_Count'], window=6)
        monthly_oobs['12_Month_MA'] = calculate_moving_average(monthly_oobs['OOB_Count'], window=12)
        
        # Create subplots
        fig = make_subplots(
            rows=2, cols=1,
            subplot_titles=('Monthly OOB Count with Moving Averages', 'OOB Trend Analysis'),
            vertical_spacing=0.15,
            row_heights=[0.7, 0.3]
        )
        
        # Add monthly OOB count bars
        fig.add_trace(
            go.Bar(
                x=monthly_oobs['created'],
                y=monthly_oobs['OOB_Count'],
                name='Monthly OOB Count',
                marker_color='lightgreen',
                opacity=0.7
            ),
            row=1, col=1
        )
        
        # Add moving averages
        fig.add_trace(
            go.Scatter(
                x=monthly_oobs['created'],
                y=monthly_oobs['3_Month_MA'],
                name='3-Month Moving Average',
                line=dict(color='red', width=2)
            ),
            row=1, col=1
        )
        
        fig.add_trace(
            go.Scatter(
                x=monthly_oobs['created'],
                y=monthly_oobs['6_Month_MA'],
                name='6-Month Moving Average',
                line=dict(color='blue', width=2)
            ),
            row=1, col=1
        )
        
        fig.add_trace(
            go.Scatter(
                x=monthly_oobs['created'],
                y=monthly_oobs['12_Month_MA'],
                name='12-Month Moving Average',
                line=dict(color='purple', width=2)
            ),
            row=1, col=1
        )
        
        # Calculate trend indicators
        monthly_oobs['Trend'] = monthly_oobs['OOB_Count'].diff()
        monthly_oobs['Trend_Direction'] = np.where(monthly_oobs['Trend'] > 0, 'Increasing', 
                                                 np.where(monthly_oobs['Trend'] < 0, 'Decreasing', 'Stable'))
        
        # Add trend analysis
        fig.add_trace(
            go.Scatter(
                x=monthly_oobs['created'],
                y=monthly_oobs['Trend'],
                name='Month-over-Month Change',
                line=dict(color='orange', width=2),
                fill='tozeroy'
            ),
            row=2, col=1
        )
        
        # Update layout
        fig.update_layout(
            title=f'OOB Trend Analysis - {department_id} Department',
            height=1000,
            showlegend=True,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1
            ),
            xaxis2_title='Date',
            yaxis_title='Number of OOBs',
            yaxis2_title='Month-over-Month Change'
        )
        
        # Add annotations for significant trends
        significant_changes = monthly_oobs[abs(monthly_oobs['Trend']) > monthly_oobs['OOB_Count'].std()]
        for idx, row in significant_changes.iterrows():
            fig.add_annotation(
                x=row['created'],
                y=row['OOB_Count'],
                text=f"Change: {row['Trend']:+.0f}",
                showarrow=True,
                arrowhead=1,
                ax=0,
                ay=-40
            )
        
        # Calculate and add summary statistics
        summary_stats = {
            'Total OOBs': monthly_oobs['OOB_Count'].sum(),
            'Average Monthly OOBs': monthly_oobs['OOB_Count'].mean(),
            'Max Monthly OOBs': monthly_oobs['OOB_Count'].max(),
            'Min Monthly OOBs': monthly_oobs['OOB_Count'].min(),
            'Current Trend': monthly_oobs['Trend_Direction'].iloc[-1]
        }
        
        # Add summary statistics as annotations
        stats_text = '<br>'.join([f"{k}: {v:.1f}" if isinstance(v, float) else f"{k}: {v}" 
                                for k, v in summary_stats.items()])
        
        fig.add_annotation(
            xref="paper", yref="paper",
            x=0.02, y=0.98,
            text=stats_text,
            showarrow=False,
            align="left",
            bgcolor="rgba(255, 255, 255, 0.8)",
            bordercolor="black",
            borderwidth=1,
            borderpad=4
        )
        
        return {'oob_trend': fig}
        
    except Exception as e:
        print(f"Error in plot_oob_trend_analysis: {str(e)}")
        return None 