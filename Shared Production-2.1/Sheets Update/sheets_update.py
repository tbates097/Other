# -*- coding: utf-8 -*-
"""
Created on Thu Nov 14 15:26:34 2024

@author: TBates
"""
import requests
import json
import os
from collections import deque


class Sheets():
    '''
    Class to automate the process of updating Google Sheets with relevant test information.
    '''
    def __init__(self, job_number, stage_type=None, **kwargs):
        '''
        Parameters
        ----------
        job_number : String
            Sales order or job number of the system/stage being tested.
        stage_type : String
            Model number of the stage being tested.

        Returns
        -------
        None.

        '''
        print("Initializing Sheets class...")

        self.job_number = job_number
        self.stage_type = stage_type
        self.sheet_id = None
        self.sheet_id_file = f"{self.job_number}_sheet_id.json"

        self._load_sheet_id()

        self.cell_data = kwargs.get('data')
        self.kp_data = kwargs.get('kp_data')

        self.url = "https://script.google.com/macros/s/AKfycbziM_9usCD5QdTubBssQpinsFl60ZUh0E5-QxNQX-I4zqoOI4G7U7-tXntJrbcFYifp/exec"
        self.token = "r~unPA2+x*Y-tHmKY>-D"

    def _save_sheet_id(self):
        directory = os.getcwd()
        # Save the sheet_id to a file
        with open(self.sheet_id_file, 'w') as f:
            json.dump({"sheet_id": self.sheet_id, "Directory": directory}, f)

    def _load_sheet_id(self):
        original_directory = os.getcwd()
        try:
            # Determine the directory where the program is being run from
            program_directory = os.path.dirname(os.path.abspath(__file__))

            # Change to the program directory
            os.chdir(program_directory)


            # Load the `.json` file
            if not os.path.exists(self.sheet_id_file):
                return

            with open(self.sheet_id_file, 'r') as f:
                data = json.load(f)
                self.sheet_id = data.get("sheet_id")

        except Exception as e:
            print(f"An error occurred while loading the Sheet ID: {e}")

        finally:
            # Change back to the original directory
            os.chdir(original_directory)

    def duplicate_sheet(self):

        # Define parameters
        params = {
            'token': self.token,
            'jobName': self.job_number,                # Name to assign to the new sheet
            'action': "create"
        }

        # Send POST request to trigger Apps Script function
        response = requests.post(self.url, json=params)

        # Handle the response
        if response.ok:
            try:
                result = response.json()
                self.sheet_id = result.get("sheetId")
                print(f"Sheet ID: {self.sheet_id}")
                self._save_sheet_id()  # Save the sheet_id for future use
            except:
                pass
        else:
            print(f"Error creating sheet: {response.status_code}, {response.text}")

    def populate_sheet(self):
        data_payload = {
            'token': self.token,
            'jobName': self.job_number,
            'action': 'populate',
            'cellData': json.dumps(self.cell_data)
        }

        if self.stage_type is not None:
            data_payload['stageType'] = self.stage_type

        response = requests.post(self.url, json=data_payload)
        if response.ok:
            print("Data populated:", response.text)  # This will print the received cellData
        else:
            print("Error populating sheet:", response.status_code, response.text)

    def kp_sheet(self):
        # Ensure kp_data is a single row (1x6 2D array)
        kp_data_list = [[value[0] for value in self.kp_data]]

        data_payload = {
            'token': self.token,
            'jobName': self.job_number,
            'stageType': self.stage_type,
            'action': 'kp',
            'kpData': json.dumps(kp_data_list)
        }
        response = requests.post(self.url, json=data_payload)
        if response.ok:
            print("Data populated:", response.text)  # This will print the received cellData
        else:
            print("Error populating sheet:", response.status_code, response.text)

    def find_folder(self, base_path, search_str):
        try:
            # Use a queue for breadth-first search
            queue = deque([base_path])

            while queue:
                current_path = queue.popleft()

                try:
                    with os.scandir(current_path) as it:
                        for entry in it:
                            if entry.is_dir():  # Check if the entry is a directory
                                # Debugging print to see what folder is being checked
                                # print(f"Checking folder: {entry.path}")

                                # Check if the search string is in the directory name
                                if search_str in entry.name:
                                    return entry.path

                                # Add subdirectory to the queue for later checking
                                queue.append(entry.path)

                except PermissionError as e:
                    print(f"PermissionError accessing {current_path}: {e}")
                    continue  # Skip folders that cannot be accessed
                except FileNotFoundError as e:
                    print(f"FileNotFoundError: {e}")
                    continue  # Skip if a directory is not found
                except Exception as e:
                    print(f"An unexpected error occurred at {current_path}: {e}")
                    continue  # Catch any other unexpected errors

        except Exception as e:
            print(f"An error occurred in the main function: {e}")

        return None  # Return None if the folder isn't found


class Checkout_Sheet(Sheets):
    '''
    Class specifically for hexapod checkout sheets. Inherits base functionality from Sheets class.
    Uses a separate Apps Script URL for handling the checkout-specific template and data format.
    '''
    def __init__(self, job_number, data=None):
        """
        Initialize checkout sheet handler with job number and test data.

        Args:
            job_number (str): Sales order or job number
            data (dict): Dictionary containing test data organized by axis
        """
        super().__init__(job_number)
        self.cell_data = data
        # Override with hexapod-specific Apps Script URL
        self.url = "https://script.google.com/macros/s/AKfycbxlPCQpdBwcntLEUwT6sZnyGp83MhA95hjfrWpnf1pDJ2Z2VEgIfH1s5VD4Dn8Mjtb7tQ/exec"

    def populate_sheet(self):
        """
        Populates the checkout sheet with flat dictionary data.
        """
        if not self.cell_data:
            print("No data provided to populate sheet")
            return

        data_payload = {
            'token': self.token,
            'jobName': self.job_number,
            'action': 'populate',
            'cellData': json.dumps(self.cell_data)  # Send as JSON string
        }

        response = requests.post(self.url, json=data_payload)

        if response.ok:
            print("Checkout data populated successfully")
        else:
            print(f"Error populating checkout sheet: {response.status_code}, {response.text}")

    def duplicate_sheet(self):
        """
        Creates a new sheet from the hexapod checkout template.
        """
        # Define parameters
        params = {
            'token': self.token,
            'jobName': self.job_number,
            'action': "create"
        }

        # Send POST request to trigger Apps Script function
        response = requests.post(self.url, json=params)

        # Handle the response
        if response.ok:
            try:
                result = response.json()
                self.sheet_id = result.get("sheetId")
                print(f"Checkout sheet created with ID: {self.sheet_id}")
                self._save_sheet_id()  # Save the sheet_id for future use
                return result
            except Exception as e:
                print(f"Error processing response: {e}")
                print(f"Response content: {response.text}")
        else:
            print(f"Error creating checkout sheet: {response.status_code}, {response.text}")
            return None