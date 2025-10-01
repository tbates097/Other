# visualizations/indirect_hours_plots.py
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import logging

def plot_indirect_hours_analysis(data, title, is_employee=False):
    """
    Create a plot for indirect hours analysis.
    
    Args:
        data (pd.DataFrame): DataFrame containing the indirect hours data with columns:
            - LaborMonth: Month of the data
            - Name: Employee name
            - IndividualMonthlyTotalHours: Hours for the employee
            - GroupAverageMonthlyHours: Average hours for the group
        title (str): Title for the plot
        is_employee (bool): Whether this is for an individual employee or department view
        
    Returns:
        dict: Dictionary containing the plotly figure
    """
    try:
        # Create figure with secondary y-axis
        fig = go.Figure()
        
        if is_employee:
            # For employee view, show individual hours vs group average
            fig.add_trace(go.Bar(
                x=data['LaborMonth'],
                y=data['IndividualMonthlyTotalHours'],
                name='Individual Hours',
                marker_color='rgb(31, 119, 180)',
                hovertemplate="<b>Month:</b> %{x}<br>" +
                             "<b>Hours:</b> %{y:.1f}<extra></extra>"
            ))
            
            fig.add_trace(go.Scatter(
                x=data['LaborMonth'],
                y=data['GroupAverageMonthlyHours'],
                name='Group Average',
                mode='lines+markers',
                line=dict(color='red', width=2, dash='dash'),
                marker=dict(size=8),
                hovertemplate="<b>Month:</b> %{x}<br>" +
                             "<b>Group Average:</b> %{y:.1f}<extra></extra>"
            ))
        else:
            # For department view, show total hours for all employees
            # Group by month and sum the hours
            monthly_totals = data.groupby('LaborMonth')['IndividualMonthlyTotalHours'].sum().reset_index()
            
            fig.add_trace(go.Bar(
                x=monthly_totals['LaborMonth'],
                y=monthly_totals['IndividualMonthlyTotalHours'],
                name='Total Department Hours',
                marker_color='rgb(31, 119, 180)',
                hovertemplate="<b>Month:</b> %{x}<br>" +
                             "<b>Total Hours:</b> %{y:.1f}<extra></extra>"
            ))
            
            # Add moving average
            window_size = min(3, len(monthly_totals))
            monthly_totals['Moving Average'] = monthly_totals['IndividualMonthlyTotalHours'].rolling(
                window=window_size, min_periods=1).mean()
            
            fig.add_trace(go.Scatter(
                x=monthly_totals['LaborMonth'],
                y=monthly_totals['Moving Average'],
                name=f'{window_size}-Month Moving Average',
                mode='lines',
                line=dict(color='red', width=2, dash='dash'),
                hovertemplate="<b>Month:</b> %{x}<br>" +
                             "<b>Moving Average:</b> %{y:.1f}<extra></extra>"
            ))
        
        # Update layout
        fig.update_layout(
            title='Indirect Hours',
            xaxis_title="Month",
            yaxis_title="Hours",
            plot_bgcolor='white',
            paper_bgcolor='white',
            template='plotly_white',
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
            margin=dict(t=80),
            xaxis=dict(
                gridcolor='rgba(211, 211, 211, 0.5)',
                showgrid=True,
                zeroline=True,
                zerolinecolor='rgba(211, 211, 211, 0.8)',
                zerolinewidth=2
            ),
            yaxis=dict(
                gridcolor='rgba(211, 211, 211, 0.5)',
                showgrid=True,
                zeroline=True,
                zerolinecolor='rgba(211, 211, 211, 0.8)',
                zerolinewidth=2
            )
        )
        
        return {'indirect_hours': fig}
        
    except Exception as e:
        logging.error(f"Error creating indirect hours plot: {str(e)}")
        return None