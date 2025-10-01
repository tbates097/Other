// Updated JavaScript section for templates/index.html
// This includes the Automation1 Bridge Client integration

        let currentSONumber = '';
        let currentPlotFolder = '';

        // Automation1 Bridge Client
        class Automation1BridgeClient {
            constructor() {
                this.bridgeUrl = 'http://localhost:8080';
                this.isConnected = false;
                this.bridgeAvailable = false;
            }

            async checkBridgeHealth() {
                try {
                    const response = await fetch(`${this.bridgeUrl}/health`, {
                        method: 'GET',
                        mode: 'cors'
                    });
                    
                    if (response.ok) {
                        const data = await response.json();
                        this.bridgeAvailable = data.status === 'running';
                        console.log('🔗 Bridge health check:', data);
                        return data;
                    } else {
                        this.bridgeAvailable = false;
                        return null;
                    }
                } catch (error) {
                    console.log('🔌 Bridge service not available:', error.message);
                    this.bridgeAvailable = false;
                    return null;
                }
            }

            async connectToController() {
                try {
                    const response = await fetch(`${this.bridgeUrl}/connect`, {
                        method: 'POST',
                        mode: 'cors',
                        headers: {
                            'Content-Type': 'application/json',
                        }
                    });
                    
                    const data = await response.json();
                    
                    if (data.success) {
                        this.isConnected = true;
                        console.log('🎯 Connected to Automation1 controller');
                    }
                    
                    return data;
                } catch (error) {
                    return {
                        success: false,
                        error: `Bridge communication failed: ${error.message}`
                    };
                }
            }

            async uploadFiles(filePaths) {
                try {
                    const response = await fetch(`${this.bridgeUrl}/upload_files`, {
                        method: 'POST',
                        mode: 'cors',
                        headers: {
                            'Content-Type': 'application/json',
                        },
                        body: JSON.stringify({
                            file_paths: filePaths
                        })
                    });
                    
                    return await response.json();
                } catch (error) {
                    return {
                        success: false,
                        error: `File upload failed: ${error.message}`
                    };
                }
            }

            async launchStudio() {
                try {
                    const response = await fetch(`${this.bridgeUrl}/launch_studio`, {
                        method: 'POST',
                        mode: 'cors',
                        headers: {
                            'Content-Type': 'application/json',
                        }
                    });
                    
                    return await response.json();
                } catch (error) {
                    return {
                        success: false,
                        error: `Studio launch failed: ${error.message}`
                    };
                }
            }

            async cleanupFiles() {
                try {
                    const response = await fetch(`${this.bridgeUrl}/cleanup_files`, {
                        method: 'POST',
                        mode: 'cors',
                        headers: {
                            'Content-Type': 'application/json',
                        }
                    });
                    
                    return await response.json();
                } catch (error) {
                    return {
                        success: false,
                        error: `Cleanup failed: ${error.message}`
                    };
                }
            }
        }

        // Global bridge client instance
        const bridgeClient = new Automation1BridgeClient();

        // Bridge-enabled openInAutomation1 function
        async function openInAutomation1() {
            const btn = document.getElementById('openAutomation1Btn');
            const progressSection = document.getElementById('progressSection');
            const progressBar = document.getElementById('progressBar');
            const progressStatus = document.getElementById('progressStatus');
            
            // Check if elements exist (they might not when called from Review Files)
            if (!btn || !progressSection || !progressBar || !progressStatus) {
                console.error('Required UI elements not found for openInAutomation1');
                showErrorNotification('UI Error', 'Required interface elements not found. Please refresh the page.');
                return;
            }
            
            const originalText = btn.innerHTML;
            
            try {
                // Show progress section and disable button
                btn.disabled = true;
                btn.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i>Checking Bridge...';
                progressSection.style.display = 'block';
                
                // Step 1: Check if bridge service is available
                updateProgress(10, "Checking local Automation1 bridge service...");
                const healthCheck = await bridgeClient.checkBridgeHealth();
                
                if (!healthCheck || !bridgeClient.bridgeAvailable) {
                    throw new Error('Local Automation1 bridge service is not running. Please start the bridge service on your PC.');
                }
                
                if (!healthCheck.automation1_available) {
                    throw new Error('Automation1 API is not available on your PC. Please ensure Automation1 is properly installed.');
                }
                
                // Step 2: Get file paths from server
                updateProgress(20, "Getting file paths from server...");
                const serverResponse = await fetch('/api/get_file_paths', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    }
                });
                
                if (!serverResponse.ok) {
                    throw new Error('Failed to get file paths from server');
                }
                
                const serverData = await serverResponse.json();
                if (!serverData.success) {
                    throw new Error(serverData.error || 'Server failed to provide file paths');
                }
                
                const filePaths = serverData.file_paths;
                const datFiles = serverData.dat_files;
                
                // Step 3: Connect to local Automation1 controller
                updateProgress(40, "Connecting to Automation1 controller...");
                btn.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i>Connecting...';
                
                const connectResult = await bridgeClient.connectToController();
                if (!connectResult.success) {
                    throw new Error(connectResult.error);
                }
                
                // Step 4: Upload files to controller
                updateProgress(60, "Uploading DAT files to controller...");
                btn.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i>Uploading Files...';
                
                const uploadResult = await bridgeClient.uploadFiles(filePaths);
                if (!uploadResult.success) {
                    throw new Error(uploadResult.error);
                }
                
                // Step 5: Launch Automation1 Studio
                updateProgress(80, "Launching Automation1 Studio...");
                btn.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i>Launching Studio...';
                
                const launchResult = await bridgeClient.launchStudio();
                if (!launchResult.success) {
                    throw new Error(launchResult.error);
                }
                
                // Step 6: Show success and instructions
                updateProgress(100, "Automation1 workflow complete!");
                btn.innerHTML = '<i class="fas fa-check me-2"></i>Files Ready in Studio';
                btn.className = 'btn btn-success btn-lg';
                
                // Show instructions notification
                showInstructionsNotification(
                    `DAT files uploaded successfully! Automation1 Studio is now open.`,
                    {
                        files_uploaded: uploadResult.files || datFiles,
                        next_steps: [
                            '1. In Automation1 Studio, connect to your controller if not already connected',
                            '2. Navigate to Controller Files in the left sidebar',
                            '3. Double-click each DAT file to open it in Data Visualizer',
                            '4. Select "Data Visualizer - Visualize" when prompted',
                            '5. Analyze the performance plots',
                            '6. Submit your analysis below (Acceptable/Unacceptable)',
                            '7. Files will be cleaned up automatically after analysis submission'
                        ]
                    }
                );
                
            } catch (error) {
                // Show error state (only if elements exist)
                if (progressBar) {
                    progressBar.className = 'progress-bar bg-danger';
                    updateProgress(100, "Error occurred during automation");
                }
                
                if (btn) {
                    btn.innerHTML = '<i class="fas fa-exclamation-triangle me-2"></i>Error - Try Again';
                    btn.className = 'btn btn-aero-outline-danger btn-lg';
                }
                
                showErrorNotification('Automation1 Bridge Error', error.message);
                
                // Reset after delay (only if elements exist)
                if (btn && progressSection) {
                    setTimeout(() => {
                        resetAutomationButton(btn, originalText, progressSection);
                    }, 5000);
                }
            }
        }
        
        // Bridge-enabled cleanup function for analysis submission
        async function cleanupAutomation1Files() {
            try {
                if (bridgeClient.isConnected) {
                    console.log('🧹 Cleaning up DAT files from controller...');
                    const cleanupResult = await bridgeClient.cleanupFiles();
                    if (cleanupResult.success) {
                        console.log('✅ DAT file cleanup completed');
                    } else {
                        console.warn('⚠️ Cleanup warning:', cleanupResult.error);
                    }
                }
            } catch (error) {
                console.warn('⚠️ Cleanup error:', error.message);
            }
        }
