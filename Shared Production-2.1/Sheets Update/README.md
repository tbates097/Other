# Sheets Update

A Python automation tool for creating and updating Google Sheets with test information, specifically designed for hexapod system testing and checkout procedures.

## Overview

This program provides a streamlined interface for:
- Creating Google Sheets from predefined templates
- Populating sheets with test data
- Managing sheet IDs for future operations
- Organizing files in specific directory structures

## Features

### Base Functionality (`Sheets` class)
- **Sheet Creation**: Duplicate Google Sheets from templates
- **Data Population**: Upload test data to specific cells
- **KP Data Handling**: Specialized data formatting for key performance metrics
- **File Management**: Automatic saving/loading of sheet IDs

### Hexapod Checkout (`Checkout_Sheet` class)
- **Specialized Templates**: Uses hexapod-specific sheet templates
- **Checkout Data**: Handles flat dictionary data structures for checkout procedures
- **Inheritance**: Extends base `Sheets` functionality with checkout-specific features

## Usage

### Hexapod Checkout Operations

```python
from sheets_update import Sheets

sheet = Sheets(job_number="542837", stage_type="HEX150-125HL", kp_data=kp_data)
sheet.kp_sheet()
```

### Basic Sheet Operations

```python
from sheets_update import Checkout_Sheet

checkout = Checkout_Sheet(job_number="SO12345", data=checkout_data)
checkout.populate_sheet()
```

### File Management

The program automatically:
- Saves sheet IDs to JSON files for future reference
- Searches for project folders based on job numbers

## Unit Tests

Unit tests are included in `test_sheets_update.py` and use mocks to avoid real file creation in Google Drive.

### Run tests (Windows)
- Double-click `run_tests.bat`, or run from a terminal in this folder:

```bat
run_tests.bat
```

### Run tests (any OS)
```bash
python -m unittest discover -s . -p "test_*.py"
```

### What is covered
- Sheet creation saves `sheet_id`
- Populate payload includes/excludes `stageType`
- KP data is flattened to a single-row payload
- Checkout sheet uses its endpoint and payload format

## File Structure

```
project_folder/
│
├── sheets_update.py          # Main program file
├── {job_number}_sheet_id.json # Auto-generated sheet ID storage
└── README.md                 # This file
```

## Error Handling

The program includes error handling for:
- File permission errors (when scanning directories)
- Missing directories (while traversing paths)
- HTTP response errors (non-OK responses are logged with status/text)
- Generic exceptions during sheet ID load are caught and logged

## API Integration

This tool communicates with Google Apps Script endpoints that handle:
- Sheet creation from templates
- Data population
- Authentication verification

Ensure your Google Apps Script is properly configured and accessible.

## Author

Created by TBates on Thu Nov 14 15:26:34 2024