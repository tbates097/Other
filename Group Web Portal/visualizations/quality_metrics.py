import plotly.graph_objects as go
import pandas as pd
from datetime import datetime
import logging

def plot_department_quality_metrics(oob_data, prd_data):
    """
    Create a combined visualization of department quality metrics (OOBs and PRDs).
    Shows timeline of events with counts in a more compact format.
    
    Args:
        oob_data (pd.DataFrame): DataFrame containing OOB data
        prd_data (pd.DataFrame): DataFrame containing PRD data
            
    Returns:
        dict: Dictionary containing the plotly figure
    """
    try:
        # If no data at all, show empty message
        if (oob_data is None or oob_data.empty) and (prd_data is None or prd_data.empty):
            fig = go.Figure()
            fig.add_annotation(
                text="No quality metrics found for the selected time period",
                xref="paper",
                yref="paper",
                x=0.5,
                y=0.5,
                showarrow=False,
                font=dict(size=16)
            )
            fig.update_layout(
                title="Department Quality Metrics",
                height=400,
                margin=dict(t=50, b=50, l=50, r=50)
            )
            return {'quality_metrics': fig}

        # Create figure
        fig = go.Figure()

        # Process and add OOB data
        if oob_data is not None and not oob_data.empty:
            oob_data['created'] = pd.to_datetime(oob_data['created'])
            fig.add_trace(go.Scatter(
                x=oob_data['created'],
                y=['OOB'] * len(oob_data),
                mode='markers',
                name=f'OOBs ({len(oob_data)})',
                marker=dict(
                    symbol='circle',
                    size=15,
                    color='red'
                ),
                hovertemplate="<b>OOB</b><br>" +
                             "Date: %{x|%Y-%m-%d}<br>" +
                             "<extra></extra>"
            ))

        # Process and add PRD data
        if prd_data is not None and not prd_data.empty:
            prd_data['created'] = pd.to_datetime(prd_data['created'])
            fig.add_trace(go.Scatter(
                x=prd_data['created'],
                y=['PRD'] * len(prd_data),
                mode='markers',
                name=f'PRDs ({len(prd_data)})',
                marker=dict(
                    symbol='circle',
                    size=15,
                    color='blue'
                ),
                hovertemplate="<b>PRD</b><br>" +
                             "Date: %{x|%Y-%m-%d}<br>" +
                             "<extra></extra>"
            ))

        # Update layout
        fig.update_layout(
            title={
                'text': "Department Quality Metrics - Past 6 Months",
                'y': 0.95,
                'x': 0.5,
                'xanchor': 'center',
                'yanchor': 'top',
                'font': {'size': 16}
            },
            showlegend=True,
            template='plotly_white',
            height=400,
            yaxis=dict(
                showticklabels=True,
                ticktext=['OOB', 'PRD'],
                tickvals=['OOB', 'PRD'],
                range=[-0.5, 1.5],  # Tighter range around the two values
                tickfont={'size': 14}
            ),
            xaxis=dict(
                showgrid=True,
                gridwidth=1,
                gridcolor='LightGray',
                title="Timeline",
                titlefont={'size': 14},
                tickfont={'size': 12}
            ),
            # Adjust margins to give more space to the plot
            margin=dict(t=60, b=50, l=80, r=30),
            # Move legend to top-right of plot area
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1,
                font={'size': 12}
            )
        )

        return {'quality_metrics': fig}
        
    except Exception as e:
        logging.error(f"Error in plot_department_quality_metrics: {str(e)}")
        return None 