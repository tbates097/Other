import os
import sys
import logging
import pandas as pd


# Add the project root to the Python path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

# Suppress pandas SettingWithCopyWarning
pd.options.mode.chained_assignment = None
import warnings
warnings.filterwarnings('ignore', message='.*timezone.*')  # Timezone warnings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# API functions have been moved to chart_generation.api.web_apps

# Data preparation functions have been moved to chart_generation.processors.data_processors
        
def generate_charts(department_id=None):
    """
    Main function to generate charts using the refactored architecture.
    
    Args:
        department_id (str, optional): Specific department ID, or None for all departments
        
    Returns:
        bool: Success status
    """
    try:
        from chart_generation.generators.chart_pipeline import ChartPipeline
        
        logging.info("🔄 Starting chart generation using refactored architecture...")
        
        # Use the new chart pipeline
        pipeline = ChartPipeline()
        success = pipeline.generate_all_charts(department_id)
        
        if success:
            logging.info("✅ Chart generation completed successfully!")
        else:
            logging.error("❌ Chart generation failed")
            
        return success
        
    except Exception as e:
        logging.error(f"Error in chart generation: {e}")
        return False

if __name__ == "__main__":
    # Check if specific department was requested
    if len(sys.argv) > 1:
        department_id = sys.argv[1].upper()
        success = generate_charts(department_id)
    else:
        # Generate for all departments
        success = generate_charts()
    sys.exit(0 if success else 1) 