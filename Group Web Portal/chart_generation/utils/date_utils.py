"""
Date utilities for chart generation.

This module handles date range calculations for different chart types.
"""

from datetime import datetime, timedelta


def calculate_date_range(months_back=6):
    """
    Calculate date range for queries, starting from the first day of a month 
    and ending on the last day of the most recent month.
    
    Args:
        months_back (int): Number of months to look back (default 6 months)
        
    Returns:
        tuple: (start_date, end_date) as datetime objects
    """
    end_date = datetime.now()
    # Start from the beginning of the current month
    end_date = end_date.replace(day=1) - timedelta(days=1)
    
    # Calculate start date (months_back months)
    start_date = end_date - timedelta(days=30 * months_back)  # Approximate months
    # Adjust to start of that month
    start_date = start_date.replace(day=1)
    
    # If start date is mid-month, move to the first of the next month
    if start_date.day > 1:
        # Move to the first of the next month
        if start_date.month == 12:
            start_date = start_date.replace(year=start_date.year + 1, month=1, day=1)
        else:
            start_date = start_date.replace(month=start_date.month + 1, day=1)
            
    return start_date, end_date 