import os
import sys
import subprocess
from datetime import datetime, timedelta
import win32com.client
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

def create_scheduled_task():
    """Create a Windows scheduled task to update Metrology charts daily"""
    try:
        # Get the absolute path to the generate_metrology_charts.py script
        script_dir = os.path.dirname(os.path.abspath(__file__))
        generate_charts_script = os.path.join(script_dir, "generate_metrology_charts.py")
        
        # Get Python executable path
        python_exe = sys.executable
        
        # Create the command to run the script
        command = f'"{python_exe}" "{generate_charts_script}"'
        
        # Create a Windows Task Scheduler task
        scheduler = win32com.client.Dispatch('Schedule.Service')
        scheduler.Connect()
        
        # Get the root folder
        root_folder = scheduler.GetFolder("\\")
        
        # Create a new task definition
        task_def = scheduler.NewTask(0)
        
        # Set task settings
        task_def.Settings.Enabled = True
        task_def.Settings.StartWhenAvailable = True
        task_def.Settings.StopIfGoingOnBatteries = False
        task_def.Settings.DisallowStartIfOnBatteries = False
        task_def.Settings.RunOnlyIfNetworkAvailable = True
        task_def.Settings.ExecutionTimeLimit = "PT1H"  # 1 hour limit
        
        # Create trigger (run daily at 1 AM)
        trigger = task_def.Triggers.Create(2)  # 2 = daily trigger
        trigger.StartBoundary = (datetime.now() + timedelta(days=1)).replace(hour=1, minute=0, second=0).isoformat()
        trigger.DaysInterval = 1
        
        # Create action (run the script)
        action = task_def.Actions.Create(0)  # 0 = execute command
        action.Path = python_exe
        action.Arguments = f'"{generate_charts_script}"'
        
        # Set task info
        task_def.RegistrationInfo.Description = "Update Metrology dashboard charts daily"
        task_def.RegistrationInfo.Author = "Aerotech"
        
        # Register the task
        task_name = "UpdateMetrologyCharts"
        root_folder.RegisterTaskDefinition(
            task_name,
            task_def,
            6,  # TASK_CREATE_OR_UPDATE
            None,  # No user
            None,  # No password
            0  # TASK_LOGON_INTERACTIVE_TOKEN
        )
        
        logging.info(f"Successfully created scheduled task '{task_name}'")
        return True
        
    except Exception as e:
        logging.error(f"Error creating scheduled task: {str(e)}")
        return False

if __name__ == "__main__":
    success = create_scheduled_task()
    sys.exit(0 if success else 1) 