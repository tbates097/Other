"""
Centralized configuration for chart dimensions and styling.
This file serves as the single source of truth for chart-related settings.
"""

# Default dimensions for Google Charts
GOOGLE_CHART_WIDTH = 1000
GOOGLE_CHART_HEIGHT = 700

# Default dimensions for regular plot frames
PLOT_FRAME_WIDTH = "100%"
PLOT_FRAME_HEIGHT = 900

# Container dimensions for wrapper elements
CHART_WRAPPER_WIDTH = "100%"
CHART_WRAPPER_HEIGHT = 900

# Maximum scale factor for charts (to preserve quality)
MAX_SCALE_FACTOR = 1.5

# Default styling for iframes
IFRAME_STYLE = {
    "border": "0",
    "width": "100%", 
    "height": f"{GOOGLE_CHART_HEIGHT}px",
    "overflow": "auto"
}

# Generate inline style string from dict
def get_iframe_style_string():
    return "; ".join([f"{k}: {v}" for k, v in IFRAME_STYLE.items()]) 