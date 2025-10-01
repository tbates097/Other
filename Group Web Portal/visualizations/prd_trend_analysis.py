import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import numpy as np
from datetime import datetime, timedelta

def calculate_moving_average(data, window=3):
    """Calculate moving average for the data."""
    return data.rolling(window=window, min_periods=1).mean()

def plot_prd_trend_analysis(prd_data, department_id):
    """
    Create visualizations for PRD trend analysis including moving averages and trend identification.
    
    Args:
        prd_data (pd.DataFrame): DataFrame containing PRD data
        department_id (str): Department identifier
    
    Returns:
        dict: Dictionary containing the generated figures
    """
    try:
        # Ensure we have a Date column
        if 'created' not in prd_data.columns:
            raise ValueError("PRD data must contain a 'created' column")
            
        # Convert Date to datetime if it's not already
        prd_data['created'] = pd.to_datetime(prd_data['created'])
        
        # Group by month and count PRDs
        monthly_prds = prd_data.groupby(prd_data['created'].dt.to_period('M')).size().reset_index()
        monthly_prds.columns = ['created', 'PRD_Count']
        monthly_prds['created'] = monthly_prds['created'].dt.to_timestamp()
        
        # Calculate moving averages
        monthly_prds['3_Month_MA'] = calculate_moving_average(monthly_prds['PRD_Count'], window=3)
        monthly_prds['6_Month_MA'] = calculate_moving_average(monthly_prds['PRD_Count'], window=6)
        monthly_prds['12_Month_MA'] = calculate_moving_average(monthly_prds['PRD_Count'], window=12)
        
        # Create subplots
        fig = make_subplots(
            rows=2, cols=1,
            subplot_titles=('Monthly PRD Count with Moving Averages', 'PRD Trend Analysis'),
            vertical_spacing=0.15,
            row_heights=[0.7, 0.3]
        )
        
        # Add monthly PRD count bars
        fig.add_trace(
            go.Bar(
                x=monthly_prds['created'],
                y=monthly_prds['PRD_Count'],
                name='Monthly PRD Count',
                marker_color='lightblue',
                opacity=0.7
            ),
            row=1, col=1
        )
        
        # Add moving averages
        fig.add_trace(
            go.Scatter(
                x=monthly_prds['created'],
                y=monthly_prds['3_Month_MA'],
                name='3-Month Moving Average',
                line=dict(color='red', width=2)
            ),
            row=1, col=1
        )
        
        fig.add_trace(
            go.Scatter(
                x=monthly_prds['created'],
                y=monthly_prds['6_Month_MA'],
                name='6-Month Moving Average',
                line=dict(color='green', width=2)
            ),
            row=1, col=1
        )
        
        fig.add_trace(
            go.Scatter(
                x=monthly_prds['created'],
                y=monthly_prds['12_Month_MA'],
                name='12-Month Moving Average',
                line=dict(color='purple', width=2)
            ),
            row=1, col=1
        )
        
        # Calculate trend indicators
        monthly_prds['Trend'] = monthly_prds['PRD_Count'].diff()
        monthly_prds['Trend_Direction'] = np.where(monthly_prds['Trend'] > 0, 'Increasing', 
                                                 np.where(monthly_prds['Trend'] < 0, 'Decreasing', 'Stable'))
        
        # Add trend analysis
        fig.add_trace(
            go.Scatter(
                x=monthly_prds['created'],
                y=monthly_prds['Trend'],
                name='Month-over-Month Change',
                line=dict(color='orange', width=2),
                fill='tozeroy'
            ),
            row=2, col=1
        )
        
        # Update layout
        fig.update_layout(
            title=f'PRD Trend Analysis - {department_id} Department',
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
            yaxis_title='Number of PRDs',
            yaxis2_title='Month-over-Month Change'
        )
        
        # Add annotations for significant trends
        significant_changes = monthly_prds[abs(monthly_prds['Trend']) > monthly_prds['PRD_Count'].std()]
        for idx, row in significant_changes.iterrows():
            fig.add_annotation(
                x=row['created'],
                y=row['PRD_Count'],
                text=f"Change: {row['Trend']:+.0f}",
                showarrow=True,
                arrowhead=1,
                ax=0,
                ay=-40
            )
        
        # Calculate and add summary statistics
        summary_stats = {
            'Total PRDs': monthly_prds['PRD_Count'].sum(),
            'Average Monthly PRDs': monthly_prds['PRD_Count'].mean(),
            'Max Monthly PRDs': monthly_prds['PRD_Count'].max(),
            'Min Monthly PRDs': monthly_prds['PRD_Count'].min(),
            'Current Trend': monthly_prds['Trend_Direction'].iloc[-1]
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
        
        return {'prd_trend': fig}
        
    except Exception as e:
        print(f"Error in plot_prd_trend_analysis: {str(e)}")
        return None 