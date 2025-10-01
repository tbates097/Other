import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
from google.cloud import bigquery # Or your specific database connector
import os

# --- Database Connection (Example using BigQuery) ---
# Configure your project ID and credentials as needed
client = bigquery.Client(project='manufacturing-393214')
# --- OR Load data from CSV / other sources if already exported ---

# --- Query 1: Get Order-Level Aggregated Data ---
# This query remains the same as before, containing all CTEs and the
# final SELECT statement with the filter WHERE oa.Count_SerialNumbers_Order = 2
sql_order_agg = """
-- PASTE YOUR FULL FINAL SQL QUERY HERE
WITH BaseData AS (
    SELECT DISTINCT
    t1.Products_StageSerialNumber AS Original_SerialNumber,
    t1.Products_SalesOrderNumber AS Original_SalesOrder,
    t1.Products_CustomIdentifier AS Original_CustomIdentifier,
    IF(NULLIF(t1.Products_SalesOrderNumber, '') IS NULL OR NOT REGEXP_CONTAINS(t1.Products_SalesOrderNumber, r'^6\d{5}$'),
       REGEXP_EXTRACT(t1.Products_CustomIdentifier, r'(6\d{5})'),
       t1.Products_SalesOrderNumber) AS Derived_SalesOrderNumber,
    t2.Condition_TestDateTime, t2.CreatedDateTime, t2.Condition_TestOrientation,
    t2.TestName, t2.Condition_UserName AS Original_UserName, t3.PartNum AS Epicor_PartNum,
    t3.OrderNum AS Epicor_OrderNum_INT, t3.Company AS Epicor_Company, t3.JobNum AS Epicor_JobNum
  FROM `warehouse-363320.Metrology.tests_Products` AS t1
  JOIN `warehouse-363320.Metrology.tests` AS t2 ON t1._id = t2._id
  LEFT JOIN `warehouse-363320.Epicor10Replication.JobProd` AS t3
    ON REGEXP_EXTRACT(t1.Products_StageSerialNumber, r'(\d{6})-\d{2}') = CAST(t3.JobNum AS STRING) AND t3.Company = 'US'
  WHERE
    t2.Condition_TestDateTime >= TIMESTAMP(DATE '2024-01-01') AND t2.Condition_TestDateTime < TIMESTAMP(DATE '2025-01-01')
    AND t2.TestName NOT IN ('Accuracy-2D', 'Accuracy-1DXY')
    AND t2.Condition_TestOrientation IN ('UpperAxis', 'LowerAxis')
    AND REGEXP_CONTAINS(t3.PartNum, 'ANT|PRO|ABL')
), TestNameFirstOccurrence AS (
  SELECT *, MIN(Condition_TestDateTime) OVER (PARTITION BY Original_SerialNumber, TestName ORDER BY Condition_TestDateTime) AS FirstTimeThisTestAppeared
  FROM BaseData
), SerialMetrics AS (
  SELECT
    Original_SerialNumber, MAX(Derived_SalesOrderNumber) AS Derived_SalesOrderNumber, MAX(Epicor_Company) AS Epicor_Company,
    MAX(Epicor_PartNum) AS Epicor_PartNum, APPROX_TOP_COUNT(Original_UserName, 1)[SAFE_OFFSET(0)].value AS MostFrequent_UserName_Serial,
    COUNT(DISTINCT Condition_TestDateTime) AS TotalTests_Serial,
    COUNT(DISTINCT CASE WHEN Condition_TestDateTime > FirstTimeThisTestAppeared THEN Condition_TestDateTime ELSE NULL END) AS Retests_Serial,
    MAX(Epicor_JobNum) AS Epicor_JobNum_Serial
  FROM TestNameFirstOccurrence GROUP BY Original_SerialNumber
), SerialUserLaborJobNum AS (
  SELECT
    sm.Original_SerialNumber, sm.Derived_SalesOrderNumber, sm.Epicor_Company, sm.MostFrequent_UserName_Serial,
    REGEXP_REPLACE(LOWER(sm.MostFrequent_UserName_Serial), r'[[:punct:] ]', '') AS Normalized_UserName_Serial,
    APPROX_TOP_COUNT(jp.JobNum, 1)[SAFE_OFFSET(0)].value AS LaborJobNum_Serial
  FROM SerialMetrics AS sm
  LEFT JOIN `warehouse-363320.Epicor10Replication.JobProd` AS jp
      ON sm.Derived_SalesOrderNumber = CAST(jp.OrderNum AS STRING) AND sm.Epicor_Company = jp.Company
  LEFT JOIN `warehouse-363320.Epicor10Replication.LaborDtl` AS ld
      ON jp.Company = ld.Company AND jp.JobNum = ld.JobNum AND REGEXP_REPLACE(LOWER(sm.MostFrequent_UserName_Serial), r'[[:punct:] ]', '') = REGEXP_REPLACE(LOWER(ld.ChangedBy), r'[[:punct:] ]', '')
  WHERE sm.Derived_SalesOrderNumber IS NOT NULL GROUP BY 1, 2, 3, 4, 5
), SerialLaborHours AS (
  SELECT sulj.Original_SerialNumber, SUM(IF(ld.JobNum = sulj.LaborJobNum_Serial, ld.LaborHrs, 0)) AS TotalLaborHours_Serial
  FROM SerialUserLaborJobNum AS sulj
  LEFT JOIN `warehouse-363320.Epicor10Replication.LaborDtl` AS ld
    ON sulj.Epicor_Company = ld.Company AND sulj.Normalized_UserName_Serial = REGEXP_REPLACE(LOWER(ld.ChangedBy), r'[[:punct:] ]', '')
    AND sulj.LaborJobNum_Serial IS NOT NULL AND ld.JobNum = sulj.LaborJobNum_Serial
  GROUP BY sulj.Original_SerialNumber
), OrderInvoiceAmounts AS (
  SELECT Derived_SalesOrderNumber AS OrderNumber, MAX(ih.InvoiceAmt) AS InvoiceAmount
  FROM BaseData bd
  LEFT JOIN `warehouse-363320.Epicor10Replication.InvcHead` AS ih
    ON bd.Derived_SalesOrderNumber = CAST(ih.OrderNum AS STRING) AND bd.Epicor_Company = ih.Company
  WHERE bd.Derived_SalesOrderNumber IS NOT NULL GROUP BY OrderNumber
), TestSequence AS (
  SELECT
    Original_SerialNumber, Derived_SalesOrderNumber, Condition_TestDateTime, CreatedDateTime,
    LEAD(Condition_TestDateTime) OVER (PARTITION BY Original_SerialNumber ORDER BY Condition_TestDateTime) AS NextTestDateTime,
    ABS(TIMESTAMP_DIFF(CreatedDateTime, Condition_TestDateTime, MINUTE)) AS TestDuration_Minutes_Serial,
    CASE WHEN EXTRACT(DAYOFWEEK FROM Condition_TestDateTime) IN (1, 7) OR EXTRACT(DAYOFWEEK FROM CreatedDateTime) IN (1, 7) THEN 0
         WHEN TIME(Condition_TestDateTime) >= TIME(22,0,0) OR TIME(CreatedDateTime) <= TIME(5,0,0) THEN 0 -- Exclude outside 7am-4pm (adjust as needed)
         ELSE ABS(TIMESTAMP_DIFF(CreatedDateTime, Condition_TestDateTime, MINUTE)) END AS BusinessTestDuration_Minutes_Serial,
    TIMESTAMP_DIFF(LEAD(Condition_TestDateTime) OVER (PARTITION BY Original_SerialNumber ORDER BY Condition_TestDateTime), CreatedDateTime, MINUTE) AS GapToNextMinutes_Serial
  FROM BaseData WHERE Derived_SalesOrderNumber IS NOT NULL
), BusinessHourGaps AS (
  SELECT
    Original_SerialNumber, Derived_SalesOrderNumber, CreatedDateTime AS CurrentTestEnd, NextTestDateTime AS NextTestStart,
    CASE WHEN NextTestDateTime IS NULL THEN 0
         WHEN (EXTRACT(DAYOFWEEK FROM CreatedDateTime) IN (1, 7) OR TIME(CreatedDateTime) >= TIME(22,0,0) OR TIME(CreatedDateTime) <= TIME(5,0,0))
          AND (EXTRACT(DAYOFWEEK FROM NextTestDateTime) IN (1, 7) OR TIME(NextTestDateTime) >= TIME(22,0,0) OR TIME(NextTestDateTime) <= TIME(5,0,0)) THEN 0
         ELSE GREATEST(0, TIMESTAMP_DIFF(NextTestDateTime, CreatedDateTime, MINUTE)) END AS BusinessHourGap_Minutes_Serial
  FROM TestSequence
), SerialTimeSpans AS (
  SELECT
    ts.Original_SerialNumber, ts.Derived_SalesOrderNumber, MIN(ts.Condition_TestDateTime) AS FirstTestDateTime_Serial,
    MAX(ts.CreatedDateTime) AS LastTestEndDateTime_Serial, SUM(ts.TestDuration_Minutes_Serial) AS TotalActualTestMinutes_Serial,
    SUM(ts.BusinessTestDuration_Minutes_Serial) AS TotalBusinessTestMinutes_Serial, SUM(GREATEST(0, IFNULL(ts.GapToNextMinutes_Serial, 0))) AS TotalGapMinutes_Serial,
    SUM(bg.BusinessHourGap_Minutes_Serial) AS TotalBusinessHourGapMinutes_Serial
  FROM TestSequence ts LEFT JOIN BusinessHourGaps bg ON ts.Original_SerialNumber = bg.Original_SerialNumber AND ts.CreatedDateTime = bg.CurrentTestEnd AND ts.NextTestDateTime = bg.NextTestStart
  GROUP BY ts.Original_SerialNumber, ts.Derived_SalesOrderNumber
), OrderAggregation AS (
  SELECT
    sts.Derived_SalesOrderNumber,
    AVG(ABS(TIMESTAMP_DIFF(bd.CreatedDateTime, bd.Condition_TestDateTime, MINUTE))) AS AvgTestDuration_Minutes_Order,
    SUM(sm.TotalTests_Serial) AS TotalTests_Order,
    SUM(sm.Retests_Serial) AS TotalRetests_Order,
    COUNT(DISTINCT sts.Original_SerialNumber) AS Count_SerialNumbers_Order,
    ARRAY_AGG(DISTINCT sts.Original_SerialNumber IGNORE NULLS ORDER BY sts.Original_SerialNumber) AS SerialNumbers_In_Order,
    ARRAY_AGG(DISTINCT sm.Epicor_PartNum IGNORE NULLS) AS PartNumbers_Order, ARRAY_AGG(DISTINCT sm.MostFrequent_UserName_Serial IGNORE NULLS) AS UserNames_Order,
    SUM(slh.TotalLaborHours_Serial) AS TotalLaborHours_Order, MIN(sts.FirstTestDateTime_Serial) AS FirstTestDateTime_Order,
    MAX(sts.LastTestEndDateTime_Serial) AS LastTestEndDateTime_Order, SUM(sts.TotalActualTestMinutes_Serial) AS TotalActualTestMinutes_Order,
    SUM(sts.TotalBusinessTestMinutes_Serial) AS TotalBusinessTestMinutes_Order, SUM(sts.TotalGapMinutes_Serial) AS TotalGapMinutes_Order,
    SUM(sts.TotalBusinessHourGapMinutes_Serial) AS TotalBusinessHourGapMinutes_Order,
    TIMESTAMP_DIFF(MAX(sts.LastTestEndDateTime_Serial), MIN(sts.FirstTestDateTime_Serial), HOUR) AS TotalSpanHours_Order,
    TIMESTAMP_DIFF(MAX(sts.LastTestEndDateTime_Serial), MIN(sts.FirstTestDateTime_Serial), MINUTE) AS TotalSpanMinutes_Order
  FROM SerialTimeSpans AS sts
  LEFT JOIN SerialMetrics AS sm ON sts.Original_SerialNumber = sm.Original_SerialNumber
  LEFT JOIN SerialLaborHours AS slh ON sts.Original_SerialNumber = slh.Original_SerialNumber
  LEFT JOIN BaseData bd ON sts.Original_SerialNumber = bd.Original_SerialNumber
  WHERE sts.Derived_SalesOrderNumber IS NOT NULL GROUP BY sts.Derived_SalesOrderNumber
)
SELECT
  oa.Derived_SalesOrderNumber AS SalesOrderNumber,
  oa.AvgTestDuration_Minutes_Order,
  oa.TotalTests_Order, oa.TotalRetests_Order, oa.Count_SerialNumbers_Order,
  oa.SerialNumbers_In_Order, oa.PartNumbers_Order, oa.UserNames_Order, oa.TotalLaborHours_Order, oia.InvoiceAmount,
  oa.FirstTestDateTime_Order, oa.LastTestEndDateTime_Order, oa.TotalSpanHours_Order, oa.TotalSpanMinutes_Order,
  oa.TotalActualTestMinutes_Order, oa.TotalBusinessTestMinutes_Order, oa.TotalGapMinutes_Order, oa.TotalBusinessHourGapMinutes_Order
FROM OrderAggregation AS oa LEFT JOIN OrderInvoiceAmounts AS oia ON oa.Derived_SalesOrderNumber = oia.OrderNumber
WHERE oa.Count_SerialNumbers_Order = 2
ORDER BY oa.Derived_SalesOrderNumber;
"""
# Execute Query 1 (Replace with your actual execution method)
df_order_agg = client.query(sql_order_agg).to_dataframe()

# --- DataFrame Check and Calculations ---
output_folder = "XY Data Analysis"  # Define output folder earlier
os.makedirs(output_folder, exist_ok=True)
print(f"Separate plots will be saved to folder: '{output_folder}'")

print("\n--- DataFrame Check ---")
if df_order_agg is not None and not df_order_agg.empty:
    print("DataFrame Info:")
    df_order_agg['FirstTestDateTime_Order'] = pd.to_datetime(df_order_agg['FirstTestDateTime_Order'], errors='coerce')
    print(df_order_agg.info())

    # --- Calculate Averages ---
    # Separate metrics into two groups
    standard_metrics = {
        'TotalTests_Order': df_order_agg['TotalTests_Order'].mean(),
        'TotalLaborHours_Order': df_order_agg['TotalLaborHours_Order'].mean(),
        'TotalSpanMinutes_Order': df_order_agg['TotalSpanMinutes_Order'].mean(),
        'TotalBusinessTestMinutes_Order': df_order_agg['TotalBusinessTestMinutes_Order'].mean()
    }

    test_duration_metric = {
        'AvgTestDuration_Minutes_Order': df_order_agg['AvgTestDuration_Minutes_Order'].mean()
    }

    # Print averages separately
    print("\nStandard Metrics Averages:")
    for metric, value in standard_metrics.items():
        print(f"{metric}: {value:.2f}")
    print(f"\nTest Duration Average: {test_duration_metric['AvgTestDuration_Minutes_Order']:.2f}")

    # --- Calculate Moving Averages ---
    sort_column = 'FirstTestDateTime_Order'
    print(f"\nSorting DataFrame by: {sort_column}")
    df_order_agg = df_order_agg.sort_values(by=sort_column).reset_index(drop=True)

    window_size = 3
    print(f"Calculating Moving Averages with window size: {window_size}")
    ma_cols = {}

    # Calculate moving averages for standard metrics
    metrics_to_plot = list(standard_metrics.keys())
    for col in metrics_to_plot:
        ma_col_name = f"MA_{col.replace('_Order', '')}"
        df_order_agg[ma_col_name] = df_order_agg[col].rolling(window=window_size, min_periods=1).mean()
        ma_cols[col] = ma_col_name

    # Calculate moving average for test duration separately
    test_duration_ma = f"MA_{list(test_duration_metric.keys())[0].replace('_Order', '')}"
    df_order_agg[test_duration_ma] = df_order_agg['AvgTestDuration_Minutes_Order'].rolling(window=window_size, min_periods=1).mean()
    ma_cols['AvgTestDuration_Minutes_Order'] = test_duration_ma

    print("\nGenerating standard metric plots...")
    for metric in metrics_to_plot:
        print(f"  Generating plot for: {metric}...")
        ma_col = ma_cols[metric]
        avg_val = standard_metrics[metric]
        metric_label = metric.replace('_Order', '').replace('_', ' ')

        # Create figure
        fig = go.Figure()

        # Add Bar Trace
        fig.add_trace(go.Bar(
            x=list(range(len(df_order_agg))),  # Use index for x-axis positioning
            y=df_order_agg[metric],
            name=metric_label,
            marker_color='lightblue',
            customdata=df_order_agg['SalesOrderNumber'],  # Store SO numbers for hover
            hovertemplate="SO#: %{customdata}<br>" + metric_label + ": %{y:.2f}<extra></extra>"
        ))

        # Add Moving Average line trace
        fig.add_trace(go.Scatter(
            x=list(range(len(df_order_agg))),  # Use index for x-axis positioning
            y=df_order_agg[ma_col],
            mode='lines',
            name=f'Moving Avg (n={window_size})',
            line=dict(color='red', width=2)
        ))

        # Add Overall Average line
        fig.add_shape(
            type='line',
            x0=0,
            x1=len(df_order_agg) - 1,
            y0=avg_val,
            y1=avg_val,
            line=dict(color='gray', width=2, dash='dot')
        )

        # Update layout
        fig.update_layout(
            title=dict(
                text=f'{metric_label} by Sales Order',
                x=0.5,
                xanchor='center'
            ),
            xaxis=dict(
                title='Sales Orders',
                ticktext=df_order_agg['SalesOrderNumber'],
                tickvals=list(range(len(df_order_agg))),
                tickmode='array',
                tickangle=45,
                showgrid=True,
                tickfont=dict(size=8),  # Smaller font for SO numbers
                nticks=20  # Limit number of visible ticks
            ),
            yaxis=dict(
                title=metric_label,
                showgrid=True,
                zeroline=True
            ),
            showlegend=True,
            legend=dict(
                yanchor="top",
                y=0.99,
                xanchor="left",
                x=0.01
            ),
            hovermode='x unified',
            plot_bgcolor='white',
            margin=dict(b=150, t=100, l=100, r=50)  # Increased bottom margin for labels
        )

        # Add average value annotation
        fig.add_annotation(
            x=len(df_order_agg) - 1,
            y=avg_val,
            text=f"Average: {avg_val:.2f}",
            showarrow=False,
            yshift=10,
            xshift=-10,
            font=dict(size=10)
        )

        # Add gridlines
        fig.update_xaxes(showgrid=True, gridwidth=1, gridcolor='LightGrey')
        fig.update_yaxes(showgrid=True, gridwidth=1, gridcolor='LightGrey')

        # Save the figure
        plot_filename = f"{metric.lower()}_plot.html"
        plot_path = os.path.join(output_folder, plot_filename)
        fig.write_html(plot_path)
        print(f"    - Saved: {plot_path}")

    print("\nGenerating test duration plot...")
    metric = 'AvgTestDuration_Minutes_Order'
    ma_col = ma_cols[metric]
    avg_val = test_duration_metric[metric]
    metric_label = metric.replace('_Order', '').replace('_', ' ')

    # Create figure
    fig = go.Figure()

    # Add Bar Trace
    fig.add_trace(go.Bar(
        x=list(range(len(df_order_agg))),  # Use index for x-axis positioning
        y=df_order_agg[metric],
        name=metric_label,
        marker_color='lightblue',
        customdata=df_order_agg['SalesOrderNumber'],  # Store SO numbers for hover
        hovertemplate="SO#: %{customdata}<br>" + metric_label + ": %{y:.2f}<extra></extra>"
    ))

    # Add Moving Average line trace
    fig.add_trace(go.Scatter(
        x=list(range(len(df_order_agg))),  # Use index for x-axis positioning
        y=df_order_agg[ma_col],
        mode='lines',
        name=f'Moving Avg (n={window_size})',
        line=dict(color='red', width=2)
    ))

    # Add Overall Average line
    fig.add_shape(
        type='line',
        x0=0,
        x1=len(df_order_agg) - 1,
        y0=avg_val,
        y1=avg_val,
        line=dict(color='gray', width=2, dash='dot')
    )

    # Update layout
    fig.update_layout(
        title=dict(
            text=f'{metric_label} by Sales Order',
            x=0.5,
            xanchor='center'
        ),
        xaxis=dict(
            title='Sales Orders',
            ticktext=df_order_agg['SalesOrderNumber'],
            tickvals=list(range(len(df_order_agg))),
            tickmode='array',
            tickangle=45,
            showgrid=True,
            tickfont=dict(size=8),  # Smaller font for SO numbers
            nticks=20  # Limit number of visible ticks
        ),
        yaxis=dict(
            title=metric_label,
            showgrid=True,
            zeroline=True
        ),
        showlegend=True,
        legend=dict(
            yanchor="top",
            y=0.99,
            xanchor="left",
            x=0.01
        ),
        hovermode='x unified',
        plot_bgcolor='white',
        margin=dict(b=150, t=100, l=100, r=50)  # Increased bottom margin for labels
    )

    # Add average value annotation
    fig.add_annotation(
        x=len(df_order_agg) - 1,
        y=avg_val,
        text=f"Average: {avg_val:.2f}",
        showarrow=False,
        yshift=10,
        xshift=-10,
        font=dict(size=10)
    )

    # Add gridlines
    fig.update_xaxes(showgrid=True, gridwidth=1, gridcolor='LightGrey')
    fig.update_yaxes(showgrid=True, gridwidth=1, gridcolor='LightGrey')

    # Save the figure
    plot_filename = f"{metric.lower()}_plot.html"
    plot_path = os.path.join(output_folder, plot_filename)
    fig.write_html(plot_path)
    print(f"    - Saved: {plot_path}")

else:
     print("DataFrame is None or empty. Cannot proceed.")
     df_order_agg = pd.DataFrame()
print("-----------------------\n")


# --- Step 2: Generate 4 SEPARATE Plots (Using go.Bar) and SAVE as HTML ---

output_folder = "XY Data Analysis" # Changed folder name
os.makedirs(output_folder, exist_ok=True)
print(f"Separate plots will be saved to folder: '{output_folder}'")

if df_order_agg is not None and not df_order_agg.empty:
    print("Attempting to create and save separate plots...")
    try:
        # Loop through each metric to create a separate plot
        for metric in metrics_to_plot:
            print(f"  Generating plot for: {metric}...")
            ma_col = ma_cols[metric]
            avg_val = standard_metrics[metric]
            metric_label = metric.replace('_Order', '').replace('_', ' ')

            # Create figure
            fig = go.Figure()

            # Add Bar Trace
            fig.add_trace(go.Bar(
                x=list(range(len(df_order_agg))),  # Use index for x-axis positioning
                y=df_order_agg[metric],
                name=metric_label,
                marker_color='lightblue',
                customdata=df_order_agg['SalesOrderNumber'],  # Store SO numbers for hover
                hovertemplate="SO#: %{customdata}<br>" + metric_label + ": %{y:.2f}<extra></extra>"
            ))

            # Add Moving Average line trace
            fig.add_trace(go.Scatter(
                x=list(range(len(df_order_agg))),  # Use index for x-axis positioning
                y=df_order_agg[ma_col],
                mode='lines',
                name=f'Moving Avg (n={window_size})',
                line=dict(color='red', width=2)
            ))

            # Add Overall Average line
            fig.add_shape(
                type='line',
                x0=0,
                x1=len(df_order_agg) - 1,
                y0=avg_val,
                y1=avg_val,
                line=dict(color='gray', width=2, dash='dot')
            )

            # Update layout
            fig.update_layout(
                title=dict(
                    text=f'{metric_label} by Sales Order',
                    x=0.5,
                    xanchor='center'
                ),
                xaxis=dict(
                    title='Sales Orders',
                    ticktext=df_order_agg['SalesOrderNumber'],
                    tickvals=list(range(len(df_order_agg))),
                    tickmode='array',
                    tickangle=45,
                    showgrid=True,
                    tickfont=dict(size=8),  # Smaller font for SO numbers
                    nticks=20  # Limit number of visible ticks
                ),
                yaxis=dict(
                    title=metric_label,
                    showgrid=True,
                    zeroline=True
                ),
                showlegend=True,
                legend=dict(
                    yanchor="top",
                    y=0.99,
                    xanchor="left",
                    x=0.01
                ),
                hovermode='x unified',
                plot_bgcolor='white',
                margin=dict(b=150, t=100, l=100, r=50)  # Increased bottom margin for labels
            )

            # Add average value annotation
            fig.add_annotation(
                x=len(df_order_agg) - 1,
                y=avg_val,
                text=f"Average: {avg_val:.2f}",
                showarrow=False,
                yshift=10,
                xshift=-10,
                font=dict(size=10)
            )

            # Add gridlines
            fig.update_xaxes(showgrid=True, gridwidth=1, gridcolor='LightGrey')
            fig.update_yaxes(showgrid=True, gridwidth=1, gridcolor='LightGrey')

            # Save the figure
            plot_filename = f"{metric.lower()}_plot.html"
            plot_path = os.path.join(output_folder, plot_filename)
            fig.write_html(plot_path)
            print(f"    - Saved: {plot_path}")

        print("\nGenerating test duration plot...")
        metric = 'AvgTestDuration_Minutes_Order'
        ma_col = ma_cols[metric]
        avg_val = test_duration_metric[metric]
        metric_label = metric.replace('_Order', '').replace('_', ' ')

        # Create figure
        fig = go.Figure()

        # Add Bar Trace
        fig.add_trace(go.Bar(
            x=list(range(len(df_order_agg))),  # Use index for x-axis positioning
            y=df_order_agg[metric],
            name=metric_label,
            marker_color='lightblue',
            customdata=df_order_agg['SalesOrderNumber'],  # Store SO numbers for hover
            hovertemplate="SO#: %{customdata}<br>" + metric_label + ": %{y:.2f}<extra></extra>"
        ))

        # Add Moving Average line trace
        fig.add_trace(go.Scatter(
            x=list(range(len(df_order_agg))),  # Use index for x-axis positioning
            y=df_order_agg[ma_col],
            mode='lines',
            name=f'Moving Avg (n={window_size})',
            line=dict(color='red', width=2)
        ))

        # Add Overall Average line
        fig.add_shape(
            type='line',
            x0=0,
            x1=len(df_order_agg) - 1,
            y0=avg_val,
            y1=avg_val,
            line=dict(color='gray', width=2, dash='dot')
        )

        # Update layout
        fig.update_layout(
            title=dict(
                text=f'{metric_label} by Sales Order',
                x=0.5,
                xanchor='center'
            ),
            xaxis=dict(
                title='Sales Orders',
                ticktext=df_order_agg['SalesOrderNumber'],
                tickvals=list(range(len(df_order_agg))),
                tickmode='array',
                tickangle=45,
                showgrid=True,
                tickfont=dict(size=8),  # Smaller font for SO numbers
                nticks=20  # Limit number of visible ticks
            ),
            yaxis=dict(
                title=metric_label,
                showgrid=True,
                zeroline=True
            ),
            showlegend=True,
            legend=dict(
                yanchor="top",
                y=0.99,
                xanchor="left",
                x=0.01
            ),
            hovermode='x unified',
            plot_bgcolor='white',
            margin=dict(b=150, t=100, l=100, r=50)  # Increased bottom margin for labels
        )

        # Add average value annotation
        fig.add_annotation(
            x=len(df_order_agg) - 1,
            y=avg_val,
            text=f"Average: {avg_val:.2f}",
            showarrow=False,
            yshift=10,
            xshift=-10,
            font=dict(size=10)
        )

        # Add gridlines
        fig.update_xaxes(showgrid=True, gridwidth=1, gridcolor='LightGrey')
        fig.update_yaxes(showgrid=True, gridwidth=1, gridcolor='LightGrey')

        # Save the figure
        plot_filename = f"{metric.lower()}_plot.html"
        plot_path = os.path.join(output_folder, plot_filename)
        fig.write_html(plot_path)
        print(f"    - Saved: {plot_path}")

    except Exception as e:
        print(f"--- ERROR during plot CREATION or SAVING: {e} ---")
else:
    print("DataFrame is empty or None, skipping plot creation.")

print("\n--- Script Finished ---")