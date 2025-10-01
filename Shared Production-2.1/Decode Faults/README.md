# Decode Faults

A Python module for decoding and managing axis faults in automation systems using the Automation1 controller API.

## Overview

The `DecodeFaults` module provides functionality to decode hexadecimal fault codes from automation axes and convert them into human-readable fault descriptions. It supports logging of detected faults and automatic acknowledgment of faults through the controller.

## Features

- **Fault Decoding**: Converts hexadecimal fault codes to descriptive fault names
- **Multi-Axis Support**: Handles faults from multiple connected axes simultaneously
- **Comprehensive Fault Types**: Supports 25 different fault types including:
  - Position Error Faults
  - Over Current Faults
  - End of Travel Limit Faults
  - Software Limit Faults
  - Amplifier Faults
  - Emergency Stop Faults
  - And many more...
- **Logging Integration**: Automatic logging of detected faults
- **Fault Acknowledgment**: Automatic acknowledgment of faults through the controller

## Usage

### Basic Usage

```python
import automation1 as a1
from DecodeFaults import decode_faults

# Initialize your controller
controller = a1.Controller()

# Set up fault logging (example with a logger)
import logging
fault_log = logging.getLogger('faults')

# Define connected axes
connected_axes = ['X', 'Y', 'Z']

# Get fault codes from your axes (this would come from your system)
faults_per_axis = {
    'X': 0x0001,  # Position Error Fault
    'Y': 0x0002,  # Over Current Fault
    'Z': 0x0000   # No faults
}

# Create decoder instance
decoder = decode_faults(
    faults_per_axis=faults_per_axis,
    connected_axes=connected_axes,
    controller=controller,
    fault_log=fault_log
)

# Decode and log faults
decoded_faults = decoder.get_fault()
print(decoded_faults)
```

## API Reference

### Class: `decode_faults`

#### Constructor

```python
decode_faults(faults_per_axis, connected_axes, controller, fault_log)
```

**Parameters:**
- `faults_per_axis` (dict): Dictionary mapping axis names to their fault codes
- `connected_axes` (list): List of connected axis names
- `controller` (a1.Controller): Automation1 controller instance
- `fault_log` (logger): Logger instance for fault logging

#### Methods

##### `get_fault()`

Decodes the fault codes and returns a dictionary of decoded faults per axis.

**Returns:**
- `dict`: Dictionary mapping axis names to lists of fault names

##### `log_faults()`

Logs detected faults using the provided fault_log instance.

##### `acknowlegde_faults()`

Acknowledges all faults through the controller.

## Fault Types

The module supports the following fault types:

1. **PositionErrorFault** - Position error exceeded tolerance
2. **OverCurrentFault** - Motor current exceeded limits
3. **CwEndOfTravelLimitFault** - Clockwise end of travel limit reached
4. **CcwEndOfTravelLimitFault** - Counter-clockwise end of travel limit reached
5. **CwSoftwareLimitFault** - Clockwise software limit exceeded
6. **CcwSoftwareLimitFault** - Counter-clockwise software limit exceeded
7. **AmplifierFault** - Amplifier fault detected
8. **FeedbackInput0Fault** - Feedback input 0 fault
9. **FeedbackInput1Fault** - Feedback input 1 fault
10. **HallSensorFault** - Hall sensor fault
11. **MaxVelocityCommandFault** - Maximum velocity command exceeded
12. **EmergencyStopFault** - Emergency stop activated
13. **VelocityErrorFault** - Velocity error exceeded tolerance
14. **ExternalFault** - External fault input activated
15. **MotorTemperatureFault** - Motor temperature exceeded limits
16. **AmplifierTemperatureFault** - Amplifier temperature exceeded limits
17. **EncoderFault** - Encoder fault detected
18. **GantryMisalignmentFault** - Gantry misalignment detected
19. **FeedbackScalingFault** - Feedback scaling fault
20. **MarkerSearchFault** - Marker search fault
21. **SafeZoneFault** - Safe zone violation
22. **InPositionTimeoutFault** - In-position timeout
23. **VoltageClampFault** - Voltage clamp fault
24. **MotorSupplyFault** - Motor supply fault
25. **InternalFault** - Internal controller fault

## Testing

Run the unit tests using:

```bash
python -m unittest test_DecodeFaults.py
```

The test suite includes:
- Basic functionality tests
- Multiple fault scenarios
- Edge cases
- Integration tests
- Fault dictionary validation

## Code Quality

The code follows PEP 8 style guidelines and can be checked with pylint:

```bash
pylint DecodeFaults.py
```

## Dependencies

- `automation1`: Automation1 controller API
- `unittest`: For unit testing (built-in)
- `unittest.mock`: For mocking in tests (built-in)

## License

This project is provided as-is for internal use.

## Author

TBates - Created on Fri Oct 11 14:55:16 2024
