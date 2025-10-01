"""
Unit tests for DecodeFaults module.

This module contains comprehensive tests for the decode_faults class,
including fault detection, logging, and acknowledgment functionality.
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
import sys
import os

# Add the parent directory to the path to import the module
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from DecodeFaults import decode_faults


class TestDecodeFaults(unittest.TestCase):
    """Test cases for the decode_faults class."""

    def setUp(self):
        """Set up test fixtures before each test method."""
        self.mock_controller = Mock()
        self.mock_fault_log = Mock()
        self.connected_axes = ['X', 'Y', 'Z']
        self.faults_per_axis = {'X': 0, 'Y': 0, 'Z': 0}
        
        self.decoder = decode_faults(
            faults_per_axis=self.faults_per_axis,
            connected_axes=self.connected_axes,
            controller=self.mock_controller,
            fault_log=self.mock_fault_log
        )

    def test_init(self):
        """Test the __init__ method."""
        self.assertEqual(self.decoder.faults_per_axis, self.faults_per_axis)
        self.assertEqual(self.decoder.connected_axes, self.connected_axes)
        self.assertEqual(self.decoder.controller, self.mock_controller)
        self.assertEqual(self.decoder.fault_log, self.mock_fault_log)

    def test_get_fault_no_faults(self):
        """Test get_fault method when no faults are present."""
        result = self.decoder.get_fault()
        
        expected = {'X': [], 'Y': [], 'Z': []}
        self.assertEqual(result, expected)
        self.assertEqual(self.decoder.decoded_faults_per_axis, expected)
        self.assertEqual(self.decoder.present_faults, [])

    def test_get_fault_single_fault(self):
        """Test get_fault method with a single fault on one axis."""
        # PositionErrorFault = 1 << 0 = 1
        self.decoder.faults_per_axis = {'X': 1, 'Y': 0, 'Z': 0}
        
        result = self.decoder.get_fault()
        
        expected = {'X': ['PositionErrorFault'], 'Y': [], 'Z': []}
        self.assertEqual(result, expected)
        self.assertEqual(self.decoder.decoded_faults_per_axis, expected)

    def test_get_fault_multiple_faults(self):
        """Test get_fault method with multiple faults on one axis."""
        # PositionErrorFault (1) + OverCurrentFault (2) + EmergencyStopFault (2048) = 2051
        self.decoder.faults_per_axis = {'X': 2051, 'Y': 0, 'Z': 0}
        
        result = self.decoder.get_fault()
        
        expected = {
            'X': ['PositionErrorFault', 'OverCurrentFault', 'EmergencyStopFault'],
            'Y': [],
            'Z': []
        }
        self.assertEqual(result, expected)

    def test_get_fault_all_fault_types(self):
        """Test get_fault method with all possible fault types."""
        # Test with a value that includes multiple fault bits
        test_value = (1 << 0) | (1 << 1) | (1 << 2) | (1 << 3) | (1 << 4) | (1 << 5)
        self.decoder.faults_per_axis = {'X': test_value, 'Y': 0, 'Z': 0}
        
        result = self.decoder.get_fault()
        
        expected_faults = [
            'PositionErrorFault',
            'OverCurrentFault',
            'CwEndOfTravelLimitFault',
            'CcwEndOfTravelLimitFault',
            'CwSoftwareLimitFault',
            'CcwSoftwareLimitFault'
        ]
        expected = {'X': expected_faults, 'Y': [], 'Z': []}
        self.assertEqual(result, expected)

    def test_get_fault_multiple_axes(self):
        """Test get_fault method with faults on multiple axes."""
        self.decoder.faults_per_axis = {
            'X': 1,  # PositionErrorFault
            'Y': 2,  # OverCurrentFault
            'Z': 4   # CwEndOfTravelLimitFault
        }
        
        result = self.decoder.get_fault()
        
        expected = {
            'X': ['PositionErrorFault'],
            'Y': ['OverCurrentFault'],
            'Z': ['CwEndOfTravelLimitFault']
        }
        self.assertEqual(result, expected)

    def test_log_faults_no_faults(self):
        """Test log_faults method when no faults are present."""
        self.decoder.decoded_faults_per_axis = {'X': [], 'Y': [], 'Z': []}
        
        self.decoder.log_faults()
        
        # Should not call error method when no faults
        self.mock_fault_log.error.assert_not_called()

    def test_log_faults_with_faults(self):
        """Test log_faults method when faults are present."""
        self.decoder.decoded_faults_per_axis = {
            'X': ['PositionErrorFault'],
            'Y': ['OverCurrentFault', 'EmergencyStopFault'],
            'Z': []
        }
        
        self.decoder.log_faults()
        
        # Should call error method for axes with faults
        expected_calls = [
            unittest.mock.call('An axis fault occurred on axis X: [\'PositionErrorFault\']'),
            unittest.mock.call('An axis fault occurred on axis Y: [\'OverCurrentFault\', \'EmergencyStopFault\']')
        ]
        self.mock_fault_log.error.assert_has_calls(expected_calls)
        self.assertEqual(self.mock_fault_log.error.call_count, 2)

    def test_acknowledge_faults(self):
        """Test acknowledge_faults method."""
        self.decoder.acknowlegde_faults()
        
        # Should call the controller's acknowledgeall method
        self.mock_controller.runtime.commands.fault_and_error.acknowledgeall.assert_called_once_with(1)

    def test_get_fault_edge_cases(self):
        """Test get_fault method with edge cases."""
        # Test with maximum fault value (all bits set)
        max_fault_value = (1 << 31) - 1  # 31-bit integer
        self.decoder.faults_per_axis = {'X': max_fault_value, 'Y': 0, 'Z': 0}
        
        result = self.decoder.get_fault()
        
        # Should decode all applicable faults
        self.assertGreater(len(result['X']), 0)
        self.assertTrue(all(fault in result['X'] for fault in [
            'PositionErrorFault', 'OverCurrentFault', 'CwEndOfTravelLimitFault'
        ]))

    def test_get_fault_unknown_fault_bits(self):
        """Test get_fault method with unknown fault bits."""
        # Test with a value that has bits set that don't correspond to known faults
        unknown_fault_value = 1 << 13  # Bit 13 is not in the fault dictionary
        self.decoder.faults_per_axis = {'X': unknown_fault_value, 'Y': 0, 'Z': 0}
        
        result = self.decoder.get_fault()
        
        # Should return empty list for unknown fault bits
        self.assertEqual(result['X'], [])
        self.assertEqual(result['Y'], [])
        self.assertEqual(result['Z'], [])

    def test_integration_get_fault_and_log(self):
        """Test integration between get_fault and log_faults methods."""
        # Set up faults
        self.decoder.faults_per_axis = {
            'X': 3,  # PositionErrorFault + OverCurrentFault
            'Y': 0,
            'Z': 8   # CcwEndOfTravelLimitFault (1 << 3)
        }
        
        # Call get_fault which should also call log_faults
        result = self.decoder.get_fault()
        
        # Verify the result
        expected = {
            'X': ['PositionErrorFault', 'OverCurrentFault'],
            'Y': [],
            'Z': ['CcwEndOfTravelLimitFault']
        }
        self.assertEqual(result, expected)
        
        # Verify that log_faults was called (through get_fault)
        expected_calls = [
            unittest.mock.call('An axis fault occurred on axis X: [\'PositionErrorFault\', \'OverCurrentFault\']'),
            unittest.mock.call('An axis fault occurred on axis Z: [\'CcwEndOfTravelLimitFault\']')
        ]
        self.mock_fault_log.error.assert_has_calls(expected_calls)
        self.assertEqual(self.mock_fault_log.error.call_count, 2)


class TestDecodeFaultsFaultDictionary(unittest.TestCase):
    """Test cases specifically for fault dictionary validation."""

    def test_fault_dictionary_completeness(self):
        """Test that all fault types are properly defined in the dictionary."""
        # This test ensures the fault dictionary is complete and correct
        # Map fault names to their actual bit positions in the dictionary
        fault_bit_positions = {
            'PositionErrorFault': 0,
            'OverCurrentFault': 1,
            'CwEndOfTravelLimitFault': 2,
            'CcwEndOfTravelLimitFault': 3,
            'CwSoftwareLimitFault': 4,
            'CcwSoftwareLimitFault': 5,
            'AmplifierFault': 6,
            'FeedbackInput0Fault': 7,
            'FeedbackInput1Fault': 8,
            'HallSensorFault': 9,
            'MaxVelocityCommandFault': 10,
            'EmergencyStopFault': 11,
            'VelocityErrorFault': 12,
            'ExternalFault': 15,
            'MotorTemperatureFault': 17,
            'AmplifierTemperatureFault': 18,
            'EncoderFault': 19,
            'GantryMisalignmentFault': 22,
            'FeedbackScalingFault': 23,
            'MarkerSearchFault': 24,
            'SafeZoneFault': 25,
            'InPositionTimeoutFault': 26,
            'VoltageClampFault': 27,
            'MotorSupplyFault': 28,
            'InternalFault': 30
        }
        
        # Create a decoder instance to access the fault dictionary
        mock_controller = Mock()
        mock_fault_log = Mock()
        decoder = decode_faults(
            faults_per_axis={},
            connected_axes=[],
            controller=mock_controller,
            fault_log=mock_fault_log
        )
        
        # Test each fault with its correct bit position
        for fault_name, bit_position in fault_bit_positions.items():
            test_value = 1 << bit_position
            decoder.faults_per_axis = {'X': test_value}
            result = decoder.get_fault()
            
            # The fault should be detected
            self.assertIn(fault_name, result['X'], f"Fault {fault_name} not detected at bit position {bit_position}")


if __name__ == '__main__':
    unittest.main()
