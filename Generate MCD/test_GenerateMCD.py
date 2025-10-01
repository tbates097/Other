"""
Simplified unit tests for GenerateMCD.py module.

This test suite focuses on testing the main scenarios:
1. Initialization with valid paths
2. Converting specs to MCD
3. Converting MCD to JSON
4. Calculating parameters
5. XML parameter extraction
"""

import unittest
import os
import sys
import json
import tempfile
import shutil
from unittest.mock import Mock, patch, MagicMock

sys.dont_write_bytecode = True

# Mock the problematic imports before importing the module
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


class TestGenerateMCDMainScenarios(unittest.TestCase):
    """Test cases for the main scenarios of GenerateMCD.py."""

    def setUp(self):
        """Set up test fixtures before each test method."""
        # Create a temporary directory structure that matches the expected layout
        self.base_dir = tempfile.mkdtemp()
        self.assets_dir = os.path.join(self.base_dir, "GenerateMCD Assets")
        self.aerotech_dll_path = os.path.join(self.assets_dir, "extern", "Automation1")
        self.config_manager_path = os.path.join(self.assets_dir, "System.Configuration.ConfigurationManager.8.0.0", "lib", "netstandard2.0")
        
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
        
        self.template_path = os.path.join(self.assets_dir, "MS_Template.json")
        with open(self.template_path, 'w') as f:
            json.dump(self.template_json, f)

    def tearDown(self):
        """Clean up after each test method."""
        shutil.rmtree(self.base_dir, ignore_errors=True)

    @patch('GenerateMCD.os.path.dirname')
    @patch('GenerateMCD.os.path.abspath')
    def test_initialization_with_valid_paths(self, mock_abspath, mock_dirname):
        """Test 1: Initialization with valid paths."""
        # Setup mocks to return string values
        mock_dirname.return_value = str(self.base_dir)
        mock_abspath.return_value = str(os.path.join(self.base_dir, "GenerateMCD.py"))
        
        controller = AerotechController("test_mcd")
        
        self.assertEqual(controller.base_dir, self.base_dir)
        self.assertEqual(controller.aerotech_dll_path, self.aerotech_dll_path)
        self.assertEqual(controller.config_manager_path, self.config_manager_path)
        self.assertEqual(controller.mcd_name, "test_mcd")
        self.assertFalse(controller.initialized)

    @patch('GenerateMCD.clr')
    @patch('GenerateMCD.System')
    @patch('GenerateMCD.os.path.dirname')
    @patch('GenerateMCD.os.path.abspath')
    def test_initialization_success(self, mock_abspath, mock_dirname, mock_system, mock_clr):
        """Test 2: Successful initialization."""
        # Setup mocks to return string values
        mock_dirname.return_value = str(self.base_dir)
        mock_abspath.return_value = str(os.path.join(self.base_dir, "GenerateMCD.py"))
        
        controller = AerotechController("test_mcd")
        
        # Mock the .NET types
        mock_mcd_converter = Mock()
        mock_machine_def = Mock()
        mock_system.Type.GetType.side_effect = [mock_mcd_converter, mock_machine_def]
        
        controller.initialize()
        
        self.assertTrue(controller.initialized)
        self.assertEqual(controller.McdFormatConverter, mock_mcd_converter)
        self.assertEqual(controller.MachineControllerDefinition, mock_machine_def)

    @patch('GenerateMCD.List')
    @patch('GenerateMCD.String')
    @patch('GenerateMCD.os.path.dirname')
    @patch('GenerateMCD.os.path.abspath')
    def test_convert_specs_to_mcd(self, mock_abspath, mock_dirname, mock_string, mock_list):
        """Test 3: Converting specifications to MCD."""
        # Setup mocks to return string values
        mock_dirname.return_value = str(self.base_dir)
        mock_abspath.return_value = str(os.path.join(self.base_dir, "GenerateMCD.py"))
        
        controller = AerotechController("test_mcd")
        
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
        
        specs_dict = {'Travel': '-100', 'Direct Linear Feedback': 'SL'}
        
        mcd_obj, mcd_path, warnings = controller.convert_to_mcd(
            specs_dict=specs_dict, 
            stage_type="PRO165", 
            axis="X"
        )
        
        self.assertEqual(mcd_obj, mock_mcd_obj)
        self.assertIsInstance(mcd_path, str)
        self.assertIsInstance(warnings, list)

    @patch('GenerateMCD.os.path.dirname')
    @patch('GenerateMCD.os.path.abspath')
    def test_convert_mcd_to_json(self, mock_abspath, mock_dirname):
        """Test 4: Converting MCD to JSON."""
        # Setup mocks to return string values
        mock_dirname.return_value = str(self.base_dir)
        mock_abspath.return_value = str(os.path.join(self.base_dir, "GenerateMCD.py"))
        
        controller = AerotechController("test_mcd")
        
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

    @patch('GenerateMCD.List')
    @patch('GenerateMCD.String')
    @patch('GenerateMCD.os.path.dirname')
    @patch('GenerateMCD.os.path.abspath')
    def test_calculate_parameters(self, mock_abspath, mock_dirname, mock_string, mock_list):
        """Test 5: Calculating parameters from specs."""
        # Setup mocks to return string values
        mock_dirname.return_value = str(self.base_dir)
        mock_abspath.return_value = str(os.path.join(self.base_dir, "GenerateMCD.py"))
        
        controller = AerotechController("test_mcd")
        
        # Mock initialization
        controller.initialized = True
        controller.JObject = Mock()
        controller.McdFormatConverter = Mock()
        
        # Mock the conversion and calculation process
        mock_jobject = Mock()
        mock_warnings = Mock()
        mock_warnings.__iter__ = lambda self: iter([])
        mock_mcd_obj = Mock()
        mock_calculated_mcd = Mock()
        
        controller.JObject.Parse.return_value = mock_jobject
        mock_list.return_value = mock_warnings
        controller.McdFormatConverter.GetMethod.return_value.Invoke.side_effect = [mock_mcd_obj, mock_calculated_mcd]
        
        specs_dict = {'Travel': '-100'}
        
        calculated_mcd, warnings, mcd_path = controller.calculate_parameters(
            specs_dict=specs_dict, 
            stage_type="PRO165", 
            axis="X"
        )
        
        self.assertEqual(calculated_mcd, mock_calculated_mcd)
        self.assertIsInstance(mcd_path, str)
        self.assertIsInstance(warnings, list)

    @patch('GenerateMCD.os.path.dirname')
    @patch('GenerateMCD.os.path.abspath')
    def test_extract_servo_loop_parameters(self, mock_abspath, mock_dirname):
        """Test 6: Extracting servo loop parameters from XML."""
        # Setup mocks to return string values
        mock_dirname.return_value = str(self.base_dir)
        mock_abspath.return_value = str(os.path.join(self.base_dir, "GenerateMCD.py"))
        
        controller = AerotechController("test_mcd")
        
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

    @patch('GenerateMCD.os.path.dirname')
    @patch('GenerateMCD.os.path.abspath')
    def test_extract_feedforward_parameters(self, mock_abspath, mock_dirname):
        """Test 7: Extracting feedforward parameters from XML."""
        # Setup mocks to return string values
        mock_dirname.return_value = str(self.base_dir)
        mock_abspath.return_value = str(os.path.join(self.base_dir, "GenerateMCD.py"))
        
        controller = AerotechController("test_mcd")
        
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

    @patch('GenerateMCD.os.path.dirname')
    @patch('GenerateMCD.os.path.abspath')
    def test_cleanup_working_template(self, mock_abspath, mock_dirname):
        """Test 8: Cleanup of temporary files."""
        # Setup mocks to return string values
        mock_dirname.return_value = str(self.base_dir)
        mock_abspath.return_value = str(os.path.join(self.base_dir, "GenerateMCD.py"))
        
        controller = AerotechController("test_mcd")
        
        # Create a dummy working template file
        with open(controller.working_json_path, 'w') as f:
            f.write('{"test": "data"}')
        
        # Verify file exists before cleanup
        self.assertTrue(os.path.exists(controller.working_json_path))
        
        # Run cleanup
        controller._cleanup_working_template()
        
        # Verify file was removed
        self.assertFalse(os.path.exists(controller.working_json_path))


if __name__ == '__main__':
    # Run the tests
    print("Running GenerateMCD main scenario tests...")
    
    # Create test suite
    test_suite = unittest.TestLoader().loadTestsFromTestCase(TestGenerateMCDMainScenarios)
    
    # Run tests with verbose output
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)
    
    # Print summary
    print(f"\n{'='*50}")
    print(f"Test Summary:")
    print(f"Tests run: {result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Success rate: {((result.testsRun - len(result.failures) - len(result.errors)) / result.testsRun * 100):.1f}%")
    
    if result.failures:
        print(f"\nFailures:")
        for test, traceback in result.failures:
            print(f"  - {test}: {traceback}")
    
    if result.errors:
        print(f"\nErrors:")
        for test, traceback in result.errors:
            print(f"  - {test}: {traceback}")
    
    # Exit with appropriate code
    sys.exit(0 if result.wasSuccessful() else 1)
