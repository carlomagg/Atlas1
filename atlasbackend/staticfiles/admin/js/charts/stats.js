// Load Chart.js if not already loaded
if (typeof Chart === 'undefined') {
    const script = document.createElement('script');
    script.src = 'https://cdnjs.cloudflare.com/ajax/libs/Chart.js/3.9.1/chart.min.js';
    script.integrity = 'sha512-ElRFoEQdI5Ht6kZvyzXhYG9NqjtkmlkfYk0wr6wHxU9JEHakS7UJZNeml5ALk+8IKlU6jDgMabC3vkumRokgJA==';
    script.crossOrigin = 'anonymous';
    script.referrerPolicy = 'no-referrer';
    document.head.appendChild(script);
    
    // Wait for Chart.js to load
    script.onload = function() {
        initializeCharts();
    };
} else {
    initializeCharts();
}

// Function to initialize all charts
function initializeCharts() {
    // Wait for DOM content to load
    document.addEventListener('DOMContentLoaded', function() {
        // Common chart options
        const commonOptions = {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'top',
                },
                title: {
                    display: true,
                    font: {
                        size: 16
                    }
                }
            }
        };
        
        // Initialize each chart if its element exists
        initializeUserRegistrationChart(commonOptions);
        initializeAgentApplicationChart(commonOptions);
        initializeUserTypesChart(commonOptions);
        initializeRecentActivityChart(commonOptions);
    });
}

// User Registration Chart
function initializeUserRegistrationChart(commonOptions) {
    const chartElement = document.getElementById('user-registration-chart');
    if (!chartElement) return;
    
    // Sample data - replace with actual data from your backend
    const data = {
        labels: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'],
        datasets: [{
            label: 'New User Registrations',
            data: [65, 59, 80, 81, 56, 55],
            backgroundColor: 'rgba(54, 162, 235, 0.5)',
            borderColor: 'rgb(54, 162, 235)',
            borderWidth: 1
        }]
    };
    
    // Create chart
    new Chart(chartElement, {
        type: 'bar',
        data: data,
        options: {
            ...commonOptions,
            plugins: {
                ...commonOptions.plugins,
                title: {
                    ...commonOptions.plugins.title,
                    text: 'Monthly User Registrations'
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: 'Number of Registrations'
                    }
                },
                x: {
                    title: {
                        display: true,
                        text: 'Month'
                    }
                }
            }
        }
    });
}

// Agent Application Chart
function initializeAgentApplicationChart(commonOptions) {
    const chartElement = document.getElementById('agent-application-chart');
    if (!chartElement) return;
    
    // Sample data - replace with actual data from your backend
    const data = {
        labels: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'],
        datasets: [
            {
                label: 'Submitted Applications',
                data: [12, 19, 13, 15, 22, 27],
                borderColor: 'rgb(75, 192, 192)',
                backgroundColor: 'rgba(75, 192, 192, 0.5)',
                tension: 0.1
            },
            {
                label: 'Approved Applications',
                data: [7, 11, 8, 9, 14, 17],
                borderColor: 'rgb(54, 162, 235)',
                backgroundColor: 'rgba(54, 162, 235, 0.5)',
                tension: 0.1
            },
            {
                label: 'Rejected Applications',
                data: [2, 3, 1, 2, 4, 3],
                borderColor: 'rgb(255, 99, 132)',
                backgroundColor: 'rgba(255, 99, 132, 0.5)',
                tension: 0.1
            }
        ]
    };
    
    // Create chart
    new Chart(chartElement, {
        type: 'line',
        data: data,
        options: {
            ...commonOptions,
            plugins: {
                ...commonOptions.plugins,
                title: {
                    ...commonOptions.plugins.title,
                    text: 'Agent Application Trends'
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: 'Number of Applications'
                    }
                },
                x: {
                    title: {
                        display: true,
                        text: 'Month'
                    }
                }
            }
        }
    });
}

// User Types Distribution Chart
function initializeUserTypesChart(commonOptions) {
    const chartElement = document.getElementById('user-types-chart');
    if (!chartElement) return;
    
    // Sample data - replace with actual data from your backend
    const data = {
        labels: ['Regular Users', 'Admin Users', 'Active Agents', 'Inactive Agents'],
        datasets: [{
            label: 'User Distribution',
            data: [65, 15, 12, 8],
            backgroundColor: [
                'rgba(54, 162, 235, 0.5)',
                'rgba(255, 99, 132, 0.5)',
                'rgba(75, 192, 192, 0.5)',
                'rgba(255, 159, 64, 0.5)'
            ],
            borderColor: [
                'rgb(54, 162, 235)',
                'rgb(255, 99, 132)',
                'rgb(75, 192, 192)',
                'rgb(255, 159, 64)'
            ],
            borderWidth: 1
        }]
    };
    
    // Create chart
    new Chart(chartElement, {
        type: 'pie',
        data: data,
        options: {
            ...commonOptions,
            plugins: {
                ...commonOptions.plugins,
                title: {
                    ...commonOptions.plugins.title,
                    text: 'User Type Distribution'
                }
            }
        }
    });
}

// Recent Activity Chart
function initializeRecentActivityChart(commonOptions) {
    const chartElement = document.getElementById('recent-activity-chart');
    if (!chartElement) return;
    
    // Sample data - replace with actual data from your backend
    const data = {
        labels: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
        datasets: [
            {
                label: 'Logins',
                data: [25, 32, 28, 35, 30, 15, 12],
                borderColor: 'rgb(75, 192, 192)',
                backgroundColor: 'rgba(75, 192, 192, 0.5)',
                tension: 0.1
            },
            {
                label: 'API Calls',
                data: [105, 120, 118, 130, 125, 85, 70],
                borderColor: 'rgb(153, 102, 255)',
                backgroundColor: 'rgba(153, 102, 255, 0.5)',
                tension: 0.1
            }
        ]
    };
    
    // Create chart
    new Chart(chartElement, {
        type: 'line',
        data: data,
        options: {
            ...commonOptions,
            plugins: {
                ...commonOptions.plugins,
                title: {
                    ...commonOptions.plugins.title,
                    text: 'Recent System Activity (Last Week)'
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: 'Number of Activities'
                    }
                },
                x: {
                    title: {
                        display: true,
                        text: 'Day'
                    }
                }
            }
        }
    });
} 