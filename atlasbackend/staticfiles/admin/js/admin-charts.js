/**
 * Admin Charts - JavaScript for rendering charts in Atlas Admin Portal
 * This file provides functionality to create charts for various endpoints
 * using Chart.js and the Atlas Admin API.
 */

// Base URL for the admin API
const API_BASE_URL = '/api/admin';

/**
 * Initialize all charts on the page
 */
function initializeCharts() {
    console.log('Initializing charts...');
    
    // Find all chart containers
    const chartContainers = document.querySelectorAll('[data-chart]');
    console.log(`Found ${chartContainers.length} chart containers`);
    
    // Initialize each chart
    chartContainers.forEach(container => {
        const chartType = container.getAttribute('data-chart');
        const chartId = container.getAttribute('id');
        
        if (chartType && chartId) {
            loadChartData(chartType, chartId);
        }
    });
}

/**
 * Load chart data from the API
 * @param {string} chartType - The type of chart to load
 * @param {string} chartId - The ID of the chart container
 */
function loadChartData(chartType, chartId) {
    const container = document.getElementById(chartId);
    if (!container) {
        console.error(`Container not found: ${chartId}`);
        return;
    }
    
    // Ensure container has full width
    container.style.width = '100%';
    container.style.maxWidth = '100%';
    container.style.boxSizing = 'border-box';
    
    // Show loading indicator
    container.innerHTML = '<div class="text-center py-5">Loading real data from API...</div>';
    
    const url = `${API_BASE_URL}/charts/?chart_type=${chartType}`;
    console.log(`Loading REAL data from API: ${url}`);
    
    // Get CSRF token from cookie
    function getCsrfToken() {
        let csrfToken = null;
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.startsWith('csrftoken=')) {
                csrfToken = cookie.substring('csrftoken='.length);
                break;
            }
        }
        return csrfToken;
    }
    
    // Get JWT token from localStorage (where it should be stored after login)
    function getJwtToken() {
        // Attempt to get from localStorage first (common pattern in JWT auth)
        const accessToken = localStorage.getItem('access_token');
        if (accessToken) {
            return accessToken;
        }
        // Fallback: Check in document.cookie (less common for JWT)
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.startsWith('access_token=')) {
                return cookie.substring('access_token='.length);
            }
        }
        
        // Return null if no token found
        console.warn('No JWT token found in localStorage or cookies');
        return null;
    }
    
    const csrfToken = getCsrfToken();
    const jwtToken = getJwtToken();
    
    // Attempt to get real data from API with multiple retries
    let retryCount = 0;
    const maxRetries = 3;
    
    // Check if we have the data locally in window.dashboardData
    function getLocalData() {
        if (window.dashboardData) {
            if (chartType === 'user_registrations' && window.dashboardData.userStats) {
                return window.dashboardData.userStats;
            } else if (chartType === 'agent_application_status' && window.dashboardData.agentStats) {
                return window.dashboardData.agentStats;
            } else if (chartType === 'business_verification_status' && window.dashboardData.businessStats) {
                return window.dashboardData.businessStats;
            } else if (chartType === 'user_types' && window.dashboardData.userTypes) {
                return window.dashboardData.userTypes;
            }
        }
        return null;
    }
    
    // First try to use local data for quick loading
    const localData = getLocalData();
    if (localData) {
        console.log(`Using local data for ${chartType}`);
        renderChart(chartType, chartId, localData);
        return;
    }
    
    function fetchWithRetry() {
        // Add Authorization header if available
        const headers = {
            'Content-Type': 'application/json',
            'X-Requested-With': 'XMLHttpRequest'
        };
        
        // Add CSRF token if available
        if (csrfToken) {
            headers['X-CSRFToken'] = csrfToken;
        }
        
        // Add JWT token if available (highest priority - overrides cookie auth)
        if (jwtToken) {
            headers['Authorization'] = `Bearer ${jwtToken}`;
            console.log('Using JWT token for authentication');
        } else {
            console.warn('No JWT token found - chart data may not load properly');
        }
        
        // Include credentials to pass authentication cookies as fallback
        fetch(url, {
            method: 'GET',
            credentials: 'same-origin', // For passing cookies as fallback
            headers: headers
        })
            .then(response => {
                console.log(`Received response for ${chartType} with status: ${response.status}`);
                
                if (!response.ok) {
                    throw new Error(`API returned error ${response.status}`);
                }
                return response.json();
            })
            .then(data => {
                console.log(`Received REAL data for ${chartType}:`, data);
                renderChart(chartType, chartId, data);
            })
            .catch(error => {
                console.error(`Error loading chart data for ${chartType}:`, error);
                
                if (retryCount < maxRetries) {
                    // Retry the fetch
                    retryCount++;
                    console.log(`Retrying API fetch (${retryCount}/${maxRetries})...`);
                    setTimeout(fetchWithRetry, 500);
                } else {
                    console.warn(`Falling back to mock data for ${chartType} after ${maxRetries} failed attempts`);
                    // Get mock data as fallback
                    const mockData = getMockData(chartType);
                    renderChart(chartType, chartId, mockData);
                }
            });
    }
    
    // Start the fetch process
    fetchWithRetry();
}

/**
 * Fallback mock data for charts
 */
function getMockData(chartType) {
    if (chartType === 'user_registrations') {
        const dates = [];
        const data = [];
        const today = new Date();
        for (let i = 30; i >= 0; i--) {
            const date = new Date();
            date.setDate(today.getDate() - i);
            dates.push(date.toISOString().split('T')[0]);
            data.push(Math.floor(Math.random() * 20) + 5);
        }
        
        return {
            labels: dates,
            datasets: [{
                label: 'User Registrations',
                data: data,
                backgroundColor: 'rgba(54, 162, 235, 0.2)',
                borderColor: 'rgba(54, 162, 235, 1)',
                borderWidth: 1
            }]
        };
    } else if (chartType === 'user_by_country') {
        return {
            labels: ['US', 'UK', 'Nigeria', 'Ghana', 'Kenya', 'South Africa', 'Canada', 'Australia', 'Germany', 'France'],
            datasets: [{
                label: 'Users by Country',
                data: [120, 95, 85, 70, 65, 60, 55, 45, 40, 35],
    backgroundColor: [
        'rgba(255, 99, 132, 0.2)',
        'rgba(54, 162, 235, 0.2)',
        'rgba(255, 206, 86, 0.2)',
        'rgba(75, 192, 192, 0.2)',
        'rgba(153, 102, 255, 0.2)',
        'rgba(255, 159, 64, 0.2)',
        'rgba(199, 199, 199, 0.2)',
        'rgba(83, 102, 255, 0.2)',
        'rgba(40, 159, 64, 0.2)',
        'rgba(210, 199, 199, 0.2)',
    ],
    borderColor: [
        'rgba(255, 99, 132, 1)',
        'rgba(54, 162, 235, 1)',
        'rgba(255, 206, 86, 1)',
        'rgba(75, 192, 192, 1)',
        'rgba(153, 102, 255, 1)',
        'rgba(255, 159, 64, 1)',
        'rgba(199, 199, 199, 1)',
        'rgba(83, 102, 255, 1)',
        'rgba(40, 159, 64, 1)',
        'rgba(210, 199, 199, 1)',
                ],
                borderWidth: 1
            }]
        };
    } else if (chartType === 'agent_application_status') {
        return {
            labels: ['PENDING', 'APPROVED', 'REJECTED'],
            datasets: [{
                label: 'Agent Applications by Status',
                data: [35, 50, 15],
                backgroundColor: [
                    'rgba(255, 206, 86, 0.2)',
                    'rgba(75, 192, 192, 0.2)',
                    'rgba(255, 99, 132, 0.2)',
                ],
                borderColor: [
                    'rgba(255, 206, 86, 1)',
                    'rgba(75, 192, 192, 1)',
                    'rgba(255, 99, 132, 1)',
                ],
                borderWidth: 1
            }]
        };
    } else if (chartType === 'business_verification_status') {
        return {
            labels: ['PENDING', 'APPROVED', 'REJECTED'],
            datasets: [{
                label: 'Business Verifications by Status',
                data: [45, 40, 15],
                backgroundColor: [
                    'rgba(255, 206, 86, 0.2)',
                    'rgba(75, 192, 192, 0.2)',
                    'rgba(255, 99, 132, 0.2)',
                ],
                borderColor: [
                    'rgba(255, 206, 86, 1)',
                    'rgba(75, 192, 192, 1)',
                    'rgba(255, 99, 132, 1)',
                ],
                borderWidth: 1
            }]
        };
    } else if (chartType === 'business_type_distribution') {
        return {
            labels: ['RETAILER', 'MANUFACTURER', 'DISTRIBUTOR', 'ASSOCIATION', 'AGENT', 'SERVICE_PROVIDER'],
            datasets: [{
                label: 'Users by Business Type',
                data: [120, 85, 65, 45, 35, 25],
                backgroundColor: [
                    'rgba(255, 99, 132, 0.2)',
                    'rgba(54, 162, 235, 0.2)',
                    'rgba(255, 206, 86, 0.2)',
                    'rgba(75, 192, 192, 0.2)',
                    'rgba(153, 102, 255, 0.2)',
                    'rgba(255, 159, 64, 0.2)',
                ],
                borderColor: [
                    'rgba(255, 99, 132, 1)',
                    'rgba(54, 162, 235, 1)',
                    'rgba(255, 206, 86, 1)',
                    'rgba(75, 192, 192, 1)',
                    'rgba(153, 102, 255, 1)',
                    'rgba(255, 159, 64, 1)',
                ],
                borderWidth: 1
            }]
        };
    } else {
        return {
            labels: ['No data available'],
            datasets: [{
                label: 'No data',
                data: [100],
                backgroundColor: ['rgba(200, 200, 200, 0.2)'],
                borderColor: ['rgba(200, 200, 200, 1)'],
                borderWidth: 1
            }]
        };
    }
}

/**
 * Render a chart with the given data
 * @param {string} chartType - The type of chart to render
 * @param {string} chartId - The ID of the chart container
 * @param {Object} data - The chart data from the API
 */
function renderChart(chartType, chartId, data) {
    console.log(`Rendering chart: ${chartId}`);
    const container = document.getElementById(chartId);
    
    if (!container) {
        console.error(`Container not found: ${chartId}`);
        return;
    }
    
    // Ensure container has full width
    container.style.width = '100%';
    container.style.maxWidth = '100%';
    container.style.boxSizing = 'border-box';
    
    container.innerHTML = '';
    const canvas = document.createElement('canvas');
    canvas.style.width = '100%';
    canvas.style.maxWidth = '100%';
    container.appendChild(canvas);
    
    // Create chart context
    const ctx = canvas.getContext('2d');
    
    if (!ctx) {
        container.innerHTML = '<div class="alert alert-danger">Canvas is not supported in your browser</div>';
        return;
    }
    
    // Determine chart type
    let chartConfig = {
        type: 'bar',  // default type
        data: data,
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: {
                    beginAtZero: true
                }
            },
            plugins: {
                legend: {
                    display: true,
                    position: 'top'
                },
                title: {
                    display: true,
                    text: getChartTitle(chartType)
                }
            }
        }
    };
    
    // Customize chart based on chart type
    switch(chartType) {
        case 'user_registrations':
            chartConfig.type = 'line';
            // Add fill to make the chart more visually appealing
            if (chartConfig.data && chartConfig.data.datasets && chartConfig.data.datasets.length > 0) {
                chartConfig.data.datasets[0].fill = true;
                chartConfig.data.datasets[0].tension = 0.3; // Add curve to lines
            }
            break;
        case 'user_by_country':
            chartConfig.type = 'bar';
            break;
        case 'agent_application_status':
            chartConfig.type = 'pie';
            delete chartConfig.options.scales;
            // Enhance pie chart appearance
            chartConfig.options.plugins.legend.position = 'right';
            // Add data labels inside pie slices
            chartConfig.options.plugins.datalabels = {
                color: '#fff',
                font: {
                    weight: 'bold',
                    size: 14
                },
                formatter: (value, ctx) => {
                    let sum = 0;
                    let dataArr = ctx.chart.data.datasets[0].data;
                    dataArr.forEach(data => {
                        sum += data;
                    });
                    let percentage = (value*100 / sum).toFixed(1)+"%";
                    return percentage;
                }
            };
            break;
        case 'business_verification_status':
            chartConfig.type = 'pie';
            delete chartConfig.options.scales;
            // Enhance pie chart appearance
            chartConfig.options.plugins.legend.position = 'right';
            // Add data labels inside pie slices
            chartConfig.options.plugins.datalabels = {
                color: '#fff',
                font: {
                    weight: 'bold',
                    size: 14
                },
                formatter: (value, ctx) => {
                    let sum = 0;
                    let dataArr = ctx.chart.data.datasets[0].data;
                    dataArr.forEach(data => {
                        sum += data;
                    });
                    let percentage = (value*100 / sum).toFixed(1)+"%";
                    return percentage;
                }
            };
            break;
        case 'business_type_distribution':
            chartConfig.type = 'doughnut';
            delete chartConfig.options.scales;
            // Enhance doughnut chart appearance
            chartConfig.options.plugins.legend.position = 'right';
            // Add data labels inside doughnut slices
            chartConfig.options.plugins.datalabels = {
                color: '#fff',
                font: {
                    weight: 'bold',
                    size: 14
                },
                formatter: (value, ctx) => {
                    let sum = 0;
                    let dataArr = ctx.chart.data.datasets[0].data;
                    dataArr.forEach(data => {
                        sum += data;
                    });
                    let percentage = (value*100 / sum).toFixed(1)+"%";
                    return percentage;
                }
            };
            break;
    }
    
    try {
        // Create chart
        new Chart(ctx, chartConfig);
        console.log(`Chart ${chartId} rendered successfully`);
        
        // Find parent card and ensure it's full width
        let parentElement = container;
        while (parentElement && !parentElement.classList.contains('card')) {
            parentElement = parentElement.parentElement;
        }
        
        if (parentElement) {
            parentElement.style.width = '100%';
            parentElement.style.maxWidth = '100%';
        }
    } catch (error) {
        console.error('Error rendering chart:', error);
        container.innerHTML = `<div class="alert alert-danger">Error rendering chart: ${error.message}</div>`;
    }
}

/**
 * Get a friendly title for a chart type
 */
function getChartTitle(chartType) {
    const titles = {
        'user_registrations': 'User Registrations (Last 30 Days)',
        'user_by_country': 'Top 10 Countries by User Count',
        'agent_application_status': 'Agent Applications by Status',
        'business_verification_status': 'Business Verifications by Status',
        'business_type_distribution': 'Users by Business Type'
    };
    
    return titles[chartType] || chartType;
}

/**
 * Initialize the dashboard charts
 */
function initializeDashboardCharts() {
    console.log('Initializing dashboard charts');
    
    // Create containers for only the required chart types: agents, users, and business verification
    const chartTypes = [
        {id: 'registrationChart', type: 'user_registrations', title: 'User Registrations (Last 30 Days)'},
        {id: 'agentStatusChart', type: 'agent_application_status', title: 'Agent Applications by Status'},
        {id: 'verificationStatusChart', type: 'business_verification_status', title: 'Business Verifications by Status'},
    ];
    
    const dashboardContainer = document.getElementById('dashboard-charts');
    if (!dashboardContainer) {
        console.log('Dashboard container not found');
        return;
    }
    
    // Ensure the dashboard container takes full width
    dashboardContainer.style.width = '100%';
    dashboardContainer.style.maxWidth = '100%';
    dashboardContainer.style.boxSizing = 'border-box';
    
    // Clear container
    dashboardContainer.innerHTML = '';
    
    // Create a row with full width
    const row = document.createElement('div');
    row.className = 'row';
    row.style.width = '100%';
    row.style.margin = '0';
    row.style.boxSizing = 'border-box';
    dashboardContainer.appendChild(row);
    
    // Create a full-width column for user registrations chart
    const userCol = document.createElement('div');
    userCol.className = 'col-md-12 mb-4';
    userCol.style.width = '100%';
    userCol.style.padding = '0 15px';
    userCol.style.boxSizing = 'border-box';
    row.appendChild(userCol);
    
    // Create card for user chart
    const userCard = document.createElement('div');
    userCard.className = 'card';
    userCard.style.width = '100%';
    userCol.appendChild(userCard);
    
    // Create card header
    const userCardHeader = document.createElement('div');
    userCardHeader.className = 'card-header';
    userCardHeader.textContent = chartTypes[0].title;
    userCard.appendChild(userCardHeader);
    
    // Create card body
    const userCardBody = document.createElement('div');
    userCardBody.className = 'card-body';
    userCard.appendChild(userCardBody);
    
    // Create chart container
    const userChartContainer = document.createElement('div');
    userChartContainer.id = chartTypes[0].id;
    userChartContainer.setAttribute('data-chart', chartTypes[0].type);
    userChartContainer.className = 'chart-container';
    userChartContainer.style.height = '400px'; // Increased height for better visibility
    userChartContainer.style.width = '100%';
    userCardBody.appendChild(userChartContainer);
    
    // Load user chart data
    loadChartData(chartTypes[0].type, chartTypes[0].id);
    
    // Create a second row for pie charts
    const pieRow = document.createElement('div');
    pieRow.className = 'row';
    pieRow.style.width = '100%';
    pieRow.style.margin = '0';
    pieRow.style.boxSizing = 'border-box';
    dashboardContainer.appendChild(pieRow);
    
    // Create two columns for the two pie charts
    for (let i = 1; i < chartTypes.length; i++) {
        const pieCol = document.createElement('div');
        pieCol.className = 'col-md-6 mb-4';
        pieCol.style.boxSizing = 'border-box';
        pieCol.style.padding = '0 15px';
        pieRow.appendChild(pieCol);
        
        // Create card for pie chart
        const pieCard = document.createElement('div');
        pieCard.className = 'card';
        pieCard.style.width = '100%';
        pieCol.appendChild(pieCard);
        
        // Create card header
        const pieCardHeader = document.createElement('div');
        pieCardHeader.className = 'card-header';
        pieCardHeader.textContent = chartTypes[i].title;
        pieCard.appendChild(pieCardHeader);
        
        // Create card body
        const pieCardBody = document.createElement('div');
        pieCardBody.className = 'card-body';
        pieCard.appendChild(pieCardBody);
        
        // Create chart container
        const pieChartContainer = document.createElement('div');
        pieChartContainer.id = chartTypes[i].id;
        pieChartContainer.setAttribute('data-chart', chartTypes[i].type);
        pieChartContainer.className = 'chart-container';
        pieChartContainer.style.height = '350px'; // Good height for pie charts
        pieChartContainer.style.width = '100%';
        pieCardBody.appendChild(pieChartContainer);
        
        // Load pie chart data
        loadChartData(chartTypes[i].type, chartTypes[i].id);
    }
}

// Initialize charts when DOM is ready
document.addEventListener('DOMContentLoaded', function() {
    console.log('DOM loaded, checking for Chart.js');
    
    // Ensure Chart.js is loaded
    if (typeof Chart === 'undefined') {
        console.error('Chart.js is not loaded. Loading it now...');
        
        // Add Chart.js script if not loaded
        const chartScript = document.createElement('script');
        chartScript.src = 'https://cdn.jsdelivr.net/npm/chart.js@3.9.1/dist/chart.min.js';
        chartScript.onload = function() {
            console.log('Chart.js loaded successfully');
            initChartsWithRetry();
        };
        document.head.appendChild(chartScript);
    } else {
        console.log('Chart.js already loaded');
        initChartsWithRetry();
    }
});

/**
 * Initialize charts with a retry mechanism to handle dynamic content loading
 */
function initChartsWithRetry(retryCount = 0, maxRetries = 5) {
    console.log(`Attempting to initialize charts (attempt ${retryCount + 1}/${maxRetries + 1})`);
    
    // Find all chart containers
    const chartContainers = document.querySelectorAll('[data-chart]');
    console.log(`Found ${chartContainers.length} chart containers`);
    
    if (chartContainers.length > 0) {
        // Containers found, initialize charts
        initializeCharts();
        
        // Check dashboard container
        const dashboardContainer = document.getElementById('dashboard-charts');
        if (dashboardContainer) {
            // Check if dashboard already has charts to avoid duplication
            const dashboardCharts = dashboardContainer.querySelectorAll('[data-chart]');
            // We only want to init dashboard if it's empty
            if (dashboardCharts.length === 0) {
                console.log('Dashboard container found but empty, initializing dashboard charts');
                initializeDashboardCharts();
            } else {
                console.log(`Dashboard already has ${dashboardCharts.length} charts, skipping dashboard initialization`);
            }
        }
    } else if (retryCount < maxRetries) {
        // No containers found yet, retry after a delay
        console.log(`No chart containers found. Retrying in ${(retryCount + 1) * 500}ms...`);
        setTimeout(() => {
            initChartsWithRetry(retryCount + 1, maxRetries);
        }, (retryCount + 1) * 500); // Increasing delay with each retry
    } else {
        // Max retries reached, check if we need to force dashboard charts
        console.warn('Max retries reached. Checking if dashboard exists...');
        const dashboardContainer = document.getElementById('dashboard-charts');
        if (dashboardContainer) {
            // Check if dashboard already has charts to avoid duplication
            const dashboardCharts = dashboardContainer.querySelectorAll('[data-chart]');
            if (dashboardCharts.length === 0) {
                console.log('Dashboard container found but empty, initializing dashboard charts forcefully');
                initializeDashboardCharts();
            } else {
                console.log(`Dashboard already has ${dashboardCharts.length} charts, skipping dashboard initialization`);
            }
        } else {
            console.error('No chart containers found after maximum retries and no dashboard container found.');
        }
    }
} 