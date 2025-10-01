#!/usr/bin/env python3
"""
Test runner script for GenerateMCD unit tests.

This script provides a convenient way to run the unit tests with different
verbosity levels and options.
"""

import sys
import unittest
import os

def run_tests(verbosity=2, pattern="test_*.py"):
    """
    Run the unit tests with specified verbosity and pattern.
    
    Args:
        verbosity (int): Test verbosity level (0=quiet, 1=normal, 2=verbose)
        pattern (str): Pattern for test file discovery
    """
    # Get the directory containing this script
    test_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Discover and run tests
    loader = unittest.TestLoader()
    suite = loader.discover(test_dir, pattern=pattern)
    
    runner = unittest.TextTestRunner(verbosity=verbosity)
    result = runner.run(suite)
    
    return result.wasSuccessful()

def run_specific_test(test_name, verbosity=2):
    """
    Run a specific test class or method.
    
    Args:
        test_name (str): Name of the test class or method (e.g., 'TestAerotechController')
        verbosity (int): Test verbosity level
    """
    # Get the directory containing this script
    test_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Add the test directory to the Python path
    sys.path.insert(0, test_dir)
    
    # Import the test module
    import test_GenerateMCD
    
    # Create a test suite for the specific test
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromName(test_name)
    
    runner = unittest.TextTestRunner(verbosity=verbosity)
    result = runner.run(suite)
    
    return result.wasSuccessful()

def main():
    """Main function to handle command line arguments and run tests."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Run GenerateMCD unit tests')
    parser.add_argument('--verbosity', '-v', type=int, default=2, 
                       choices=[0, 1, 2], help='Test verbosity level (0=quiet, 1=normal, 2=verbose)')
    parser.add_argument('--pattern', '-p', default='test_*.py',
                       help='Pattern for test file discovery (default: test_*.py)')
    parser.add_argument('--test', '-t', help='Run a specific test class or method')
    parser.add_argument('--list', '-l', action='store_true', 
                       help='List all available tests without running them')
    
    args = parser.parse_args()
    
    if args.list:
        # List all available tests
        test_dir = os.path.dirname(os.path.abspath(__file__))
        sys.path.insert(0, test_dir)
        
        try:
            import test_GenerateMCD
            loader = unittest.TestLoader()
            suite = loader.loadTestsFromModule(test_GenerateMCD)
            
            print("Available tests:")
            for test_case in suite:
                for test_method in test_case:
                    print(f"  {test_method}")
        except ImportError as e:
            print(f"Error importing test module: {e}")
            print("Make sure test_GenerateMCD.py is in the current directory.")
        return
    
    if args.test:
        # Run a specific test
        success = run_specific_test(args.test, args.verbosity)
    else:
        # Run all tests
        success = run_tests(args.verbosity, args.pattern)
    
    # Exit with appropriate code
    sys.exit(0 if success else 1)

if __name__ == '__main__':
    main()
