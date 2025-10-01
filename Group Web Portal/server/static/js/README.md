# Dashboard Builder JavaScript Modules

This directory contains the modular JavaScript components for the dashboard builder. The code has been organized into separate files to improve maintainability and make it easier to extend functionality.

## Module Overview

The dashboard builder is split into these key modules:

1. **dashboard-state.js**: Manages the state of the dashboard, including widgets and their data.
2. **widget-renderer.js**: Renders different widget types to the DOM.
3. **form-handler.js**: Handles form submissions and data collection for widgets.
4. **file-browser.js**: Provides file browsing functionality for selecting Plotly charts.
5. **utilities.js**: Common utility functions used across the application.

## Dependencies

The modules depend on each other in the following way:

- **dashboard-state.js**: No dependencies on other modules
- **widget-renderer.js**: Depends on dashboard-state.js
- **form-handler.js**: Depends on dashboard-state.js, widget-renderer.js, and file-browser.js
- **file-browser.js**: No dependencies on other modules
- **utilities.js**: No dependencies on other modules

## Usage

The modules should be loaded in the HTML file in the correct order:

```html
<script src="{{ url_for('static', filename='js/utilities.js') }}"></script>
<script src="{{ url_for('static', filename='js/dashboard-state.js') }}"></script>
<script src="{{ url_for('static', filename='js/widget-renderer.js') }}"></script>
<script src="{{ url_for('static', filename='js/form-handler.js') }}"></script>
<script src="{{ url_for('static', filename='js/file-browser.js') }}"></script>
```

Then, initialize them in your main script:

```javascript
document.addEventListener('DOMContentLoaded', function() {
    // Initialize DashboardState
    DashboardState.init({
        title: 'My Dashboard',
        description: 'Dashboard description',
        widgets: []
    });
    
    // Initialize FormHandler
    FormHandler.init();
    
    // Initialize FileBrowser
    FileBrowser.init({
        apiUrl: '/api/file-browser',
        startPath: '/content/MET/plots',
        modalId: 'file-browser-modal',
        onFileSelected: function(filePath) {
            document.getElementById('plotly-chart-url').value = filePath;
        }
    });
    
    // Render widgets
    WidgetRenderer.renderAll();
});
```

## Module Functions

### DashboardState

- `init(data)`: Initialize dashboard state with provided data
- `getWidgets()`: Get all widgets
- `addWidget(widget)`: Add a new widget
- `updateWidget(index, widget)`: Update a widget
- `deleteWidget(index)`: Delete a widget
- `moveWidget(fromIndex, toIndex)`: Move a widget
- `getDashboardData()`: Get complete dashboard data
- `setTitle(title)`: Set dashboard title
- `setDescription(description)`: Set dashboard description

### WidgetRenderer

- `renderAll()`: Render all widgets in the dashboard
- `renderWidget(widget, container, index)`: Render a single widget
- `handleIframeError(iframe, encodedUrl)`: Handle iframe loading errors

### FormHandler

- `init()`: Initialize the form handler
- `openWidgetEditor(widgetIndex, insertAt)`: Open widget editor
- `closeWidgetEditor()`: Close widget editor
- `toggleEmployeeNameField(event)`: Toggle employee name field visibility
- `createDepartmentDashboard(event)`: Create a department dashboard
- `createEmployeeDashboard(event)`: Create an employee dashboard

### FileBrowser

- `init(config)`: Initialize file browser with configuration
- `openFileBrowser()`: Open the file browser modal
- `loadDirectoryContents(path)`: Load directory contents

### Utilities

- `showMessage(message, type, autoHide)`: Show a message to the user
- `loadDashboard(dashboardJson)`: Load dashboard from JSON
- `saveDashboard()`: Save dashboard to JSON

## Extending Functionality

To add a new widget type:

1. Add the form fields to the HTML
2. Add the widget type to the widget type selector options
3. Add validation logic in `FormHandler.validateWidgetData()`
4. Add data collection logic in `FormHandler.getWidgetData()`
5. Add a rendering function in `WidgetRenderer.renderWidget()`

## Troubleshooting

If there are issues with widget rendering:

- Check browser console for errors
- Verify that all modules are loaded in the correct order
- Ensure that all widget data includes required fields (type, title, etc.)
- Test each widget type individually to isolate the problem 