import pandas as pd
import plotly.graph_objects as go
import numpy as np

def plot_employee_efficiency_scatter(df):
    """
    Creates a scatter plot showing employee efficiency compared to operations per week.
    Handles both mapped and unmapped data to calculate combined efficiency ratios.
    
    Args:
        df: DataFrame containing the CMP data
        
    Returns:
        go.Figure: Plotly figure object
    """
    # Count total raw entries per employee before any aggregation
    raw_entry_counts = df.groupby('Name').size().reset_index(name='TotalEntries')
    
    # Split data into mapped and unmapped
    mapped_df = df[df['NormalizedPartNum'].notna()].copy()
    unmapped_df = df[df['NormalizedPartNum'].isna()].copy()
    
    # Add after splitting data into mapped and unmapped
    print("\nDEBUG: Checking overall data:")
    print(f"Total employees: {df['Name'].nunique()}")
    print(f"Employees with mapped parts: {mapped_df['Name'].nunique()}")
    nan_employees = ['Abdel Aguilar', 'Anthony Gribbin', 'Scott Bloomfield']
    
    # Process unmapped entries
    if not unmapped_df.empty:
        # Group by JobNum, OprSeq to get counts of people who worked on each
        unmapped_counts = unmapped_df.groupby(['JobNum', 'OprSeq'])['Name'].nunique().reset_index(name='WorkerCount')
        
        # Merge worker counts back to unmapped data
        unmapped_df = unmapped_df.merge(unmapped_counts, on=['JobNum', 'OprSeq'])
        
        # Calculate estimated quantity per person
        unmapped_df['EstimatedQty'] = unmapped_df['ProdQty'] / unmapped_df['WorkerCount']
        
        # Calculate hours per estimated unit
        unmapped_df['EstHrsPerUnit'] = unmapped_df['LaborHrs'] / unmapped_df['EstimatedQty']
        unmapped_df['EstEfficiencyRatio'] = unmapped_df['EstHrsPerUnit'] / unmapped_df['ProdStandard']
    
    # Calculate weekly metrics for all operations before filtering
    all_job_op = df.groupby(['Name', 'JobNum', 'OprSeq', 'StartDate']).agg({
        'LaborHrs': 'sum',
        'ProdStandard': 'first',
        'ProdQty': 'first'
    }).reset_index()
    
    # Add week start date for all operations
    all_job_op['WeekStart'] = pd.to_datetime(all_job_op['StartDate']).dt.to_period('W').dt.start_time
    
    # Calculate total operations per week (mapped + unmapped)
    total_weekly_ops = all_job_op.groupby(['Name', 'WeekStart']).agg({
        'JobNum': 'nunique',            # Count unique jobs
        'OprSeq': 'count'               # Count all operations
    }).reset_index()
    
    # Process mapped entries for efficiency calculations
    mapped_job_op = mapped_df.groupby(['Name', 'JobNum', 'OprSeq']).agg({
        'LaborHrs': 'sum',
        'ProdStandard': 'first',
        'ProdQty': 'first',
        'StartDate': 'first'
    }).reset_index()
    
    mapped_job_op['HrsPerUnit'] = np.where(mapped_job_op['ProdQty'] > 0,
                                          mapped_job_op['LaborHrs'] / mapped_job_op['ProdQty'],
                                          np.nan)
    mapped_job_op['EfficiencyRatio'] = np.where(mapped_job_op['ProdStandard'] > 0,
                                               mapped_job_op['HrsPerUnit'] / mapped_job_op['ProdStandard'],
                                               np.nan)
    
    # Add week start dates
    mapped_job_op['WeekStart'] = pd.to_datetime(mapped_job_op['StartDate']).dt.to_period('W').dt.start_time
    unmapped_df['WeekStart'] = pd.to_datetime(unmapped_df['StartDate']).dt.to_period('W').dt.start_time
    
    # Calculate weekly metrics for mapped items
    mapped_metrics = mapped_job_op.groupby(['Name', 'WeekStart']).agg({
        'JobNum': 'nunique',
        'OprSeq': 'nunique',
        'EfficiencyRatio': 'mean',
        'ProdStandard': 'mean'
    }).reset_index()
    
    # Calculate and combine weekly metrics including unmapped items
    if not unmapped_df.empty:
        unmapped_metrics = unmapped_df.groupby(['Name', 'WeekStart']).agg({
            'JobNum': 'nunique',
            'OprSeq': 'nunique',
            'EstEfficiencyRatio': 'mean',
            'ProdStandard': 'mean'
        }).reset_index()
        
        # Combine metrics (weighted average based on operation counts)
        weekly_metrics = pd.merge(mapped_metrics, unmapped_metrics, 
                                on=['Name', 'WeekStart'], 
                                how='outer',
                                suffixes=('_mapped', '_unmapped'))
        
        # Calculate combined efficiency ratio
        weekly_metrics['TotalOps'] = weekly_metrics['OprSeq_mapped'].fillna(0) + weekly_metrics['OprSeq_unmapped'].fillna(0)

        # FIX: For employees who only have mapped parts, use their EfficiencyRatio directly
        # If OprSeq_unmapped is NaN (no unmapped parts) and OprSeq_mapped has a value, just use EfficiencyRatio
        weekly_metrics['CombinedEfficiencyRatio'] = np.where(
            weekly_metrics['OprSeq_unmapped'].isna() & weekly_metrics['OprSeq_mapped'].notna(),
            weekly_metrics['EfficiencyRatio'],  # If only mapped parts exist, use EfficiencyRatio directly
            (weekly_metrics['EfficiencyRatio'] * weekly_metrics['OprSeq_mapped'].fillna(0) +
             weekly_metrics['EstEfficiencyRatio'] * weekly_metrics['OprSeq_unmapped'].fillna(0)) / 
            weekly_metrics['TotalOps']  # Otherwise use the weighted average
        )
    else:
        weekly_metrics = mapped_metrics.copy()
        weekly_metrics['CombinedEfficiencyRatio'] = weekly_metrics['EfficiencyRatio']
    
    # Before employee summary calculation, merge total operations metrics
    employee_averages = pd.merge(weekly_metrics, 
                                total_weekly_ops,  
                                on=['Name', 'WeekStart'],
                                how='outer',
                                suffixes=('', '_total'))

    # Update employee_summary calculation using available columns
    employee_summary = employee_averages.groupby('Name').agg({
        'JobNum': 'mean',            
        'OprSeq': 'mean',           
        'CombinedEfficiencyRatio': 'mean'
    }).reset_index()

    # Add raw entry counts
    employee_summary = employee_summary.merge(raw_entry_counts, on='Name')

    # Calculate average ProdStandard from mapped data separately
    avg_prod_standard = mapped_df.groupby('Name')['ProdStandard'].mean().reset_index()
    employee_summary = employee_summary.merge(avg_prod_standard, on='Name', how='left')

    # Create the scatter plot
    fig = go.Figure()
    
    fig.add_trace(go.Scatter(
        x=employee_summary['OprSeq'],  # Changed from JobNum
        y=employee_summary['CombinedEfficiencyRatio'],  # Now using combined efficiency
        mode='markers+text',
        name='Employees',
        text=employee_summary['Name'],
        textposition='top center',
        marker=dict(
            size=employee_summary['TotalEntries'],
            sizemode='area',
            sizeref=2.*max(employee_summary['TotalEntries'])/(50.**2),
            sizemin=10,
            color=employee_summary['ProdStandard'],
            colorscale='Viridis',  # Changed from 'Blues' to 'Viridis' for better contrast
            showscale=True,
            colorbar=dict(
                title='Avg Production Standard',
                titleside='right'
            )
        ),
        hovertemplate="<br>".join([
            "Name: %{text}",
            "Avg Ops/Week: %{x:.1f}",
            "Efficiency Ratio: %{y:.2f}",
            "Total Entries: %{marker.size}",
            "Avg Prod Standard: %{marker.color:.3f}"
        ])
    ))
    
    # Add horizontal average line
    avg_efficiency = employee_summary['CombinedEfficiencyRatio'].mean()
    fig.add_trace(go.Scatter(
        x=[min(employee_summary['OprSeq']), max(employee_summary['OprSeq'])],  # Changed from JobNum
        y=[avg_efficiency, avg_efficiency],
        mode='lines',
        name='Group Avg Efficiency',
        line=dict(color='blue', dash='dot'),
        hovertemplate=f"Group Average Efficiency: {avg_efficiency:.2f}"
    ))
    
    # Add vertical average line
    avg_ops = employee_summary['OprSeq'].mean()  # Changed from JobNum
    fig.add_trace(go.Scatter(
        x=[avg_ops, avg_ops],  # Changed from avg_jobs
        y=[min(employee_summary['CombinedEfficiencyRatio']), max(employee_summary['CombinedEfficiencyRatio'])],
        mode='lines',
        name='Group Avg Operations',  # Updated name
        line=dict(color='blue', dash='dot'),
        hovertemplate=f"Group Average Operations: {avg_ops:.1f}"  # Updated text
    ))
    
    # Add standard efficiency line (1.0)
    fig.add_trace(go.Scatter(
        x=[min(employee_summary['OprSeq']), max(employee_summary['OprSeq'])],  # Changed from JobNum
        y=[1.0, 1.0],
        mode='lines',
        name='Standard (Target)',
        line=dict(color='red', dash='dash'),
        hovertemplate="Standard Efficiency: 1.00"
    ))
    
    # Add annotations
    fig.add_annotation(
        x=max(employee_summary['OprSeq']),  # Changed from JobNum
        y=avg_efficiency,
        text=f"Group Avg: {avg_efficiency:.2f}",
        showarrow=True,
        arrowhead=2,
        arrowsize=1,
        arrowwidth=1,
        arrowcolor="blue",
        ax=40,
        ay=0,
        font=dict(color="blue"),
        xanchor='left',
        xshift=10
    )
    
    fig.add_annotation(
        x=avg_ops,  # Changed from avg_jobs
        y=max(employee_summary['CombinedEfficiencyRatio']),
        text=f"Group Avg: {avg_ops:.1f}",  # Changed to avg_ops
        showarrow=True,
        arrowhead=2,
        arrowsize=1,
        arrowwidth=1,
        arrowcolor="blue",
        ax=0,
        ay=-40,
        font=dict(color="blue")
    )
    
    # Update the layout section with adjusted vertical spacing
    fig.update_layout(
        title={
            'text': 'Employee Efficiency Analysis<br><br><span style="font-size:12px;color:gray">Marker size indicates total number of labor entries</span>',
            'y': 0.97,  # Moved up slightly
            'x': 0.5,
            'xanchor': 'center',
            'yanchor': 'top'
        },
        xaxis_title='Average Operations per Week',
        yaxis_title='Combined Efficiency Ratio',
        showlegend=True,
        hovermode='closest',
        hoverlabel=dict(namelength=-1),
        legend=dict(
            y=1.15,    # Increased vertical position
            x=0.5,
            xanchor='center',
            yanchor='top',
            orientation='h',
            bgcolor='rgba(255,255,255,0.8)'
        ),
        margin=dict(t=120)  # Increased top margin to accommodate spacing
    )
    
    # After calculating HrsPerUnit and EfficiencyRatio for mapped data
    print("\nDEBUG: Checking mapped data efficiency ratios:")
    for name in nan_employees:
        emp_data = mapped_job_op[mapped_job_op['Name'] == name]
        if not emp_data.empty:
            print(f"\n{name}:")
            print(f"  Total mapped operations: {len(emp_data)}")
            print(f"  Operations with NaN EfficiencyRatio: {emp_data['EfficiencyRatio'].isna().sum()}")
            if not emp_data['EfficiencyRatio'].isna().all():
                print(f"  Sample valid EfficiencyRatio values: {emp_data.loc[emp_data['EfficiencyRatio'].notna(), 'EfficiencyRatio'].head(3).tolist()}")

    # After calculating weekly metrics
    print("\nDEBUG: Checking weekly metrics for problem employees:")
    for name in nan_employees:
        emp_data = mapped_metrics[mapped_metrics['Name'] == name]
        if not emp_data.empty:
            print(f"\n{name}:")
            print(f"  Total weeks: {len(emp_data)}")
            print(f"  Weeks with NaN EfficiencyRatio: {emp_data['EfficiencyRatio'].isna().sum()}")
            if not emp_data['EfficiencyRatio'].isna().all():
                print(f"  Sample weeks with valid values: {emp_data.loc[emp_data['EfficiencyRatio'].notna(), 'WeekStart'].head(3).tolist()}")

    # Before calculating combined efficiency ratio
    print("\nDEBUG: Checking combined metrics inputs:")
    for name in nan_employees:
        emp_data = weekly_metrics[weekly_metrics['Name'] == name]
        if not emp_data.empty:
            print(f"\n{name} (showing up to 3 weeks):")
            for i, row in emp_data.head(3).iterrows():
                print(f"  Week {row['WeekStart']}:")
                print(f"    EfficiencyRatio: {row['EfficiencyRatio']}")
                print(f"    OprSeq_mapped: {row.get('OprSeq_mapped', 'N/A')}")
                print(f"    EstEfficiencyRatio: {row.get('EstEfficiencyRatio', 'N/A')}")
                print(f"    OprSeq_unmapped: {row.get('OprSeq_unmapped', 'N/A')}")
                print(f"    TotalOps calculation: {float(row.get('OprSeq_mapped', 0) or 0) + float(row.get('OprSeq_unmapped', 0) or 0)}")

    # After computing combined efficiency ratio
    print("\nDEBUG: Final weekly metrics with CombinedEfficiencyRatio:")
    for name in nan_employees:
        emp_data = weekly_metrics[weekly_metrics['Name'] == name]
        if not emp_data.empty:
            print(f"\n{name}:")
            print(f"  Total weeks: {len(emp_data)}")
            print(f"  Weeks with NaN CombinedEfficiencyRatio: {emp_data['CombinedEfficiencyRatio'].isna().sum()}")
            if not emp_data['CombinedEfficiencyRatio'].isna().all():
                print(f"  Sample valid values: {emp_data.loc[emp_data['CombinedEfficiencyRatio'].notna(), 'CombinedEfficiencyRatio'].head(3).tolist()}")

    # After computing employee summary
    print("\nDEBUG: Final employee summary:")
    for name in nan_employees:
        emp_data = employee_summary[employee_summary['Name'] == name]
        if not emp_data.empty:
            print(f"\n{name}:")
            print(f"  CombinedEfficiencyRatio: {emp_data['CombinedEfficiencyRatio'].values[0] if not emp_data['CombinedEfficiencyRatio'].isna().all() else 'NaN'}")
            print(f"  OprSeq: {emp_data['OprSeq'].values[0]}")

    # Return both the figure and the data summaries
    return fig