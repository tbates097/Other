import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import numpy as np
import logging
from data.department_config import DEPARTMENT_CONFIG  # Add this import

# Aerotech color scheme
AEROTECH_BLUE = "#004C97"
AEROTECH_LIGHT_GRAY = '#D3D3D3'

def plot_job_count_analysis(data, department_id, user_name=None, frequency='Weekly'):
    """
    Create an interactive plot for job count analysis using a more modern and integrated visualization
    
    Args:
        data: DataFrame with 'Date' and 'Unique Jobs' columns, already grouped by date
        department_id: The department ID (e.g. 'MET', 'CMP')
        user_name: Optional user name for display
        frequency: 'Daily', 'Weekly', or 'Monthly' grouping for the visualization
    """
    try:
        # Get department name for display
        dept_config = DEPARTMENT_CONFIG.get(department_id)
        if not dept_config:
            logging.error(f"Unknown department: {department_id}")
            return None
            
        department_name = dept_config['name']
        # Make a copy of the data
        plot_data = data.copy()
        
        # Verify we have the required columns
        if 'Unique Jobs' not in plot_data.columns or 'Date' not in plot_data.columns:
            logging.error(f"Required columns missing from job count data. Available columns: {plot_data.columns.tolist()}")
            return None
        
        # Determine if we have invoice amount data to display
        has_invoice_data = 'InvoiceAmount' in plot_data.columns and plot_data['InvoiceAmount'].sum() > 0
        
        # Adjust data for weekly or monthly frequency if specified
        if frequency != 'Daily':
            # Convert Date to datetime if it's not already
            if not pd.api.types.is_datetime64_dtype(plot_data['Date']):
                plot_data['Date'] = pd.to_datetime(plot_data['Date'])
                
            if frequency == 'Weekly':
                # Group by the start of each week (Monday)
                plot_data['Week'] = plot_data['Date'].apply(lambda x: x - pd.Timedelta(days=x.weekday()))
                grouped = plot_data.groupby('Week').agg({
                    'Unique Jobs': 'sum',
                    'InvoiceAmount': 'sum' if 'InvoiceAmount' in plot_data.columns else 'first'
                }).reset_index()
                grouped = grouped.rename(columns={'Week': 'Date'})
                # Sort by date to ensure proper ordering
                grouped = grouped.sort_values('Date')
                plot_data = grouped
            elif frequency == 'Monthly':
                # Group by month
                plot_data['Month'] = plot_data['Date'].apply(lambda x: x.replace(day=1))
                grouped = plot_data.groupby('Month').agg({
                    'Unique Jobs': 'sum',
                    'InvoiceAmount': 'sum' if 'InvoiceAmount' in plot_data.columns else 'first'
                }).reset_index()
                grouped = grouped.rename(columns={'Month': 'Date'})
                # Sort by date to ensure proper ordering
                grouped = grouped.sort_values('Date')
                plot_data = grouped
        
        # Check if we have any data to plot
        if plot_data.empty:
            logging.warning("No data available to plot after frequency adjustment")
            return None
            
        # Calculate window size based on data length
        window_size = max(len(plot_data) // 10, 3)  # At least 3, or 1/10th of data points
        min_periods = max(window_size // 2, 1)
        
        # Calculate moving average with improved parameters
        plot_data['Moving Average'] = plot_data['Unique Jobs'].rolling(
            window=window_size, 
            min_periods=min_periods, 
            center=True
        ).mean()

        # Calculate invoice moving average if available
        if has_invoice_data:
            # Calculate moving average for invoice amounts
            plot_data['Invoice Moving Average'] = plot_data['InvoiceAmount'].rolling(
                window=window_size,
                min_periods=min_periods,
                center=True
            ).mean()
            
            # Calculate average invoice per SO
            plot_data['Avg Invoice per SO'] = plot_data['InvoiceAmount'] / plot_data['Unique Jobs'].replace(0, np.nan)
            # Fill NaN values with 0
            plot_data['Avg Invoice per SO'].fillna(0, inplace=True)
        
        # Create hover templates based on frequency
        if frequency == 'Monthly':
            date_format = "%B %Y"
        elif frequency == 'Weekly':
            date_format = "%b %d, %Y"
        else:
            date_format = "%b %d, %Y"

        # Calculate statistics
        total_jobs = plot_data['Unique Jobs'].sum()
        max_jobs = plot_data['Unique Jobs'].max()
        active_periods = plot_data[plot_data['Unique Jobs'] > 0]
        avg_jobs = active_periods['Unique Jobs'].mean() if len(active_periods) > 0 else 0
        
        # Calculate invoice statistics if available
        if has_invoice_data:
            total_invoice = plot_data['InvoiceAmount'].sum()
            max_invoice = plot_data['InvoiceAmount'].max()
            avg_invoice_per_so = total_invoice / total_jobs if total_jobs > 0 else 0

        # Create a more modern visualization approach
        if has_invoice_data:
            # Create a figure with three subplots stacked vertically
            fig = make_subplots(
                rows=3, 
                cols=1,
                shared_xaxes=True,
                vertical_spacing=0.15,  # Increase spacing between subplots
                subplot_titles=(
                    f"{frequency} Sales Orders Worked On",
                    "Invoice Amount ($)",
                    "Average $ per Sales Order"
                ),
                row_heights=[0.33, 0.33, 0.33]  # Equal height distribution
            )
            
            # Add Sales Orders bar chart to top subplot
            fig.add_trace(
                go.Bar(
                    x=plot_data['Date'],
                    y=plot_data['Unique Jobs'],
                    name='Sales Orders',
                    marker=dict(color=AEROTECH_BLUE),
                    hovertemplate=f"<b>Date:</b> %{{x|{date_format}}}<br><b>Sales Orders:</b> %{{y}}<extra></extra>"
                ),
                row=1, col=1
            )
            
            # Add Moving Average line to top subplot
            fig.add_trace(
                go.Scatter(
                    x=plot_data['Date'],
                    y=plot_data['Moving Average'],
                    mode='lines',
                    name='Order Moving Avg',
                    line=dict(color='red', width=2, dash='dash'),
                    hovertemplate=f"<b>Date:</b> %{{x|{date_format}}}<br><b>Moving Average:</b> %{{y:.1f}}<extra></extra>"
                ),
                row=1, col=1
            )
            
            # Add Invoice Amount area chart to middle subplot
            fig.add_trace(
                go.Scatter(
                    x=plot_data['Date'],
                    y=plot_data['InvoiceAmount'],
                    mode='lines',
                    name='Invoice Amount',
                    fill='tozeroy',
                    line=dict(color='rgba(0, 100, 0, 0.7)', width=1),
                    hovertemplate=f"<b>Date:</b> %{{x|{date_format}}}<br><b>Invoice Amount:</b> $%{{y:,.2f}}<extra></extra>"
                ),
                row=2, col=1
            )
            
            # Add Invoice Moving Average to middle subplot
            fig.add_trace(
                go.Scatter(
                    x=plot_data['Date'],
                    y=plot_data['Invoice Moving Average'],
                    mode='lines',
                    name='Invoice Moving Avg',
                    line=dict(color='darkgreen', width=2, dash='dot'),
                    hovertemplate=f"<b>Date:</b> %{{x|{date_format}}}<br><b>Invoice Moving Avg:</b> $%{{y:,.2f}}<extra></extra>"
                ),
                row=2, col=1
            )
            
            # Add Average Invoice per SO as a separate subplot
            if 'Avg Invoice per SO' in plot_data.columns:
                plot_data_filtered = plot_data[plot_data['Unique Jobs'] > 0].copy()
                if not plot_data_filtered.empty:
                    # Add a bar chart for Avg Invoice per SO
                    fig.add_trace(
                        go.Bar(
                            x=plot_data_filtered['Date'],
                            y=plot_data_filtered['Avg Invoice per SO'],
                            name='Avg $ per SO',
                            marker=dict(
                                color='rgba(128, 0, 128, 0.7)',
                                line=dict(width=1, color='rgba(128, 0, 128, 1)')
                            ),
                            hovertemplate=f"<b>Date:</b> %{{x|{date_format}}}<br><b>Avg Invoice per SO:</b> $%{{y:,.2f}}<br><b>Sales Orders:</b> %{{customdata}}<extra></extra>",
                            customdata=plot_data_filtered['Unique Jobs']
                        ),
                        row=3, col=1
                    )
                    
                    # Calculate moving average for Avg Invoice per SO
                    plot_data_filtered['Avg Invoice MA'] = plot_data_filtered['Avg Invoice per SO'].rolling(
                        window=window_size,
                        min_periods=min_periods,
                        center=True
                    ).mean()
                    
                    # Add moving average line for Avg Invoice per SO
                    fig.add_trace(
                        go.Scatter(
                            x=plot_data_filtered['Date'],
                            y=plot_data_filtered['Avg Invoice MA'],
                            mode='lines',
                            name='Avg $ per SO Trend',
                            line=dict(color='purple', width=2, dash='dash'),
                            hovertemplate=f"<b>Date:</b> %{{x|{date_format}}}<br><b>Average $ Trend:</b> $%{{y:,.2f}}<extra></extra>"
                        ),
                        row=3, col=1
                    )
        else:
            # If no invoice data, create a simpler single plot
            fig = go.Figure()
            
            # Add the bar graph for Sales Orders
            fig.add_trace(
                go.Bar(
                    x=plot_data['Date'],
                    y=plot_data['Unique Jobs'],
                    name='Sales Orders',
                    marker=dict(color=AEROTECH_BLUE),
                    hovertemplate=f"<b>Date:</b> %{{x|{date_format}}}<br><b>Sales Orders:</b> %{{y}}<extra></extra>"
                )
            )

            # Add the moving average line
            fig.add_trace(
                go.Scatter(
                    x=plot_data['Date'],
                    y=plot_data['Moving Average'],
                    mode='lines',
                    name='Order Moving Avg',
                    line=dict(color='red', width=2, dash='dash'),
                    hovertemplate=f"<b>Date:</b> %{{x|{date_format}}}<br><b>Moving Average:</b> %{{y:.1f}}<extra></extra>"
                )
            )

        # Add summary statistics as annotations
        if has_invoice_data:
            fig.add_annotation(
                x=0.5, y=1.12,  # Changed x from 0.01 to 0.5 for center
                xref='paper', yref='paper',
                text=f"<b>Total SOs:</b> {total_jobs} | <b>Avg SOs/{frequency}:</b> {avg_jobs:.1f}* | <b>Total Invoice:</b> ${total_invoice:,.2f} | <b>Avg $/SO:</b> ${avg_invoice_per_so:,.2f}",
                showarrow=False,
                font=dict(size=12),
                align='center',  # Changed from 'left' to 'center'
                bgcolor="rgba(255, 255, 255, 0.8)",
                bordercolor="rgba(0, 0, 0, 0.2)",
                borderwidth=1,
                xanchor='center'  # Added to ensure centering
            )
        else:
            fig.add_annotation(
                x=0.5, y=1.12,  # Changed x from 0.01 to 0.5 for center
                xref='paper', yref='paper',
                text=f"<b>Total SOs:</b> {total_jobs} | <b>Avg SOs/{frequency}:</b> {avg_jobs:.1f}*",
                showarrow=False,
                font=dict(size=12),
                align='center',  # Changed from 'left' to 'center'
                bgcolor="rgba(255, 255, 255, 0.8)",
                bordercolor="rgba(0, 0, 0, 0.2)",
                borderwidth=1,
                xanchor='center'  # Added to ensure centering
            )
        
        # Add an asterisk explanation annotation at the bottom with adjusted position and margin
        fig.add_annotation(
            x=0.01, y=-0.2,  # Adjusted y from -0.13 to -0.2 to make it more visible
            xref='paper', yref='paper',
            text="* Average calculated only from periods with activity",
            showarrow=False,
            font=dict(size=10, color="rgba(0, 0, 0, 0.6)"),
            align='left'
        )

        # Set a consistent date format for the x-axis
        if frequency == 'Monthly':
            date_format = '%b %Y'
        elif frequency == 'Weekly':
            date_format = '%b %d'
        else:
            date_format = '%b %d'

        # Update layout
        fig.update_layout(
            template="plotly_white",
            plot_bgcolor='white',
            paper_bgcolor='white',
            showlegend=True,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1
            ),
            margin=dict(t=100, b=50),  # Adjust margins
            hovermode="x unified",
            height=950,  # Increase overall figure height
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
        
        # Update xaxis to be consistent
        fig.update_xaxes(
            tickangle=-45,
            tickformat=date_format
        )
        
        # Format yaxis for the invoice subplot to show currency
        if has_invoice_data:
            fig.update_yaxes(tickprefix="$", tickformat=",.0f", row=2, col=1)
            fig.update_yaxes(tickprefix="$", tickformat=",.2f", row=3, col=1)

        # Update layout with better spacing and organization
        fig.update_layout(
            height=950,  # Match the container height
            margin=dict(
                t=120,  # Increase top margin for title and stats
                b=50,
                l=50,
                r=50
            ),
            showlegend=True,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=0.98,  # Changed from 1.15 to be within valid range
                xanchor="center",
                x=0.5,
                bgcolor='rgba(255,255,255,0.8)'
            )
        )

        # Update subplot title positions
        for i in fig['layout']['annotations']:
            i['y'] = i['y'] + 0.02  # Reduced from 0.03 to avoid going out of bounds
        
        return fig
    except Exception as e:
        logging.error(f"Error in plot_job_count_analysis: {str(e)}")
        return None