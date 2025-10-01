/**
 * form-handler.js
 * 
 * Manages form data collection, validation, and submission for the dashboard builder.
 * Handles the various forms for different widget types.
 * 
 * Dependencies: 
 * - DashboardState module
 * - WidgetRenderer module
 * - FileBrowser module (for Plotly chart file selection)
 */

const FormHandler = (function() {
    // Track the currently active widget form
    let currentWidgetType = null;
    let currentWidgetIndex = null;
    let isInsertMode = false;
    let insertIndex = null;
    
    // Store the last loaded chart data
    let lastLoadedChartData = null;
    
    // Initialize the form handler
    function init() {
        console.log('Initializing FormHandler module');
        
        // Track dashboard type for customized behavior
        window.dashboardType = document.querySelector('input[name="dashboard_type"]').value || 'department';
        console.log('Dashboard type:', window.dashboardType);
        
        // ADDED: Ensure Google Sheets Chart option is removed
        const widgetTypeSelector = document.getElementById('widget-type');
        if (widgetTypeSelector) {
            // Remove Google Sheets Chart option if it exists
            for (let i = 0; i < widgetTypeSelector.options.length; i++) {
                const option = widgetTypeSelector.options[i];
                if (option.value === 'google-sheets-chart' || option.text === 'Google Sheets Chart') {
                    console.log('Removing Google Sheets Chart option from dropdown');
                    widgetTypeSelector.remove(i);
                    break;
                }
            }
        }
        
        setupEventListeners();
    }
    
    // Set up all event listeners for forms
    function setupEventListeners() {
        // Widget type selector change
        const widgetTypeSelector = document.getElementById('widget-type');
        if (widgetTypeSelector) {
            // ADDED: Check for and remove any Google Sheets Chart option
            for (let i = 0; i < widgetTypeSelector.options.length; i++) {
                const option = widgetTypeSelector.options[i];
                if (option.value === 'google-sheets-chart' || option.text === 'Google Sheets Chart') {
                    console.log('Removing Google Sheets Chart option from dropdown during event setup');
                    widgetTypeSelector.remove(i);
                    break;
                }
            }
            
            widgetTypeSelector.addEventListener('change', handleWidgetTypeChange);
        }
        
        // Widget form submission
        const widgetForm = document.getElementById('widget-form');
        if (widgetForm) {
            widgetForm.addEventListener('submit', handleWidgetFormSubmit);
        }
        
        // Chart type change for Apps Script charts
        const chartTypeSelector = document.getElementById('apps-script-chart-type');
        if (chartTypeSelector) {
            chartTypeSelector.addEventListener('change', toggleEmployeeNameField);
        }
        
        // Save Dashboard button
        const saveBtn = document.querySelector('.btn-primary i.bi-save').closest('button');
        if (saveBtn) {
            saveBtn.addEventListener('click', function() {
                saveDashboard();
            });
        }
        
        // View Dashboard button
        const viewDashboardBtn = document.getElementById('view-dashboard-btn');
        if (viewDashboardBtn) {
            viewDashboardBtn.addEventListener('click', function() {
                const url = this.getAttribute('data-view-url');
                if (url) {
                    window.location.href = url;
                }
            });
        }
        
        // Cancel button for widget form
        const cancelBtn = document.querySelector('#widget-editor .cancel-btn');
        if (cancelBtn) {
            cancelBtn.addEventListener('click', closeWidgetEditor);
        }
        
        // Add listener to the second cancel button (in footer)
        const cancelBtnFooter = document.querySelector('#widget-editor .widget-editor-footer .cancel-btn');
        if (cancelBtnFooter) {
            cancelBtnFooter.addEventListener('click', closeWidgetEditor);
        }
        
        // Add Widget button
        const addWidgetBtn = document.querySelector('.btn-success i.bi-plus-circle').closest('button');
        if (addWidgetBtn) {
            addWidgetBtn.addEventListener('click', function() {
                openWidgetEditor(null);
            });
        }
    }
    
    // Open widget editor
    function openWidgetEditor(widgetIndex, insertAt = null) {
        console.log(`Opening widget editor. Widget index: ${widgetIndex}, Insert at: ${insertAt}`);
        
        // Reset form
        resetWidgetForm();
        
        // Set mode
        isInsertMode = widgetIndex === null;
        currentWidgetIndex = widgetIndex;
        insertIndex = insertAt;
        
        // Show editor
        document.getElementById('widget-editor').classList.remove('d-none');
        
        // If editing existing widget, populate form
        if (!isInsertMode) {
            populateWidgetForm(widgetIndex);
        }
        
        // Focus on title field
        setTimeout(() => {
            document.getElementById('widget-title').focus();
        }, 100);
    }
    
    // Close widget editor
    function closeWidgetEditor() {
        document.getElementById('widget-editor').classList.add('d-none');
        resetWidgetForm();
    }
    
    // Reset widget form
    function resetWidgetForm() {
        // Reset current state
        currentWidgetType = null;
        currentWidgetIndex = null;
        isInsertMode = false;
        insertIndex = null;
        
        // Reset form fields
        const form = document.getElementById('widget-form');
        if (form) {
            form.reset();
        }
        
        // Set default widget type
        const widgetTypeSelector = document.getElementById('widget-type');
        if (widgetTypeSelector) {
            widgetTypeSelector.value = 'text-block';
            widgetTypeSelector.dispatchEvent(new Event('change'));
        }
        
        // Hide all form sections
        document.querySelectorAll('.widget-form-section').forEach(section => {
            section.classList.add('d-none');
        });
        
        // Show text block section by default
        const textBlockSection = document.getElementById('text-block-form');
        if (textBlockSection) {
            textBlockSection.classList.remove('d-none');
        }
    }
    
    // Handle widget type change
    function handleWidgetTypeChange(event) {
        const widgetType = event.target.value;
        console.log(`Widget type changed to: ${widgetType}`);
        currentWidgetType = widgetType;
        
        // Hide all form sections
        document.querySelectorAll('.widget-form-section').forEach(section => {
            section.classList.add('d-none');
        });
        
        // Show selected form section
        const formSection = document.getElementById(`${widgetType}-form`);
        if (formSection) {
            formSection.classList.remove('d-none');
        } else {
            console.warn(`Form section not found for widget type: ${widgetType}`);
        }
        
        // Additional logic for specific widget types
        if (widgetType === 'apps-script-chart') {
            // Initialize the employee name field visibility
            const chartTypeSelector = document.getElementById('chart-type');
            if (chartTypeSelector) {
                // Ensure a valid default option is selected
                if (!chartTypeSelector.value || 
                    !['total', 'ops', 'department', 'employee', 'individual-ops'].includes(chartTypeSelector.value)) {
                    console.log('Setting default chart type to "total" (Indirect Hours)');
                    chartTypeSelector.value = 'total';
                }
                
                // Trigger the change event to properly update dependent fields
                toggleEmployeeNameField({ target: chartTypeSelector });
                
                // Add event listener to the chart type selector if it doesn't have one
                if (!chartTypeSelector.hasAttribute('data-event-attached')) {
                    chartTypeSelector.addEventListener('change', function(e) {
                        console.log(`Chart type changed to: ${e.target.value}`);
                        toggleEmployeeNameField(e);
                    });
                    chartTypeSelector.setAttribute('data-event-attached', 'true');
                    console.log('Added event listener to chart type selector');
                }
            }
        }
    }
    
    // Handle widget form submission
    function handleWidgetFormSubmit(event) {
        event.preventDefault();
        
        try {
            console.log('Form submission started');
            const widgetData = getWidgetData();
            console.log('Widget data collected:', widgetData);
            
            if (!widgetData) {
                console.error('Failed to collect widget data');
                return;
            }
            
            // Ensure chartUrl is set correctly for Plotly charts
            if (widgetData.type === 'plotly-chart') {
                console.log('Processing Plotly chart widget:');
                console.log('- chartUrl:', widgetData.chartUrl);
                console.log('- url property check:', widgetData.url);
                
                // Safeguard: If url is accidentally set instead of chartUrl, fix it
                if (widgetData.url && !widgetData.chartUrl) {
                    console.log('WARNING: url property was set instead of chartUrl, fixing...');
                    widgetData.chartUrl = widgetData.url;
                    delete widgetData.url; // Remove the old property
                }
                
                // Network path check
                if (widgetData.chartUrl && widgetData.chartUrl.match(/^[a-zA-Z]:[/\\]/)) {
                    console.log('DETECTED NETWORK PATH in form submission:', widgetData.chartUrl);
                }
            }
            
            // Validate the widget data
            if (!validateWidgetData(widgetData)) {
                return;
            }
            
            // Add or update widget
            if (isInsertMode) {
                if (insertIndex !== null) {
                    DashboardState.insertWidgetAt(widgetData, insertIndex);
                    console.log(`Inserted widget at index ${insertIndex}`);
                } else {
                    DashboardState.addWidget(widgetData);
                    console.log('Added new widget');
                }
            } else {
                DashboardState.updateWidget(currentWidgetIndex, widgetData);
                console.log(`Updated widget at index ${currentWidgetIndex}`);
            }
            
            // Update the dashboard-json input with current state
            try {
                const dashboardData = DashboardState.getDashboardData();
                const jsonInput = document.getElementById('dashboard-json');
                if (jsonInput) {
                    jsonInput.value = JSON.stringify(dashboardData);
                    // Mark as having unsaved changes
                    if (typeof window.hasUnsavedChanges !== 'undefined') {
                        window.hasUnsavedChanges = true;
                    }
                }
            } catch (error) {
                console.error('Error updating dashboard JSON input:', error);
            }
            
            // Close the editor
            closeWidgetEditor();
            
            // Render widgets
            WidgetRenderer.renderAll();
            
            // Show success message
            showMessage('Widget saved successfully!', 'success');
        } catch (error) {
            console.error('Error saving widget:', error);
            showMessage(`Error saving widget: ${error.message}`, 'danger');
        }
    }
    
    // Validate widget data before saving
    function validateWidgetData(widgetData) {
        // Basic validation
        if (!widgetData.title) {
            showMessage('Widget title is required', 'danger');
            return false;
        }
        
        // Type-specific validation
        switch (widgetData.type) {
            case 'plotly-chart':
                if (!widgetData.chartUrl && !widgetData.code) {
                    showMessage('Plotly chart requires either a URL or custom code', 'danger');
                    return false;
                }
                break;
                
            case 'apps-script-chart':
                if (!widgetData.appsScriptUrl) {
                    showMessage('Apps Script chart requires a web app URL', 'danger');
                    return false;
                }
                
                const dashboardType = window.dashboardType || 'user';
                console.log(`Validating chart: type=${widgetData.chartType}, dashboard=${dashboardType}`);
                
                // Validate chart type
                const validChartTypes = ['indirect', 'ops', 'department', 'employee', 'individual-ops'];
                if (!validChartTypes.includes(widgetData.chartType)) {
                    showMessage(`Invalid chart type: ${widgetData.chartType}`, 'danger');
                    return false;
                }
                
                // For user dashboards with employee-specific charts, require employee name
                if (dashboardType === 'user' && 
                    (widgetData.chartType === 'employee' || widgetData.chartType === 'individual-ops') && 
                    !widgetData.employeeName) {
                    showMessage('Employee name is required for employee-specific charts', 'danger');
                    return false;
                }
                
                // No longer require sheet_name - removed since each department has its own Google Sheet
                break;
        }
        
        return true;
    }
    
    // Gather widget data from form fields
    function getWidgetData() {
        try {
            const widgetTypeElem = document.getElementById('widget-type');
            if (!widgetTypeElem) {
                console.error('Widget type element not found');
                return null;
            }
            
            const widgetType = widgetTypeElem.value;
            if (!widgetType) {
                console.error('No widget type selected');
                return null;
            }
            
            // Create base widget data
            const widgetData = {
                type: widgetType,
                id: 'widget-' + Date.now() + '-' + Math.floor(Math.random() * 1000),
                title: document.getElementById('widget-title')?.value || 'New Widget'
            };
            
            // Add type-specific data
            switch (widgetType) {
                case 'text-block':
                    const contentElem = document.getElementById('text-block-content');
                    widgetData.content = contentElem?.value || '<p>Enter your content here...</p>';
                    break;
                    
                case 'plotly-chart':
                    const chartUrlElem = document.getElementById('plotly-chart-url');
                    const chartHeightElem = document.getElementById('plotly-chart-height');
                    const chartCodeElem = document.getElementById('plotly-chart-code');
                    
                    widgetData.chartUrl = chartUrlElem?.value || '';
                    widgetData.height = parseInt(chartHeightElem?.value || '400', 10);
                    widgetData.code = chartCodeElem?.value || '';
                    break;
                    
                case 'apps-script-chart':
                    const appsScriptUrlElem = document.getElementById('apps-script-chart-url');
                    const appsScriptHeightElem = document.getElementById('apps-script-chart-height');
                    const chartTypeElem = document.getElementById('chart-type');
                    // sheet-name removed since it's no longer needed
                    const allowScrollElem = document.getElementById('apps-script-allow-scroll');
                    const employeeNameElem = document.getElementById('apps-script-employee-name');
                    
                    widgetData.appsScriptUrl = appsScriptUrlElem?.value || '';
                    widgetData.height = parseInt(appsScriptHeightElem?.value || '500', 10);
                    widgetData.chartType = chartTypeElem?.value;  // No default needed
                    widgetData.allowScroll = allowScrollElem?.checked || false;
                    widgetData.employeeName = employeeNameElem?.value || '';
                    
                    // Set employee name for user dashboards from the current user if not specified
                    if (!widgetData.employeeName && window.dashboardType === 'user') {
                        if (window.username) {
                            widgetData.employeeName = window.username;
                            console.log(`Auto-setting employee name to current username: ${window.username}`);
                        }
                    }
                    
                    // Add additional chart type info for better user experience
                    switch (widgetData.chartType) {
                        case 'total':
                            widgetData.chartTypeLabel = 'Indirect Hours';
                            break;
                        case 'ops':
                            widgetData.chartTypeLabel = 'Ops Completed';
                            break;
                        case 'department':
                            widgetData.chartTypeLabel = 'Department';
                            break;
                        case 'employee':
                            widgetData.chartTypeLabel = 'Employee';
                            break;
                        default:
                            widgetData.chartTypeLabel = widgetData.chartType;
                    }
                    
                    console.log(`Chart type set to: ${widgetData.chartType} (${widgetData.chartTypeLabel})`);
                    break;
                    
                case 'two-column':
                    const leftContentElem = document.getElementById('two-column-left-content');
                    const rightContentElem = document.getElementById('two-column-right-content');
                    const leftWidthElem = document.getElementById('two-column-left-width');
                    
                    widgetData.leftContent = leftContentElem?.value || '';
                    widgetData.rightContent = rightContentElem?.value || '';
                    widgetData.leftColWidth = parseInt(leftWidthElem?.value || '6', 10);
                    widgetData.rightColWidth = 12 - widgetData.leftColWidth;
                    break;
                    
                default:
                    console.warn(`Unknown widget type: ${widgetType}`);
                    return null;
            }
            
            return widgetData;
        } catch (error) {
            console.error('Error collecting widget data:', error);
            showMessage(`Error collecting widget data: ${error.message}`, 'danger');
            return null;
        }
    }
    
    // Populate widget form with existing data
    function populateWidgetForm(widgetIndex) {
        try {
            const widgets = DashboardState.getWidgets();
            if (!widgets || widgetIndex < 0 || widgetIndex >= widgets.length) {
                console.error(`Widget not found at index ${widgetIndex}`);
                return;
            }
            
            const widget = widgets[widgetIndex];
            if (!widget) {
                console.error(`Widget not found at index ${widgetIndex}`);
                return;
            }
            
            console.log(`Populating form with widget data:`, widget);
            
            // Set widget type
            const widgetTypeElem = document.getElementById('widget-type');
            if (widgetTypeElem) {
                widgetTypeElem.value = widget.type || 'text-block';
                widgetTypeElem.dispatchEvent(new Event('change'));
                console.log(`Set widget type to: ${widgetTypeElem.value}`);
            }
            
            // Set common fields
            const titleElem = document.getElementById('widget-title');
            if (titleElem) {
                titleElem.value = widget.title || '';
            }
            
            // Set fields specific to widget type
            switch (widget.type) {
                case 'text-block':
                    const contentElem = document.getElementById('text-block-content');
                    if (contentElem) {
                        contentElem.value = widget.content || '';
                    }
                    break;
                    
                case 'plotly-chart':
                    const urlElem = document.getElementById('plotly-chart-url');
                    const heightElem = document.getElementById('plotly-chart-height');
                    const codeElem = document.getElementById('plotly-chart-code');
                    
                    if (urlElem) urlElem.value = widget.chartUrl || '';
                    if (heightElem) heightElem.value = widget.height || 400;
                    if (codeElem) codeElem.value = widget.code || '';
                    break;
                    
                case 'apps-script-chart':
                    showFormSection('apps-script-chart-form');
                    
                    const appsUrlElem = document.getElementById('apps-script-chart-url');
                    const appsHeightElem = document.getElementById('apps-script-chart-height');
                    const chartTypeElem = document.getElementById('chart-type');
                    const allowScrollElem = document.getElementById('apps-script-allow-scroll');
                    const employeeNameElem = document.getElementById('apps-script-employee-name');
                    
                    if (appsUrlElem) appsUrlElem.value = widget.appsScriptUrl || '';
                    if (appsHeightElem) appsHeightElem.value = widget.height || 500;
                    
                    // Set chart type, ensuring valid options are used
                    if (chartTypeElem) {
                        // If chartType is not set or invalid, default to 'indirect' (Indirect Hours)
                        const validTypes = ['indirect', 'ops', 'department', 'employee', 'individual-ops'];
                        let chartType = widget.chartType || 'indirect';
                        
                        // Verify the chart type exists in the dropdown
                        if (!validTypes.includes(chartType)) {
                            console.warn(`Invalid chart type "${chartType}" detected, defaulting to "indirect"`);
                            chartType = 'indirect';
                        }
                        
                        chartTypeElem.value = chartType;
                        console.log(`Set chart type dropdown to: ${chartType}`);
                        
                        // Trigger the change event to update dependent fields
                        chartTypeElem.dispatchEvent(new Event('change'));
                    }
                    
                    if (allowScrollElem) allowScrollElem.checked = widget.allowScroll || false;
                    if (employeeNameElem) employeeNameElem.value = widget.employeeName || '';
                    break;
                    
                case 'two-column':
                    const leftContentElem = document.getElementById('two-column-left-content');
                    const rightContentElem = document.getElementById('two-column-right-content');
                    const leftWidthElem = document.getElementById('two-column-left-width');
                    
                    if (leftContentElem) leftContentElem.value = widget.leftContent || '';
                    if (rightContentElem) rightContentElem.value = widget.rightContent || '';
                    if (leftWidthElem) leftWidthElem.value = widget.leftColWidth || 6;
                    break;
                    
                default:
                    console.warn(`Unknown widget type during form population: ${widget.type}`);
            }
        } catch (error) {
            console.error('Error populating widget form:', error);
            showMessage(`Error populating widget form: ${error.message}`, 'danger');
        }
    }
    
    // Toggle employee name field based on chart type and dashboard type
    function toggleEmployeeNameField(event) {
        if (!event || !event.target) {
            console.error('Invalid event passed to toggleEmployeeNameField');
            return;
        }
        
        const chartType = event.target.value;
        const employeeFieldRow = document.getElementById('employee-name-row');
        const employeeNameField = document.getElementById('employee-name');
        const dashboardType = window.dashboardType || 'user';
        
        console.log(`Toggle employee field: chart type=${chartType}, dashboard type=${dashboardType}`);
        
        if (employeeFieldRow) {
            // Show employee field only for user dashboards with employee chart types
            if (dashboardType === 'user' && 
                (chartType === 'employee' || chartType === 'individual-ops')) {
                console.log('Showing employee name field for employee-specific chart');
                employeeFieldRow.classList.remove('d-none');
            } else {
                console.log('Hiding employee name field for group/department chart');
                employeeFieldRow.classList.add('d-none');
                
                // Clear the employee name field for non-employee chart types
                // This prevents the Apps Script from using employee-specific logic
                if (employeeNameField && employeeNameField.value) {
                    console.log('Clearing employee name field because chart type is: ' + chartType);
                    employeeNameField.value = '';
                }
            }
        }
        
        // Log the selection for debugging
        console.log(`Chart type selected: ${chartType} (${chartType === 'total' ? 'Indirect Hours' : 
            chartType === 'ops' ? 'Ops Completed' : 
            chartType === 'department' ? 'Department' : 
            chartType === 'employee' ? 'Employee' : 'Unknown'})`);
    }
    
    // Generate a unique ID for a widget
    function generateWidgetId(widgetType) {
        return `${widgetType}-${Date.now()}-${Math.floor(Math.random() * 1000)}`;
    }
    
    // Helper function to show messages to the user
    function showMessage(message, type = 'info') {
        // Check if we have the showMessage function in global scope
        if (typeof window.showMessage === 'function') {
            window.showMessage(message, type);
        } else {
            // Fallback to alert if the global function is not available
            alert(`${type.toUpperCase()}: ${message}`);
        }
    }
    
    // Public API
    return {
        init: init,
        openWidgetEditor: openWidgetEditor,
        closeWidgetEditor: closeWidgetEditor,
        toggleEmployeeNameField: toggleEmployeeNameField,
        populateWidgetForm: populateWidgetForm
    };
})();

// Export some functions to the global scope
window.openWidgetEditor = FormHandler.openWidgetEditor;
window.editWidget = function(index) {
    FormHandler.openWidgetEditor(index);
};
window.deleteWidget = function(index) {
    if (confirm('Are you sure you want to delete this widget?')) {
        DashboardState.deleteWidget(index);
        WidgetRenderer.renderAll();
        showMessage('Widget deleted successfully', 'success');
    }
}; 