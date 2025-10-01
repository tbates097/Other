"""
File utilities for chart generation.

This module handles file operations like creating symlinks, cleanup, and file management.
"""

import shutil
import logging
from pathlib import Path


def create_latest_symlink(target_file, link_name):
    """
    Create a copy of the latest chart file.
    
    Args:
        target_file (Path): The source file to copy
        link_name (str): The name for the latest version copy
    """
    try:
        link_path = target_file.parent / link_name
        # Remove existing file if it exists
        if link_path.exists():
            link_path.unlink()
        # Create a copy instead of a symlink
        shutil.copy2(target_file, link_path)
        # logging.info(f"Created copy {link_path} from {target_file}")
    except Exception as e:
        logging.error(f"Error creating file copy: {str(e)}")


def cleanup_old_charts(directory, keep_latest=True):
    """
    Clean up old chart files, keeping only the latest versions.
    
    Args:
        directory (Path): Directory containing chart files
        keep_latest (bool): Whether to keep the latest version of each chart type
    """
    try:
        # Get all HTML files in the directory
        files = list(directory.glob('*.html'))
        
        # Group files by chart type (excluding 'latest' files)
        chart_groups = {}
        for file in files:
            if 'latest' not in file.name:
                # Extract chart type from filename (e.g., 'job_count_analysis' from 'job_count_analysis_20240321_123456.html')
                chart_type = '_'.join(file.name.split('_')[:-2])
                if chart_type not in chart_groups:
                    chart_groups[chart_type] = []
                chart_groups[chart_type].append(file)
        
        # For each chart type, keep only the latest file and delete the rest
        for chart_type, files in chart_groups.items():
            if files:
                # Sort files by modification time (newest first)
                files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
                
                # Keep the latest file if requested
                if keep_latest:
                    files_to_delete = files[1:]
                else:
                    files_to_delete = files
                
                # Delete old files
                for file in files_to_delete:
                    file.unlink()
                    
    except Exception as e:
        logging.error(f"Error cleaning up old charts: {str(e)}") 