import plotly.graph_objects as go
import pandas as pd
import logging
from datetime import datetime, timedelta

def plot_employee_card_data(data, title):
    """
    Create a bar chart for employee card data.
    
    Args:
        data (dict): Dictionary containing employee card data where each key is an employee name
                    and value is a dict of date: count pairs
        title (str): Title for the plot
        
    Returns:
        plotly.graph_objects.Figure: The plotly figure object
    """
    try:
        # Check if data is empty or None
        if not data or not isinstance(data, dict):
            logging.error("Invalid or empty data provided")
            return None

        # Extract employee name from the title (format is "Card Access Analysis - username")
        employee_username = title.split(' - ')[1] if ' - ' in title else None
        if not employee_username:
            logging.error("Could not extract employee name from title")
            return None

        # Find the matching employee data
        normalized_username = employee_username[1:].lower() if len(employee_username) > 1 else employee_username.lower()
        employee_data = data.get(normalized_username)

        if not employee_data:
            logging.error(f"No data found for employee {employee_username} (normalized: {normalized_username})")
            return None

        # Convert the data to a DataFrame
        df = pd.DataFrame(list(employee_data.items()), columns=['LaborMonth', 'count'])
        df['LaborMonth'] = pd.to_datetime(df['LaborMonth'])
        
        # Sort by date and fill in any missing months with zeros
        # Use the actual data range instead of extending to current month
        min_date = df['LaborMonth'].min()
        max_date = df['LaborMonth'].max()
        
        date_range = pd.date_range(
            start=min_date,
            end=max_date,
            freq='MS'  # Month Start frequency
        )
        
        # Reindex the DataFrame to include all months within the actual data range
        df = df.set_index('LaborMonth').reindex(date_range, fill_value=0)
        df = df.reset_index()
        df = df.rename(columns={'index': 'LaborMonth'})

        # Create figure
        fig = go.Figure()
        
        # Add bar chart
        fig.add_trace(go.Bar(
            x=df['LaborMonth'],
            y=df['count'],
            name='Card Swipes',
            marker_color='rgb(31, 119, 180)',
            hovertemplate="<b>Month:</b> %{x|%B %Y}<br>" +
                         "<b>Swipes:</b> %{y}<extra></extra>"
        ))
        
        # Add moving average line
        window_size = min(3, len(df))  # 3-month moving average or less if less data
        df['moving_avg'] = df['count'].rolling(window=window_size, min_periods=1).mean()
        
        fig.add_trace(go.Scatter(
            x=df['LaborMonth'],
            y=df['moving_avg'],
            name=f'{window_size}-Month Moving Average',
            mode='lines+markers',
            line=dict(color='red', width=2, dash='dash'),
            marker=dict(size=8),
            hovertemplate="<b>Month:</b> %{x|%B %Y}<br>" +
                         "<b>Moving Average:</b> %{y:.1f}<extra></extra>"
        ))
        
        # Update layout
        fig.update_layout(
            title='Card Swipes',  # Remove title to match indirect hours plot
            xaxis_title="Month",
            yaxis_title="Late Card Swipes",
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
                zerolinewidth=2,
                dtick="M1",  # Show every month
                tickformat="%b %Y"  # Format as "MMM YYYY"
            ),
            yaxis=dict(
                gridcolor='rgba(211, 211, 211, 0.5)',
                showgrid=True,
                zeroline=True,
                zerolinecolor='rgba(211, 211, 211, 0.8)',
                zerolinewidth=2
            )
        )
        
        return {'card_data': fig}
        
    except Exception as e:
        logging.error(f"Error creating employee card data plot: {str(e)}")
        return None

def plot_all_employees_card_data(data):
    """
    Create a combined bar chart showing card access data for all employees.
    
    Args:
        data (dict): Dictionary containing employee card data where each key is an employee name
                    and value is a dict of date: count pairs
        
    Returns:
        dict: Dictionary containing the plotly figure
    """
    try:
        # Check if data is empty or None
        if not data or not isinstance(data, dict):
            logging.error("Invalid or empty data provided")
            return None

        # Convert all employee data to a single DataFrame
        all_data = []
        for employee, employee_data in data.items():
            df = pd.DataFrame(list(employee_data.items()), columns=['LaborMonth', 'count'])
            df['LaborMonth'] = pd.to_datetime(df['LaborMonth'])
            df['Employee'] = employee
            all_data.append(df)
        
        if not all_data:
            logging.error("No employee data found")
            return None
            
        combined_df = pd.concat(all_data, ignore_index=True)
        
        # Get the overall date range
        min_date = combined_df['LaborMonth'].min()
        max_date = combined_df['LaborMonth'].max()
        
        date_range = pd.date_range(
            start=min_date,
            end=max_date,
            freq='MS'  # Month Start frequency
        )
        
        # Create a pivot table with employees as columns and dates as index
        pivot_df = combined_df.pivot_table(
            index='LaborMonth',
            columns='Employee',
            values='count',
            fill_value=0
        ).reindex(date_range, fill_value=0)
        
        # Create figure
        fig = go.Figure()
        
        # Add bars for each employee
        for employee in pivot_df.columns:
            fig.add_trace(go.Bar(
                x=pivot_df.index,
                y=pivot_df[employee],
                name=employee,
                hovertemplate="<b>Month:</b> %{x|%B %Y}<br>" +
                             "<b>Employee:</b> " + employee + "<br>" +
                             "<b>Swipes:</b> %{y}<extra></extra>"
            ))
        
        # Add department-wide moving average
        department_avg = pivot_df.sum(axis=1).rolling(window=3, min_periods=1).mean()
        fig.add_trace(go.Scatter(
            x=pivot_df.index,
            y=department_avg,
            name='Department 3-Month Moving Average',
            mode='lines+markers',
            line=dict(color='red', width=2, dash='dash'),
            marker=dict(size=8),
            hovertemplate="<b>Month:</b> %{x|%B %Y}<br>" +
                         "<b>Department Average:</b> %{y:.1f}<extra></extra>"
        ))
        
        # Update layout
        fig.update_layout(
            title="Card Swipes",
            xaxis_title="Month",
            yaxis_title="Late Card Swipes",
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
                zerolinewidth=2,
                dtick="M1",  # Show every month
                tickformat="%b %Y"  # Format as "MMM YYYY"
            ),
            yaxis=dict(
                gridcolor='rgba(211, 211, 211, 0.5)',
                showgrid=True,
                zeroline=True,
                zerolinecolor='rgba(211, 211, 211, 0.8)',
                zerolinewidth=2
            ),
            barmode='group'  # Group bars by month
        )
        
        return {'all_card_data': fig}
        
    except Exception as e:
        logging.error(f"Error creating all employees card data plot: {str(e)}")
        return None 