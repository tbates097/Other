import requests
import json
import os # Added for path operations
import re # Added for sanitizing filenames

# --- Configuration ---
# IMPORTANT: Replace this with the actual URL of your deployed Google Apps Script web app
WEB_APP_URL = 'https://script.google.com/macros/s/AKfycbxjNnc4BX6iPt-j-Fe6nmCZ0akti7fI__pI8p6uWvic2kVbkCPjw2bIV1rFik93T__Hrg/exec'

# List of group names you want to get information for
GROUP_NAMES_TO_QUERY = ["Core Mechatronics Production", "Mechanical Metrology", "Electrical Systems Checkout", "Mechanical Systems Assembly", "Electrical Stage Wiring", "NonExistentGroup"]

# Directory to save the JSON files
OUTPUT_DIRECTORY = "group_reports"

def sanitize_filename(name):
    """
    Sanitizes a string to be used as a valid filename.
    Removes or replaces characters that are not typically allowed in filenames.
    """
    name = re.sub(r'[^\w\s-]', '', name) # Remove non-alphanumeric, non-whitespace, non-hyphen
    name = re.sub(r'[-\s]+', '_', name).strip('_') # Replace spaces and hyphens with underscore
    return name

def call_apps_script(url, group_names):
    """
    Calls the Google Apps Script web app with a list of group names.

    Args:
        url (str): The URL of the deployed Apps Script web app.
        group_names (list): A list of strings, where each string is a group name.

    Returns:
        dict: The JSON response from the Apps Script as a Python dictionary,
              or None if an error occurs.
    """
    if url == 'YOUR_WEB_APP_URL_HERE' or not url: # Check for placeholder
        print("ERROR: WEB_APP_URL is not configured. Please replace 'YOUR_WEB_APP_URL_HERE' with your actual web app URL in the script.")
        return None

    payload = {
        "groupNames": group_names
    }

    headers = {
        'Content-Type': 'application/json'
    }

    print(f"Sending POST request to: {url}")
    print(f"Payload: {json.dumps(payload, indent=2)}")

    try:
        response = requests.post(url, headers=headers, data=json.dumps(payload), timeout=30)
        response.raise_for_status()
        print(f"Response Status Code: {response.status_code}")
        response_data = response.json()
        return response_data

    except requests.exceptions.HTTPError as http_err:
        print(f"HTTP error occurred: {http_err}")
        print(f"Response status code: {response.status_code}")
        print(f"Response content: {response.text}")
        return None
    except requests.exceptions.ConnectionError as conn_err:
        print(f"Connection error occurred: {conn_err}")
        print("Please check your network connection and the Apps Script URL.")
        return None
    except requests.exceptions.Timeout as timeout_err:
        print(f"Timeout error occurred: {timeout_err}")
        print("The request to the Apps Script timed out.")
        return None
    except requests.exceptions.RequestException as req_err:
        print(f"An unexpected error occurred with the request: {req_err}")
        return None
    except json.JSONDecodeError as json_err:
        print(f"Error decoding JSON response: {json_err}")
        print(f"Received content (first 500 chars): {response.text[:500]}")
        return None
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        return None

# --- Main execution block ---
if __name__ == "__main__":
    print("--- Starting Python script to call Google Apps Script ---")

    # Create the output directory if it doesn't exist
    if not os.path.exists(OUTPUT_DIRECTORY):
        try:
            os.makedirs(OUTPUT_DIRECTORY)
            print(f"Created output directory: {OUTPUT_DIRECTORY}")
        except OSError as e:
            print(f"Error creating directory {OUTPUT_DIRECTORY}: {e}")
            # Optionally, exit if directory creation fails, or try to save in current dir
            OUTPUT_DIRECTORY = "." # Save in current directory as a fallback

    api_response = call_apps_script(WEB_APP_URL, GROUP_NAMES_TO_QUERY)

    if api_response:
        print("\n--- Apps Script Response Received ---")
        print(json.dumps(api_response, indent=4)) # Print the whole response for debugging

        if api_response.get("status") == "success":
            print("\n--- Processing and Saving Data by Group ---")
            data_by_group = api_response.get("data", {})
            
            if not data_by_group:
                print("No group data found in the response.")

            for group_name, details in data_by_group.items():
                print(f"\nProcessing Group: {group_name}")

                # Sanitize group name for filename
                safe_group_name = sanitize_filename(group_name)
                filename = os.path.join(OUTPUT_DIRECTORY, f"{safe_group_name}_data.json")

                # Prepare data to be saved for this group
                group_data_to_save = {
                    "groupName": group_name, # Original group name
                    "fullTimeMembersInfo": details.get("fullTimeMembers", {}),
                    "allMembersInfo": details.get("allMembers", {})
                }

                try:
                    with open(filename, 'w') as f:
                        json.dump(group_data_to_save, f, indent=4)
                    print(f"  Successfully saved data for '{group_name}' to {filename}")
                except IOError as io_err:
                    print(f"  Error saving data for '{group_name}' to {filename}: {io_err}")
                except Exception as e_save:
                    print(f"  An unexpected error occurred while saving data for '{group_name}': {e_save}")
                
                # Optional: Print parsed data to console as before
                ft_data = details.get("fullTimeMembers", {})
                if "fullTimeMembersInGroup" in ft_data:
                    print(f"  Full-Time Members: {', '.join(ft_data['fullTimeMembersInGroup']) if ft_data['fullTimeMembersInGroup'] else 'None'}")
                elif "message" in ft_data:
                    print(f"  Full-Time Members Info: {ft_data['message']}")
                elif "error" in ft_data:
                     print(f"  Error fetching full-time members: {ft_data['error']}")

                all_data = details.get("allMembers", {})
                if "allMembersInGroup" in all_data:
                    print(f"  All Members: {', '.join(all_data['allMembersInGroup']) if all_data['allMembersInGroup'] else 'None'}")
                elif "message" in all_data:
                    print(f"  All Members Info: {all_data['message']}")
                elif "error" in all_data:
                    print(f"  Error fetching all members: {all_data['error']}")

        elif api_response.get("status") == "error":
            print(f"\nError from Apps Script: {api_response.get('message')}")
        else:
            print("\nReceived an unexpected response format from Apps Script.")
    else:
        print("\n--- No response received or an error occurred during the call ---")

    print("\n--- Python script finished ---")
