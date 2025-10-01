import plotly.graph_objects as go
import pandas as pd
from datetime import datetime
import logging

def plot_department_oob_analysis(data):
    """
    Create a bar chart showing monthly OOB counts for the department.
    No sensitive information is displayed.
    
    Args:
        data (pd.DataFrame): DataFrame containing OOB data
            
    Returns:
        dict: Dictionary containing the plotly figure
    """
    try:
        # Check if data is empty or None
        if data is None or data.empty:
            fig = go.Figure()
            fig.add_annotation(
                text="No OOBs found for the selected time period",
                xref="paper",
                yref="paper",
                x=0.5,
                y=0.5,
                showarrow=False,
                font=dict(size=16)
            )
            fig.update_layout(
                title="Department OOBs",
                height=400,
                margin=dict(t=50, b=50, l=50, r=50)
            )
            return {'oob_analysis': fig}

        # Convert to datetime and extract month
        data['created'] = pd.to_datetime(data['created'])
        data['month'] = data['created'].dt.strftime('%Y-%m')
        
        # Count OOBs per month
        monthly_counts = data.groupby('month').size().reset_index()
        monthly_counts.columns = ['month', 'count']
        
        # Create the figure
        fig = go.Figure()
        
        # Add bar for OOBs
        fig.add_trace(go.Bar(
            x=monthly_counts['month'],
            y=monthly_counts['count'],
            name='OOBs',
            marker_color='red',
            hovertemplate="<b>Month:</b> %{x}<br>" +
                         "<b>OOBs:</b> %{y}<br>" +
                         "<extra></extra>"
        ))
        
        # Update layout
        fig.update_layout(
            title="Department OOBs",
            xaxis_title="Month",
            yaxis_title="Number of OOBs",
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
        
        return {'oob_analysis': fig}
        
    except Exception as e:
        logging.error(f"Error in plot_department_oob_analysis: {str(e)}")
        return None

def plot_employee_oob_table(data, employee_name):
    """
    Create a table visualization for an employee's OOBs.
    
    Args:
        data (pd.DataFrame): DataFrame containing OOB data
        employee_name (str): Name of the employee to filter for
        
    Returns:
        dict: Dictionary containing the plotly figure
    """
    try:
        # Check if data is empty or None
        if data is None or data.empty:
            fig = go.Figure()
            fig.add_annotation(
                text="No OOBs found for the selected time period",
                xref="paper",
                yref="paper",
                x=0.5,
                y=0.5,
                showarrow=False,
                font=dict(size=16)
            )
            fig.update_layout(
                title='OOBs',
                height=400,
                margin=dict(t=50, b=20, l=20, r=20)
            )
            return {'oob_table': fig}

        # Filter for the specific employee
        emp_data = data[data['ResponsibleEmpName'] == employee_name].copy()
        
        # Check if employee data is empty
        if emp_data.empty:
            fig = go.Figure()
            fig.add_annotation(
                text=f"No OOBs found for {employee_name} in the selected time period",
                xref="paper",
                yref="paper",
                x=0.5,
                y=0.5,
                showarrow=False,
                font=dict(size=16)
            )
            fig.update_layout(
                title='OOBs',
                height=400,
                margin=dict(t=50, b=20, l=20, r=20)
            )
            return {'oob_table': fig}
            
        # Sort by date
        emp_data['created'] = pd.to_datetime(emp_data['created'])
        emp_data = emp_data.sort_values('created', ascending=False)
        
        # Create the table figure
        fig = go.Figure(data=[go.Table(
            header=dict(
                values=['<b>Date</b>', '<b>Issue</b>', '<b>Sales Order</b>', '<b>Description</b>'],
                fill_color='paleturquoise',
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
            title='OOBs',
            height=400,
            margin=dict(t=50, b=20, l=20, r=20)
        )
        
        return {'oob_table': fig}
        
    except Exception as e:
        logging.error(f"Error in plot_employee_oob_table: {str(e)}")
        return None

def plot_all_employees_oob_table(data):
    """
    Create a table visualization showing OOBs for all employees.
    
    Args:
        data (pd.DataFrame): DataFrame containing OOB data
        
    Returns:
        dict: Dictionary containing the plotly figure
    """
    try:
        # Check if data is empty or None
        if data is None or data.empty:
            fig = go.Figure()
            fig.add_annotation(
                text="No OOBs found for the selected time period",
                xref="paper",
                yref="paper",
                x=0.5,
                y=0.5,
                showarrow=False,
                font=dict(size=16)
            )
            fig.update_layout(
                title="Department OOB Records",
                height=400,
                margin=dict(t=50, b=20, l=20, r=20)
            )
            return {'all_oob_table': fig}
            
        # Sort by date
        data['created'] = pd.to_datetime(data['created'])
        data = data.sort_values('created', ascending=False)
        
        # Create the table figure
        fig = go.Figure(data=[go.Table(
            header=dict(
                values=['<b>Date</b>', '<b>Issue</b>', '<b>Employee</b>', '<b>Department</b>', '<b>Description</b>'],
                fill_color='paleturquoise',
                align='left',
                font=dict(size=12)
            ),
            cells=dict(
                values=[
                    data['created'].dt.strftime('%Y-%m-%d'),
                    data['issue'],
                    data['ResponsibleEmpName'],
                    data['description']
                ],
                align='left',
                font=dict(size=11)
            )
        )])
        
        # Update layout
        fig.update_layout(
            title="Department OOB Records",
            height=600,  # Increased height for better visibility
            margin=dict(t=50, b=20, l=20, r=20)
        )
        
        return {'all_oob_table': fig}
        
    except Exception as e:
        logging.error(f"Error in plot_all_employees_oob_table: {str(e)}")
        return None 