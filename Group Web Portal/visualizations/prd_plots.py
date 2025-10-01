import plotly.graph_objects as go
import pandas as pd
from datetime import datetime
import logging

def plot_department_prd_analysis(data):
    """
    Create a bar chart showing monthly PRD counts for the department.
    No sensitive information is displayed.
    
    Args:
        data (pd.DataFrame): DataFrame containing PRD data
            
    Returns:
        dict: Dictionary containing the plotly figure
    """
    try:
        # Check if data is empty or None
        if data is None or data.empty:
            fig = go.Figure()
            fig.add_annotation(
                text="No PRDs found for the selected time period",
                xref="paper",
                yref="paper",
                x=0.5,
                y=0.5,
                showarrow=False,
                font=dict(size=16)
            )
            fig.update_layout(
                title="Department PRDs",
                height=400,
                margin=dict(t=50, b=50, l=50, r=50)
            )
            return {'prd_analysis': fig}

        # Convert to datetime and extract month
        data['created'] = pd.to_datetime(data['created'])
        data['month'] = data['created'].dt.strftime('%Y-%m')
        
        # Count PRDs per month
        monthly_counts = data.groupby('month').size().reset_index()
        monthly_counts.columns = ['month', 'count']
        
        # Create the figure
        fig = go.Figure()
        
        # Add bar for PRDs
        fig.add_trace(go.Bar(
            x=monthly_counts['month'],
            y=monthly_counts['count'],
            name='PRDs',
            marker_color='blue',
            hovertemplate="<b>Month:</b> %{x}<br>" +
                         "<b>PRDs:</b> %{y}<br>" +
                         "<extra></extra>"
        ))
        
        # Update layout
        fig.update_layout(
            title="Department PRDs",
            xaxis_title="Month",
            yaxis_title="Number of PRDs",
            showlegend=True,
            template='plotly_white',
            height=400,
            margin=dict(t=50, b=50, l=50, r=50),
            yaxis=dict(
                tickmode='linear',
                tick0=0,
                dtick=1  # Force whole number ticks since we're counting discrete events
            )
        )
        
        # Add gridlines
        fig.update_xaxes(showgrid=True, gridwidth=1, gridcolor='LightGray')
        fig.update_yaxes(showgrid=True, gridwidth=1, gridcolor='LightGray')
        
        return {'prd_analysis': fig}
        
    except Exception as e:
        logging.error(f"Error in plot_department_prd_analysis: {str(e)}")
        return None

def plot_employee_prd_table(data, employee_name):
    """
    Create a table visualization for an employee's PRDs.
    
    Args:
        data (pd.DataFrame): DataFrame containing PRD data
        employee_name (str): Name of the employee to filter for
        
    Returns:
        dict: Dictionary containing the plotly figure
    """
    try:
        # Check if data is empty or None
        if data is None or data.empty:
            fig = go.Figure()
            fig.add_annotation(
                text="No PRDs found for the selected time period",
                xref="paper",
                yref="paper",
                x=0.5,
                y=0.5,
                showarrow=False,
                font=dict(size=16)
            )
            fig.update_layout(
                title='PRDs',
                height=400,
                margin=dict(t=50, b=20, l=20, r=20)
            )
            return {'prd_table': fig}

        # Filter for the specific employee
        emp_data = data[data['ResponsibleEmpName'] == employee_name].copy()
        
        # Check if employee data is empty
        if emp_data.empty:
            fig = go.Figure()
            fig.add_annotation(
                text=f"No PRDs found for {employee_name} in the selected time period",
                xref="paper",
                yref="paper",
                x=0.5,
                y=0.5,
                showarrow=False,
                font=dict(size=16)
            )
            fig.update_layout(
                title='PRDs',
                height=400,
                margin=dict(t=50, b=20, l=20, r=20)
            )
            return {'prd_table': fig}
            
        # Sort by date
        emp_data['created'] = pd.to_datetime(emp_data['created'])
        emp_data = emp_data.sort_values('created', ascending=False)
        
        # Create the table figure
        fig = go.Figure(data=[go.Table(
            header=dict(
                values=['<b>Date</b>', '<b>Issue</b>', '<b>Sales Order</b>', '<b>Description</b>'],
                fill_color='lightblue',
                align='left',
                font=dict(size=12)
            ),
            cells=dict(
                values=[
                    emp_data['created'].dt.strftime('%Y-%m-%d'),
                    emp_data['issue'],
                    emp_data['SalesOrderNos'],
                    emp_data['description']
                ],
                align='left',
                font=dict(size=11)
            )
        )])
        
        # Update layout
        fig.update_layout(
            title='PRDs',
            height=400,
            margin=dict(t=50, b=20, l=20, r=20)
        )
        
        return {'prd_table': fig}
        
    except Exception as e:
        logging.error(f"Error in plot_employee_prd_table: {str(e)}")
        return None

def plot_all_employees_prd_table(data):
    """
    Create a table visualization showing PRDs for all employees.
    
    Args:
        data (pd.DataFrame): DataFrame containing PRD data
        
    Returns:
        dict: Dictionary containing the plotly figure
    """
    try:
        # Check if data is empty or None
        if data is None or data.empty:
            fig = go.Figure()
            fig.add_annotation(
                text="No PRDs found for the selected time period",
                xref="paper",
                yref="paper",
                x=0.5,
                y=0.5,
                showarrow=False,
                font=dict(size=16)
            )
            fig.update_layout(
                title="Department PRD Records",
                height=400,
                margin=dict(t=50, b=20, l=20, r=20)
            )
            return {'all_prd_table': fig}
            
        # Sort by date
        data['created'] = pd.to_datetime(data['created'])
        data = data.sort_values('created', ascending=False)
        
        # Create the table figure
        fig = go.Figure(data=[go.Table(
            header=dict(
                values=['<b>Date</b>', '<b>Issue</b>', '<b>Employee</b>', '<b>Job Number</b>', '<b>Description</b>'],
                fill_color='lightblue',
                align='left',
                font=dict(size=12)
            ),
            cells=dict(
                values=[
                    data['created'].dt.strftime('%Y-%m-%d'),
                    data['issue'],
                    data['ResponsibleEmpName'],
                    data['Jobs'],
                    data['description']
                ],
                align='left',
                font=dict(size=11)
            )
        )])
        
        # Update layout
        fig.update_layout(
            title="Department PRD Records",
            height=600,  # Increased height for better visibility
            margin=dict(t=50, b=20, l=20, r=20)
        )
        
        return {'all_prd_table': fig}
        
    except Exception as e:
        logging.error(f"Error in plot_all_employees_prd_table: {str(e)}")
        return None 