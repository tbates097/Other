/**
 * utilities.js
 * 
 * Common utility functions for the dashboard builder application.
 * This includes UI helpers, message display, and other shared functionality.
 */

// URL handling utilities
const URLUtils = {
    // Fix URL protocol based on the current page protocol
    fixProtocol: function(url) {
        console.log('URLUtils.fixProtocol called with:', url);
        
        if (!url) return '';
        
        try {
            // Handle network paths (C:/ or other drive letter paths)
            if (url.match(/^[a-zA-Z]:[/\\]/)) {
                console.log('URLUtils: Detected network path, using proxy route');
                const normalizedPath = url.replace(/\\/g, '/');
                return `/plotly-chart-iframe/${encodeURIComponent(normalizedPath)}`;
            }
            
            // Handle file:/// URLs
            if (url.startsWith('file:///')) {
                console.log('URLUtils: Detected file:/// URL, converting to proxy route');
                const networkPath = url.replace('file:///', '');
                return `/plotly-chart-iframe/${encodeURIComponent(networkPath)}`;
            }
            
            // Handle http://server/O:/ format network paths
            if (url.match(/^https?:\/\/[^\/]+\/[a-zA-Z]:[/\\]/)) {
                console.log('URLUtils: Detected HTTP URL with embedded network path');
                const match = url.match(/\/([a-zA-Z]:[/\\][^"]+)/);
                if (match && match[1]) {
                    const networkPath = match[1].replace(/\\/g, '/');
                    console.log('URLUtils: Extracted network path:', networkPath);
                    return `/plotly-chart-iframe/${encodeURIComponent(networkPath)}`;
                }
            }
            
            // For development with localhost, we want to make sure URLs are relative
            if (url.startsWith('http:') || url.startsWith('https:')) {
                // Check if it's a local URL (same domain)
                const currentHost = window.location.host;
                const urlHost = new URL(url).host;
                
                if (urlHost === currentHost) {
                    console.log('URLUtils: Converting same-domain absolute URL to relative');
                    const relativePath = new URL(url).pathname;
                    return relativePath;
                }
            }

            // If it's just a relative URL starting with /, keep it as is
            if (url.startsWith('/')) {
                console.log('URLUtils: Using relative URL as-is');
                return url;
            }
            
            // If we get here and url doesn't have a protocol, add the current one
            if (!url.match(/^[a-zA-Z]+:\/\//) && !url.startsWith('/')) {
                console.log('URLUtils: Adding current protocol to URL');
                return `${window.location.protocol}//${url}`;
            }
            
            // Otherwise, return the original URL
            return url;
        } catch (error) {
            console.error('URLUtils: Error fixing URL protocol:', error);
            return url; // Return original on error
        }
    }
};

const Utilities = (function() {
    // Initialize utility functions
    function init() {
        console.log('Initializing Utilities module');
        setupGlobalFunctions();
    }
    
    // Setup global utility functions
    function setupGlobalFunctions() {
        // Make showMessage available globally
        window.showMessage = showMessage;
        
        // Make loadDashboard available globally
        window.loadDashboard = loadDashboard;
        
        // Make saveDashboard available globally
        window.saveDashboard = saveDashboard;
        
        // Make viewDashboard available globally
        window.viewDashboard = viewDashboard;
        
        // Set up navigation handlers
        setupNavigationHandlers();
    }
    
    // Set up navigation handlers for dashboard buttons
    function setupNavigationHandlers() {
        // View dashboard button
        const viewDashboardBtn = document.getElementById('view-dashboard-btn');
        if (viewDashboardBtn) {
            // Replace placeholder with actual ID if needed
            const dashboardId = document.querySelector('input[name="dashboard_id"]')?.value || '';
            if (dashboardId && viewDashboardBtn.dataset.viewUrl) {
                viewDashboardBtn.dataset.viewUrl = 
                    viewDashboardBtn.dataset.viewUrl.replace('__ID__', dashboardId);
            }
            viewDashboardBtn.addEventListener('click', viewDashboard);
        }
        
        // Convert remaining onclick handlers to event listeners for consistency
        const saveBtn = document.querySelector('.btn-primary[onclick="saveDashboard()"]');
        if (saveBtn) {
            saveBtn.removeAttribute('onclick');
            saveBtn.addEventListener('click', saveDashboard);
        }
        
        const addWidgetBtn = document.querySelector('.btn-success[onclick="openWidgetEditor(null)"]');
        if (addWidgetBtn) {
            addWidgetBtn.removeAttribute('onclick');
            addWidgetBtn.addEventListener('click', function() {
                window.openWidgetEditor(null);
            });
        }
    }
    
    // Navigate to view dashboard
    function viewDashboard() {
        const viewBtn = document.getElementById('view-dashboard-btn');
        const dashboardId = document.querySelector('input[name="dashboard_id"]')?.value || '';
        
        if (dashboardId && viewBtn.dataset.viewUrl) {
            // Navigate to the specific dashboard view
            window.location.href = viewBtn.dataset.viewUrl;
        } else if (viewBtn.dataset.indexUrl) {
            // Navigate to the dashboard index
            window.location.href = viewBtn.dataset.indexUrl;
        } else {
            // Fallback URLs if data attributes aren't available
            window.location.href = dashboardId ? `/dashboard/${dashboardId}` : '/';
        }
    }
    
    // Show a message to the user
    function showMessage(message, type = 'info', autoHide = true) {
        try {
            console.log(`[${type.toUpperCase()}] ${message}`);
            
            // Create message container if it doesn't exist
            let messageContainer = document.getElementById('message-container');
            if (!messageContainer) {
                messageContainer = document.createElement('div');
                messageContainer.id = 'message-container';
                messageContainer.style.position = 'fixed';
                messageContainer.style.top = '20px';
                messageContainer.style.right = '20px';
                messageContainer.style.zIndex = '9999';
                messageContainer.style.maxWidth = '400px';
                document.body.appendChild(messageContainer);
            }
            
            // Create message element
            const messageId = `message-${Date.now()}`;
            const messageElem = document.createElement('div');
            messageElem.id = messageId;
            messageElem.classList.add('alert', `alert-${type}`, 'alert-dismissible', 'fade', 'show', 'mb-3');
            messageElem.innerHTML = `
                ${message}
                <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
            `;
            
            // Add message to container
            messageContainer.appendChild(messageElem);
            
            // Auto-hide message after 5 seconds
            if (autoHide) {
                setTimeout(() => {
                    const msgElem = document.getElementById(messageId);
                    if (msgElem) {
                        msgElem.classList.remove('show');
                        setTimeout(() => {
                            msgElem.remove();
                        }, 150);
                    }
                }, 5000);
            }
            
            // Add click event to close button
            const closeBtn = messageElem.querySelector('.btn-close');
            if (closeBtn) {
                closeBtn.addEventListener('click', function() {
                    messageElem.classList.remove('show');
                    setTimeout(() => {
                        messageElem.remove();
                    }, 150);
                });
            }
        } catch (error) {
            console.error('Error showing message:', error);
            // Fallback to alert if there's an error
            alert(`${type.toUpperCase()}: ${message}`);
        }
    }
    
    // Load dashboard data from JSON
    function loadDashboard(dashboardJson) {
        try {
            if (!dashboardJson) {
                showMessage('No dashboard data provided', 'warning');
                return false;
            }
            
            console.log('Loading dashboard data:', dashboardJson);
            
            // Parse dashboard data
            let dashboardData;
            try {
                if (typeof dashboardJson === 'string') {
                    dashboardData = JSON.parse(dashboardJson);
                } else {
                    dashboardData = dashboardJson;
                }
            } catch (e) {
                console.error('Error parsing dashboard JSON:', e);
                showMessage('Error parsing dashboard data', 'danger');
                return false;
            }
            
            // Initialize dashboard state with the data
            DashboardState.init(dashboardData);
            
            // Update title and description fields if they exist
            const titleInput = document.getElementById('dashboard-title');
            if (titleInput && dashboardData.title) {
                titleInput.value = dashboardData.title;
            }
            
            const descInput = document.getElementById('dashboard-description');
            if (descInput && dashboardData.description) {
                descInput.value = dashboardData.description;
            }
            
            // Render the widgets
            WidgetRenderer.renderAll();
            
            showMessage('Dashboard loaded successfully', 'success');
            return true;
        } catch (error) {
            console.error('Error loading dashboard:', error);
            showMessage(`Error loading dashboard: ${error.message}`, 'danger');
            return false;
        }
    }
    
    // Save dashboard data
    function saveDashboard() {
        try {
            // Get dashboard title and description
            const title = document.getElementById('dashboard-title').value || 'Untitled Dashboard';
            const description = document.getElementById('dashboard-description').value || '';
            
            // Set dashboard title and description
            DashboardState.setTitle(title);
            DashboardState.setDescription(description);
            
            // Get dashboard data
            const dashboardData = DashboardState.getDashboardData();
            
            // Fix any network paths in Plotly chart widgets
            if (dashboardData.widgets && dashboardData.widgets.length > 0) {
                dashboardData.widgets = dashboardData.widgets.map(widget => {
                    if (widget.type === 'plotly-chart') {
                        // Check for url property (legacy)
                        if (widget.url && typeof widget.url === 'string' && widget.url.match(/^[a-zA-Z]:[/\\]/)) {
                            console.log('SAVE FIX: Converting legacy url property to chartUrl:', widget.url);
                            widget.chartUrl = widget.url;
                            delete widget.url; // Remove the old property
                        }
                        
                        // Ensure no direct network path is saved without being flagged
                        if (widget.chartUrl && typeof widget.chartUrl === 'string') {
                            // Fix Windows network paths (starting with drive letter)
                            if (widget.chartUrl.match(/^[a-zA-Z]:[/\\]/)) {
                                console.log('SAVE FIX: Flagging network path in chartUrl:', widget.chartUrl);
                                // Add a flag to indicate this is a network path (helps with rendering)
                                widget._isNetworkPath = true;
                                
                                // Normalize slashes to forward slashes
                                widget.chartUrl = widget.chartUrl.replace(/\\/g, '/');
                                console.log('SAVE FIX: Normalized path:', widget.chartUrl);
                            }
                            // Check if URL is already prefixed with http://localhost/
                            else if (widget.chartUrl.match(/^https?:\/\/[^\/]+\/[a-zA-Z]:[/\\]/)) {
                                // Extract the network path and save it properly
                                const match = widget.chartUrl.match(/\/([a-zA-Z]:[/\\][^"]+)/);
                                if (match && match[1]) {
                                    const networkPath = match[1].replace(/\\/g, '/');
                                    console.log('SAVE FIX: Extracted network path from URL:', networkPath);
                                    widget.chartUrl = networkPath;
                                    widget._isNetworkPath = true;
                                }
                            }
                            // Check if it's a file:/// URL
                            else if (widget.chartUrl.startsWith('file:///')) {
                                // Convert file:/// URL to a network path
                                const networkPath = widget.chartUrl.replace('file:///', '');
                                console.log('SAVE FIX: Converting file:/// URL to network path:', networkPath);
                                widget.chartUrl = networkPath;
                                widget._isNetworkPath = true;
                            }
                        }
                    }
                    return widget;
                });
            }
            
            // Convert to JSON
            const dashboardJson = JSON.stringify(dashboardData);
            
            console.log('Dashboard data to save:', dashboardData);
            
            // If we have a form, submit it
            const form = document.getElementById('dashboard-form');
            if (form) {
                const jsonInput = document.getElementById('dashboard-json');
                if (jsonInput) {
                    jsonInput.value = dashboardJson;
                } else {
                    console.error('Dashboard JSON input field not found');
                    showMessage('Error: Could not find the dashboard data field.', 'danger');
                    return false;
                }
                
                console.log('Submitting dashboard form');
                // Submit the form
                form.submit();
                showMessage('Saving dashboard...', 'info');
                return true;
            } else {
                console.warn('No dashboard form found for submission');
                showMessage('Error: Dashboard form not found.', 'danger');
                
                // If we don't have a form, return the JSON
                return dashboardJson;
            }
        } catch (error) {
            console.error('Error saving dashboard:', error);
            showMessage(`Error saving dashboard: ${error.message}`, 'danger');
            return false;
        }
    }
    
    // Debounce function to limit the rate at which a function can fire
    function debounce(func, wait = 300) {
        let timeout;
        
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    }
    
    // Format a date for display
    function formatDate(date) {
        if (!date) return '';
        
        if (typeof date === 'string') {
            date = new Date(date);
        }
        
        return new Intl.DateTimeFormat('en-US', {
            year: 'numeric',
            month: 'short',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
        }).format(date);
    }
    
    // Truncate a string to a maximum length and add ellipsis
    function truncateString(str, maxLength = 100) {
        if (!str) return '';
        if (str.length <= maxLength) return str;
        
        return str.substring(0, maxLength) + '...';
    }
    
    // Validate URL format
    function isValidUrl(url) {
        try {
            new URL(url);
            return true;
        } catch (e) {
            return false;
        }
    }
    
    // Escape HTML to prevent XSS
    function escapeHtml(html) {
        const div = document.createElement('div');
        div.textContent = html;
        return div.innerHTML;
    }
    
    // Generate a UUID for unique identifiers
    function generateUUID() {
        return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
            const r = Math.random() * 16 | 0;
            const v = c === 'x' ? r : (r & 0x3 | 0x8);
            return v.toString(16);
        });
    }
    
    // Simple hash function for strings
    function hashString(str) {
        let hash = 0;
        if (str.length === 0) return hash;
        
        for (let i = 0; i < str.length; i++) {
            const char = str.charCodeAt(i);
            hash = ((hash << 5) - hash) + char;
            hash = hash & hash; // Convert to 32bit integer
        }
        
        return hash;
    }
    
    // Public API
    return {
        init: init,
        showMessage: showMessage,
        loadDashboard: loadDashboard,
        saveDashboard: saveDashboard,
        debounce: debounce,
        formatDate: formatDate,
        truncateString: truncateString,
        isValidUrl: isValidUrl,
        escapeHtml: escapeHtml,
        generateUUID: generateUUID,
        hashString: hashString
    };
})();

// Auto-initialize when the document is ready
document.addEventListener('DOMContentLoaded', function() {
    Utilities.init();
}); 