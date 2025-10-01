# GenerateMCD

A Python module for interacting with Aerotech Automation1 DLLs to generate Machine Controller Definition (MCD) files with calculated parameters.

## Overview

This project provides a robust class to interact with Aerotech Automation1 DLLs needed for executing Machine Setup calculations. The `AerotechController` class can generate new MCD files with calculated parameters based on either stage configuration options or existing MCD files. The resulting MCD will have parameters calculated as if it were processed through Machine Setup.

## Features

- **Multiple Workflows**: Support for 4 different workflows to handle various MCD generation scenarios
- **JSON ↔ MCD Conversion**: Convert between JSON configuration files and MCD objects
- **Parameter Calculation**: Calculate machine parameters using Aerotech's algorithms
- **XML Parameter Extraction**: Extract servo loop and feedforward parameters from MCD files
- **Comprehensive Testing**: Full unit test suite with mocking for external dependencies

## Requirements

- Aerotech Automation1 DLLs (for production use)
- pythonnet (for .NET interop)

## Installation

1. Clone or download this repository
2. Ensure you have the required Aerotech DLLs in the appropriate directories
3. Install pythonnet if not already installed:
   ```bash
   pip install pythonnet
   ```

## Project Structure

```
Generate MCD/
├── GenerateMCD.py          # Main module with AerotechController class
├── test_GenerateMCD.py     # Comprehensive unit test suite
├── run_tests.py           # Python test runner script
├── RunTests.bat           # Windows batch file for running tests
├── README.md              # This file
└── README_TESTS.md        # Detailed test documentation
```

## Usage

### Basic Usage

```python
from GenerateMCD import AerotechController

# Initialize the controller
controller = AerotechController(
    base_dir="path/to/your/directory",
    aerotech_dll_path="path/to/aerotech/dlls",
    config_manager_path="path/to/config/manager",
    mcd_name="output_mcd"
)

# Initialize the .NET assemblies
controller.initialize()

# Workflow 1: Create MCD from JSON specs
specs_dict = {
    'Direct Linear Feedback': 'SL',
    'Travel': '-100',
    'Tabletop': '-TT1'
}

calculated_mcd, warnings, output_path = controller.calculate_parameters(
    specs_dict=specs_dict,
    stage_type="PRO165",
    axis="X"
)
```

### Available Workflows

The module supports 4 different workflows:

#### Workflow 1 (wf1): JSON → Calculated MCD
- Takes JSON specifications and creates a calculated MCD object
- Generates parameters as if processed through Machine Setup

#### Workflow 2 (wf2): JSON → MCD Object
- Converts JSON specifications to an MCD object
- No parameter calculation performed

#### Workflow 3 (wf3): MCD File → JSON File
- Reads an existing MCD file and converts it to JSON format

#### Workflow 4 (wf4): MCD File → Calculated MCD
- Reads an existing MCD file and recalculates its parameters

### Running the Main Program

```python
# Set your workflow and parameters
workflow = 'wf1'
stage_type = 'PRO165 - ACS'
axis = 'X'

# Run the main function
main(workflow, stage_type, axis)
```

## Testing

### Running Tests

The project includes a comprehensive unit test suite that can be run in several ways:

#### Using the Windows Batch File (Recommended)
```batch
# Run all tests
RunTests.bat

# Run with verbose output
RunTests.bat -v

# Run with quiet output
RunTests.bat -q

# List all available tests
RunTests.bat -l

# Run a specific test
RunTests.bat TestAerotechController.test_init_with_valid_paths

# Show help
RunTests.bat -h
```

#### Using Python Directly
```bash
# Run all tests
python run_tests.py

# Run with different verbosity
python run_tests.py --verbosity 0  # Quiet
python run_tests.py --verbosity 2  # Verbose

# List all tests
python run_tests.py --list

# Run specific tests
python run_tests.py --test TestAerotechController
```

#### Using unittest directly
```bash
# Run all tests
python -m unittest test_GenerateMCD -v

# Run specific test class
python -m unittest test_GenerateMCD.TestAerotechController -v

# Run specific test method
python -m unittest test_GenerateMCD.TestAerotechController.test_init_with_valid_paths -v
```

### Test Coverage

The test suite covers:
- **AerotechController Class** (16 tests)
  - Initialization and validation
  - .NET assembly loading
  - JSON configuration updates
  - MCD ↔ JSON conversions
  - XML parameter extraction
  - File operations

- **Main Function** (7 tests)
  - All four workflow options
  - File selection functionality
  - Error handling

### Test Safety

- **No Side Effects**: Tests don't modify your original code or system files
- **Temporary Files**: All test files are created in temporary directories
- **Automatic Cleanup**: Temporary files are automatically deleted after each test
- **Mocked Dependencies**: External dependencies are mocked, so no real system calls are made

## Configuration

### Required Directories

The `AerotechController` expects the following directory structure (will change with 2.11 release):

```
your_project/
├── extern/
│   └── Automation1/           # Aerotech DLLs
├── System.Configuration.ConfigurationManager.8.0.0/
│   └── lib/
│       └── netstandard2.0/    # ConfigurationManager DLL
└── Template-iXC4e.json        # JSON template file
```

### JSON Template Format

The template JSON file should follow this structure:

```json
{
  "MechanicalProducts": [
    {
      "Name": "PRO165",
      "DisplayName": "PRO165 - ACS",
      "ConfiguredOptions": {}
    }
  ],
  "InterconnectedAxes": [
    {
      "Name": "X",
      "MechanicalAxis": {
        "DisplayName": "PRO165 - ACS"
      }
    }
  ]
}
```

## Error Handling

The module includes comprehensive error handling for:
- Missing DLL files
- Invalid file paths
- .NET assembly loading failures
- JSON parsing errors
- XML processing errors