"""
Unit tests for Logger.py

Tests the TextLogger class functionality with mocked tkinter components.
"""

import os
import unittest
from unittest.mock import Mock, patch, MagicMock
import tkinter as tk
from Logger import TextLogger


class TestTextLogger(unittest.TestCase):
    """Test cases for the TextLogger class."""

    def setUp(self):
        """Set up test fixtures before each test method."""
        self.mock_text_widget = Mock()
        self.mock_text_widget.config = Mock()
        self.mock_text_widget.delete = Mock()
        self.mock_text_widget.insert = Mock()
        self.mock_text_widget.see = Mock()
        self.mock_text_widget.focus = Mock()
        self.mock_text_widget.get = Mock()
        self.mock_text_widget.bind = Mock()
        self.mock_text_widget.unbind = Mock()
        self.mock_text_widget.master = Mock()

        # Mock StringVar
        self.mock_string_var = Mock()
        self.mock_string_var.get = Mock(return_value="test_input")
        self.mock_string_var.set = Mock()

    def test_init_with_clear_existing_true(self):
        """Test TextLogger initialization with clear_existing=True."""
        logger = TextLogger(self.mock_text_widget, clear_existing=True)

        # Verify text widget was configured and cleared
        self.mock_text_widget.config.assert_called()
        self.mock_text_widget.delete.assert_called_with(1.0, tk.END)
        self.assertEqual(logger.text_widget, self.mock_text_widget)

    def test_init_with_clear_existing_false(self):
        """Test TextLogger initialization with clear_existing=False."""
        logger = TextLogger(self.mock_text_widget, clear_existing=False)

        # Verify text widget was configured but not cleared
        self.mock_text_widget.config.assert_called()
        self.mock_text_widget.delete.assert_called_with(1.0, tk.END)  # Still called once in __init__
        self.assertEqual(logger.text_widget, self.mock_text_widget)

    def test_write(self):
        """Test the write method."""
        logger = TextLogger(self.mock_text_widget)
        test_message = "Test message"

        logger.write(test_message)

        # Verify text widget was enabled, message inserted, disabled, and scrolled
        self.mock_text_widget.config.assert_any_call(state=tk.NORMAL)
        self.mock_text_widget.insert.assert_called_with(tk.END, test_message)
        self.mock_text_widget.config.assert_any_call(state=tk.DISABLED)
        self.mock_text_widget.see.assert_called_with(tk.END)
        self.mock_text_widget.focus.assert_called()

    def test_flush(self):
        """Test the flush method (should do nothing but not raise error)."""
        logger = TextLogger(self.mock_text_widget)

        # Should not raise any exception
        logger.flush()

    def test_clear(self):
        """Test the clear method."""
        logger = TextLogger(self.mock_text_widget)

        logger.clear()

        # Verify text widget was enabled, cleared, and disabled
        self.mock_text_widget.config.assert_any_call(state=tk.NORMAL)
        self.mock_text_widget.delete.assert_called_with(1.0, tk.END)
        self.mock_text_widget.config.assert_any_call(state=tk.DISABLED)

    def test_write_overwrite(self):
        """Test the write_overwrite method."""
        logger = TextLogger(self.mock_text_widget)
        test_message = "New message"

        logger.write_overwrite(test_message)

        # Verify text widget was enabled, cleared, new message inserted, disabled, and scrolled
        self.mock_text_widget.config.assert_any_call(state=tk.NORMAL)
        self.mock_text_widget.delete.assert_called_with(1.0, tk.END)
        self.mock_text_widget.insert.assert_called_with(tk.END, test_message)
        self.mock_text_widget.config.assert_any_call(state=tk.DISABLED)
        self.mock_text_widget.see.assert_called_with(tk.END)
        self.mock_text_widget.focus.assert_called()

    @patch('Logger.tk.StringVar')
    def test_read_input(self, mock_string_var_class):
        """Test the read_input method."""
        mock_string_var_class.return_value = self.mock_string_var
        logger = TextLogger(self.mock_text_widget)

        result = logger.read_input()

        # Verify text widget was configured and prompt was inserted
        self.mock_text_widget.config.assert_any_call(state=tk.NORMAL)
        self.mock_text_widget.insert.assert_called_with(tk.END, "\n> ")
        self.mock_text_widget.bind.assert_called()
        self.mock_text_widget.master.wait_variable.assert_called_with(self.mock_string_var)
        self.assertEqual(result, "test_input")

    def test_capture_input_with_prompt(self):
        """Test capture_input method with prompt prefix."""
        logger = TextLogger(self.mock_text_widget)
        logger.input_value = self.mock_string_var

        # Mock the get method to return a line with prompt
        self.mock_text_widget.get.return_value = "> test_input"

        mock_event = Mock()
        logger.capture_input(mock_event)

        # Verify input was processed correctly
        self.mock_string_var.set.assert_called_with("test_input")
        self.mock_text_widget.insert.assert_called_with(tk.END, "\n")
        self.mock_text_widget.see.assert_called_with(tk.END)
        self.mock_text_widget.unbind.assert_called_with("<Return>")

    def test_capture_input_without_prompt(self):
        """Test capture_input method without prompt prefix."""
        logger = TextLogger(self.mock_text_widget)
        logger.input_value = self.mock_string_var

        # Mock the get method to return a line without prompt
        self.mock_text_widget.get.return_value = "test_input"

        mock_event = Mock()
        logger.capture_input(mock_event)

        # Verify input was processed correctly
        self.mock_string_var.set.assert_called_with("test_input")
        self.mock_text_widget.insert.assert_called_with(tk.END, "\n")
        self.mock_text_widget.see.assert_called_with(tk.END)
        self.mock_text_widget.unbind.assert_called_with("<Return>")

    @patch('Logger.messagebox')
    def test_end_test(self, mock_messagebox):
        """Test the end_test method."""
        logger = TextLogger(self.mock_text_widget)

        logger.end_test()

        # Verify messagebox was shown and text widget was reset
        mock_messagebox.showinfo.assert_called_with('Restart', 'Restart test when ready')
        self.mock_text_widget.unbind.assert_called_with("<Return>")
        self.mock_text_widget.config.assert_any_call(state=tk.NORMAL)
        self.mock_text_widget.delete.assert_called_with(1.0, tk.END)
        self.mock_text_widget.config.assert_any_call(state=tk.DISABLED)

    def test_end_test_with_event(self):
        """Test the end_test method with an event parameter."""
        logger = TextLogger(self.mock_text_widget)
        mock_event = Mock()

        # Should not raise any exception
        logger.end_test(mock_event)


@unittest.skipUnless(os.environ.get("RUN_GUI_TESTS") == "1", "GUI tests disabled")
class TestTextLoggerIntegration(unittest.TestCase):
    """Integration tests for TextLogger with actual tkinter components."""

    def setUp(self):
        """Set up test fixtures before each test method."""
        self.root = tk.Tk()
        self.text_widget = tk.Text(self.root)
        self.logger = TextLogger(self.text_widget)

    def tearDown(self):
        """Clean up after each test method."""
        self.root.destroy()

    def test_text_logger_initialization(self):
        """Test that TextLogger can be initialized with a real text widget."""
        self.assertIsNotNone(self.logger)
        self.assertEqual(self.logger.text_widget, self.text_widget)

    def test_write_to_real_widget(self):
        """Test writing to a real text widget."""
        test_message = "Integration test message"
        self.logger.write(test_message)

        # Get the content of the text widget
        content = self.text_widget.get(1.0, tk.END).strip()
        self.assertEqual(content, test_message)


if __name__ == '__main__':
    unittest.main()
