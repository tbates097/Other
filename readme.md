#Metrology Database Tool
*Issues, concerns, or suggestions should be submitted as a comment on PSP-42 in Jira


##V1.0.0
*Major Update: Initial Build
##V1.1.0
*Minor Update: Added moving average line and removed line graph to avoid clutter
##V1.2.0
*Minor Update: Added option to further filter the "Group Name" field by "Part Number"
##v1.3.0
*Minor Update: Added average lines for daily total number of tests and tests per stage serial number
##v2.0.0
*Major Update: Added plotting for total time spent in testing. 
*Fix: Reformatted the plotting when sorted by User Name and Part Number.
##v2.1.0
*Minor Update: Plots will now be saved in the working directory in a "Plots" folder. 
*Minor Update: Added a button to exclude Stage Serial Numbers entries that are "Unknown"
##v3.0.0
*Major Update: Restyled the UI to fit the Automation1 styling. Added a progress bar for large .csv files. Restructured the program to allow the user to select a .csv and store it for subsequent analyses.

## About The Utility

This tool is intended to easily parse a .csv file generated from the Metrology Database Portal and present an analysis based on the parameters you give it.

## Getting Started

In order to use this tool, you will need to export a .csv file for the tool to parse from the Metrology Database Portal:
https://aeroapps.aerotech.com/MetrologyDataPortal

The goal here will be to input two filters which will create a date range.

If you would like to look at FY 2023, you would establish a filter for Test Date >= 07/1/2023, then click "Add Filter". Then, establish a filter for Test Date <= 06/31/2024, then click "And".

After the two filters have been added, click "Search"

The results from you search parameters will be displayed. At this time, you can click "Export" and the .csv file will be downloaded.

It will be helpful to name the .csv in such a way that it indicates the search parameters. For example: "FY 2023.csv"

## Running The Program

The program is deployed to K:\10. Released Software per the Python Deployment Best Practices. If you do not have Python installed on your PC, or don't have the Python Standard Production Environment,
it is recommended that you submit an IT issue to have the Production Standard Environment installed on your PC. 

### Shortcut

The utility shortcut is part of the Deployed Programs Installer found here: 
O:\Deployed Program Installer\CreateShortcutInstaller.exe
After running the installer, multiple shortcuts will be placed on your desktop, including the Metrology Database Tool icon.
  
## Usage

1. Click on the Metrology Database Tool icon on your desktop.

2. A GUI window will open.

3. Select the .csv file you'd like to analyze.

4. Select the filter type from the dropdown list.

5. Enter the filter parameter in the entry field.

6. Click "Run Analysis"

7. A html window will pop up with an interactive Plotly plot. Files will be saved in the folder or location where the .exe was run from.
