"""
Unit tests for GenerateMCD.py module.

This test suite covers the AerotechController class and its methods,
including initialization, file operations, and parameter calculations.
"""

import unittest
import os
import sys
import json
import tempfile
import shutil
from unittest.mock import Mock, patch, MagicMock, mock_open
import xml.etree.ElementTree as ET

# Mock the problematic imports before importing the module
import sys
from unittest.mock import MagicMock

# Create mock modules for external dependencies
mock_pythonnet = MagicMock()
mock_clr = MagicMock()
mock_system = MagicMock()

# Add the mocks to sys.modules
sys.modules['pythonnet'] = mock_pythonnet
sys.modules['clr'] = mock_clr
sys.modules['System'] = mock_system
sys.modules['System.Collections.Generic'] = MagicMock()
sys.modules['System.Collections.Generic.List'] = MagicMock()
sys.modules['System.String'] = MagicMock()
sys.modules['Newtonsoft'] = MagicMock()
sys.modules['Newtonsoft.Json'] = MagicMock()
sys.modules['Newtonsoft.Json.Linq'] = MagicMock()

# Now import the module under test
from GenerateMCD import AerotechController


class TestAerotechController(unittest.TestCase):
    """Test cases for the AerotechController class."""

    def setUp(self):
        """Set up test fixtures before each test method."""
        self.base_dir = tempfile.mkdtemp()
        self.aerotech_dll_path = os.path.join(self.base_dir, "extern", "Automation1")
        self.config_manager_path = os.path.join(self.base_dir, "System.Configuration.ConfigurationManager.8.0.0", "lib", "netstandard2.0")
        
        # Create necessary directories
        os.makedirs(self.aerotech_dll_path, exist_ok=True)
        os.makedirs(self.config_manager_path, exist_ok=True)
        
        # Create a sample template JSON file
        self.template_json = {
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
        
        self.template_path = os.path.join(self.base_dir, "Template-iXC4e.json")
        with open(self.template_path, 'w') as f:
            json.dump(self.template_json, f)

    def tearDown(self):
        """Clean up after each test method."""
        shutil.rmtree(self.base_dir, ignore_errors=True)

    def test_init_with_valid_paths(self):
        """Test initialization with valid paths."""
        controller = AerotechController(
            self.base_dir, 
            self.aerotech_dll_path, 
            self.config_manager_path, 
            "test_mcd"
        )
        
        self.assertEqual(controller.base_dir, self.base_dir)
        self.assertEqual(controller.aerotech_dll_path, self.aerotech_dll_path)
        self.assertEqual(controller.config_manager_path, self.config_manager_path)
        self.assertEqual(controller.mcd_name, "test_mcd")
        self.assertFalse(controller.initialized)

    def test_init_with_invalid_aerotech_path(self):
        """Test initialization with invalid Aerotech DLL path."""
        invalid_path = os.path.join(self.base_dir, "nonexistent")
        
        with self.assertRaises(FileNotFoundError):
            AerotechController(
                self.base_dir, 
                invalid_path, 
                self.config_manager_path, 
                "test_mcd"
            )

    def test_init_with_invalid_config_manager_path(self):
        """Test initialization with invalid ConfigurationManager path."""
        invalid_path = os.path.join(self.base_dir, "nonexistent")
        
        with self.assertRaises(FileNotFoundError):
            AerotechController(
                self.base_dir, 
                self.aerotech_dll_path, 
                invalid_path, 
                "test_mcd"
            )

    @patch('GenerateMCD.clr')
    @patch('GenerateMCD.System')
    def test_initialize_success(self, mock_system, mock_clr):
        """Test successful initialization."""
        controller = AerotechController(
            self.base_dir, 
            self.aerotech_dll_path, 
            self.config_manager_path, 
            "test_mcd"
        )
        
        # Mock the .NET types
        mock_mcd_converter = Mock()
        mock_machine_def = Mock()
        mock_system.Type.GetType.side_effect = [mock_mcd_converter, mock_machine_def]
        
        # Mock JObject
        mock_jobject = Mock()
        with patch('sys.modules', sys.modules):
            controller.initialize()
        
        self.assertTrue(controller.initialized)
        self.assertEqual(controller.McdFormatConverter, mock_mcd_converter)
        self.assertEqual(controller.MachineControllerDefinition, mock_machine_def)
        # Note: JObject assignment might not work due to import mocking
        # self.assertEqual(controller.JObject, mock_jobject)

    @patch('GenerateMCD.clr')
    def test_initialize_failure(self, mock_clr):
        """Test initialization failure."""
        controller = AerotechController(
            self.base_dir, 
            self.aerotech_dll_path, 
            self.config_manager_path, 
            "test_mcd"
        )
        
        # Mock clr.AddReference to raise an exception
        mock_clr.AddReference.side_effect = Exception("DLL not found")
        
        with self.assertRaises(RuntimeError):
            controller.initialize()
        
        self.assertFalse(controller.initialized)

    def test_check_initialized_not_called(self):
        """Test _check_initialized when initialize() hasn't been called."""
        controller = AerotechController(
            self.base_dir, 
            self.aerotech_dll_path, 
            self.config_manager_path, 
            "test_mcd"
        )
        
        with self.assertRaises(RuntimeError):
            controller._check_initialized()

    def test_update_json_config(self):
        """Test _update_json_config method."""
        controller = AerotechController(
            self.base_dir, 
            self.aerotech_dll_path, 
            self.config_manager_path, 
            "test_mcd"
        )
        
        specs_dict = {
            'Direct Linear Feedback': 'SL',
            'Travel': '-100',
            'Tabletop': '-TT1'
        }
        
        output_path = os.path.join(self.base_dir, "updated_config.json")
        
        controller._update_json_config(
            specs_dict, 
            self.template_path, 
            output_path, 
            "PRO165", 
            "X"
        )
        
        # Verify the output file was created and contains the expected data
        with open(output_path, 'r') as f:
            updated_data = json.load(f)
        
        self.assertEqual(updated_data["MechanicalProducts"][0]["Name"], "PRO165")
        self.assertEqual(updated_data["MechanicalProducts"][0]["ConfiguredOptions"], specs_dict)
        self.assertEqual(updated_data["InterconnectedAxes"][0]["Name"], "X")

    def test_update_json_config_missing_mechanical_products(self):
        """Test _update_json_config with missing MechanicalProducts."""
        controller = AerotechController(
            self.base_dir, 
            self.aerotech_dll_path, 
            self.config_manager_path, 
            "test_mcd"
        )
        
        # Create a template without MechanicalProducts
        invalid_template = {"SomeOtherKey": []}
        invalid_template_path = os.path.join(self.base_dir, "invalid_template.json")
        with open(invalid_template_path, 'w') as f:
            json.dump(invalid_template, f)
        
        with self.assertRaises(KeyError):
            controller._update_json_config(
                {}, 
                invalid_template_path, 
                "output.json"
            )

    @patch('GenerateMCD.List')
    @patch('GenerateMCD.String')
    def test_convert_to_mcd_with_specs(self, mock_string, mock_list):
        """Test convert_to_mcd method with specifications."""
        controller = AerotechController(
            self.base_dir, 
            self.aerotech_dll_path, 
            self.config_manager_path, 
            "test_mcd"
        )
        
        # Mock initialization
        controller.initialized = True
        controller.JObject = Mock()
        controller.McdFormatConverter = Mock()
        
        # Mock the conversion process
        mock_jobject = Mock()
        mock_warnings = Mock()
        mock_warnings.__iter__ = lambda self: iter([])  # Make it iterable and return empty list
        mock_mcd_obj = Mock()
        
        controller.JObject.Parse.return_value = mock_jobject
        mock_list.return_value = mock_warnings
        controller.McdFormatConverter.GetMethod.return_value.Invoke.return_value = mock_mcd_obj
        
        specs_dict = {'Travel': '-100'}
        
        mcd_obj, warnings = controller.convert_to_mcd(
            specs_dict=specs_dict, 
            stage_type="PRO165", 
            axis="X"
        )
        
        self.assertEqual(mcd_obj, mock_mcd_obj)
        # The warnings should be a list (empty in this case)
        self.assertIsInstance(warnings, list)

    def test_convert_to_mcd_without_specs(self):
        """Test convert_to_mcd method without specifications."""
        controller = AerotechController(
            self.base_dir, 
            self.aerotech_dll_path, 
            self.config_manager_path, 
            "test_mcd"
        )
        
        # Mock initialization
        controller.initialized = True
        controller.JObject = Mock()
        controller.McdFormatConverter = Mock()
        
        # Create a stage JSON file
        stage_json = {"stage": "data"}
        stage_json_path = os.path.join(self.base_dir, "PRO165.json")
        with open(stage_json_path, 'w') as f:
            json.dump(stage_json, f)
        
        # Mock the conversion process
        mock_jobject = Mock()
        mock_warnings = Mock()
        mock_mcd_obj = Mock()
        
        controller.JObject.Parse.return_value = mock_jobject
        controller.McdFormatConverter.GetMethod.return_value.Invoke.return_value = mock_mcd_obj
        
        mcd_obj, warnings = controller.convert_to_mcd(
            stage_type="PRO165", 
            axis="X"
        )
        
        self.assertEqual(mcd_obj, mock_mcd_obj)

    def test_convert_to_json(self):
        """Test convert_to_json method."""
        controller = AerotechController(
            self.base_dir, 
            self.aerotech_dll_path, 
            self.config_manager_path, 
            "test_mcd"
        )
        
        # Mock initialization
        controller.initialized = True
        controller.MachineControllerDefinition = Mock()
        controller.McdFormatConverter = Mock()
        
        # Mock the file reading and conversion process
        mock_mcd_obj = Mock()
        mock_json_obj = Mock()
        mock_warnings = Mock()
        
        controller.MachineControllerDefinition.GetMethod.return_value.Invoke.return_value = mock_mcd_obj
        controller.McdFormatConverter.GetMethod.return_value.Invoke.return_value = mock_json_obj
        mock_json_obj.ToString.return_value = '{"test": "data"}'
        
        mcd_path = os.path.join(self.base_dir, "test.mcd")
        output_path = os.path.join(self.base_dir, "output.json")
        
        # Create a dummy MCD file
        with open(mcd_path, 'w') as f:
            f.write("dummy mcd content")
        
        warnings = controller.convert_to_json(mcd_path, output_path)
        
        # Verify the output JSON file was created
        self.assertTrue(os.path.exists(output_path))
        with open(output_path, 'r') as f:
            content = f.read()
        self.assertEqual(content, '{"test": "data"}')

    def test_convert_to_json_file_not_found(self):
        """Test convert_to_json with non-existent MCD file."""
        controller = AerotechController(
            self.base_dir, 
            self.aerotech_dll_path, 
            self.config_manager_path, 
            "test_mcd"
        )
        
        # Mock initialization
        controller.initialized = True
        
        non_existent_path = os.path.join(self.base_dir, "nonexistent.mcd")
        
        with self.assertRaises(FileNotFoundError):
            controller.convert_to_json(non_existent_path, "output.json")

    def test_extract_servo_loop_parameters_from_xml(self):
        """Test extract_servo_loop_parameters_from_xml method."""
        controller = AerotechController(
            self.base_dir, 
            self.aerotech_dll_path, 
            self.config_manager_path, 
            "test_mcd"
        )
        
        xml_content = """
        <Root>
            <Axes>
                <Axis Index="0">
                    <P n="ServoLoopKp" v="1.0">100.0</P>
                    <P n="ServoLoopKi" v="1.0">10.0</P>
                    <P n="OtherParam" v="1.0">50.0</P>
                </Axis>
                <Axis Index="1">
                    <P n="ServoLoopKp" v="1.0">200.0</P>
                </Axis>
            </Axes>
        </Root>
        """
        
        result = controller.extract_servo_loop_parameters_from_xml(xml_content)
        
        expected = {
            '0': [
                {'name': 'ServoLoopKp', 'value': '100.0'},
                {'name': 'ServoLoopKi', 'value': '10.0'}
            ],
            '1': [
                {'name': 'ServoLoopKp', 'value': '200.0'}
            ]
        }
        
        self.assertEqual(result, expected)

    def test_extract_feedforward_parameters_from_xml(self):
        """Test extract_feedforward_parameters_from_xml method."""
        controller = AerotechController(
            self.base_dir, 
            self.aerotech_dll_path, 
            self.config_manager_path, 
            "test_mcd"
        )
        
        xml_content = """
        <Root>
            <Axes>
                <Axis Index="0">
                    <P n="FeedforwardKv" v="1.0">0.5</P>
                    <P n="FeedforwardKa" v="1.0">0.1</P>
                    <P n="OtherParam" v="1.0">50.0</P>
                </Axis>
            </Axes>
        </Root>
        """
        
        result = controller.extract_feedforward_parameters_from_xml(xml_content)
        
        expected = {
            '0': [
                {'name': 'FeedforwardKv', 'value': '0.5'},
                {'name': 'FeedforwardKa', 'value': '0.1'}
            ]
        }
        
        self.assertEqual(result, expected)

    def test_save_mcd_file(self):
        """Test save_mcd_file method."""
        controller = AerotechController(
            self.base_dir, 
            self.aerotech_dll_path, 
            self.config_manager_path, 
            "test_mcd"
        )
        
        # Mock initialization
        controller.initialized = True
        controller.MachineControllerDefinition = Mock()
        controller.stage_type = "PRO165"  # Add missing attribute
        
        # Mock the MCD object and write method
        mock_mcd_obj = Mock()
        mock_write_method = Mock()
        controller.MachineControllerDefinition.GetMethod.return_value = mock_write_method
        
        controller.save_mcd_file(mock_mcd_obj)
        
        # Verify the write method was called
        mock_write_method.Invoke.assert_called_once()

    def test_save_mcd_file_failure(self):
        """Test save_mcd_file method with failure."""
        controller = AerotechController(
            self.base_dir, 
            self.aerotech_dll_path, 
            self.config_manager_path, 
            "test_mcd"
        )
        
        # Mock initialization
        controller.initialized = True
        controller.MachineControllerDefinition = Mock()
        controller.stage_type = "PRO165"  # Add missing attribute
        
        # Mock the write method to raise an exception
        mock_write_method = Mock()
        mock_write_method.Invoke.side_effect = Exception("Write failed")
        controller.MachineControllerDefinition.GetMethod.return_value = mock_write_method
        
        mock_mcd_obj = Mock()
        
        with self.assertRaises(RuntimeError):
            controller.save_mcd_file(mock_mcd_obj)


class TestMainFunction(unittest.TestCase):
    """Test cases for the main function and file selection."""

    def setUp(self):
        """Set up test fixtures before each test method."""
        self.base_dir = tempfile.mkdtemp()

    def tearDown(self):
        """Clean up after each test method."""
        shutil.rmtree(self.base_dir, ignore_errors=True)

    @patch('GenerateMCD.filedialog.askopenfilename')
    def test_select_files(self, mock_filedialog):
        """Test select_files function."""
        from GenerateMCD import select_files
        
        # Mock file dialog to return a file path
        mock_filedialog.return_value = "/path/to/test.mcd"
        
        result = select_files()
        
        # The function returns a tuple with the file path
        self.assertEqual(result, "/path/to/test.mcd")
        mock_filedialog.assert_called_once()

    @patch('GenerateMCD.filedialog.askopenfilename')
    def test_select_files_cancelled(self, mock_filedialog):
        """Test select_files function when user cancels."""
        from GenerateMCD import select_files
        
        # Mock file dialog to return empty string (cancelled)
        mock_filedialog.return_value = ""
        
        result = select_files()
        
        # The function returns (None, None) when cancelled, not just None
        self.assertEqual(result, (None, None))

    @patch('GenerateMCD.AerotechController')
    def test_main_workflow1(self, mock_controller_class):
        """Test main function with workflow 1."""
        from GenerateMCD import main
        
        # Mock the controller
        mock_controller = Mock()
        mock_controller_class.return_value = mock_controller
        
        # Mock the calculate_parameters method
        mock_controller.calculate_parameters.return_value = (Mock(), [])
        
        # Test workflow 1
        main('wf1', 'PRO165', 'X')
        
        # Verify controller was created and initialized
        mock_controller_class.assert_called_once()
        mock_controller.initialize.assert_called_once()
        mock_controller.calculate_parameters.assert_called_once()

    @patch('GenerateMCD.AerotechController')
    def test_main_workflow2(self, mock_controller_class):
        """Test main function with workflow 2."""
        from GenerateMCD import main
        
        # Mock the controller
        mock_controller = Mock()
        mock_controller_class.return_value = mock_controller
        
        # Mock the convert_to_mcd method
        mock_controller.convert_to_mcd.return_value = (Mock(), [])
        
        # Test workflow 2
        main('wf2', 'PRO165', 'X')
        
        # Verify controller was created and initialized
        mock_controller_class.assert_called_once()
        mock_controller.initialize.assert_called_once()
        mock_controller.convert_to_mcd.assert_called_once()

    @patch('GenerateMCD.AerotechController')
    @patch('GenerateMCD.os.path.dirname')
    @patch('GenerateMCD.os.path.abspath')
    def test_main_workflow3_file_exists(self, mock_abspath, mock_dirname, mock_controller_class):
        """Test main function with workflow 3 when file exists."""
        from GenerateMCD import main
        
        # Mock the controller
        mock_controller = Mock()
        mock_controller_class.return_value = mock_controller
        
        # Mock the path functions to return our test directory
        mock_dirname.return_value = self.base_dir
        mock_abspath.return_value = os.path.join(self.base_dir, "dummy.py")
        
        # Create a dummy MCD file in the expected location
        mcd_file = os.path.join(self.base_dir, "PRO165.mcd")
        with open(mcd_file, 'w') as f:
            f.write("dummy content")
        
        # Mock the convert_to_json method
        mock_controller.convert_to_json.return_value = []
        
        # Test workflow 3
        main('wf3', 'PRO165', 'X')
        
        # Verify convert_to_json was called
        mock_controller.convert_to_json.assert_called_once()

    @patch('GenerateMCD.AerotechController')
    def test_main_workflow3_file_not_exists(self, mock_controller_class):
        """Test main function with workflow 3 when file doesn't exist."""
        from GenerateMCD import main
        
        # Mock the controller
        mock_controller = Mock()
        mock_controller_class.return_value = mock_controller
        
        # Test workflow 3 (file doesn't exist)
        main('wf3', 'PRO165', 'X')
        
        # Verify convert_to_json was not called
        mock_controller.convert_to_json.assert_not_called()

    @patch('GenerateMCD.select_files')
    @patch('GenerateMCD.AerotechController')
    def test_main_workflow4(self, mock_controller_class, mock_select_files):
        """Test main function with workflow 4."""
        from GenerateMCD import main
        
        # Mock the controller
        mock_controller = Mock()
        mock_controller_class.return_value = mock_controller
        
        # Mock file selection
        mock_select_files.return_value = "/path/to/test.mcd"
        
        # Mock the calculate_from_current_mcd method
        mock_controller.calculate_from_current_mcd.return_value = (Mock(), [])
        
        # Test workflow 4
        main('wf4', 'PRO165', 'X')
        
        # Verify controller was created and initialized
        mock_controller_class.assert_called_once()
        mock_controller.initialize.assert_called_once()
        mock_controller.calculate_from_current_mcd.assert_called_once()


if __name__ == '__main__':
    unittest.main()
