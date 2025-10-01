# Aerotech MCD Generation Utility
This Python-based utility provides a reusable class (AerotechController) to programmatically interact with Aerotech's Machine Setup engine. It allows users to generate new, calculated Machine Controller Definition (MCD) files from stage specifications or recalculate parameters for existing MCD files by leveraging Aerotech's core .dll libraries.

## Features
-- Generate Calculated MCDs: Create new .mcd files from a dictionary of stage specifications (using a JSON template), as if they were processed through the official Machine Setup software.

-- Recalculate Existing MCDs: Update the parameters of an existing .mcd file using the calculation engine.

-- MCD to JSON Conversion: Convert a .mcd file into a readable .json file.

-- JSON to MCD Conversion: Create a .mcd file directly from a .json configuration.

-- Safe Initialization: Uses an explicit initialize() method to safely load required .NET assemblies, preventing common runtime errors.

## Prerequisites
Before you begin, ensure you have the following:

-- Python 3.x

-- pythonnet Library:

	pip install pythonnet

-- Aerotech Automation1 Software: You must have a local installation of Aerotech's Automation1 software. The script is configured to find the necessary .dll files in the default installation path.

-- .NET Framework: The underlying libraries require the .NET runtime.

## Setup & Installation
This utility is designed to be used as an imported library in your own Python projects. The GenerateMCD.py script and its dependencies are stored in K: 10. Released Software\Shared Python Programs\production-2.1

Add to Python Path: In your own script, you must add the path to this central location to sys.path before you can import the AerotechController class.

The script will automatically locate the core Aerotech DLLs from the default software installation directory.

## How it Works: 

### The JSON Template
The Template-iXC4e.json file is the blueprint for creating a new stage configuration. The AerotechController class reads this template and dynamically inserts your specific stage options into it.

The most important section is MechanicalProducts -> ConfiguredOptions. This is where the script injects the key-value pairs from your Python dictionary.

Example Template-iXC4e.json (Simplified):

{
  "SchemaVersion": "3.0.0.0",
  "MechanicalProducts": [
    {
      "Name": "PRO165LM",
      "DisplayName": "PRO165LM",
      "ConfiguredOptions": {
        // The script will insert your specs here!
        // "Travel": "-0100",
        // "Feedback": "-E1"
      }
    }
  ],
  "InterconnectedAxes": [
    {
      "Name": "X"
      // ...
    }
  ]
}

When you provide a specs_dict in your Python code, the script updates this ConfiguredOptions object before passing the entire JSON structure to the Aerotech conversion engine.

Future implementations include updating the Electrical Products section. For now, you will have to update this template for a specific drive.

### Usage & Code Examples
You can import and use the AerotechController class directly in your own applications after setting up the path.

1. Initialization
The class constructor requires the path to the shared directory where its dependencies are located.
```python
import os
import sys

# 1. Add the path to the GenerateMCD library
sys.path.append(r"K:\10. Released Software\Shared Python Programs\production-2.1")

# 2. Now you can import the class
from GenerateMCD import AerotechController

# Define the standard path to the Automation1 DLLs
AEROTECH_DLL_PATH = r"C:\Program Files (x86)\Aerotech\Controller Version Selector\Bin\Automation1\2.10.2\release\Bin"

try:
    # Create an instance of the controller
    controller = AerotechController(
        base_dir=lib_path, # The base directory is the library path
        aerotech_dll_path=AEROTECH_DLL_PATH
    )

    # Load all .NET assemblies
    controller.initialize()
    print("Controller initialized successfully!")

except Exception as e:
    print(f"An error occurred during initialization: {e}")
```

2. Example: Create a Calculated MCD from Specs
This workflow generates a new, calculated .mcd file from a dictionary of stage options. The output file will be saved in the base_dir specified during initialization.
```python
# (Assumes controller is initialized)

stage_type = 'PRO165LM'
axis = 'Z'
specs = {
    'Travel': '-0100',
    'Feedback': '-E1',
    'Cable Management': '-CMS2'
}

# Set the desired output name for the MCD file
controller.mcd_name = f"{stage_type}_{axis}_Calculated" 

# This single method handles the entire process
_, _, output_path = controller.calculate_parameters(
    specs_dict=specs, 
    stage_type=stage_type, 
    axis=axis
)
    
print(f"✅ Success! Calculated MCD saved to: {output_path}")
```

3. Example: Recalculate an Existing MCD File
This workflow updates an existing .mcd file with newly calculated parameters.
```python
# (Assumes controller is initialized)

# Note: The input MCD can be from any location
input_mcd = r"C:\path\to\your\files\My_Existing_Stage.mcd"

if os.path.exists(input_mcd):
    # Define the output file name
    controller.mcd_name = "My_Existing_Stage_recalculated"

    # 1. Read the MCD file into a .NET object
    read_method = controller.MachineControllerDefinition.GetMethod("ReadFromFile")
    mcd_obj = read_method.Invoke(None, [input_mcd])

    # 2. Run the calculation on the object
    _, warnings = controller.calculate_from_current_mcd(mcd_obj)

    print(f"✅ Success! Recalculated MCD saved to: {controller.example_mcd_path}")
```

## Author
Todd Bates