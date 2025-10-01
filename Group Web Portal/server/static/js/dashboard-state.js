/**
 * dashboard-state.js
 * 
 * Manages the state of the dashboard, including widgets and their data.
 * This module provides a clean API for adding, updating, and removing widgets.
 */

const DashboardState = (function() {
    // Private variables
    let dashboardData = {
        title: '',
        description: '',
        widgets: []
    };
    let lastLoadedChartData = null;
    let widgetRenderingError = false;

    // Initialize the dashboard state
    function init(initialData) {
        console.log('Initializing dashboard state with:', initialData);
        
        // Set default values if not provided
        dashboardData = {
            title: (initialData && initialData.title) || '',
            description: (initialData && initialData.description) || '',
            widgets: (initialData && initialData.widgets) || []
        };
        
        // Log widget count
        console.log(`Dashboard has ${dashboardData.widgets.length} widgets`);
        
        // Ensure widgets have IDs and fix any property name inconsistencies
        dashboardData.widgets = dashboardData.widgets.map(widget => {
            // Ensure widget has an ID
            if (!widget.id) {
                widget.id = 'widget-' + Date.now() + '-' + Math.floor(Math.random() * 1000);
            }
            
            // Fix Plotly chart property inconsistencies (migrate 'url' to 'chartUrl')
            if (widget.type === 'plotly-chart') {
                console.log('Fixing Plotly chart widget properties:', widget);
                if (widget.url && !widget.chartUrl) {
                    console.log('Migrating url property to chartUrl:', widget.url);
                    widget.chartUrl = widget.url;
                    delete widget.url; // Remove the old property to avoid confusion
                }
            }
            
            return widget;
        });
        
        // If we have widgets from initialData, make sure the widget container is ready
        if (dashboardData.widgets.length > 0) {
            console.log('Dashboard has widgets, ensuring container is ready');
            const container = document.getElementById('widgets-container');
            
            // If we found the container and it has static content, clear it
            if (container) {
                const emptyState = container.querySelector('.widget-empty-state');
                if (emptyState) {
                    console.log('Found static empty state in container, removing it');
                    container.innerHTML = '';
                }
            }
        }
    }

    // Get all widgets
    function getWidgets() {
        return dashboardData.widgets;
    }

    // Get a single widget by index
    function getWidget(index) {
        if (index >= 0 && index < dashboardData.widgets.length) {
            return dashboardData.widgets[index];
        }
        return null;
    }

    // Add a widget to the end of the list
    function addWidget(widget) {
        if (!widget) {
            console.error('Cannot add empty widget');
            return false;
        }
        
        // Ensure widget has an ID
        if (!widget.id) {
            widget.id = 'widget-' + Date.now() + '-' + Math.floor(Math.random() * 1000);
        }
        
        dashboardData.widgets.push(widget);
        return true;
    }

    // Insert a widget at a specific position
    function insertWidgetAt(widget, index) {
        if (!widget) {
            console.error('Cannot insert empty widget');
            return false;
        }
        
        // Ensure widget has an ID
        if (!widget.id) {
            widget.id = 'widget-' + Date.now() + '-' + Math.floor(Math.random() * 1000);
        }
        
        // If index is out of bounds, add to the end
        if (index < 0 || index > dashboardData.widgets.length) {
            return addWidget(widget);
        }
        
        dashboardData.widgets.splice(index, 0, widget);
        return true;
    }

    // Update a widget at a specific index
    function updateWidget(index, widget) {
        if (index < 0 || index >= dashboardData.widgets.length) {
            console.error(`Widget index ${index} out of bounds`);
            return false;
        }
        
        if (!widget) {
            console.error('Cannot update with empty widget');
            return false;
        }
        
        // Preserve the widget ID if it exists
        if (dashboardData.widgets[index].id) {
            widget.id = dashboardData.widgets[index].id;
        } else {
            widget.id = 'widget-' + Date.now() + '-' + Math.floor(Math.random() * 1000);
        }
        
        dashboardData.widgets[index] = widget;
        return true;
    }

    // Delete a widget at a specific index
    function deleteWidget(index) {
        if (index < 0 || index >= dashboardData.widgets.length) {
            console.error(`Widget index ${index} out of bounds`);
            return false;
        }
        
        dashboardData.widgets.splice(index, 1);
        return true;
    }

    // Move a widget to a new position
    function moveWidget(fromIndex, toIndex) {
        if (fromIndex < 0 || fromIndex >= dashboardData.widgets.length) {
            console.error(`Source index ${fromIndex} out of bounds`);
            return false;
        }
        
        if (toIndex < 0 || toIndex >= dashboardData.widgets.length) {
            console.error(`Target index ${toIndex} out of bounds`);
            return false;
        }
        
        const widget = dashboardData.widgets[fromIndex];
        dashboardData.widgets.splice(fromIndex, 1);
        dashboardData.widgets.splice(toIndex, 0, widget);
        return true;
    }

    // Set dashboard title
    function setTitle(title) {
        dashboardData.title = title;
    }

    // Set dashboard description
    function setDescription(description) {
        dashboardData.description = description;
    }

    // Get the complete dashboard data
    function getDashboardData() {
        // Create a deep copy to prevent direct manipulation
        return JSON.parse(JSON.stringify({
            title: dashboardData.title,
            description: dashboardData.description,
            widgets: dashboardData.widgets
        }));
    }

    // Store the last loaded chart data
    function setLastLoadedChartData(data) {
        lastLoadedChartData = data;
    }

    // Get the last loaded chart data
    function getLastLoadedChartData() {
        return lastLoadedChartData;
    }

    // Set widget rendering error flag
    function setWidgetRenderingError(hasError) {
        widgetRenderingError = hasError;
    }

    // Check if there was a widget rendering error
    function hasWidgetRenderingError() {
        return widgetRenderingError;
    }

    // Set the complete widgets array
    function setWidgets(widgets) {
        console.log('Setting widgets array:', widgets);
        if (Array.isArray(widgets)) {
            // Make sure all widgets have IDs
            dashboardData.widgets = widgets.map(widget => {
                // Ensure widget has an ID
                if (!widget.id) {
                    widget.id = 'widget-' + Date.now() + '-' + Math.floor(Math.random() * 1000);
                }
                return widget;
            });
            return true;
        } else {
            console.error('setWidgets requires an array, got:', typeof widgets);
            return false;
        }
    }

    // Load dashboard data from a JSON string
    function loadFromJson(jsonString) {
        try {
            const data = JSON.parse(jsonString);
            init(data);
            return true;
        } catch (error) {
            console.error('Error loading dashboard data from JSON:', error);
            return false;
        }
    }

    // Save dashboard data to a JSON string
    function saveToJson() {
        try {
            return JSON.stringify(getDashboardData());
        } catch (error) {
            console.error('Error saving dashboard data to JSON:', error);
            return null;
        }
    }

    // Public API
    return {
        init: init,
        getWidgets: getWidgets,
        getWidget: getWidget,
        addWidget: addWidget,
        insertWidgetAt: insertWidgetAt,
        updateWidget: updateWidget,
        deleteWidget: deleteWidget,
        moveWidget: moveWidget,
        setTitle: setTitle,
        setDescription: setDescription,
        getDashboardData: getDashboardData,
        setLastLoadedChartData: setLastLoadedChartData,
        getLastLoadedChartData: getLastLoadedChartData,
        setWidgetRenderingError: setWidgetRenderingError,
        hasWidgetRenderingError: hasWidgetRenderingError,
        loadFromJson: loadFromJson,
        saveToJson: saveToJson,
        setWidgets: setWidgets
    };
})(); 