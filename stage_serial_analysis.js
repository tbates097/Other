// Function to run stage analysis
function runStageAnalysis(stageSerialNumber) {
    // Show loading indicator
    $('#loading-indicator').css('display', 'flex');
    
    // Make API call to get stage analysis data
    fetch('/api/stage-analysis', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({
            stage_serial_number: stageSerialNumber
        })
    })
    .then(response => {
        if (!response.ok) {
            return response.json().then(data => {
                throw new Error(data.error || 'Failed to get stage analysis data');
            });
        }
        return response.json();
    })
    .then(data => {
        // Hide loading indicator
        $('#loading-indicator').css('display', 'none');
        
        if (data.status === 'success') {
            // Show the stage analysis tab
            $('#stage-analysis-tab').show();
            $('#stage-analysis-tab-btn').tab('show');
            
            // Display the stage analysis results
            displayStageAnalysis(data.data, stageSerialNumber);
        } else {
            showNotification('Error getting stage analysis data', 'error');
        }
    })
    .catch(error => {
        // Hide loading indicator
        $('#loading-indicator').css('display', 'none');
        
        console.error('Error:', error);
        showNotification(error.message || 'Error getting stage analysis data', 'error');
    });
}

// Function to display stage analysis results
function displayStageAnalysis(data, stageSerialNumber) {
    // Create summary table
    const summaryTable = $('<table class="table table-striped table-bordered">');
    summaryTable.append(`
        <thead>
            <tr>
                <th>Test Type</th>
                <th>Count</th>
                <th>Mean</th>
                <th>Std Dev</th>
                <th>Min</th>
                <th>Max</th>
            </tr>
        </thead>
        <tbody>
        </tbody>
    `);
    
    // Add rows for each test type
    const tbody = summaryTable.find('tbody');
    for (const testName in data) {
        const testData = data[testName];
        const stats = testData.stats;
        
        tbody.append(`
            <tr>
                <td>${testName}</td>
                <td>${stats.count}</td>
                <td>${stats.mean.toFixed(4)}</td>
                <td>${stats.std_dev.toFixed(4)}</td>
                <td>${stats.min.toFixed(4)}</td>
                <td>${stats.max.toFixed(4)}</td>
            </tr>
        `);
    }
    
    // Clear and populate the summary table
    $('#stage-summary-table').empty().append(summaryTable);
    
    // Add Part Number information if available
    if (data.partNumber) {
        $('#stage-summary-table').before(`
            <div class="alert alert-info mb-3">
                <strong>Part Number:</strong> ${data.partNumber}
            </div>
        `);
    }
    
    // Clear existing tabs
    $('#stageTestTabs').empty();
    $('#stageTestTabContent').empty();
    
    // Create a tab for each test type
    let firstTab = true;
    for (const testName in data) {
        // Skip the partNumber property as it's not a test type
        if (testName === 'partNumber') continue;
        
        const testData = data[testName];
        const stats = testData.stats;
        
        // Create a safe ID for the tab
        const safeId = testName.replace(/\s+/g, '-').toLowerCase();
        
        // Add tab button
        $('#stageTestTabs').append(`
            <li class="nav-item" role="presentation">
                <button class="nav-link ${firstTab ? 'active' : ''}" 
                        id="tab-${safeId}" 
                        data-bs-toggle="tab" 
                        data-bs-target="#content-${safeId}" 
                        type="button" 
                        role="tab" 
                        aria-controls="content-${safeId}" 
                        aria-selected="${firstTab ? 'true' : 'false'}">
                    ${testName}
                </button>
            </li>
        `);
        
        // Add tab content with fixed width container
        $('#stageTestTabContent').append(`
            <div class="tab-pane fade ${firstTab ? 'show active' : ''}" 
                 id="content-${safeId}" 
                 role="tabpanel" 
                 aria-labelledby="tab-${safeId}">
                <div class="chart-container" style="height: 500px; width: 100%; position: relative;">
                    <div id="chart-${safeId}" style="height: 100%; width: 100%; position: absolute; top: 0; left: 0;"></div>
                </div>
            </div>
        `);
        
        // Create the plot for this test
        const traces = [];
        
        // Create sequential test numbers (1 to n)
        const testNumbers = Array.from({length: testData.values.length}, (_, i) => i + 1);
        
        // Add scatter plot for actual values
        traces.push({
            name: testName,
            x: testNumbers,
            y: testData.values,
            type: 'scatter',
            mode: 'markers',
            marker: {
                size: 8
            }
        });
        
        // Add lines for mean ± 2*std_dev
        const upperBound = testNumbers.map(() => stats.mean + 2 * stats.std_dev);
        const lowerBound = testNumbers.map(() => stats.mean - 2 * stats.std_dev);
        
        traces.push({
            name: 'Upper Bound',
            x: testNumbers,
            y: upperBound,
            type: 'scatter',
            mode: 'lines',
            line: {
                dash: 'dash',
                color: 'rgba(0,0,0,0.3)'
            },
            showlegend: false
        });
        
        traces.push({
            name: 'Lower Bound',
            x: testNumbers,
            y: lowerBound,
            type: 'scatter',
            mode: 'lines',
            line: {
                dash: 'dash',
                color: 'rgba(0,0,0,0.3)'
            },
            showlegend: false
        });
        
        // Create the layout with autosize and responsive settings
        const layout = {
            title: `${testName} Results for Stage Serial Number: ${stageSerialNumber}`,
            xaxis: {
                title: 'Test Number',
                tickmode: 'linear',
                tick0: 1,
                dtick: 1,
                range: [0.5, testData.values.length + 0.5],
                fixedrange: false
            },
            yaxis: {
                title: 'Value',
                fixedrange: false
            },
            legend: {
                orientation: 'h',
                y: -0.2
            },
            autosize: true,
            height: 500,
            width: null,
            margin: { l: 80, r: 80, t: 80, b: 80 },
            showlegend: true,
            hovermode: 'closest'
        };
        
        // Create the plot with responsive settings
        Plotly.newPlot(`chart-${safeId}`, traces, layout, {
            responsive: true,
            displayModeBar: true,
            displaylogo: false
        });
        
        // Force a resize after a short delay to ensure proper sizing
        setTimeout(() => {
            Plotly.Plots.resize(`chart-${safeId}`);
        }, 100);
        
        firstTab = false;
    }
    
    // Add event listener for tab changes to resize charts
    $('#stageTestTabs button').on('shown.bs.tab', function (e) {
        const targetId = $(e.target).attr('data-bs-target');
        const chartId = targetId.replace('#content-', 'chart-');
        setTimeout(() => {
            Plotly.Plots.resize(chartId);
        }, 100);
    });
}

// Function to update serial number filters
function updateSerialNumberFilters() {
    const filterType = $('#serial-filter-type').val();
    
    // Hide all filter inputs first
    $('.filter-input').hide();
    
    if (filterType === 'Stage Serial Number') {
        $('#stage-serial-filter').show();
        console.log('Showing stage serial filter');
    }
} 
function runStageAnalysis(stageSerialNumber) {
    // Show loading indicator
    $('#loading-indicator').css('display', 'flex');
    
    // Make API call to get stage analysis data
    fetch('/api/stage-analysis', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({
            stage_serial_number: stageSerialNumber
        })
    })
    .then(response => {
        if (!response.ok) {
            return response.json().then(data => {
                throw new Error(data.error || 'Failed to get stage analysis data');
            });
        }
        return response.json();
    })
    .then(data => {
        // Hide loading indicator
        $('#loading-indicator').css('display', 'none');
        
        if (data.status === 'success') {
            // Show the stage analysis tab
            $('#stage-analysis-tab').show();
            $('#stage-analysis-tab-btn').tab('show');
            
            // Display the stage analysis results
            displayStageAnalysis(data.data, stageSerialNumber);
        } else {
            showNotification('Error getting stage analysis data', 'error');
        }
    })
    .catch(error => {
        // Hide loading indicator
        $('#loading-indicator').css('display', 'none');
        
        console.error('Error:', error);
        showNotification(error.message || 'Error getting stage analysis data', 'error');
    });
}

// Function to display stage analysis results
function displayStageAnalysis(data, stageSerialNumber) {
    // Create summary table
    const summaryTable = $('<table class="table table-striped table-bordered">');
    summaryTable.append(`
        <thead>
            <tr>
                <th>Test Type</th>
                <th>Count</th>
                <th>Mean</th>
                <th>Std Dev</th>
                <th>Min</th>
                <th>Max</th>
            </tr>
        </thead>
        <tbody>
        </tbody>
    `);
    
    // Add rows for each test type
    const tbody = summaryTable.find('tbody');
    for (const testName in data) {
        const testData = data[testName];
        const stats = testData.stats;
        
        tbody.append(`
            <tr>
                <td>${testName}</td>
                <td>${stats.count}</td>
                <td>${stats.mean.toFixed(4)}</td>
                <td>${stats.std_dev.toFixed(4)}</td>
                <td>${stats.min.toFixed(4)}</td>
                <td>${stats.max.toFixed(4)}</td>
            </tr>
        `);
    }
    
    // Clear and populate the summary table
    $('#stage-summary-table').empty().append(summaryTable);
    
    // Add Part Number information if available
    if (data.partNumber) {
        $('#stage-summary-table').before(`
            <div class="alert alert-info mb-3">
                <strong>Part Number:</strong> ${data.partNumber}
            </div>
        `);
    }
    
    // Clear existing tabs
    $('#stageTestTabs').empty();
    $('#stageTestTabContent').empty();
    
    // Create a tab for each test type
    let firstTab = true;
    for (const testName in data) {
        // Skip the partNumber property as it's not a test type
        if (testName === 'partNumber') continue;
        
        const testData = data[testName];
        const stats = testData.stats;
        
        // Create a safe ID for the tab
        const safeId = testName.replace(/\s+/g, '-').toLowerCase();
        
        // Add tab button
        $('#stageTestTabs').append(`
            <li class="nav-item" role="presentation">
                <button class="nav-link ${firstTab ? 'active' : ''}" 
                        id="tab-${safeId}" 
                        data-bs-toggle="tab" 
                        data-bs-target="#content-${safeId}" 
                        type="button" 
                        role="tab" 
                        aria-controls="content-${safeId}" 
                        aria-selected="${firstTab ? 'true' : 'false'}">
                    ${testName}
                </button>
            </li>
        `);
        
        // Add tab content with fixed width container
        $('#stageTestTabContent').append(`
            <div class="tab-pane fade ${firstTab ? 'show active' : ''}" 
                 id="content-${safeId}" 
                 role="tabpanel" 
                 aria-labelledby="tab-${safeId}">
                <div class="chart-container" style="height: 500px; width: 100%; position: relative;">
                    <div id="chart-${safeId}" style="height: 100%; width: 100%; position: absolute; top: 0; left: 0;"></div>
                </div>
            </div>
        `);
        
        // Create the plot for this test
        const traces = [];
        
        // Create sequential test numbers (1 to n)
        const testNumbers = Array.from({length: testData.values.length}, (_, i) => i + 1);
        
        // Add scatter plot for actual values
        traces.push({
            name: testName,
            x: testNumbers,
            y: testData.values,
            type: 'scatter',
            mode: 'markers',
            marker: {
                size: 8
            }
        });
        
        // Add lines for mean ± 2*std_dev
        const upperBound = testNumbers.map(() => stats.mean + 2 * stats.std_dev);
        const lowerBound = testNumbers.map(() => stats.mean - 2 * stats.std_dev);
        
        traces.push({
            name: 'Upper Bound',
            x: testNumbers,
            y: upperBound,
            type: 'scatter',
            mode: 'lines',
            line: {
                dash: 'dash',
                color: 'rgba(0,0,0,0.3)'
            },
            showlegend: false
        });
        
        traces.push({
            name: 'Lower Bound',
            x: testNumbers,
            y: lowerBound,
            type: 'scatter',
            mode: 'lines',
            line: {
                dash: 'dash',
                color: 'rgba(0,0,0,0.3)'
            },
            showlegend: false
        });
        
        // Create the layout with autosize and responsive settings
        const layout = {
            title: `${testName} Results for Stage Serial Number: ${stageSerialNumber}`,
            xaxis: {
                title: 'Test Number',
                tickmode: 'linear',
                tick0: 1,
                dtick: 1,
                range: [0.5, testData.values.length + 0.5],
                fixedrange: false
            },
            yaxis: {
                title: 'Value',
                fixedrange: false
            },
            legend: {
                orientation: 'h',
                y: -0.2
            },
            autosize: true,
            height: 500,
            width: null,
            margin: { l: 80, r: 80, t: 80, b: 80 },
            showlegend: true,
            hovermode: 'closest'
        };
        
        // Create the plot with responsive settings
        Plotly.newPlot(`chart-${safeId}`, traces, layout, {
            responsive: true,
            displayModeBar: true,
            displaylogo: false
        });
        
        // Force a resize after a short delay to ensure proper sizing
        setTimeout(() => {
            Plotly.Plots.resize(`chart-${safeId}`);
        }, 100);
        
        firstTab = false;
    }
    
    // Add event listener for tab changes to resize charts
    $('#stageTestTabs button').on('shown.bs.tab', function (e) {
        const targetId = $(e.target).attr('data-bs-target');
        const chartId = targetId.replace('#content-', 'chart-');
        setTimeout(() => {
            Plotly.Plots.resize(chartId);
        }, 100);
    });
}

// Function to update serial number filters
function updateSerialNumberFilters() {
    const filterType = $('#serial-filter-type').val();
    
    // Hide all filter inputs first
    $('.filter-input').hide();
    
    if (filterType === 'Stage Serial Number') {
        $('#stage-serial-filter').show();
        console.log('Showing stage serial filter');
    }
} 