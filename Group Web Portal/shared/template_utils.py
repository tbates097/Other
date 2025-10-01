"""
Template utilities for loading templates from a central location.
This helps prevent duplication and maintenance issues with multiple copies.
"""
import os
import logging
from pathlib import Path
from jinja2 import Environment, FileSystemLoader, select_autoescape

# Base paths
PROJECT_ROOT = Path(__file__).parent.parent
SHARED_TEMPLATES_DIR = os.path.join(PROJECT_ROOT, 'shared', 'templates')

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def get_template_environment():
    """
    Get a Jinja2 environment configured to load templates from the central
    shared templates directory.
    """
    env = Environment(
        loader=FileSystemLoader([SHARED_TEMPLATES_DIR]),
        autoescape=select_autoescape(['html', 'xml'])
    )
    return env

def get_template(template_name):
    """
    Get a template from the central shared templates directory.
    
    Args:
        template_name (str): The name of the template to load
        
    Returns:
        jinja2.Template: The loaded template
    """
    env = get_template_environment()
    try:
        template = env.get_template(template_name)
        return template
    except Exception as e:
        logger.error(f"Error loading template {template_name}: {e}")
        raise
        
def render_template(template_name, **context):
    """
    Render a template with the given context.
    
    Args:
        template_name (str): The name of the template to render
        **context: The context to render the template with
        
    Returns:
        str: The rendered template
    """
    template = get_template(template_name)
    try:
        return template.render(**context)
    except Exception as e:
        logger.error(f"Error rendering template {template_name}: {e}")
        raise 