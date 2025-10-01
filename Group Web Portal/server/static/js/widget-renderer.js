/**
 * widget-renderer.js
 * 
 * Handles rendering of various widget types in the dashboard.
 * This module creates DOM elements for each widget type and adds them to the dashboard.
 * 
 * Dependencies:
 * - DashboardState module
 */

const WidgetRenderer = (function() {
    // URL utilities for iframe source handling
    const URLUtils = {
        // Fix a URL to ensure it uses the correct protocol
        fixProtocol: function(url) {
            if (!url) return url;
            
            // ENHANCED NETWORK PATH DETECTION: Check for drive letter patterns with both slash types
            // This covers O:/, O:\, etc. with more robust pattern matching
            if (url.match(/^[a-zA-Z]:[/\\]/) || url.match(/^\/[a-zA-Z]:/) || url.match(/^http:\/\/[^\/]+\/[a-zA-Z]:/)) {
                console.log('URLUtils.fixProtocol: Detected network path, using proxy. Original URL:', url);
                
                // Extract the actual path if it's already been prefixed with http://
                let actualPath = url;
                const prefixMatch = url.match(/^https?:\/\/[^\/]+\/([a-zA-Z]:[/\\].+)$/);
                if (prefixMatch) {
                    actualPath = prefixMatch[1];
                    console.log('Extracted actual path from prefixed URL:', actualPath);
                }
                
                return `/plotly-chart-iframe/${encodeURIComponent(actualPath)}`;
            }
            
            // For local development with different ports (localhost:5000, etc.)
            const isLocalDev = window.location.hostname === 'localhost' || 
                               window.location.hostname === '127.0.0.1' ||
                               window.location.hostname.match(/^192\.168\./);
            
            // If it's an absolute URL starting with a single slash
            if (url.startsWith('/') && !url.startsWith('//')) {
                // Add the current host with protocol
                return `${window.location.protocol}//${window.location.host}${url}`;
            }
            
            // If it's an HTTP URL and we're on HTTPS
            if (url.startsWith('http:') && window.location.protocol === 'https:') {
                return url.replace('http:', 'https:');
            }
            
            // If it has malformed protocol (https:/ instead of https://)
            if (url.match(/^https?:\/[^\/]/)) {
                return url.replace(/^(https?:\/)[^\/]/, '$1/');
            }
            
            // For relative URLs that don't start with slash, make them absolute
            if (!url.startsWith('/') && !url.startsWith('http') && !url.startsWith('//')) {
                return `${window.location.protocol}//${window.location.host}/${url}`;
            }
            
            return url;
        },
        
        // Debug URL issues
        debugURL: function(url, label = 'URL Debug') {
            console.group(label);
            console.log('Original URL:', url);
            console.log('Fixed URL:', this.fixProtocol(url));
            console.log('Current location protocol:', window.location.protocol);
            console.log('Current location host:', window.location.host);
            console.groupEnd();
        }
    };

    // Main render function for all widgets
    function renderAll() {
        try {
            console.log('Starting widget rendering');
            // Clear any previous error state
            DashboardState.setWidgetRenderingError(false);
            
            // Get all widgets
            const widgets = DashboardState.getWidgets();
            const totalWidgets = widgets.length;
            console.log(`Total widgets to render: ${totalWidgets}`);
            
            // Get widget container
            const container = document.getElementById('widgets-container');
            if (!container) {
                console.error("Widget container not found!");
                DashboardState.setWidgetRenderingError(true);
                return;
            }
            
            // Clear container
            console.log('Clearing widget container...');
            container.innerHTML = '';
            
            // If no widgets, show message
            if (totalWidgets === 0) {
                console.log('No widgets to render, showing empty state');
                container.innerHTML = `
                    <div class="widget-empty-state p-5 text-center">
                        <div class="mb-4">
                            <i class="bi bi-grid-3x3-gap" style="font-size: 3rem; color: #6c757d;"></i>
                        </div>
                        <h3>No widgets added yet</h3>
                        <p class="text-muted">Use the buttons above to add widgets to your dashboard.</p>
                    </div>
                `;
                return;
            }
            
            // Render each widget
            let renderErrors = 0;
            console.log(`Rendering ${totalWidgets} widgets:`);
            
            widgets.forEach((widget, index) => {
                try {
                    console.log(`Rendering widget ${index}: Type=${widget.type}, ID=${widget.id || 'unknown'}, Title=${widget.title || 'untitled'}`);
                    renderWidget(widget, container, index);
                } catch (error) {
                    console.error(`Error rendering widget ${index}:`, error);
                    renderErrors++;
                    
                    // Add error element 
                    const errorElem = document.createElement('div');
                    errorElem.classList.add('widget-error', 'my-4', 'p-3', 'border', 'border-danger', 'rounded', 'bg-light');
                    errorElem.innerHTML = `
                        <h4 class="text-danger"><i class="bi bi-exclamation-triangle-fill"></i> Widget Error</h4>
                        <p>There was a problem rendering this widget (type: ${widget.type || 'unknown'}).</p>
                        <details>
                            <summary>Technical Details</summary>
                            <pre class="bg-dark text-light p-2 mt-2">${error.toString()}</pre>
                        </details>
                    `;
                    container.appendChild(errorElem);
                }
            });
            
            // Log summary
            if (renderErrors > 0) {
                console.warn(`Finished rendering with ${renderErrors} errors out of ${totalWidgets} widgets`);
            } else {
                console.log(`Successfully rendered all ${totalWidgets} widgets`);
            }
            
            // Add widget insertion points if in editor mode
            if (inEditorMode()) {
                addWidgetInsertionPoints(container);
            }
        } catch (error) {
            console.error("Fatal error in renderAll:", error);
            DashboardState.setWidgetRenderingError(true);
            
            // Show error message
            const container = document.getElementById('widgets-container');
            if (container) {
                container.innerHTML = `
                    <div class="alert alert-danger">
                        <h4><i class="bi bi-exclamation-triangle-fill"></i> Dashboard Rendering Error</h4>
                        <p>There was a problem rendering your dashboard.</p>
                        <details>
                            <summary>Technical Details</summary>
                            <pre class="bg-dark text-light p-2 mt-2">${error.toString()}</pre>
                        </details>
                    </div>
                `;
            }
        }
    }

    // Render a single widget
    function renderWidget(widget, container, index) {
        try {
            // Create widget element
            const widgetElem = document.createElement('div');
            widgetElem.className = 'widget mb-4';
            widgetElem.dataset.index = index;
            widgetElem.id = widget.id || `widget-${index}`;
            
            // Create content element
            const contentElem = document.createElement('div');
            contentElem.className = 'widget-content';
            
            // Add title for text blocks only
            if (widget.type === 'text-block') {
                const titleElem = document.createElement('h3');
                titleElem.textContent = widget.title || '';
                contentElem.appendChild(titleElem);
            }
            
            // Dispatch to appropriate renderer based on widget type
            switch (widget.type) {
                case 'text-block':
                    renderTextBlock(widget, contentElem);
                    break;
                    
                case 'plotly-chart':
                    renderPlotlyChart(widget, contentElem);
                    break;
                    
                case 'apps-script-chart':
                    renderAppsScriptChart(widget, contentElem);
                    break;
                    
                case 'two-column':
                    renderTwoColumn(widget, contentElem);
                    break;
                    
                default:
                    console.warn(`Unknown widget type: ${widget.type}`);
                    contentElem.innerHTML = `
                        <div class="alert alert-warning">
                            <h4>Unknown Widget Type</h4>
                            <p>The widget type "${widget.type}" is not recognized.</p>
                        </div>
                    `;
            }
            
            // Add the content element to the widget
            widgetElem.appendChild(contentElem);
            
            // In editor mode, add widget actions
            if (inEditorMode()) {
                addWidgetActions(widgetElem, index);
            }
            
            // Add the widget to the container
            container.appendChild(widgetElem);
            
            return true;
        } catch (error) {
            console.error(`Error rendering widget at index ${index}:`, error);
            return false;
        }
    }

    // Add widget actions (edit, delete)
    function addWidgetActions(widgetElem, index) {
        try {
            const actionsElem = document.createElement('div');
            actionsElem.classList.add('widget-actions');
            
            // Edit button
            const editBtn = document.createElement('button');
            editBtn.classList.add('btn', 'btn-sm', 'btn-outline-primary');
            editBtn.innerHTML = '<i class="bi bi-pencil"></i> Edit';
            editBtn.dataset.widgetIndex = index;
            
            // Use a safer event binding approach
            editBtn.addEventListener('click', function() {
                const widgetIndex = parseInt(this.dataset.widgetIndex, 10);
                if (!isNaN(widgetIndex)) {
                    window.editWidget(widgetIndex);
                } else {
                    console.error("Invalid widget index for edit:", this.dataset.widgetIndex);
                }
            });
            
            // Delete button
            const deleteBtn = document.createElement('button');
            deleteBtn.classList.add('btn', 'btn-sm', 'btn-outline-danger');
            deleteBtn.innerHTML = '<i class="bi bi-trash"></i> Delete';
            deleteBtn.dataset.widgetIndex = index;
            
            // Use a safer event binding approach
            deleteBtn.addEventListener('click', function() {
                const widgetIndex = parseInt(this.dataset.widgetIndex, 10);
                if (!isNaN(widgetIndex)) {
                    window.deleteWidget(widgetIndex);
                } else {
                    console.error("Invalid widget index for delete:", this.dataset.widgetIndex);
                }
            });
            
            actionsElem.appendChild(editBtn);
            actionsElem.appendChild(deleteBtn);
            widgetElem.appendChild(actionsElem);
        } catch (error) {
            console.error("Error adding widget actions:", error);
            // Add a simple fallback if we can't add the proper actions
            const errorActions = document.createElement('div');
            errorActions.classList.add('widget-actions');
            errorActions.innerHTML = `
                <button class="btn btn-sm btn-outline-danger" onclick="showMessage('Error with widget controls. Please try refreshing the page.', 'warning')">
                    <i class="bi bi-exclamation-triangle"></i> Error
                </button>
            `;
            widgetElem.appendChild(errorActions);
        }
    }

    // Add widget insertion points
    function addWidgetInsertionPoints(container) {
        const widgets = DashboardState.getWidgets();
        const totalWidgets = widgets.length;
        console.log(`Adding insertion points for ${totalWidgets} widgets`);
        
        // First, clear existing insertion points
        const existingPoints = container.querySelectorAll('.widget-insertion-point');
        existingPoints.forEach(point => point.remove());
        
        // If no widgets, just add a single insertion point
        if (totalWidgets === 0) {
            console.log('No widgets, adding single insertion point');
            const insertPoint = createInsertionElement(0, 'empty');
            container.appendChild(insertPoint);
            return;
        }
        
        // Strategy: Progressively process each widget and add insertion points
        // Just to be sure, we'll remove all insertion points first (done above)
        
        // Get all widget elements (these won't include insertion points since we just removed them)
        const widgetElements = Array.from(container.querySelectorAll('.widget'));
        
        // Add insertion point at the top (before the first widget)
        const firstInsertPoint = createInsertionElement(0, 'top');
        
        if (widgetElements.length > 0) {
            // Insert before the first widget
            container.insertBefore(firstInsertPoint, widgetElements[0]);
        } else {
            // Fallback, just append it
            container.appendChild(firstInsertPoint);
        }
        
        // Now add insertion points after each widget
        widgetElements.forEach((widget, index) => {
            // Calculate the insertion index for the point we're adding
            const insertIndex = index + 1;
            const isLast = insertIndex === totalWidgets;
            const position = isLast ? 'bottom' : 'between';
            
            // Create the insertion point
            const insertPoint = createInsertionElement(insertIndex, position);
            
            // Insert it right after the current widget
            if (widget.nextSibling) {
                container.insertBefore(insertPoint, widget.nextSibling);
            } else {
                container.appendChild(insertPoint);
            }
        });
        
        // Verify the order - should alternate: insertion point, widget, insertion point...
        console.log('Verifying final order of children in container');
        
        let childrenCount = container.children.length;
        let expectedOrder = true;
        
        for (let i = 0; i < childrenCount; i++) {
            const child = container.children[i];
            const isEven = i % 2 === 0;
            const isInsertionPoint = child.classList.contains('widget-insertion-point');
            
            if ((isEven && !isInsertionPoint) || (!isEven && isInsertionPoint)) {
                expectedOrder = false;
                console.error(`Child at position ${i} has incorrect type. Expected ${isEven ? 'insertion point' : 'widget'}, got ${isInsertionPoint ? 'insertion point' : 'widget'}`);
            }
        }
        
        if (expectedOrder) {
            console.log('Container order verification: SUCCESS');
        } else {
            console.error('Container order verification: FAILED');
        }
        
        console.log('Insertion points added successfully. Total container children:', container.children.length);
    }
    
    // Re-attach event handlers to widgets after DOM manipulation
    function reattachWidgetEventHandlers(container) {
        const widgets = DashboardState.getWidgets();
        
        // Find all widget elements
        const widgetElements = container.querySelectorAll('.widget');
        
        // For each widget element, reattach the event handlers
        widgetElements.forEach((widgetElem) => {
            const index = parseInt(widgetElem.dataset.index, 10);
            if (isNaN(index) || index < 0 || index >= widgets.length) return;
            
            // Find the edit and delete buttons
            const editBtn = widgetElem.querySelector('.btn-outline-primary');
            const deleteBtn = widgetElem.querySelector('.btn-outline-danger');
            
            // Reattach edit button event
            if (editBtn) {
                // Clone and replace to remove old event listeners
                const newEditBtn = editBtn.cloneNode(true);
                editBtn.parentNode.replaceChild(newEditBtn, editBtn);
                
                // Attach new event listener
                newEditBtn.addEventListener('click', function() {
                    console.log(`Edit button clicked for widget ${index}`);
                    if (typeof window.editWidget === 'function') {
                        window.editWidget(index);
                    } else if (typeof FormHandler !== 'undefined' && typeof FormHandler.openWidgetEditor === 'function') {
                        FormHandler.openWidgetEditor(index);
                    } else {
                        console.error('Edit widget function not found');
                    }
                });
            }
            
            // Reattach delete button event
            if (deleteBtn) {
                // Clone and replace to remove old event listeners
                const newDeleteBtn = deleteBtn.cloneNode(true);
                deleteBtn.parentNode.replaceChild(newDeleteBtn, deleteBtn);
                
                // Attach new event listener
                newDeleteBtn.addEventListener('click', function() {
                    console.log(`Delete button clicked for widget ${index}`);
                    if (typeof window.deleteWidget === 'function') {
                        window.deleteWidget(index);
                    } else if (typeof DashboardState !== 'undefined' && typeof DashboardState.deleteWidget === 'function') {
                        if (confirm('Are you sure you want to delete this widget?')) {
                            DashboardState.deleteWidget(index);
                            renderAll(); // Re-render the dashboard
                        }
                    } else {
                        console.error('Delete widget function not found');
                    }
                });
            }
        });
        
        console.log('Re-attached event handlers to widget action buttons');
    }

    // Create a widget insertion point element
    function createInsertionElement(index, position) {
        const insertPoint = document.createElement('div');
        insertPoint.classList.add('widget-insertion-point');
        insertPoint.style.padding = "8px";
        insertPoint.style.textAlign = "center";
        insertPoint.style.margin = "15px 0";
        insertPoint.style.border = "2px dashed #28a745";
        insertPoint.style.borderRadius = "5px";
        insertPoint.style.backgroundColor = "#f8fff9";
        insertPoint.style.transition = "all 0.2s ease";
        insertPoint.style.position = "relative";
        
        // Add hover effect styles
        insertPoint.addEventListener('mouseenter', function() {
            this.style.backgroundColor = "#e8ffe9";
            this.style.borderColor = "#218838";
            this.style.boxShadow = "0 0 8px rgba(40, 167, 69, 0.3)";
        });
        
        insertPoint.addEventListener('mouseleave', function() {
            this.style.backgroundColor = "#f8fff9";
            this.style.borderColor = "#28a745";
            this.style.boxShadow = "none";
        });
        
        // Add visual indicators only for top, bottom, and empty positions (not for between widgets)
        let visualIndicator, arrowPosition;
        
        if (position === 'top') {
            // Top insertion point - show arrows pointing down to indicate "insert at top"
            visualIndicator = '<i class="bi bi-arrow-down-circle-fill" style="color: #28a745; font-size: 1.2rem;"></i>';
            arrowPosition = 'bottom';
        } else if (position === 'bottom') {
            // Bottom insertion point - show arrows pointing up to indicate "insert at bottom"
            visualIndicator = '<i class="bi bi-arrow-up-circle-fill" style="color: #28a745; font-size: 1.2rem;"></i>';
            arrowPosition = 'top';
        } else if (position === 'empty') {
            // Empty dashboard - show placeholder with dotted outline
            visualIndicator = '<i class="bi bi-grid-3x3-gap" style="color: #28a745; font-size: 1.5rem;"></i>';
            arrowPosition = 'none';
        } else {
            // Between widgets - no arrows for these positions to avoid interference with buttons
            visualIndicator = null;
            arrowPosition = null;
        }
        
        // Create visual indicator elements only if we have a visualIndicator
        if (visualIndicator) {
            const indicatorElem = document.createElement('div');
            indicatorElem.classList.add('position-visual-indicator');
            indicatorElem.style.position = 'absolute';
            indicatorElem.style.width = '100%';
            indicatorElem.style.textAlign = 'center';
            indicatorElem.style.left = '0';
            
            if (arrowPosition === 'top') {
                indicatorElem.style.top = '-12px';
            } else if (arrowPosition === 'bottom') {
                indicatorElem.style.bottom = '-12px';
            }
            
            indicatorElem.innerHTML = visualIndicator;
            insertPoint.appendChild(indicatorElem);
        }
        
        // Add the button
        const insertBtn = document.createElement('button');
        insertBtn.classList.add('btn', 'btn-sm', 'btn-outline-success');
        
        // Customize button text based on position
        if (position === 'top') {
            insertBtn.innerHTML = '<i class="bi bi-plus-circle"></i> Add to Top';
        } else if (position === 'bottom') {
            insertBtn.innerHTML = '<i class="bi bi-plus-circle"></i> Add to Bottom';
        } else if (position === 'empty') {
            insertBtn.innerHTML = '<i class="bi bi-plus-circle"></i> Add First Widget';
            insertBtn.classList.add('btn-success');
            insertBtn.classList.remove('btn-outline-success');
        } else {
            insertBtn.innerHTML = '<i class="bi bi-plus-circle"></i> Insert Here';
        }
        
        insertBtn.dataset.insertIndex = index;
        insertBtn.style.minWidth = "150px";
        insertBtn.style.margin = "5px";
        
        insertBtn.addEventListener('click', function() {
            const insertIndex = parseInt(this.dataset.insertIndex, 10);
            window.openWidgetEditor(null, insertIndex);
        });
        
        // Add a descriptive label
        let positionLabel;
        if (position === 'empty') {
            positionLabel = "Start building your dashboard";
        } else if (position === 'top') {
            positionLabel = "Place widget at the beginning";
        } else if (position === 'bottom') {
            positionLabel = "Place widget at the end";
        } else {
            positionLabel = "Insert widget between existing widgets";
        }
        
        const positionIndicator = document.createElement('div');
        positionIndicator.className = "position-indicator";
        positionIndicator.style.fontSize = "0.75rem";
        positionIndicator.style.color = "#6c757d";
        positionIndicator.style.marginTop = "5px";
        positionIndicator.textContent = positionLabel;
        
        // Group button and indicator
        const buttonContainer = document.createElement('div');
        buttonContainer.appendChild(insertBtn);
        insertPoint.appendChild(buttonContainer);
        insertPoint.appendChild(positionIndicator);
        
        return insertPoint;
    }

    // Keep this function for backwards compatibility
    function createInsertionPoint(container, index, mode) {
        // Convert old mode parameter to new position parameter
        let position = 'between';
        if (mode === 'empty' || mode === true) {
            position = 'empty';
        }
        
        const insertPoint = createInsertionElement(index, position);
        container.appendChild(insertPoint);
    }

    // Render text block widget
    function renderTextBlock(widget, contentElem) {
        contentElem.innerHTML = `
            <h3>${widget.title || 'Text Block'}</h3>
            <div>${widget.content || ''}</div>
        `;
    }

    // Render Plotly chart widget
    function renderPlotlyChart(widget, contentElem) {
        console.log('==================== PLOTLY CHART RENDERING START ====================');
        console.log('Widget data:', JSON.stringify(widget, null, 2));
        console.log('Widget object type:', typeof widget);
        console.log('Widget chartUrl raw value:', widget.chartUrl);
        console.log('Widget chartUrl typeof:', typeof widget.chartUrl);
        
        // Track the complete transformation chain
        console.log('PATH TRACKING LOG:');
        console.log('STARTING PATH:', widget.chartUrl);
        
        const title = widget.title || 'Plotly Chart';
        const height = widget.height || 400;
        
        // For backwards compatibility - If chartUrl is not defined but url is, use that instead
        // This handles widgets saved with the old property name
        if (!widget.chartUrl && widget.url) {
            console.log('PATH TRACKING: Using legacy url property instead of chartUrl:', widget.url);
            widget.chartUrl = widget.url;
        }
        
        if (widget.chartUrl) {
            try {
                // DEBUGGING: Log exact string value with precise length and character codes
                console.log('PATH TRACKING: URL value exact length:', widget.chartUrl.length);
                console.log('PATH TRACKING: URL value first 10 chars (as char codes):');
                for (let i = 0; i < Math.min(10, widget.chartUrl.length); i++) {
                    console.log(`  Char ${i}: '${widget.chartUrl[i]}' (code ${widget.chartUrl.charCodeAt(i)})`);
                }
                
                // FINAL FIX: Simple direct check for network paths with clear console logging
                let iframeSrc;
                console.log('PATH TRACKING: Raw URL value:', widget.chartUrl);
                
                // Pure network path detection - most reliable method
                const isDirectNetworkPath = widget.chartUrl.match(/^[a-zA-Z]:[/\\]/);
                const isFileProtocolPath = widget.chartUrl.startsWith('file:///');
                const isHttpWithNetworkPath = widget.chartUrl.includes('http') && widget.chartUrl.match(/\/[a-zA-Z]:[/\\]/);
                const isMarkedAsNetworkPath = widget._isNetworkPath === true;
                
                console.log('PATH TRACKING: Path type detection results:');
                console.log('- isDirectNetworkPath:', isDirectNetworkPath ? 'Yes' : 'No');
                console.log('- isFileProtocolPath:', isFileProtocolPath ? 'Yes' : 'No');
                console.log('- isHttpWithNetworkPath:', isHttpWithNetworkPath ? 'Yes' : 'No');
                console.log('- isMarkedAsNetworkPath:', isMarkedAsNetworkPath ? 'Yes' : 'No');
                
                // OPTION 1: Network path embedded in HTTP URL
                if (isHttpWithNetworkPath) {
                    console.log('PATH TRACKING: FOUND NETWORK PATH EMBEDDED IN HTTP URL');
                    // Extract just the network path part (after the drive letter)
                    const match = widget.chartUrl.match(/\/([a-zA-Z]:[/\\][^"]+)/);
                    if (match && match[1]) {
                        const networkPath = match[1].replace(/\\/g, '/');
                        console.log('PATH TRACKING: Extracted network path:', networkPath);
                        iframeSrc = `/plotly-chart-iframe/${encodeURIComponent(networkPath)}`;
                        console.log('PATH TRACKING: Created proxy URL from extracted path:', iframeSrc);
                    } else {
                        // Fallback - use the original URL through the proxy anyway
                        console.log('PATH TRACKING: COULD NOT EXTRACT NETWORK PATH - USING FULL URL VIA PROXY');
                        iframeSrc = `/plotly-chart-iframe/${encodeURIComponent(widget.chartUrl)}`;
                        console.log('PATH TRACKING: Created proxy URL from full URL:', iframeSrc);
                    }
                }
                // OPTION 2: File protocol URL
                else if (isFileProtocolPath) {
                    console.log('PATH TRACKING: DETECTED FILE:/// URL');
                    // Extract the path after file:///
                    const networkPath = widget.chartUrl.replace('file:///', '');
                    console.log('PATH TRACKING: Extracted network path from file URL:', networkPath);
                    iframeSrc = `/plotly-chart-iframe/${encodeURIComponent(networkPath)}`;
                    console.log('PATH TRACKING: Created proxy URL from file:/// path:', iframeSrc);
                    // Flag this as a network path for future reference
                    widget._isNetworkPath = true;
                }
                // OPTION 3: Direct network path
                else if (isDirectNetworkPath || isMarkedAsNetworkPath) {
                    console.log('PATH TRACKING: DIRECT NETWORK PATH DETECTED');
                    // Convert backslashes to forward slashes and encode
                    const networkPath = widget.chartUrl.replace(/\\/g, '/');
                    console.log('PATH TRACKING: Normalized network path:', networkPath);
                    iframeSrc = `/plotly-chart-iframe/${encodeURIComponent(networkPath)}`;
                    console.log('PATH TRACKING: Created proxy URL from network path:', iframeSrc);
                }
                // OPTION 4: Standard web URL
                else {
                    console.log('PATH TRACKING: STANDARD URL DETECTED - USING NORMAL URL HANDLER');
                    iframeSrc = widget.chartUrl;
                    
                    // For absolute URLs starting with single slash, add the protocol and host
                    if (iframeSrc.startsWith('/') && !iframeSrc.startsWith('//')) {
                        const originalSrc = iframeSrc;
                        iframeSrc = `${window.location.protocol}//${window.location.host}${iframeSrc}`;
                        console.log(`PATH TRACKING: Converted absolute path "${originalSrc}" to full URL "${iframeSrc}"`);
                    } else {
                        console.log('PATH TRACKING: Using URL as-is:', iframeSrc);
                    }
                }
                
                console.log('PATH TRACKING: FINAL IFRAME SRC:', iframeSrc);
                
                // FINAL SAFETY CHECK: If we end up with http://...O:/ format, it's wrong - fix it
                if (iframeSrc.match(/^https?:\/\/[^\/]+\/[a-zA-Z]:[/\\]/)) {
                    console.log('PATH TRACKING: SAFETY CHECK - Found incorrect http://server/O:/ format');
                    const match = iframeSrc.match(/\/([a-zA-Z]:[/\\][^"]+)/);
                    if (match && match[1]) {
                        const networkPath = match[1].replace(/\\/g, '/');
                        console.log('PATH TRACKING: SAFETY CHECK - Extracted network path:', networkPath);
                        iframeSrc = `/plotly-chart-iframe/${encodeURIComponent(networkPath)}`;
                        console.log('PATH TRACKING: SAFETY CHECK - Fixed to use proxy:', iframeSrc);
                    }
                }
                
                console.log('PATH TRACKING: FINAL (AFTER SAFETY CHECK) IFRAME SRC:', iframeSrc);
                
                // Check if the current user is an admin
                const isAdmin = window.userInfo && window.userInfo.is_admin;
                
                // Create base HTML content
                let htmlContent = `
                    <div class="chart-container">
                        <iframe 
                            src="${iframeSrc}" 
                            width="100%" 
                            height="${height}px" 
                            frameborder="0"
                            onload="this.parentNode.classList.add('loaded'); console.log('Iframe loaded successfully:', '${iframeSrc.replace(/'/g, "\\'")}');"
                            onerror="handleIframeError(this, '${encodeURIComponent(iframeSrc)}')"
                        ></iframe>
                        <div class="loading-indicator text-center py-3">
                            <div class="spinner-border text-primary" role="status">
                                <span class="visually-hidden">Loading...</span>
                            </div>
                            <p>Loading chart...</p>
                        </div>
                    </div>`;
                
                // Add debug info only for admin users
                if (isAdmin) {
                    htmlContent += `
                    <!-- Debug info -->
                    <div class="chart-debug mt-2 small text-muted">
                        <details open>
                            <summary>Debug Info</summary>
                            <p><strong>Original URL:</strong> ${widget.chartUrl}</p>
                            <p><strong>Iframe src:</strong> ${iframeSrc}</p>
                            <p><strong>Is network path:</strong> ${isDirectNetworkPath || isMarkedAsNetworkPath ? 'Yes' : 'No'}</p>
                            <p><strong>Is file:/// URL:</strong> ${isFileProtocolPath ? 'Yes' : 'No'}</p>
                            <p><button class="btn btn-sm btn-primary retry-with-proxy">Retry Using Proxy</button></p>
                        </details>
                    </div>`;
                }
                
                // Set the HTML content
                contentElem.innerHTML = htmlContent;
                
                // Add event listener to the retry button for admin users
                if (isAdmin) {
                    setTimeout(() => {
                        const retryBtn = contentElem.querySelector('.retry-with-proxy');
                        if (retryBtn) {
                            retryBtn.addEventListener('click', function() {
                                console.log('PATH TRACKING: Manual retry requested by user');
                                let fixedUrl = widget.chartUrl;
                                
                                // Handle different URL formats
                                if (fixedUrl.startsWith('file:///')) {
                                    fixedUrl = fixedUrl.replace('file:///', '');
                                } else if (fixedUrl.match(/^https?:\/\/[^\/]+\/[a-zA-Z]:[/\\]/)) {
                                    const match = fixedUrl.match(/\/([a-zA-Z]:[/\\][^"]+)/);
                                    if (match && match[1]) {
                                        fixedUrl = match[1].replace(/\\/g, '/');
                                    }
                                } else if (fixedUrl.match(/^[a-zA-Z]:[/\\]/)) {
                                    fixedUrl = fixedUrl.replace(/\\/g, '/');
                                }
                                
                                const proxyUrl = `/plotly-chart-iframe/${encodeURIComponent(fixedUrl)}`;
                                console.log('PATH TRACKING: Manual retry - will use URL:', proxyUrl);
                                
                                // Find the iframe and update its src
                                const iframe = contentElem.querySelector('iframe');
                                if (iframe) {
                                    iframe.src = proxyUrl;
                                    console.log('PATH TRACKING: Updated iframe src to:', proxyUrl);
                                }
                            });
                        }
                    }, 100);
                }
                
            } catch (error) {
                console.error('PATH TRACKING: ERROR rendering Plotly chart from URL:', error);
                console.error('Error details:', error.message);
                console.error('Error stack:', error.stack);
                
                // Check if the current user is an admin
                const isAdmin = window.userInfo && window.userInfo.is_admin;
                
                // Create basic error message
                let errorContent = `
                    <h3>${title}</h3>
                    <div class="alert alert-danger">
                        <h5>Error rendering chart</h5>
                        <p>There was a problem loading this chart.</p>`;
                
                // Add technical details for admin users only
                if (isAdmin) {
                    errorContent += `
                        <details>
                            <summary>Technical Details</summary>
                            <p>${error.message}</p>
                            <p>Error occurred in widget-renderer.js</p>
                            <p><strong>URL:</strong> ${widget.chartUrl || 'Not provided'}</p>
                            <p><strong>Error Type:</strong> ${error.name}</p>
                            <p><button class="btn btn-sm btn-primary retry-with-proxy">Try Using Proxy</button></p>
                        </details>`;
                }
                
                errorContent += `
                    </div>
                `;
                
                contentElem.innerHTML = errorContent;
                
                // Add event listener to the retry button
                if (isAdmin) {
                    setTimeout(() => {
                        const retryBtn = contentElem.querySelector('.retry-with-proxy');
                        if (retryBtn) {
                            retryBtn.addEventListener('click', function() {
                                let fixedUrl = widget.chartUrl;
                                
                                // Handle different URL formats
                                if (fixedUrl.startsWith('file:///')) {
                                    fixedUrl = fixedUrl.replace('file:///', '');
                                } else if (fixedUrl.match(/^https?:\/\/[^\/]+\/[a-zA-Z]:[/\\]/)) {
                                    const match = fixedUrl.match(/\/([a-zA-Z]:[/\\][^"]+)/);
                                    if (match && match[1]) {
                                        fixedUrl = match[1].replace(/\\/g, '/');
                                    }
                                } else if (fixedUrl.match(/^[a-zA-Z]:[/\\]/)) {
                                    fixedUrl = fixedUrl.replace(/\\/g, '/');
                                }
                                
                                const proxyUrl = `/plotly-chart-iframe/${encodeURIComponent(fixedUrl)}`;
                                console.log('PATH TRACKING: Error recovery - will use URL:', proxyUrl);
                                
                                // Replace the error message with an iframe
                                contentElem.innerHTML = `
                                    <h3>${title}</h3>
                                    <div class="chart-container">
                                        <iframe 
                                            src="${proxyUrl}" 
                                            width="100%" 
                                            height="${height}px" 
                                            frameborder="0"
                                            onload="this.parentNode.classList.add('loaded'); console.log('Recovery iframe loaded:', '${proxyUrl}');"
                                        ></iframe>
                                        <div class="loading-indicator text-center py-3">
                                            <div class="spinner-border text-primary" role="status">
                                                <span class="visually-hidden">Loading...</span>
                                            </div>
                                            <p>Attempting recovery...</p>
                                        </div>
                                    </div>
                                `;
                            });
                        }
                    }, 100);
                }
            }
        } else if (widget.code) {
            try {
                // Create a unique ID for the chart div
                const chartId = widget.chartId || ('chart-' + Date.now());
                
                // Create a container for the chart
                contentElem.innerHTML = `
                    <h3>${title}</h3>
                    <div id="${chartId}" style="width:100%; height:${height}px;"></div>
                `;
                
                // Evaluate the chart code in a safe way
                const scriptElem = document.createElement('script');
                scriptElem.textContent = `
                    (function() {
                        try {
                            ${widget.code}
                        } catch(e) {
                            document.getElementById('${chartId}').innerHTML = '<div class="alert alert-danger">Error executing chart code: ' + e.message + '</div>';
                        }
                    })();
                `;
                
                contentElem.appendChild(scriptElem);
            } catch (error) {
                console.error('Error rendering Plotly chart from code:', error);
                contentElem.innerHTML = `
                    <h3>${title}</h3>
                    <div class="alert alert-danger">
                        Error rendering chart: ${error.message}
                    </div>
                `;
            }
        } else {
            // No chart data provided
            contentElem.innerHTML = `
                <h3>${title}</h3>
                <div class="alert alert-warning">
                    No chart data provided. Please edit this widget to add a chart URL or code.
                </div>
            `;
        }
    }

    // Render Google Apps Script chart widget
    function renderAppsScriptChart(widget, contentElem) {
        // Force console output to be visible
        console.log = console.log.bind(console);
        console.warn = console.warn.bind(console);
        console.error = console.error.bind(console);
        
        // Add debug panel only for admin users
        const isAdmin = window.userInfo && window.userInfo.is_admin;
        let debugPanel = null;
        let updateDebugLog = function(message) {
            // Still log to console, but only show in UI for admins
            console.log(message);
        };
        
        if (isAdmin) {
            // Create debug panel for admin users
            debugPanel = document.createElement('div');
            debugPanel.className = 'debug-panel mb-3';
            debugPanel.style.backgroundColor = '#f8f9fa';
            debugPanel.style.padding = '10px';
            debugPanel.style.border = '1px solid #dee2e6';
            debugPanel.style.borderRadius = '4px';
            debugPanel.innerHTML = `
                <div class="d-flex justify-content-between align-items-center">
                    <h5 class="mb-0">Debug Information</h5>
                    <button class="btn btn-sm btn-outline-secondary toggle-debug">Toggle Details</button>
                </div>
                <div class="debug-content mt-2" style="display: none;">
                    <pre class="debug-log mb-0"></pre>
                </div>
            `;
            
            // Add the debug panel before the chart container
            contentElem.insertBefore(debugPanel, contentElem.firstChild);
            
            // Function to update debug log
            updateDebugLog = function(message) {
                const debugLog = debugPanel.querySelector('.debug-log');
                if (debugLog) {
                    debugLog.textContent += message + '\n';
                    debugLog.scrollTop = debugLog.scrollHeight;
                }
                console.log(message);
            };
            
            // Add toggle functionality
            const toggleBtn = debugPanel.querySelector('.toggle-debug');
            const debugContent = debugPanel.querySelector('.debug-content');
            if (toggleBtn && debugContent) {
                toggleBtn.addEventListener('click', () => {
                    const isHidden = debugContent.style.display === 'none';
                    debugContent.style.display = isHidden ? 'block' : 'none';
                    toggleBtn.textContent = isHidden ? 'Hide Details' : 'Show Details';
                });
            }
        }
        
        updateDebugLog('==================== APPS SCRIPT CHART RENDERING START ====================');
        updateDebugLog('Widget data: ' + JSON.stringify(widget, null, 2));
        
        // Get widget settings with defaults
        const appsScriptUrl = widget.appsScriptUrl || '';
        const chartType = widget.chartType || 'indirect';  // Default to 'indirect' if not specified
        const chartHeight = widget.chartHeight || 500;
        const allowScroll = widget.allowScroll || false;
        const employeeName = widget.employeeName || '';
        
        // Get dashboard type from URL path
        const currentPath = window.location.pathname;
        updateDebugLog('Current URL path: ' + currentPath);
        
        // Determine dashboard type
        let dashboardType = 'user'; // Default to user
        
        // Fix: Check for both hyphen and underscore versions of dashboard builder path
        if (currentPath.includes('/dashboard-builder/') || currentPath.includes('/dashboard_builder/')) {
            // In dashboard builder
            if (currentPath.includes('/department/')) {
                dashboardType = 'department';
            } else if (currentPath.includes('/user/')) {
                // For user dashboards, check if target user is a supervisor
                const targetUserInfo = window.targetUserInfo || { is_supervisor: false };
                dashboardType = targetUserInfo.is_supervisor ? 'supervisor' : 'user';
                updateDebugLog('Target user is supervisor: ' + targetUserInfo.is_supervisor);
            }
        } else {
            // In actual dashboard view
            if (currentPath.includes('/departments/') && currentPath.includes('/dashboard')) {
                dashboardType = 'department';
            } else if (currentPath.includes('/admin/user-dashboard/')) {
                // For user dashboards, check if target user is a supervisor
                const targetUserInfo = window.targetUserInfo || { is_supervisor: false };
                dashboardType = targetUserInfo.is_supervisor ? 'supervisor' : 'user';
                updateDebugLog('Target user is supervisor: ' + targetUserInfo.is_supervisor);
            }
        }
        
        // Fix: Get dashboard type from the template variable if available
        // This provides a more reliable way to determine the dashboard type
        if (window.dashboardType) {
            dashboardType = window.dashboardType;
            updateDebugLog('Using dashboard type from template variable: ' + dashboardType);
        }
        
        updateDebugLog('Dashboard type: ' + dashboardType);
        
        // Build the URL with parameters
        let url = new URL(appsScriptUrl);
        
        // Add core parameters
        url.searchParams.append('chart', chartType);
        url.searchParams.append('dashboard_type', dashboardType);
        
        // Add employee parameter if specified (for user dashboards)
        if (dashboardType === 'user' && employeeName) {
            url.searchParams.append('employee', employeeName);
        }
        
        updateDebugLog('Final URL with parameters: ' + url.toString());
        
        // Create iframe for the chart
        const iframe = document.createElement('iframe');
        iframe.style.width = '100%';
        iframe.style.height = `${chartHeight}px`;
        iframe.style.border = 'none';
        iframe.style.overflow = allowScroll ? 'auto' : 'hidden';
        iframe.src = URLUtils.fixProtocol(url.toString());
        
        // Add error handling
        iframe.onerror = () => handleIframeError(iframe, url.toString());
        
        // Add the iframe to the content element
        contentElem.appendChild(iframe);
        
        updateDebugLog('==================== APPS SCRIPT CHART RENDERING END ====================');
    }

    // Render two-column widget
    function renderTwoColumn(widget, contentElem) {
        const leftColWidth = widget.leftColWidth || 6;
        const rightColWidth = widget.rightColWidth || (12 - leftColWidth);
        
        contentElem.innerHTML = `
            <div class="row">
                <div class="col-md-${leftColWidth}">
                    ${widget.leftContent || ''}
                </div>
                <div class="col-md-${rightColWidth}">
                    ${widget.rightContent || ''}
                </div>
            </div>
        `;
    }

    // Helper function to determine if we're in editor mode
    function inEditorMode() {
        return document.getElementById('dashboard-form') !== null && 
               document.getElementById('widget-editor') !== null;
    }

    // Handle iframe loading errors
    function handleIframeError(iframe, encodedUrl) {
        console.log('==================== IFRAME ERROR HANDLER START ====================');
        console.log('Error loading iframe. Encoded URL:', encodedUrl);
        
        // Check if this was a file:/// or network path error and try to recover
        const url = decodeURIComponent(encodedUrl);
        console.log('IFRAME ERROR: Decoded URL:', url);
        
        let recoveryUrl = null;
        
        // Log detailed information about the URL structure
        console.log('IFRAME ERROR: URL Analysis:');
        console.log('- Starts with file://?: ', url.startsWith('file:///') ? 'Yes' : 'No');
        console.log('- Starts with http://?: ', url.startsWith('http://') ? 'Yes' : 'No');
        console.log('- Starts with https://?: ', url.startsWith('https://') ? 'Yes' : 'No');
        console.log('- Contains drive letter pattern?: ', url.match(/[a-zA-Z]:[/\\]/) ? 'Yes' : 'No');
        console.log('- Contains /plotly-chart-iframe/?: ', url.includes('/plotly-chart-iframe/') ? 'Yes' : 'No');
        
        // If it's a file:/// URL, try to convert it to use the proxy
        if (url.startsWith('file:///')) {
            console.log('IFRAME ERROR: DETECTED FILE:/// URL, ATTEMPTING RECOVERY');
            const networkPath = url.replace('file:///', '');
            console.log('IFRAME ERROR: Extracted network path:', networkPath);
            recoveryUrl = `/plotly-chart-iframe/${encodeURIComponent(networkPath)}`;
            console.log('IFRAME ERROR: Recovery URL created:', recoveryUrl);
            
            // For file:/// URLs, we'll try automatic recovery
            console.log('IFRAME ERROR: ATTEMPTING AUTOMATIC RECOVERY FOR FILE:/// URL');
            iframe.src = recoveryUrl;
            console.log('IFRAME ERROR: Updated iframe src to use proxy. New src:', recoveryUrl);
            
            // Inform the user about the recovery attempt
            const container = iframe.parentNode;
            const loadingIndicator = container.querySelector('.loading-indicator');
            if (loadingIndicator) {
                loadingIndicator.innerHTML = `
                    <div class="alert alert-info">
                        <p><i class="bi bi-info-circle"></i> Attempting recovery from file:/// URL error...</p>
                        <p>Retrying with proxy URL.</p>
                    </div>
                `;
            }
            
            // Log the recovery attempt
            console.log('IFRAME ERROR: Automatic recovery initiated. Returning from handler.');
            return;
        }
        
        // If it's a direct network path not using the proxy, try to fix it
        else if (url.match(/^[a-zA-Z]:[/\\]/) || url.match(/^\/[a-zA-Z]:[/\\]/) || url.match(/^http:\/\/[^\/]+\/[a-zA-Z]:[/\\]/)) {
            console.log('IFRAME ERROR: DETECTED NETWORK PATH OR HTTP-PREFIXED NETWORK PATH');
            
            // Extract the network path portion
            let cleanPath = url;
            
            // Handle http://server/O:/ format
            if (url.match(/^http:\/\/[^\/]+\/[a-zA-Z]:[/\\]/)) {
                console.log('IFRAME ERROR: URL has format http://server/O:/...');
                const match = url.match(/\/([a-zA-Z]:[/\\][^"]+)/);
                if (match && match[1]) {
                    cleanPath = match[1];
                    console.log('IFRAME ERROR: Extracted network path from HTTP URL:', cleanPath);
                }
            }
            
            // Remove leading slash if present
            cleanPath = cleanPath.replace(/^\//, '');
            
            // Convert backslashes to forward slashes
            cleanPath = cleanPath.replace(/\\/g, '/');
            console.log('IFRAME ERROR: Normalized network path:', cleanPath);
            
            // Create recovery URL
            recoveryUrl = `/plotly-chart-iframe/${encodeURIComponent(cleanPath)}`;
            console.log('IFRAME ERROR: Recovery URL created:', recoveryUrl);
            
            // For network paths, we'll try automatic recovery too
            console.log('IFRAME ERROR: ATTEMPTING AUTOMATIC RECOVERY FOR NETWORK PATH');
            iframe.src = recoveryUrl;
            console.log('IFRAME ERROR: Updated iframe src to use proxy. New src:', recoveryUrl);
            
            // Inform the user about the recovery attempt
            const container = iframe.parentNode;
            const loadingIndicator = container.querySelector('.loading-indicator');
            if (loadingIndicator) {
                loadingIndicator.innerHTML = `
                    <div class="alert alert-info">
                        <p><i class="bi bi-info-circle"></i> Attempting recovery from network path error...</p>
                        <p>Retrying with proxy URL.</p>
                    </div>
                `;
            }
            
            // Log the recovery attempt
            console.log('IFRAME ERROR: Automatic recovery initiated. Returning from handler.');
            return;
        }
        
        // Create error display container
        console.log('IFRAME ERROR: Creating error display for URL:', url);
        const errorContainer = document.createElement('div');
        errorContainer.className = 'alert alert-danger mt-3';
        
        // Check if current user is admin
        const isAdmin = window.userInfo && window.userInfo.is_admin;
        
        // Add error information with more details
        let recoveryLink = '';
        
        // Only add recovery link if we have a valid recovery URL
        if (recoveryUrl && isAdmin) {
            recoveryLink = `<p>Try this recovery link: <a href="${recoveryUrl}" target="_blank">View with proxy</a></p>`;
        }
        
        // Basic error message for all users
        let errorHtml = `
            <h5><i class="bi bi-exclamation-triangle-fill"></i> Error Loading Chart</h5>
            <p>There was a problem loading the chart.</p>`;
            
        // Additional technical details only for admin users
        if (isAdmin) {
            errorHtml += `
            <div class="chart-debug small">
                <details open>
                    <summary>Technical Details</summary>
                    <p><strong>URL:</strong> ${url}</p>
                    <p><strong>URL Type:</strong> ${
                        url.startsWith('file:///') ? 'File Protocol URL' :
                        url.match(/^[a-zA-Z]:[/\\]/) ? 'Direct Network Path' :
                        url.match(/^http:\/\/[^\/]+\/[a-zA-Z]:[/\\]/) ? 'HTTP with Network Path' :
                        url.startsWith('http') ? 'Standard HTTP URL' : 'Unknown'
                    }</p>
                    <p><strong>Error:</strong> Browser cannot load this resource directly.</p>
                    <p>If this is a network path, make sure the server has access to this location.</p>
                    <p><button class="btn btn-sm btn-outline-primary try-proxy-btn">Try using proxy</button></p>
                    ${recoveryLink}
                </details>
            </div>`;
        }
        
        errorContainer.innerHTML = errorHtml;
        
        // Replace loading indicator with error
        const container = iframe.parentNode;
        container.querySelector('.loading-indicator').style.display = 'none';
        container.appendChild(errorContainer);
        console.log('IFRAME ERROR: Added error container to the DOM');
        
        // Add event listener to the recovery button for admin users
        if (isAdmin) {
            const recoveryBtn = errorContainer.querySelector('.try-proxy-btn');
            if (recoveryBtn) {
                recoveryBtn.addEventListener('click', function() {
                    console.log('IFRAME ERROR: Manual recovery button clicked');
                    let fixedUrl = url;
                    
                    // Handle different URL formats
                    if (url.startsWith('file:///')) {
                        fixedUrl = url.replace('file:///', '');
                        console.log('IFRAME ERROR: Removed file:/// prefix:', fixedUrl);
                    } else if (url.match(/^https?:\/\/[^\/]+\/[a-zA-Z]:[/\\]/)) {
                        const match = url.match(/\/([a-zA-Z]:[/\\][^"]+)/);
                        if (match && match[1]) {
                            fixedUrl = match[1].replace(/\\/g, '/');
                            console.log('IFRAME ERROR: Extracted network path from HTTP URL:', fixedUrl);
                        }
                    } else if (url.match(/^[a-zA-Z]:[/\\]/)) {
                        fixedUrl = url.replace(/\\/g, '/');
                        console.log('IFRAME ERROR: Converted backslashes to forward slashes:', fixedUrl);
                    }
                    
                    const proxyUrl = `/plotly-chart-iframe/${encodeURIComponent(fixedUrl)}`;
                    console.log('IFRAME ERROR: Manual recovery - will use URL:', proxyUrl);
                    
                    // Update the iframe src
                    iframe.src = proxyUrl;
                    console.log('IFRAME ERROR: Updated iframe src to:', proxyUrl);
                    
                    // Replace error message with recovery message
                    errorContainer.innerHTML = `
                        <div class="alert alert-info">
                            <p><i class="bi bi-info-circle"></i> Attempting recovery...</p>
                            <p>Using proxy URL: ${proxyUrl}</p>
                        </div>
                    `;
                });
                console.log('IFRAME ERROR: Added event listener to recovery button');
            }
        }
        
        console.log('==================== IFRAME ERROR HANDLER END ====================');
    }

    // Public API
    return {
        renderAll: renderAll,
        renderWidget: renderWidget,
        handleIframeError: handleIframeError,
        URLUtils: URLUtils
    };
})();

// Export the handleIframeError function to the global scope
window.handleIframeError = WidgetRenderer.handleIframeError; 
window.handleIframeError = WidgetRenderer.handleIframeError; 