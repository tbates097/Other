import threading
import control
import numpy as np
from scipy import stats
import time
import Utils
import os
import traceback

import a1_interface
from Block_Layout import Block_Layout_With_Data
from Blocks import Filter_Model, FilterType, Enhanced_Tracking_Control, FILTER_PARAMETER_MAPPING
from FRD_Data import Loop_Type, FR_Type, LOOP_RESPONSES, get_user_facing_text

# Only import GUI modules if needed
GUI_AVAILABLE = False
try:
    from pyqt_ui import Ui_MainWindow
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QFont
    from PyQt5.QtWidgets import *
    from Modules.Block_Explorer_Module import Block_Explorer_Module
    GUI_AVAILABLE = True
except ImportError:
    pass

MODULE_NAME = "EasyTune"

OPTIMIZATION_TARGET_RANGE_MIN = -3
OPTIMIZATION_TARGET_RANGE_MAX = +3

class Easy_Tune_Module():
    def __init__(self, gui:Ui_MainWindow=None, block_layout_module:Block_Explorer_Module=None):
        self.is_headless = gui is None
        self.gui = gui
        self.block_layout_module = block_layout_module
        self.active_thread = None
        self.did_easy_tune_succeed = False
        self.servo_controller = None
        self.zip_directory = None
        self.exception = None
        self.fr_filepath = None

        # Only setup GUI components if gui is provided
        if gui is not None:
            self.setup_gui()

    def setup_gui(self):
        # Add custom layout to toolbar.
        widget = QWidget()
        layout = QHBoxLayout()
        
        """ Left Column. """
        left_column_layout = QVBoxLayout()
        first_row_layout = QHBoxLayout()
        second_row_layout = QHBoxLayout()
        left_column_layout.addLayout(first_row_layout)
        left_column_layout.addLayout(second_row_layout)

        # Module Name.
        label = QLabel(MODULE_NAME)
        font = QFont()
        font.setBold(True)
        label.setFont(font)
        first_row_layout.addWidget(label)

       # spacer = QSpacerItem(100, 1)
       # first_row_layout.addSpacerItem(spacer)

        # Run Button.
        self.action_button = QPushButton("&Run")
        self.action_button.setFixedWidth(54)
        self.action_button.pressed.connect(self.run_easy_tune)
        second_row_layout.addWidget(self.action_button)

        # Running progress bar.
        self.progress_bar = QProgressBar()
        size_policy = self.progress_bar.sizePolicy()
        size_policy.setRetainSizeWhenHidden(True)
        self.progress_bar.setSizePolicy(size_policy)
        self.progress_bar.setMinimum(0)
        self.progress_bar.setMaximum(0) # Setting the minimum and maximum to 0 makes the progress bar indeterminate.
        self.progress_bar.setFixedWidth(100)
        self.progress_bar.setVisible(False)
        self.progress_bar.valueChanged.connect(self.thread_changed_state)
        second_row_layout.addWidget(self.progress_bar)

        """ Right Column. """
        right_column_layout = QVBoxLayout()
        first_row_layout = QHBoxLayout()
        second_row_layout = QHBoxLayout()
        right_column_layout.addLayout(first_row_layout)
        right_column_layout.addLayout(second_row_layout)

        # Performance Slider.
        self.slider = QSlider()
        self.slider.setOrientation(Qt.Orientation.Horizontal)
        self.slider.setFixedWidth(400)
        self.slider.setFixedHeight(20)
        self.slider.setTickInterval(1)
        self.slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self.slider.setMinimum(OPTIMIZATION_TARGET_RANGE_MIN)
        self.slider.setMaximum(OPTIMIZATION_TARGET_RANGE_MAX)
        self.slider.setSingleStep(1)
        self.slider.setSliderPosition(0)
        first_row_layout.addWidget(self.slider)

        label = QLabel("Conservative")
        label.setToolTip("Handle variations in load better.")
        second_row_layout.addWidget(label)
        
        spacer = QSpacerItem(105, 1)
        second_row_layout.addSpacerItem(spacer)

        label = QLabel("Normal")
        second_row_layout.addWidget(label)

        spacer = QSpacerItem(95, 1)
        second_row_layout.addSpacerItem(spacer)

        label = QLabel("Aggressive")
        label.setToolTip("Better tracking performance.")
        second_row_layout.addWidget(label)

        """ Spacer Column """
        spacer_column_layout = QVBoxLayout()
        spacer = QSpacerItem(1, 1, QSizePolicy.Expanding, QSizePolicy.Minimum)
        spacer_column_layout.addSpacerItem(spacer)

        """ Add the finalized layout. """
        layout.addLayout(left_column_layout)
        layout.addLayout(right_column_layout)
        layout.addLayout(spacer_column_layout)
        widget.setLayout(layout)
        self.gui.easy_tune_module.addWidget(widget)

    def run_easy_tune(self, fr_filepath=None) -> None:
        """Launches EasyTune in a separate thread."""
        
        # For headless mode (A1TestBed.py)
        if self.block_layout_module is None:
            if fr_filepath is None:
                raise ValueError("fr_filepath is required when running without block_layout_module")
            if self.active_thread is None:
                self.fr_filepath = fr_filepath
                self.active_thread = threading.Thread(target=self.easy_tune_thread)
                self.active_thread.start()
                
        # For GUI mode
        else:
            if self.active_thread is None:
                if self.block_layout_module.primary_block_layout is not None:
                    # Get FR filepath from block layout if not provided
                    self.fr_filepath = fr_filepath or self.block_layout_module.primary_block_layout.filename
                    self.active_thread = threading.Thread(target=self.easy_tune_thread)
                    self.active_thread.start()
                else:
                    raise ValueError("No block layout loaded - please load an FR file first")

    def set_thread_state(self, thread_started:bool) -> None:
        """Update thread state and GUI if available"""
        if not self.is_headless:
            if thread_started:
                self.progress_bar.setValue(1)
                self.progress_bar.setVisible(True)
            else:
                self.progress_bar.setValue(0)
                self.progress_bar.setVisible(False)

    def thread_changed_state(self) -> None:
        """ The event thats called whenever the progress bar changes values. This ultimately is called in the
        application thread and is used to handle gui changes where we normally couldn't from any secondary threads.
        """
        if self.is_headless:
            return
        
        def popup_button_clicked(button):
            if button.text() == "&Yes":
                # Accept EasyTune changes.
                self.block_layout_module.accept_optimized_controller()
            else:
                # Reject EasyTune changes.
                self.block_layout_module.restore_pre_optimized_controller()

        if self.progress_bar.value():
            # Started.
            self.progress_bar.setVisible(True)
        else:
            # Ended.
            self.progress_bar.setVisible(False)

            if self.did_easy_tune_succeed:
                self.block_layout_module.display_optimized_controller(self.servo_controller)

                # Display popup.
                # https://www.techwithtim.net/tutorials/python-module-walk-throughs/pyqt5-tutorial/messageboxes
                popup = QMessageBox()
                popup.setWindowTitle("EasyTune Completed")
                popup.setIcon(QMessageBox.Question)
                popup.setText("Would you like to keep these changes?")
                popup.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
                popup.setDefaultButton(QMessageBox.Yes)
                popup.setInformativeText("Logs written to:\n" + self.zip_directory)
                popup.buttonClicked.connect(popup_button_clicked)
                popup.exec_()
            else:
                popup = QMessageBox()
                popup.setWindowTitle("EasyTune Completed")
                popup.setIcon(QMessageBox.Critical)
                popup.setText("EasyTune failed to optimize the response.")
                popup.setInformativeText("Logs written to:\n" + self.zip_directory if self.zip_directory else "")
                if self.exception:
                    popup.setDetailedText("Exception: " + repr(self.exception))
                popup.setStandardButtons(QMessageBox.Ok)
                popup.exec_()

    @staticmethod
    def analyze_plant_ff_match(block_layout_with_data, loop_type=Loop_Type.Servo):
        """Analyze how well the Inverse Feedforward matches the Plant response"""
        
        # Get frequency response data
        servo_plant = block_layout_with_data.frd_data[loop_type][FR_Type.Servo_Plant]
        servo_ff = block_layout_with_data.frd_data[loop_type][FR_Type.Servo_Inverse_Feedforward]
        
        # Get frequencies in Hz and convert to 1D array
        freq_hz = np.asarray(Utils.radian_to_hertz(servo_plant.shaped.frequency)).flatten()
        
        # Get magnitude responses in dB and convert to 1D arrays
        plant_response = np.asarray(servo_plant.shaped.response).flatten()
        ff_response = np.asarray(servo_ff.shaped.response).flatten()
        
        plant_mag = 20 * np.log10(np.abs(plant_response))
        ff_mag = 20 * np.log10(np.abs(ff_response))
        
        # Calculate best fit lines
        plant_fit = np.polyfit(np.log10(freq_hz), plant_mag, 1)
        ff_fit = np.polyfit(np.log10(freq_hz), ff_mag, 1)
        
        # Get center frequency point (geometric mean of min and max freq)
        log_center_freq = np.mean(np.log10([min(freq_hz), max(freq_hz)]))
        
        # Calculate magnitudes at center frequency using fit lines
        # plant_fit[0] is slope, plant_fit[1] is y-intercept
        plant_center_mag = plant_fit[0] * log_center_freq + plant_fit[1]
        ff_center_mag = ff_fit[0] * log_center_freq + ff_fit[1]
        
        # Calculate directional differences
        center_mag_diff = ff_center_mag - plant_center_mag  # Positive means FF above plant
        slope_diff = ff_fit[0] - plant_fit[0]  # Positive means FF steeper
        
        print("\nPlant vs Inverse Feedforward Analysis:")
        print(f"  Center Frequency: {10**log_center_freq:.1f} Hz")
        print(f"  Center Magnitude Difference: {center_mag_diff:.1f} dB ({'above' if center_mag_diff > 0 else 'below'} plant)")
        print(f"  Slope Difference: {slope_diff:.1f} dB/decade ({'steeper' if slope_diff > 0 else 'shallower'} than plant)")
        print(f"  Plant Slope: {plant_fit[0]:.1f} dB/decade")
        print(f"  Inverse FF Slope: {ff_fit[0]:.1f} dB/decade")
        
        return {
            'center_frequency_hz': 10**log_center_freq,
            'center_magnitude_difference_db': center_mag_diff,
            'slope_difference_db_per_decade': slope_diff,
            'plant_fit': plant_fit,
            'ff_fit': ff_fit,
            'plant_center_magnitude': plant_center_mag,
            'ff_center_magnitude': ff_center_mag
        }

    @staticmethod
    def print_filter_details(filters: list[Filter_Model], prefix="") -> None:
        """Helper to print filter configuration details"""
        for i, filter in enumerate(filters):
            if filter.properties.filter_type != FilterType.Empty:
                params = filter.properties.parameters
                
                # Get parameter names from mapping
                param_names = FILTER_PARAMETER_MAPPING[filter.properties.filter_type]
                
                print(f"{prefix}Filter {i}:")
                print(f"{prefix}  Type: {filter.properties.filter_type.name}")
                for name, value in zip(param_names, params):
                    print(f"{prefix}  {name}: {value:.3f}")

    def easy_tune_thread(self) -> None:
        """The actual EasyTune thread to run when started."""
        try:
            print("\nStarting EasyTune thread...")
            self.set_thread_state(True)

            if hasattr(self, 'fr_filepath') and self.fr_filepath:
                try:
                    print(f"Reading FR file: {self.fr_filepath}")
                    [version, a1_data] = a1_interface.read_frequency_response_result_from_a1_file(self.fr_filepath)
                    
                    # Print a1_data details for debugging
                    print("\nLoaded FR Data:")
                    print(f"Version: {version}")
                    print(f"Data type: {type(a1_data)}")
                    
                    block_layout_with_data = Block_Layout_With_Data(
                        a1_data=a1_data, 
                        filename=self.fr_filepath
                    )
                    print("Successfully created block layout")

                    print("\nAttempting EasyTune optimization...")
                    try:
                        [self.did_easy_tune_succeed, self.servo_controller, 
                         number_of_generations, optimization_time_ms, 
                         self.zip_directory, self.exception] = \
                            a1_interface.run_easy_tune(block_layout_with_data.shaped, block_layout_with_data.a1_data)
                        
                        print("\nEasyTune Results:")
                        print(f"Success: {self.did_easy_tune_succeed}")
                        print(f"Generations: {number_of_generations}")
                        print(f"Time: {optimization_time_ms/1000:.2f}s")
                        print(f"Logs: {self.zip_directory}")
                        
                        #if not self.did_easy_tune_succeed:
                            #if self.exception:
                                #print(f"Optimization failed: {str(self.exception)}")
                            #return
                            
                    except Exception as e:
                        print(f"Error during optimization: {str(e)}")
                        import traceback
                        traceback.print_exc()
                        self.exception = e
                        self.did_easy_tune_succeed = False
                        return
                    results = {
                                'Gains': {},
                                'Filters': {},
                                'Enhanced_Tracking': {},
                                'Stability_Metrics': {},
                                'FF_Analysis': {}
                            }
                    print("\nController Properties (Shaped vs Original):")
                    shaped_controller = self.servo_controller
                    original_controller = block_layout_with_data.shaped.user_facing_layout["Servo_Loop"]["Servo_Controller"]
                    
                    for property_name in shaped_controller.properties.__dict__:
                        # Skip special properties
                        if property_name.startswith("__") and property_name.endswith("__"):
                            continue
                            
                        shaped_value = getattr(shaped_controller.properties, property_name)
                        original_value = getattr(original_controller.properties, property_name)
                        
                        # Handle different property types
                        if isinstance(shaped_value, (int, float)):
                            print(f"  {property_name:20} Shaped: {shaped_value:8.3f}  Original: {original_value:8.3f}")
                            results['Gains'][property_name] = {
                                'shaped': shaped_value,
                                'original': original_value
                            }
                        elif isinstance(shaped_value, bool):
                            print(f"  {property_name:20} Shaped: {shaped_value!s:8}  Original: {original_value!s:8}")
                            results['Gains'][property_name] = {
                                'shaped': shaped_value,
                                'original': original_value
                            }
                        elif property_name in ["Servo_Filters", "Feedforward_Filters"]:
                            active_shaped = sum(1 for f in shaped_value if f.properties.filter_type != FilterType.Empty)
                            active_orig = sum(1 for f in original_value if f.properties.filter_type != FilterType.Empty)
                            print(f"\n  {property_name} ({active_shaped} shaped, {active_orig} original):")
                            print("    Shaped Filters:")
                            self.print_filter_details(shaped_value, "      ")
                            print("\n    Original Filters:")
                            self.print_filter_details(original_value, "      ")

                            results['Filters'][property_name] = {
                            'shaped': {
                                'count': active_shaped,
                                'filters': [
                                    {
                                        'type': f.properties.filter_type.name,
                                        'parameters': dict(zip(
                                            FILTER_PARAMETER_MAPPING[f.properties.filter_type],
                                            f.properties.parameters
                                        ))
                                    }
                                    for f in shaped_value 
                                    if f.properties.filter_type != FilterType.Empty
                                ]
                            },
                            'original': {
                                'count': active_orig,
                                'filters': [
                                    {
                                        'type': f.properties.filter_type.name,
                                        'parameters': dict(zip(
                                            FILTER_PARAMETER_MAPPING[f.properties.filter_type],
                                            f.properties.parameters
                                        ))
                                    }
                                    for f in original_value
                                    if f.properties.filter_type != FilterType.Empty
                                ]
                            }
                        }

                        elif isinstance(shaped_value, Enhanced_Tracking_Control):
                            print(f"  {property_name:20} Shaped: Setup={shaped_value.properties.Setup}, BW={shaped_value.properties.Bandwidth:.1f}Hz, Scale={shaped_value.properties.Scale:.3f}")
                            print(f"                      Original: Setup={original_value.properties.Setup}, BW={original_value.properties.Bandwidth:.1f}Hz, Scale={original_value.properties.Scale:.3f}")
                            
                            if 'Enhanced_Tracking' not in results:
                                results['Enhanced_Tracking'] = {}
                                
                            results['Enhanced_Tracking'][property_name] = {
                                'shaped': {
                                    'setup': shaped_value.properties.Setup,
                                    'bandwidth': shaped_value.properties.Bandwidth,
                                    'scale': shaped_value.properties.Scale
                                },
                                'original': {
                                    'setup': original_value.properties.Setup,
                                    'bandwidth': original_value.properties.Bandwidth,
                                    'scale': original_value.properties.Scale
                                }
                            }
                        else:
                            print(f"  {property_name:20} Shaped: {shaped_value!s:8}  Original: {original_value!s:8}")
                            # Store other properties in Gains section
                            if 'Gains' not in results:
                                results['Gains'] = {}
                            results['Gains'][property_name] = {
                                'shaped': str(shaped_value),
                                'original': str(original_value)
                            }

                    # Print stability analysis results
                    print("\nServo Open Loop Stability Analysis:")
                    loop_type = Loop_Type.Servo
                    fr_type = FR_Type.Servo_Open_Loop

                    # Get original stability metrics
                    original_frd = block_layout_with_data.frd_data[loop_type][fr_type].original
                    shaped_frd = block_layout_with_data.frd_data[loop_type][fr_type].shaped
                    if shaped_frd is not None:
                        [gain_margin, phase_margin, sensitivity_margin, 
                        gain_crossover_frequency, phase_crossover_frequency, sensitivity_crossover_frequency] = control.stability_margins(shaped_frd)
                        
                        # Print metrics
                        print("\n  Original Response:")
                        print(f"    Gain Margin: {Utils.to_dB(gain_margin):.1f} dB @ {Utils.radian_to_hertz(gain_crossover_frequency):.1f} Hz")
                        print(f"    Phase Margin: {phase_margin:.1f} degrees @ {Utils.radian_to_hertz(phase_crossover_frequency):.1f} Hz")
                        print(f"    Sensitivity: {-Utils.to_dB(sensitivity_margin):.1f} dB @ {Utils.radian_to_hertz(sensitivity_crossover_frequency):.1f} Hz")
                        
                        # Store metrics in results dictionary
                        if 'Stability_Metrics' not in results:
                            results['Stability_Metrics'] = {}
                            
                        results['Stability_Metrics']['original'] = {
                            'gain_margin': {
                                'db': Utils.to_dB(gain_margin),
                                'frequency_hz': Utils.radian_to_hertz(gain_crossover_frequency)
                            },
                            'phase_margin': {
                                'degrees': phase_margin,
                                'frequency_hz': Utils.radian_to_hertz(phase_crossover_frequency)
                            },
                            'sensitivity': {
                                'db': -Utils.to_dB(sensitivity_margin),
                                'frequency_hz': Utils.radian_to_hertz(sensitivity_crossover_frequency)
                            }
                        }

                    # Analyze plant vs feedforward match
                    print("\nAnalyzing Plant vs Inverse Feedforward match...")
                    match_analysis = self.analyze_plant_ff_match(block_layout_with_data)
                    results['FF Analysis'] = match_analysis
                    def convert_numpy_types(obj):
                        if isinstance(obj, np.ndarray):
                            return obj.tolist()
                        elif isinstance(obj, np.float64):
                            return float(obj)
                        elif isinstance(obj, dict):
                            return {k: convert_numpy_types(v) for k, v in obj.items()}
                        elif isinstance(obj, (list, tuple)):
                            return [convert_numpy_types(i) for i in obj]
                        return obj

                    # After collecting all results, convert numpy types
                    results = convert_numpy_types(results)
                    
                    print(results)
                except Exception as e:
                    print(f"Error processing FR file: {str(e)}")
                    print("\nFull traceback:")
                    import traceback
                    traceback.print_exc()
                    self.exception = e
                    self.did_easy_tune_succeed = False
                    return
            else:
                print("No FR file provided")
                self.exception = ValueError("No FR file provided")
                self.did_easy_tune_succeed = False
                return

        except Exception as e:
            print(f"Error in EasyTune thread: {str(e)}")
            print("\nFull traceback:")
            import traceback
            traceback.print_exc()
            self.exception = e
            self.did_easy_tune_succeed = False
            
        finally:
            print("EasyTune thread completed")
            self.set_thread_state(False)
            self.active_thread = None
