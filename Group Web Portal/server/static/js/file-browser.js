/**
 * file-browser.js
 * 
 * Handles file browsing functionality for selecting Plotly HTML files.
 * This module manages the file browser modal and directory navigation.
 */

const FileBrowser = (function() {
    // Private variables
    let apiUrl = '';
    let currentPath = '';
    let modalId = 'file-browser-modal';
    let selectedFile = null;
    let onFileSelectedCallback = null;
    
    // Initialize the file browser
    function init(config) {
        console.log('Initializing FileBrowser module');
        
        if (config) {
            apiUrl = config.apiUrl || '';
            currentPath = config.startPath || '/';
            modalId = config.modalId || 'file-browser-modal';
            onFileSelectedCallback = config.onFileSelected || null;
        }
        
        setupEventListeners();
    }
    
    // Set up event listeners
    function setupEventListeners() {
        // Browse button click
        const browseBtn = document.getElementById('browse-plotly-files');
        if (browseBtn) {
            browseBtn.addEventListener('click', openFileBrowser);
        }
        
        // File browser modal loaded event
        const fileBrowserModal = document.getElementById(modalId);
        if (fileBrowserModal) {
            fileBrowserModal.addEventListener('shown.bs.modal', function() {
                loadDirectoryContents(currentPath);
            });
        }
        
        // Parent directory button click
        const parentDirBtn = document.getElementById('parent-directory');
        if (parentDirBtn) {
            parentDirBtn.addEventListener('click', navigateToParent);
        }
        
        // Select file button click
        const selectFileBtn = document.getElementById('select-file');
        if (selectFileBtn) {
            selectFileBtn.addEventListener('click', confirmFileSelection);
        }
    }
    
    // Open the file browser modal
    function openFileBrowser() {
        console.log('Opening file browser');
        
        // Reset selected file
        selectedFile = null;
        document.getElementById('selected-file').value = '';
        document.getElementById('select-file').disabled = true;
        
        // Show the modal
        const modal = new bootstrap.Modal(document.getElementById(modalId));
        modal.show();
    }
    
    // Load directory contents
    function loadDirectoryContents(path) {
        console.log(`Loading directory contents for: ${path}`);
        currentPath = path;
        
        // Update the file list with loading indicator
        document.getElementById('file-list').innerHTML = `
            <tr>
                <td colspan="3" class="text-center">
                    <div class="spinner-border spinner-border-sm text-primary" role="status">
                        <span class="visually-hidden">Loading...</span>
                    </div>
                    Loading...
                </td>
            </tr>
        `;
        
        // Update breadcrumb
        updateBreadcrumb(path);
        
        // Fetch directory contents
        fetch(`${apiUrl}?path=${encodeURIComponent(path)}`)
            .then(response => {
                if (!response.ok) {
                    throw new Error(`HTTP error! Status: ${response.status}`);
                }
                return response.json();
            })
            .then(data => {
                renderFileList(data);
            })
            .catch(error => {
                console.error('Error loading directory contents:', error);
                document.getElementById('file-list').innerHTML = `
                    <tr>
                        <td colspan="3" class="text-center text-danger">
                            <i class="bi bi-exclamation-triangle"></i>
                            Error loading directory contents: ${error.message}
                        </td>
                    </tr>
                `;
            });
    }
    
    // Render the file list
    function renderFileList(data) {
        const fileList = document.getElementById('file-list');
        
        if (!data || !data.files || data.files.length === 0) {
            fileList.innerHTML = `
                <tr>
                    <td colspan="3" class="text-center">
                        <i class="bi bi-info-circle"></i>
                        No files or directories found
                    </td>
                </tr>
            `;
            return;
        }
        
        // Sort directories first, then files
        data.files.sort((a, b) => {
            if (a.is_dir && !b.is_dir) return -1;
            if (!a.is_dir && b.is_dir) return 1;
            return a.name.localeCompare(b.name);
        });
        
        // Build the file list HTML
        let html = '';
        
        data.files.forEach(file => {
            const icon = file.is_dir ? 
                '<i class="bi bi-folder-fill text-warning"></i>' : 
                '<i class="bi bi-file-earmark-text"></i>';
            
            const size = file.is_dir ? '-' : formatFileSize(file.size);
            
            html += `
                <tr data-path="${file.path}" data-is-dir="${file.is_dir}" class="file-row">
                    <td>${icon}</td>
                    <td>${file.name}</td>
                    <td>${size}</td>
                </tr>
            `;
        });
        
        fileList.innerHTML = html;
        
        // Add click event to rows
        document.querySelectorAll('#file-list .file-row').forEach(row => {
            row.addEventListener('click', handleFileRowClick);
        });
    }
    
    // Handle file row click
    function handleFileRowClick(event) {
        const row = event.currentTarget;
        const path = row.dataset.path;
        const isDir = row.dataset.isDir === 'true';
        
        if (isDir) {
            // Navigate to directory
            loadDirectoryContents(path);
        } else {
            // Select file
            selectFile(path, row);
        }
    }
    
    // Select a file
    function selectFile(path, row) {
        // Clear previous selection
        document.querySelectorAll('#file-list .file-row.table-primary').forEach(r => {
            r.classList.remove('table-primary');
        });
        
        // Highlight selected row
        if (row) {
            row.classList.add('table-primary');
        }
        
        // Update selected file
        selectedFile = path;
        document.getElementById('selected-file').value = path;
        document.getElementById('select-file').disabled = false;
    }
    
    // Navigate to parent directory
    function navigateToParent() {
        if (currentPath === '/') return;
        
        const parentPath = currentPath.substring(0, currentPath.lastIndexOf('/'));
        loadDirectoryContents(parentPath || '/');
    }
    
    // Update breadcrumb
    function updateBreadcrumb(path) {
        const breadcrumb = document.getElementById('directory-breadcrumb');
        const parts = path.split('/').filter(p => p);
        
        let html = `<li class="breadcrumb-item"><a href="#" data-path="/">Root</a></li>`;
        
        let currentPath = '';
        parts.forEach((part, index) => {
            currentPath += '/' + part;
            
            if (index === parts.length - 1) {
                html += `<li class="breadcrumb-item active" aria-current="page">${part}</li>`;
            } else {
                html += `<li class="breadcrumb-item"><a href="#" data-path="${currentPath}">${part}</a></li>`;
            }
        });
        
        breadcrumb.innerHTML = html;
        
        // Add click event to breadcrumb links
        document.querySelectorAll('#directory-breadcrumb a').forEach(link => {
            link.addEventListener('click', function(e) {
                e.preventDefault();
                loadDirectoryContents(this.dataset.path);
            });
        });
    }
    
    // Confirm file selection
    function confirmFileSelection() {
        if (!selectedFile) return;
        
        // Close the modal
        const modal = bootstrap.Modal.getInstance(document.getElementById(modalId));
        modal.hide();
        
        // Format the path properly before sending it to callback
        let formattedPath = selectedFile;
        
        // Check if it's a network path (starts with drive letter)
        if (formattedPath.match(/^[a-zA-Z]:[/\\]/)) {
            console.log('FILE BROWSER: Selected file is a network path', formattedPath);
            
            // Ensure we're using consistent slashes (forward slashes)
            formattedPath = formattedPath.replace(/\\/g, '/');
            
            console.log('FILE BROWSER: Formatted network path', formattedPath);
        }
        
        // Call the callback function with the formatted path
        if (typeof onFileSelectedCallback === 'function') {
            console.log('FILE BROWSER: Calling onFileSelected with path', formattedPath);
            onFileSelectedCallback(formattedPath);
        } else {
            console.warn('No callback function provided for file selection');
        }
    }
    
    // Format file size
    function formatFileSize(bytes) {
        if (bytes === 0) return '0 Bytes';
        
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }
    
    // Public API
    return {
        init: init,
        openFileBrowser: openFileBrowser,
        loadDirectoryContents: loadDirectoryContents
    };
})(); 