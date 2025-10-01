import zipfile
import os
import xml.etree.ElementTree as ET
import json
import shutil
import tkinter as tk
from tkinter import filedialog

def extract_mcd(mcd_path, extract_path):
    """Extracts the contents of an .MCD file to a specified directory."""
    os.makedirs(extract_path, exist_ok=True)
    with zipfile.ZipFile(mcd_path, 'r') as zip_ref:
        zip_ref.extractall(extract_path)

def parse_parameters(xml_path):
    """Parses the XML parameters file and groups parameters by axis."""
    tree = ET.parse(xml_path)
    root = tree.getroot()
    axes_dict = {}

    print(f"\nParsing file: {xml_path}")
    
    # First, let's look for ANY motor-related parameters in the entire file
    print("\nSearching entire file for motor-related parameters:")
    for elem in root.findall(".//*"):
        if 'motor' in str(elem.attrib).lower() or 'motor' in str(elem.text).lower():
            print(f"Found motor-related element: {elem.tag}")
            print(f"Attributes: {elem.attrib}")
            print(f"Text: {elem.text}")
            print(f"Parent: {elem.getparent().tag if hasattr(elem, 'getparent') else 'unknown'}\n")
    
    # Only find Axis with Index="0"
    for axis in root.findall(".//Axes/Axis[@Index='0']"):
        axis_index = axis.get("Index", "Unknown")  # Get axis index
        print(f"\nProcessing Axis {axis_index}")
        
        # Print raw XML for debugging
        print("\nRaw XML content for Axis 0:")
        print(ET.tostring(axis, encoding='unicode', method='xml'))
        
        axes_dict[axis_index] = {}  # Create a dictionary for axis 0
        
        # Search for ALL P elements under this axis, regardless of nesting
        params = axis.findall(".//P")
        print(f"\nFound {len(params)} parameters")
        print("\nAll P elements found:")
        for p in params:
            print(f"Tag: {p.tag}, Attributes: {p.attrib}, Text: {p.text}")
            if 'motor' in str(p.attrib).lower() or 'motor' in str(p.text).lower():
                print("^^^ MOTOR-RELATED PARAMETER ^^^")
            
        # Now process them
        for param in params:
            name = param.get("n")  # Parameter name
            value = param.text  # Parameter value
            if name and value is not None:
                axes_dict[axis_index][name] = value  # Store parameters by axis
                if 'motor' in str(name).lower():
                    print(f"  Motor Parameter: {name} = {value}")
                else:
                    print(f"  Parameter: {name} = {value}")
            else:
                print(f"  Skipped parameter: name={name}, value={value}")

        # Look for motor-related parameters outside the axis node
        motor_params = root.findall(".//P[@n='MotorType']")
        for param in motor_params:
            if param not in axis.findall(".//P[@n='MotorType']"):  # Only if not already in axis
                name = param.get("n")
                value = param.text
                if name and value is not None and name not in axes_dict[axis_index]:
                    axes_dict[axis_index][name] = value
                    print(f"  Added global Motor Parameter: {name} = {value}")

    # Print summary of parameters found for axis 0
    if "0" in axes_dict:
        print(f"\nAxis 0 has {len(axes_dict['0'])} parameters")
        print("\nAll parameter names found:", sorted(axes_dict["0"].keys()))
        print("\nMotor-related parameters found:", 
              [p for p in axes_dict["0"].keys() if 'motor' in p.lower()])
    else:
        print("\nWarning: Axis 0 not found in file")

    return axes_dict

def select_files():
    """Opens a file dialog to select two .MCD files."""
    root = tk.Tk()
    root.withdraw()  # Hide the root window
    root.attributes('-topmost', True)  # Make sure dialog appears on top
    
    print("Please select first MCD file from Old MCD folder...")
    file1 = filedialog.askopenfilename(
        title="Select First .MCD File from Old MCD folder",
        filetypes=[("MCD Files", "*.mcd")],
        initialdir="Old MCD"  # Start in Old MCD folder
    )
    
    if not file1:  # If user cancels first selection
        root.destroy()
        return None, None
        
    print("Please select second MCD file from New MCD folder...")
    file2 = filedialog.askopenfilename(
        title="Select Second .MCD File from New MCD folder",
        filetypes=[("MCD Files", "*.mcd")],
        initialdir="New MCD"  # Start in New MCD folder
    )
    
    root.destroy()
    
    if not file2:  # If user cancels second selection
        return None, None
    
    return file1, file2

def xml_to_dict(element):
    """Convert XML to dictionary, preserving attributes and text."""
    result = {}
    
    # Add attributes if present
    if element.attrib:
        result['@attributes'] = dict(element.attrib)
    
    # Add text content if present and not just whitespace
    if element.text and element.text.strip():
        result['@text'] = element.text.strip()
    
    # Process child elements
    child_elements = list(element)
    if child_elements:
        child_dict = {}
        for child in child_elements:
            tag = child.tag
            child_content = xml_to_dict(child)
            
            # Handle multiple children with same tag
            if tag in child_dict:
                if isinstance(child_dict[tag], list):
                    child_dict[tag].append(child_content)
                else:
                    child_dict[tag] = [child_dict[tag], child_content]
            else:
                child_dict[tag] = child_content
                
        result.update(child_dict)
    
    return result

def compare_mcd_files():
    """Compares two .MCD files' parameters for axis 0 only, showing differences."""
    # Open file explorer to select two files
    mcd_file1, mcd_file2 = select_files()
    if not mcd_file1 or not mcd_file2:
        return
    
    extract_path1 = "extracted_mcd1"
    extract_path2 = "extracted_mcd2"
    output_json = "parameters_comparison.json"
    full_xml_json = "full_xml_content.json"

    # Step 1: Extract both .MCD files
    extract_mcd(mcd_file1, extract_path1)
    extract_mcd(mcd_file2, extract_path2)

    # Step 2: Locate and parse the Parameters files
    parameters_file1 = os.path.join(extract_path1, "config", "Parameters")
    parameters_file2 = os.path.join(extract_path2, "config", "Parameters")

    # Parse both XML files into dictionaries
    tree1 = ET.parse(parameters_file1)
    tree2 = ET.parse(parameters_file2)
    
    # Convert both XML trees to dictionaries
    xml_dict1 = xml_to_dict(tree1.getroot())
    xml_dict2 = xml_to_dict(tree2.getroot())
    
    # Save full XML content to JSON
    full_content = {
        "file1": {
            "path": mcd_file1,
            "content": xml_dict1
        },
        "file2": {
            "path": mcd_file2,
            "content": xml_dict2
        }
    }
    
    with open(full_xml_json, "w", encoding="utf-8") as f:
        json.dump(full_content, f, indent=2)
    
    print(f"\nFull XML content saved to: {full_xml_json}")

    # Continue with regular parameter comparison
    params1 = parse_parameters(parameters_file1)
    params2 = parse_parameters(parameters_file2)

    # Step 3: Compare axis 0 parameters and save only differences
    comparison_results = {}
    
    # Only look at axis "0" and only include different parameters
    if "0" in params1 and "0" in params2:
        different_params = {}
        
        # Print all parameters from both files
        print("\nParameters in file 1:", sorted(params1["0"].keys()))
        print("\nParameters in file 2:", sorted(params2["0"].keys()))
        
        # Find parameters that are in file2 but not in file1
        missing_in_file1 = set(params2["0"].keys()) - set(params1["0"].keys())
        if missing_in_file1:
            print("\nParameters in file 2 but not in file 1:", sorted(missing_in_file1))
        
        # Find parameters that are in file1 but not in file2
        missing_in_file2 = set(params1["0"].keys()) - set(params2["0"].keys())
        if missing_in_file2:
            print("\nParameters in file 1 but not in file 2:", sorted(missing_in_file2))
        
        for param, value2 in params2["0"].items():
            # Skip AxisName parameter
            if param == "AxisName":
                continue
            
            if param in params1["0"]:
                value1 = params1["0"][param]
                if value1 != value2:  # Only include if values are different
                    different_params[param] = value2
                    print(f"\nParameter {param} differs: {value1} -> {value2}")
        
        if different_params:  # Only create axis "0" entry if there are differences
            comparison_results["0"] = different_params

    with open(output_json, "w", encoding="utf-8") as json_file:
        json.dump(comparison_results, json_file, indent=4)

    print(f"Comparison complete! JSON saved to: {output_json}")

    # Clean up Old MCD directory
    old_mcd_dir = 'Old MCD'
    try:
        for file in os.listdir(old_mcd_dir):
            file_path = os.path.join(old_mcd_dir, file)
            try:
                if os.path.isfile(file_path):
                    os.unlink(file_path)
                elif os.path.isdir(file_path):
                    shutil.rmtree(file_path)
            except Exception as e:
                print(f'Error deleting {file_path}: {e}')
        print(f"Cleaned up {old_mcd_dir} directory")
    except Exception as e:
        print(f"Error accessing {old_mcd_dir}: {e}")

# Run the program
if __name__ == "__main__":
    compare_mcd_files()
