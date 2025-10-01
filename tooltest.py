import pandas as pd
from datetime import timedelta, date, time, datetime
import plotly.express as px
import plotly.graph_objects as go
import numpy as np
import logging
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import os
import re
import threading
from queue import Queue

# Aerotech Color Scheme and Styling
AEROTECH_BLUE = "#004C97"
LIGHT_BLUE = "#E6F3FF"
GRAY = "#F5F5F5"
TEXT_COLOR = "#333333"
BUTTON_HOVER = "#003D78"

# Light Theme Colors
LIGHT_BG = "#FFFFFF"
LIGHT_SECONDARY = "#F0F4F8"
LIGHT_ACCENT = "#E2EAF3"
LIGHT_BORDER = "#D0D7DE"
LIGHT_BUTTON = AEROTECH_BLUE
LIGHT_BUTTON_HOVER = "#1A65B0"

def configure_styles():
    """Configure the styles for the application"""
    global style
    style = ttk.Style()
    style.theme_use('clam')
    
    # Light Theme Styles
    style.configure('TFrame', 
                   background=LIGHT_BG,
                   borderwidth=1,
                   relief='solid',
                   bordercolor=LIGHT_BORDER)
    
    # Header frame style without border
    style.configure('Header.TFrame',
                   background=LIGHT_BG,
                   borderwidth=0)

    # File selection button style
    style.configure('FileSelect.TButton',
                   background=LIGHT_BUTTON,
                   foreground='white',
                   font=('Segoe UI Semibold', 11),
                   padding=(20, 10),
                   borderwidth=0,
                   relief='flat',
                   anchor='center',
                   justify='center')
    
    style.map('FileSelect.TButton',
              background=[('active', LIGHT_BUTTON_HOVER), 
                         ('disabled', GRAY)],
              foreground=[('disabled', '#999999')],
              padding=[('pressed', (20, 10)),
                      ('active', (20, 10)),
                      ('focus', (20, 10))])

    # File label style
    style.configure('File.TLabel',
                   background=LIGHT_BG,
                   foreground='#666666',
                   font=('Segoe UI', 10, 'italic'),
                   padding=10)
    
    # Filter label style
    style.configure('Filter.TLabel',
                   background=LIGHT_BG,
                   foreground='#444444',
                   font=('Segoe UI Semibold', 10),
                   padding=(5, 2))

    # Radio button style with enhanced typography
    style.configure('Filter.TRadiobutton',
                   background=LIGHT_BG,
                   foreground='#444444',
                   font=('Segoe UI Semibold', 10),
                   padding=(5, 2))
    
    # Label styles with enhanced typography
    style.configure('TLabel', 
                   background=LIGHT_BG, 
                   foreground=TEXT_COLOR, 
                   font=('Segoe UI', 10),
                   padding=10)
    
    style.configure('Title.TLabel', 
                   background=LIGHT_BG, 
                   foreground=AEROTECH_BLUE, 
                   font=('Segoe UI Semibold', 24),
                   padding=15)
    
    # Enhanced button styling
    style.configure('TButton', 
                   background=LIGHT_BUTTON,
                   foreground='white',
                   font=('Segoe UI Semibold', 10),
                   padding=(12, 10),
                   borderwidth=0,
                   relief='flat',
                   anchor='center',
                   justify='center')
    
    style.map('TButton',
              background=[('active', LIGHT_BUTTON_HOVER), 
                         ('disabled', GRAY)],
              foreground=[('disabled', '#999999')],
              padding=[('pressed', (12, 10)),
                      ('active', (12, 10)),
                      ('focus', (12, 10))])
    
    # Run button special styling
    style.configure('Run.TButton',
                   background=LIGHT_BUTTON,
                   foreground='white',
                   font=('Segoe UI Semibold', 13),
                   padding=(40, 15),
                   borderwidth=0,
                   relief='flat',
                   anchor='center',
                   justify='center')
    
    style.map('Run.TButton',
              background=[('active', LIGHT_BUTTON_HOVER), 
                         ('disabled', GRAY)],
              foreground=[('disabled', '#999999')],
              padding=[('pressed', (40, 15)),
                      ('active', (40, 15)),
                      ('focus', (40, 15))])

    # Entry styling with better contrast
    style.configure('TEntry', 
                   fieldbackground=LIGHT_SECONDARY,
                   font=('Segoe UI', 10),
                   padding=10,
                   borderwidth=1,
                   relief='solid')
    
    # Enhanced Dropdown styling
    style.configure('TMenubutton', 
                   background=LIGHT_SECONDARY,
                   foreground=TEXT_COLOR,
                   font=('Segoe UI Semibold', 10),
                   padding=(10, 5),
                   arrowcolor=AEROTECH_BLUE,
                   borderwidth=1,
                   relief='solid',
                   anchor='w',
                   height=1)
    
    style.map('TMenubutton',
              background=[('active', LIGHT_ACCENT),
                         ('pressed', LIGHT_ACCENT),
                         ('focus', LIGHT_ACCENT)],
              foreground=[('pressed', AEROTECH_BLUE),
                         ('active', AEROTECH_BLUE)],
              bordercolor=[('focus', AEROTECH_BLUE)],
              relief=[('pressed', 'solid'),
                     ('active', 'solid'),
                     ('focus', 'solid')],
              padding=[('pressed', (15, 8)),
                      ('active', (15, 8)),
                      ('focus', (15, 8))])
    
    # Progress bar styling
    style.configure('Horizontal.TProgressbar',
                   background=AEROTECH_BLUE,
                   troughcolor=LIGHT_SECONDARY,
                   borderwidth=0,
                   thickness=8)
    
    # Radio button styling
    style.configure('TRadiobutton',
                   background=LIGHT_BG,
                   font=('Segoe UI', 10),
                   padding=5)

total_date_range = None
total_start_date = None
total_end_date = None

USER_GROUPS = {
    "Metrology": ["cdelsignore", "gschliffka", "mtrozzi", "nguy", "bmowry", "atempalski", "mlegler", "tspiering", "mechassy", "jmoist", "blamouree", "tbates", "travetto", "dyounge", "mlunardi", "bsomerville"],
    "CMP": ["gschliffka", "chollick", "PCandreva", "nguy", "AMickey", "burso", "ckuciak", "jbirch", "atempalski", "sbraun", "ruhric", "mdepaoli", "tdurci", "aaguilar", "bchurchfield", "sbloomfield", "bskomo", 
            "ddeighan", "lrunco", "cpohl", "dbilling", "scornish", "rjohn", "ajkustra", "kschoch", "jbalochko", "JHadley", "jprice", "tschwab", "nmellott", "rharkins", "bsomerville", "mechassy", "dpare", "jross"],
    "Cleanroom": ["dyounge", "bgarver", "jclagett", "ajung", "abertsch", "JSimcic", "cleanroom"],
    "GTS": ["dhilliard", "bstoots", "jedgar", "jzigarovich", "dbeaulieu"]
}

USER_MOVEMENTS = {
    "nguy": {"from": "CMP", "to": "Metrology", "date": "04/01/2024 00:00"},
    "atempalski": {"from": "CMP", "to": "Metrology", "date": "03/01/2020 00:00"},
    "gschliffka": {"from": "CMP", "to": "Metrology", "date": "05/01/2023 00:00"},
    "bsomerville": {"from": "CMP", "to": "Metrology", "date": "03/01/2023 00:00"},
    "dyounge": {"from": "Metrology", "to": "Cleanroom", "date": "03/20/2023 00:00"},
}

time_spent = None

def center_window(window):
    """
    Center a tkinter window on the screen
    """
    window.update_idletasks()
    width = window.winfo_width()
    height = window.winfo_height()
    x = (window.winfo_screenwidth() // 2) - (width // 2)
    y = (window.winfo_screenheight() // 2) - (height // 2)
    window.geometry(f'{width}x{height}+{x}+{y}')

def configure_logging(log_file):
    """
    Configure logging to output messages to a log file.
    """
    logging.basicConfig(
        filename=log_file,
        filemode='w',  # Overwrite the file each time the program runs
        level=logging.INFO,  # Log INFO-level messages and above
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    logging.info("Logging initialized.")

def on_selection_change():
    """
    Callback function for when radio button selection changes
    """
    print(f"Include 'Unknown': {include_unknown.get()}")  # For demonstration

def calculate_business_hours(start, end, business_start=time(7, 0), business_end=time(15,0)):
    total_time=timedelta(0)
    current=start

    while current.date() <= end.date():
        if current.weekday() >= 5:
            current = pd.Timestamp.combine(current.date() + pd.Timedelta(days=1), business_start)
            continue
    
        business_start_datetime = pd.Timestamp.combine(current.date(), business_start)
        business_end_datetime = pd.Timestamp.combine(current.date(), business_end)

        overlap_start = max(current, business_start_datetime)
        overlap_end = min(end, business_end_datetime)

        if overlap_start < overlap_end:
            total_time += overlap_end - overlap_start

        current = pd.Timestamp.combine(current.date() + pd.Timedelta(days=1), business_start)
    
    return total_time

def normalize_part_number(part_number):
        return re.sub(r'[^A-Za-z0-9]', '', part_number).upper()

def load_and_prepare_data(file_path):
    global total_date_range, total_start_date, total_end_date
    logging.info("Loading and preparing data...")
    data = pd.read_csv(file_path, low_memory=False)
    # Extract all unique entries from the 'User Name' column
    #unique_user_names = data['User Name'].dropna().unique()

    # Convert the resulting numpy array to a list (optional)
    #unique_user_names_list = unique_user_names.tolist()

    #output_file = 'unique_user_names.txt'

    #with open(output_file, 'w') as file:
        #for user in unique_user_names_list:
            #file.write(user + '\n')

    if 'Sales Order Number' not in data.columns or 'Custom Identifier' not in data.columns:
        logging.error("'Sales Order Number' or 'Custom Identifier' column is missing from the data.")
        raise KeyError("'Sales Order Number' or 'Custom Identifier' column not found in the dataset.")

    # Process columns - Remove infer_datetime_format as it's now default behavior
    data['Created Date Time'] = pd.to_datetime(data['Created Date Time'], errors='coerce')
    data['Test Date Time'] = pd.to_datetime(data['Test Date Time'], errors='coerce')

    total_start_date = data['Test Date Time'].min()
    total_end_date = data['Test Date Time'].max()
    total_date_range = (total_end_date - total_start_date).days

    # Extract the date part and format it as '1/2/2024'
    data['Date'] = data['Test Date Time'].dt.strftime('%-m/%-d/%Y')
    # Replace empty Sales Order Number with value from Custom Identifier
    data['Sales Order Number'] = data['Sales Order Number'].fillna(data['Custom Identifier'])

    data['User Name'] = data['User Name'].fillna("Unknown").str.lower()

    # Normalize Sales Order Number to extract numerical or meaningful data
    data['Sales Order Number'] = data['Sales Order Number'].astype(str).str.extract(r'(\d+)', expand=False).fillna("Unknown")

    data['Part Number'] = data['Part Number'].fillna("Unknown").astype(str)

    data['ES Number'] = data['Part Number'].str.extract(r'(ES\d+)', expand=False).fillna("Unknown")
    data['ES Number'] = data['ES Number'].fillna("Unknown").astype(str)
    # Extract the part of the "Part Number" column before the first "-"
    # Ensure "Part Number" column exists
    if 'Part Number' not in data.columns:
        raise KeyError("'Part Number' column is missing in the selected CSV file.")

    # Normalize "Part Number" column
    data['Part Number Prefix'] = data['Part Number'].apply(normalize_part_number)
    data['Part Number Prefix'] = data['Part Number Prefix'].fillna("Unknown").astype(str)

    data['Stage Serial Number'] = data['Stage Serial Number'].fillna("Unknown")

    data['Stage Serial Number'] = data['Stage Serial Number'].apply(
        lambda x: x if str(x)[:6].isdigit() else "Unknown"
    )
    logging.info("Data loaded and prepared successfully.")
    data.to_csv('FilteredData.csv')
    return data

def filter_data(data, filter_type, filter_value, part_number):
    if not filter_value:
        logging.error(f"No value provided for '{filter_type}' filter.")
        messagebox.showerror("Error", f"No value provided for '{filter_type}' filter.")
        return None

    if filter_type == 'Sales Order Number':
        logging.info(f"Filtering by Sales Order Number: {filter_value}...")
        filtered_data = data[data['Sales Order Number'].fillna("Unknown") == filter_value]
    elif filter_type == 'Part Number':
        if 'ES' in filter_value.upper():
            logging.info(f"Filtering by ES Number: {filter_value}...")
            filtered_data = data[data['ES Number'].str.startswith(filter_value.upper())]
        else:
            logging.info(f"Filtering by Part Number Prefix: {filter_value}...")
            filtered_data = data[data['Part Number Prefix'].str.startswith(filter_value.upper())]
    elif filter_type == 'User Name':
        logging.info(f"Filtering by User Name: {filter_value}...")
        filtered_data = data[data['User Name'].str.lower() == filter_value.lower()]
    elif filter_type == 'Group Name':
        logging.info(f"Filtering by Group Name: {filter_value}...")
        # Get user names from the selected group
        group_usernames = USER_GROUPS.get(filter_value, [])
        if not group_usernames:
            logging.warning(f"No users found in group: {filter_value}")
            messagebox.showerror("Error", f"No users found in group: {filter_value}")
            return None
        
        data['Test Date Time'] = pd.to_datetime(data['Test Date Time'], format="%m/%d/%Y %H:%M", errors='coerce')

        # Filter data based on dynamic group membership
        def is_in_group(row):
            user = row['User Name'].lower()
            test_date = row['Test Date Time']
            if user in USER_MOVEMENTS:
                move_info = USER_MOVEMENTS[user]
                move_date = datetime.strptime(move_info['date'], "%m/%d/%Y %H:%M")
                # Check if the user belongs to the selected group at the given time
                if test_date < move_date and move_info["from"] == filter_value:
                    return True  # User is still in the original group
                elif test_date >= move_date and move_info["to"] == filter_value:
                    return True  # User has moved to the new group
                else:
                    return False  # User is not in the group
            return user in [u.lower() for u in group_usernames]  # Default group membership

        filtered_data = data[data.apply(is_in_group, axis=1)]

        if part_number:
            logging.info(f"Further filtering by Part Number Prefix: {part_number}...")
            filtered_data = filtered_data[filtered_data['Part Number Prefix'].str.startswith(part_number.upper())]
    else:
        logging.error(f"Invalid filter type: {filter_type}")
        raise ValueError("Invalid filter type. Choose 'Sales Order Number', 'Part Number', 'User Name', or 'Group Name'.")

    if filtered_data.empty:
        logging.warning(f"No data found for '{filter_type}': {filter_value}")
        messagebox.showerror("Error", f"No data found for '{filter_type}': {filter_value}")
        return None

    logging.info(f"Filtered data contains {len(filtered_data)} rows.")
    return filtered_data

def plot_bar_graph_with_trendline_and_line(results, title):
    global total_date_range
    """
    Create a Plotly bar graph with a trendline, a line graph, and a moving average for total tests by serial number.
    Dynamically adjust bar width based on detected screen size.
    """
    logging.info("Generating bar graph with dynamic bar width and plot width (WebGL)...")

    # Convert inputs to DataFrame for consistent handling
    results_df = results

    if include_unknown.get() == 'exclude':
        results_df = results_df[results_df['Stage Serial Number'] != 'Unknown']

    # Ensure the 'Date' column is in datetime format
    results_df['Last Update Date Time'] = pd.to_datetime(results_df['Last Update Date Time'], errors='coerce')

    start_date = results_df['Last Update Date Time'].min()
    end_date = results_df['Last Update Date Time'].max()
    date_range = (end_date - start_date).days

    sorted_hover_text = results_df['Stage Serial Number']
    sorted_user_name = results_df['User Name']
    sorted_date = results_df['Date']
    sorted_system_serial_numbers = results_df['Sales Order Number']
    total_test_time = results_df['Total Time Spent']

    customdata = np.array([sorted_system_serial_numbers, total_test_time, results_df['Total Tests'], sorted_user_name, sorted_date]).T

    # Step 2: Define dynamic window size rules
    if date_range <= 7:  # 1 week or less
        window_size = 1
    elif date_range <= 30:  # 1 month or less
        window_size = 7
    elif date_range <= 90:  # 3 months or less
        window_size = 12
    elif date_range <= 180:  # 6 months or less
        window_size = 17
    elif date_range <= 365:  # 1 year or less
        window_size = 30
    else:  # More than a year
        window_size = 90
    time_window_size = window_size if window_size <= 17 else window_size * 2

    moving_average = results_df['Total Tests'].rolling(window=window_size, min_periods=1).mean()

    # Calculate the moving average
    if filter_type_var.get() == 'Part Number':

        total_tests_by_sn = (
            results_df.groupby(['Stage Serial Number', 'Date'])['Total Tests']
            .sum()
            .reset_index()
        )
        total_tests_tally = (
            total_tests_by_sn.groupby('Stage Serial Number')['Total Tests']
            .sum()
            .reset_index()
        )
        total_tests_tally.rename(columns={'Total Tests': 'Total Tests Per SN'}, inplace=True)

        total_tests_by_sn = total_tests_by_sn.merge(total_tests_tally, on='Stage Serial Number', how='left')

        unique_sn_data = total_tests_by_sn.drop_duplicates(subset=['Stage Serial Number'])

        # Sort the DataFrame by Date
        unique_sn_data_sorted = unique_sn_data.sort_values(by='Date', ascending=True)
        # Reset the index for a clean look
        unique_sn_data_sorted.reset_index(drop=True, inplace=True)

        unique_sn_data_sorted['Moving Average'] = (
            unique_sn_data_sorted['Total Tests Per SN']
            .rolling(window=window_size, min_periods=1)
            .mean()
        )

    total_average = round(np.average(results_df['Total Tests']),2)

    data = results_df['Total Time Spent']

    time_results = pd.DataFrame(data)
    time_results[['hours', 'minutes']] = time_results['Total Time Spent'].str.extract(r'(\d+)\s+hours\s+(\d+)\s+minutes').astype(float)
    time_results['Total Minutes'] = time_results['hours'] * 60 + time_results['minutes']
    time_results['Total Hours'] = time_results['Total Minutes'] / 60

    average_minutes = time_results['Total Minutes'].mean()
    average_hours = int(average_minutes // 60)
    average_hours_decimal = average_minutes / 60
    average_remaining_minutes = int(average_minutes % 60)

    time_moving_average = time_results['Total Hours'].rolling(window=time_window_size, min_periods=1).mean()

    # Create the figure
    fig = go.Figure()
    if filter_type_var.get() not in ['Sales Order Number', 'Part Number']:
        time_fig = go.Figure()
    moving_fig = go.Figure()

    # Add the bar graph if it fits
    fig.add_trace(go.Bar(
        x=results_df['Stage Serial Number'],
        y=results_df['Total Tests'],
        name='Total Tests',
        marker=dict(color='blue'),
        yaxis="y",
        text=sorted_hover_text,
        customdata=customdata,
        hovertemplate="<b>Serial Number:</b> %{x}<br>" +
                        "<b>Total Tests:</b> %{y}<br>" +
                        "<b>User Name:</b> %{customdata[3]}<br>" +
                        "<b>Sales Order Number:</b> %{customdata[0]}<br>" +
                        "<b>Test Date:</b> %{customdata[4]}<br>" +
                        "<b>Total Test Time:</b> %{customdata[1]}<extra></extra>"
    ))

    if filter_type_var.get() not in ['Sales Order Number', 'Part Number']:
        # Add the moving average line
        fig.add_trace(go.Scattergl(
            x=results_df['Stage Serial Number'],
            y=moving_average,
            mode='lines',
            name='Moving Average',
            yaxis="y",
            line=dict(color='red', width=2, dash='dash'),
            customdata=results_df['Date'],
            hovertemplate="<b>Date:</b> %{customdata}<br><b>Moving Average:</b> %{y}<extra></extra>",
        ))
        moving_fig.add_trace(go.Scattergl(
            x=results_df['Stage Serial Number'],
            y=moving_average,
            mode='lines',
            name='Moving Average',
            yaxis="y",
            line=dict(color='red', width=2, dash='dash'),
            customdata=results_df['Date'],
            hovertemplate="<b>Date:</b> %{customdata}<br><b>Moving Average:</b> %{y}<extra></extra>",
        ))
    

    elif filter_type_var.get() == 'Part Number':
        # Add the moving average line
        fig.add_trace(go.Scattergl(
            x=unique_sn_data_sorted['Stage Serial Number'],
            y=unique_sn_data_sorted['Moving Average'],
            mode='lines',
            name='Moving Average',
            yaxis="y",
            line=dict(color='red', width=2, dash='dash'),
            hoverinfo="y"
        ))
        moving_fig.add_trace(go.Scattergl(
            x=unique_sn_data_sorted['Stage Serial Number'],
            y=unique_sn_data_sorted['Moving Average'],
            mode='lines',
            name='Moving Average',
            yaxis="y",
            line=dict(color='red', width=2, dash='dash'),
            customdata=results_df['Date'],
            hovertemplate="<b>Date:</b> %{customdata}<br><b>Moving Average:</b> %{y}<extra></extra>",
        ))
        
    if filter_type_var.get() not in ['Sales Order Number', 'Part Number']:
        # -- Add your annotation with line breaks using <br> --
        fig.add_annotation(
            x=1.02,      # Place near the right edge (1.0 is the far edge in 'paper' coordinates)
            y=0.8,       # Near the top of the figure
            xref='paper',
            yref='paper',
            xanchor='left',     # Anchor the left edge of the text at x=0.97
            #yanchor='top',      # Anchor the top of the text at y=1.0
            showarrow=False,
            text=f"<b>Avg # of Tests:<b> {total_average}",
            font=dict(size=12, color='black'),
            align='left'
        )

    if filter_type_var.get() not in ['Sales Order Number', 'Part Number'] or ('es' in filter_value_entry.get().lower()):
        fig.add_annotation(
            x=1.02,      # Place near the right edge (1.0 is the far edge in 'paper' coordinates)
            y=0.7,       # Near the top of the figure
            xref='paper',
            yref='paper',
            xanchor='left',     # Anchor the left edge of the text at x=0.97
            #yanchor='top',      # Anchor the top of the text at y=1.0
            showarrow=False,
            text=f"<b>Average Time In Lab:<b><br>{average_hours} Hours, {average_remaining_minutes} Minutes",
            font=dict(size=12, color='black'),
            align='left'
        )
    
    if filter_type_var.get() not in ['Sales Order Number', 'Part Number']:
        time_fig.add_trace(go.Bar(
            x=results_df['Stage Serial Number'],
            y=time_results['Total Hours'],
            name='Total Time Spent',
            marker=dict(color='blue'),
            yaxis="y",
            text=sorted_hover_text,
            customdata=customdata,
            hovertemplate="<b>Serial Number:</b> %{x}<br>" +
                            "<b>Total Tests:</b> %{customdata[2]}<br>" +
                            "<b>User Name:</b> %{customdata[3]}<br>" +
                            "<b>Sales Order Number:</b> %{customdata[0]}<br>" +
                            "<b>Test Date:</b> %{customdata[4]}<br>" +
                            "<b>Total Test Time:</b> %{customdata[1]}<extra></extra>"
        ))
    if filter_type_var.get() not in ['Sales Order Number', 'Part Number']:
        time_fig.add_trace(go.Scattergl(
            x=results_df['Stage Serial Number'],
            y=time_moving_average,
            mode='lines',
            name='Moving Average',
            yaxis="y",
            line=dict(color='orange', width=2, dash='dash'),
            customdata=results_df['Date'],
            hovertemplate="<b>Date:</b> %{customdata}<br><b>Moving Average:</b> %{y}<extra></extra>",
        ))

        # Add the average per job line
        time_fig.add_trace(go.Scattergl(
            x=results_df['Stage Serial Number'],
            y=[average_hours_decimal] * len(results_df['Stage Serial Number']),
            mode='lines',
            name='Cumulative Average',
            yaxis="y",
            line=dict(color='red', width=2, dash='dash'),
            customdata=results_df['Date'],
            hovertemplate="<b>Date:</b> %{customdata}<br><b>Cumulative Average:</b> %{y}<extra></extra>",
        ))

    # Customize layout
    fig.update_layout(
        title=title,
        xaxis=dict(title="Stage Serial Number",
                   type="category",
                   tickangle=-45
        ),
        yaxis=dict(
            title="Total Tests",
            titlefont=dict(color='black'),
            tickfont=dict(color='black'),
        ),
        template="plotly_white"
    )
    moving_fig.update_layout(
        showlegend=True,
        title=title,
        xaxis=dict(title="Stage Serial Number",
                   type="category",
                   tickangle=-45
        ),
        yaxis=dict(
            title="Total Tests",
            titlefont=dict(color='black'),
            tickfont=dict(color='black'),
        ),
        template="plotly_white"
    )
    
    if filter_type_var.get() not in ['Sales Order Number', 'Part Number']:
        if time_results['Total Hours'].max() >= 80:
            time_fig.update_layout(
                title=title,
                xaxis=dict(title="Stage Serial Number",
                        type="category",
                        tickangle=-45
                ),
                yaxis=dict(
                    range=[0, 80],
                    title="Total Time Spent",
                    titlefont=dict(color='black'),
                    tickfont=dict(color='black'),
                ),
                template="plotly_white"
            )
        else:
            time_fig.update_layout(
                title=title,
                xaxis=dict(title="Stage Serial Number",
                        type="category",
                        tickangle=-45
                ),
                yaxis=dict(
                    title="Total Time Spent",
                    titlefont=dict(color='black'),
                    tickfont=dict(color='black'),
                ),
                template="plotly_white"
            )

    output_dir = "Plots"
    os.makedirs(output_dir, exist_ok=True)

    formatted_start_date = total_start_date.strftime("%m/%d/%y")
    formatted_end_date = total_end_date.strftime("%m/%d/%y")
    file_name_tests = f"{title} ({formatted_start_date} to {formatted_end_date}) - Total Tests.html"
    file_name_time = f"{title} ({formatted_start_date} to {formatted_end_date}) - Total Time.html"
    file_name_moving_tests = f"{title} ({formatted_start_date} to {formatted_end_date}) - Moving Average - Tests.html"

    invalid_chars = ['\\', '/', ':', '*', '?', '"', '<', '>', '|']
    for char in invalid_chars:
        file_name_tests = file_name_tests.replace(char, '_')
        file_name_time = file_name_time.replace(char, '_')
        file_name_moving_tests = file_name_moving_tests.replace(char, '_')

    html_path = os.path.join(output_dir, file_name_tests)
    fig.write_html(html_path, auto_open=True)
    moving_html_path = os.path.join(output_dir, file_name_moving_tests)
    moving_fig.write_html(moving_html_path, auto_open=True)

    if filter_type_var.get() not in ['Sales Order Number', 'Part Number']:
        # Write the graph to an HTML file
        time_html_path = os.path.join(output_dir, file_name_time)
        time_fig.write_html(time_html_path, auto_open=True)

    # Add JavaScript for screen width detection
    logging.info(f"Graph for 'Total Tests By Serial Number' saved to {output_dir}")

def main(file_path, filter_type, filter_value, part_number=None):
    """
    Main function to load data, process filtering, and generate plots.
    """
    log_file = 'output.log'
    configure_logging(log_file)

    # Load and prepare the data
    data = load_and_prepare_data(file_path)
    
    filtered_data = filter_data(data, filter_type, filter_value, part_number)

    def calculate_total_business_time(group):
        start = group['Test Date Time'].min()
        end = group['Created Date Time'].max()
        return calculate_business_hours(start, end)
    
    if filtered_data is None:
        logging.error("No data to process. Exiting.")
        return

    # Remove duplicate tests within the same stage group
    filtered_data = filtered_data.drop_duplicates(subset=['Stage Serial Number', 'Test Date Time'])

    # Fix the groupby warning by explicitly selecting non-grouping columns
    time_spent = (filtered_data
                 .groupby('Stage Serial Number')
                 .agg({
                     'Test Date Time': 'min',
                     'Created Date Time': 'max'
                 })
                 .apply(lambda x: calculate_business_hours(x['Test Date Time'], x['Created Date Time']), axis=1)
                 .reset_index(name='Total Time Spent'))

    time_spent['Total Time Spent'] = time_spent['Total Time Spent'].apply(
        lambda x: f"{x.days * 24 + x.seconds // 3600} hours {x.seconds % 3600 // 60} minutes"
    )

    filtered_data = filtered_data.merge(
        time_spent[['Stage Serial Number', 'Total Time Spent']],
        on='Stage Serial Number', 
        how='left'
    )

    filtered_data.groupby('Test Date Time')['Stage Serial Number']

    # Count the number of unique test times for each stage and user
    if filter_type == 'Part Number':
        # Get the earliest test time for each Stage Serial Number
        first_test_times = (
            filtered_data.groupby('Stage Serial Number')['Test Date Time']
            .min()
            .reset_index()
            .rename(columns={'Test Date Time': 'First_Test_Time'})  # Give it a unique name
        )
        
        unique_test_counts = (
            filtered_data.groupby(['Stage Serial Number', 'User Name'])['Test Date Time']
            .nunique()
            .reset_index()
        )
        unique_test_counts.rename(columns={'Test Date Time': 'Total Tests'}, inplace=True)

        # Merge test counts
        filtered_data = filtered_data.merge(
            unique_test_counts,
            on=['Stage Serial Number', 'User Name'],
            how='left'
        )
        
        # Keep one row per Stage Serial Number, maintaining the User Name info
        filtered_data = filtered_data.drop_duplicates(subset=['Stage Serial Number', 'User Name', 'Total Tests'])
        
        # Sort by the first test time
        filtered_data = filtered_data.merge(first_test_times, on='Stage Serial Number')
        filtered_data = filtered_data.sort_values('First_Test_Time')  # Sort by the renamed column
    else:
        unique_test_counts = (
            filtered_data.groupby('Stage Serial Number')['Test Date Time']
            .nunique()
            .sort_values(ascending=False)
        )
        unique_test_counts = unique_test_counts.reset_index(name='Total Tests')

        filtered_data = filtered_data.merge(
            unique_test_counts[['Stage Serial Number', 'Total Tests']],
            on='Stage Serial Number',
            how='left'
        )

    if filter_type == 'Part Number':
        filtered_data = filtered_data.drop_duplicates(subset=['Stage Serial Number', 'User Name', 'Total Tests'])
    else:
        filtered_data = filtered_data.drop_duplicates(subset=['Stage Serial Number'])

    filtered_data.to_csv('FilteredDataDuplicateSNRemoved.csv')
    
    logging.info(f"Unique test times saved to 'unique_test_times_by_stage_{filter_value}.csv'.")

    # Generate the bar graph with trendline and line
    # Generate the bar graph by date with hover info
    if filter_type == 'Group Name':
        title = f"Tests Over Time for {filter_value}"
        if part_number:
            title = f"Tests Over Time for {part_number} in {filter_value}"
    else:
        title = f"Tests Over Time for {filter_value}"
    plot_bar_graph_with_trendline_and_line(filtered_data, title)

    # Clear the filtered data to free memory
    filtered_data = None

def run_analysis():
    """
    Run the analysis based on user input from the UI.
    """
    try:
        # Get filter type and filter value from the UI
        filter_type = filter_type_var.get()
        if filter_type == 'Group Name':
            filter_value = group_name_var.get()  # Get the selected group name
            part_number = part_number_entry.get()
            part_number = None if part_number == "" else part_number
            if part_number:
                part_number = normalize_part_number(part_number) if part_number else None
        elif filter_type == 'User Name':
            filter_value = user_name_var.get()  # Get the selected user name
        else:
            filter_value = filter_value_entry.get()  # Get the filter value from the entry field
            if filter_type == 'Part Number':
                filter_value = normalize_part_number(filter_value)

        if not filter_value:
            raise ValueError("Filter value cannot be empty!")

        # Check if we have a selected file
        if not selected_file_path:
            raise ValueError("Please select a CSV file first!")

        # Disable the run button and show progress bar
        run_button.config(state='disabled')
        progress_bar.grid()  # Show progress bar
        progress_label.grid()  # Show progress label
        progress_bar['value'] = 0
        progress_label['text'] = "Starting analysis..."
        root.update()

        # Create a queue for thread communication
        progress_queue = Queue()

        def update_progress():
            while True:
                try:
                    progress_msg = progress_queue.get_nowait()
                    if progress_msg == "DONE":
                        progress_bar.grid_remove()
                        progress_label.grid_remove()
                        run_button.config(state='normal')
                        break
                    elif isinstance(progress_msg, tuple):
                        progress, message = progress_msg
                        progress_bar['value'] = progress
                        progress_label['text'] = message
                    root.update()
                except:
                    root.update()
                    root.after(100, update_progress)
                    break

        def run_analysis_thread():
            try:
                progress_queue.put((10, "Loading and preparing data..."))
                if filter_type == 'Group Name':
                    main(selected_file_path, filter_type, filter_value, part_number)
                else:
                    main(selected_file_path, filter_type, filter_value)
                progress_queue.put((100, "Analysis complete!"))
                progress_queue.put("DONE")
            except Exception as e:
                messagebox.showerror("Error", str(e))
                progress_queue.put("DONE")

        # Start the analysis thread
        analysis_thread = threading.Thread(target=run_analysis_thread)
        analysis_thread.daemon = True
        analysis_thread.start()

        # Start progress updates
        update_progress()

    except Exception as e:
        # Show any errors in a messagebox
        messagebox.showerror("Error", str(e))
        run_button.config(state='normal')

# Create the main tkinter window
root = tk.Tk()
root.title("Metrology Database Analysis Tool")
root.configure(bg=LIGHT_BG)

# Configure the styles
configure_styles()

# Create main frame with padding and background
main_frame = ttk.Frame(root, padding="50 50 50 80", style='TFrame')  # Increased bottom padding from 50 to 80
main_frame.grid(row=0, column=0, sticky="nsew", padx=20, pady=20)

# Create a frame for the header area with no border
header_frame = ttk.Frame(main_frame, style='Header.TFrame')
header_frame.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 40))
header_frame.columnconfigure(0, weight=1)  # Single column for title

# Title at the top
title_label = ttk.Label(header_frame, 
    text="Metrology Database Analysis Tool",
    style='Title.TLabel'
)
title_label.grid(row=0, column=0, sticky="w")

# Global variable to store the selected file path
selected_file_path = None

def update_filter_ui(*args):
    """Update the UI based on the selected filter type"""
    filter_type = filter_type_var.get()
    filter_value_entry.delete(0, tk.END)  # Clear the filter value entry
    user_name_var.set("")  # Clear the user name variable
    group_name_var.set("")  # Clear the group name variable
    
    # Hide all optional widgets first
    for widget in [group_name_label, group_name_menu, user_name_label, user_name_menu,
                  filter_value_label, filter_value_entry, part_number_label, part_number_entry]:
        widget.grid_remove()
    
    if filter_type == "Group Name":
        # Show group selection and part number filter
        group_name_label.grid(row=5, column=0, padx=15, pady=(0, 5), sticky='w')
        group_name_menu.grid(row=5, column=1, padx=15, pady=(0, 5), sticky='ew')
        part_number_label.grid(row=6, column=0, padx=15, pady=(0, 5), sticky='w')
        part_number_entry.grid(row=6, column=1, padx=15, pady=(0, 5), sticky='ew')
        radio_exclude.grid(row=7, column=0, padx=15, pady=(10, 15))
        radio_include.grid(row=7, column=1, padx=15, pady=(10, 15))
        run_button.grid(row=8, column=0, columnspan=2, pady=20)
    elif filter_type == "User Name":
        # Show group and user selection
        group_name_label.grid(row=5, column=0, padx=15, pady=(0, 5), sticky='w')
        group_name_menu.grid(row=5, column=1, padx=15, pady=(0, 5), sticky='ew')
        user_name_label.grid(row=6, column=0, padx=15, pady=(0, 5), sticky='w')
        user_name_menu.grid(row=6, column=1, padx=15, pady=(0, 5), sticky='ew')
        radio_exclude.grid(row=7, column=0, padx=15, pady=(10, 15))
        radio_include.grid(row=7, column=1, padx=15, pady=(10, 15))
        run_button.grid(row=8, column=0, columnspan=2, pady=20)
    else:
        # Show filter value entry
        filter_value_label.grid(row=5, column=0, padx=15, pady=(0, 5), sticky='w')
        filter_value_entry.grid(row=5, column=1, padx=15, pady=(0, 5), sticky='ew')
        radio_exclude.grid(row=6, column=0, padx=15, pady=(10, 15))
        radio_include.grid(row=6, column=1, padx=15, pady=(10, 15))
        run_button.grid(row=7, column=0, columnspan=2, pady=20)

def update_user_name_menu(*args):
    """Update the user name dropdown based on selected group"""
    selected_group = group_name_var.get()
    if selected_group in USER_GROUPS:
        user_names = USER_GROUPS[selected_group]
        menu = user_name_menu["menu"]
        menu.delete(0, "end")
        for name in user_names:
            menu.add_command(label=name, command=lambda value=name: user_name_var.set(value))
        if filter_type_var.get() == "User Name":
            user_name_menu.grid()  # Show the user name dropdown
            user_name_label.grid()
    else:
        user_name_menu.grid_remove()  # Hide the user name dropdown if no group is selected
        user_name_label.grid_remove()

def select_csv_file():
    """
    Open file dialog to select a CSV file and store the path
    """
    global selected_file_path
    file_path = filedialog.askopenfilename(
        title="Select a CSV file",
        filetypes=[("CSV files", "*.csv")]
    )
    if file_path:
        selected_file_path = file_path
        file_label.config(
            text=f"Selected file: {os.path.basename(file_path)}",
            style='File.TLabel',
            foreground=AEROTECH_BLUE
        )
        run_button.config(state='normal')  # Enable run button when file is selected
    else:
        file_label.config(
            text="No file selected",
            style='File.TLabel'
        )
        run_button.config(state='disabled')  # Disable run button if no file selected

# File Selection Button and Label
select_file_button = ttk.Button(main_frame, 
    text="Select CSV File",
    command=select_csv_file,
    style='FileSelect.TButton'
)
select_file_button.grid(row=2, column=0, columnspan=2, pady=(0, 15))

file_label = ttk.Label(main_frame,
    text="No file selected",
    style='File.TLabel'
)
file_label.grid(row=3, column=0, columnspan=2, pady=(0, 25))

# Filter Type Section
filter_type_label = ttk.Label(main_frame,
    text="Select Filter Type:",
    style='Filter.TLabel'
)
filter_type_label.grid(row=4, column=0, padx=15, pady=(0, 5), sticky='w')

filter_type_var = tk.StringVar(value="Part Number")
filter_type_menu = ttk.OptionMenu(main_frame,
    filter_type_var,
    "Part Number",
    "Part Number",
    "User Name",
    "Group Name"
)
# Configure the dropdown menu appearance
filter_type_menu["menu"].config(
    font=('Segoe UI', 10),
    background=LIGHT_SECONDARY,
    foreground=TEXT_COLOR,
    activebackground=LIGHT_ACCENT,
    activeforeground=AEROTECH_BLUE,
    borderwidth=0,
    relief='flat'
)
filter_type_menu.grid(row=4, column=1, padx=15, pady=(0, 5), sticky='ew')

# Group Name Dropdown
group_name_label = ttk.Label(main_frame,
    text="Select Group Name:",
    style='Filter.TLabel'
)
group_name_var = tk.StringVar(value="")
group_name_menu = ttk.OptionMenu(main_frame,
    group_name_var,
    "",
    *USER_GROUPS.keys()
)
# Configure the dropdown menu appearance
group_name_menu["menu"].config(
    font=('Segoe UI', 10),
    background=LIGHT_SECONDARY,
    foreground=TEXT_COLOR,
    activebackground=LIGHT_ACCENT,
    activeforeground=AEROTECH_BLUE,
    borderwidth=0,
    relief='flat'
)
group_name_menu.grid(row=5, column=1, padx=10, pady=10)
group_name_menu.grid_remove()

# User Name Dropdown
user_name_label = ttk.Label(main_frame,
    text="Select User Name:",
    style='Filter.TLabel'
)
user_name_var = tk.StringVar(value="")
user_name_menu = ttk.OptionMenu(main_frame,
    user_name_var,
    ""
)
# Configure the dropdown menu appearance
user_name_menu["menu"].config(
    font=('Segoe UI', 10),
    background=LIGHT_SECONDARY,
    foreground=TEXT_COLOR,
    activebackground=LIGHT_ACCENT,
    activeforeground=AEROTECH_BLUE,
    borderwidth=0,
    relief='flat'
)
user_name_menu.grid(row=6, column=1, padx=10, pady=10)
user_name_menu.grid_remove()

# Filter Value Entry
filter_value_label = ttk.Label(main_frame,
    text="Enter Filter Value:",
    style='Filter.TLabel'
)
filter_value_entry = ttk.Entry(main_frame, style='TEntry')
filter_value_entry.grid(row=7, column=1, padx=10, pady=10, sticky='ew')

# Part Number Entry
part_number_label = ttk.Label(main_frame,
    text="Filter By Part Number:",
    style='Filter.TLabel'
)
part_number_entry = ttk.Entry(main_frame, style='TEntry')
part_number_entry.grid(row=8, column=1, padx=10, pady=10)
part_number_entry.grid_remove()

# Radio buttons with enhanced styling
include_unknown = tk.StringVar(value="exclude")
radio_exclude = ttk.Radiobutton(main_frame,
    text="Exclude Unknown SN",
    variable=include_unknown,
    value="exclude",
    command=on_selection_change,
    style='Filter.TRadiobutton'
)
radio_exclude.grid(row=9, column=0, pady=10)

radio_include = ttk.Radiobutton(main_frame,
    text="Include Unknown SN",
    variable=include_unknown,
    value="include",
    command=on_selection_change,
    style='Filter.TRadiobutton'
)
radio_include.grid(row=9, column=1, pady=10)

# Run Button
run_button = ttk.Button(main_frame,
    text="Run Analysis",
    command=run_analysis,
    state='disabled',
    style='Run.TButton'
)
run_button.grid(row=10, column=0, columnspan=2, pady=20)

# Progress Bar and Label
progress_bar = ttk.Progressbar(main_frame,
    mode='determinate',
    length=300,
    style='Horizontal.TProgressbar'
)
progress_bar.grid(row=11, column=0, columnspan=2, padx=15, pady=(0, 5), sticky='ew')
progress_bar.grid_remove()  # Hide initially

progress_label = ttk.Label(main_frame,
    text="",
    style='TLabel'
)
progress_label.grid(row=12, column=0, columnspan=2, padx=15, pady=(0, 5))
progress_label.grid_remove()  # Hide initially

# Configure grid weights
root.grid_rowconfigure(0, weight=1)
root.grid_columnconfigure(0, weight=1)

for i in range(13):
    main_frame.grid_rowconfigure(i, weight=1)
main_frame.grid_columnconfigure(0, weight=1)
main_frame.grid_columnconfigure(1, weight=1)

# Set minimum window size
root.minsize(700, 750)  # Increased minimum height from 650 to 750

# Center window
root.update_idletasks()
center_window(root)

# Bind update functions
filter_type_var.trace_add("write", update_filter_ui)
group_name_var.trace_add("write", update_user_name_menu)

# Start the event loop
root.mainloop()