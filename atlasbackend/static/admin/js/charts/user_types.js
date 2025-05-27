// This file would typically fetch data from your Django backend
// but for now, we'll use sample data

// Sample user types distribution data
const userTypesData = {
    labels: ['Regular Users', 'Admin Users', 'Active Agents', 'Inactive Agents'],
    datasets: [{
        label: 'User Distribution',
        data: [65, 15, 12, 8],
        backgroundColor: [
            'rgba(54, 162, 235, 0.8)',   // Brighter blue
            'rgba(255, 99, 132, 0.8)',   // Brighter red
            'rgba(75, 192, 192, 0.8)',   // Brighter teal
            'rgba(255, 159, 64, 0.8)'    // Brighter orange
        ],
        borderColor: [
            'rgb(54, 162, 235)',
            'rgb(255, 99, 132)',
            'rgb(75, 192, 192)',
            'rgb(255, 159, 64)'
        ],
        borderWidth: 2,
        hoverOffset: 15,    // Increase offset on hover for better UX
        hoverBorderWidth: 3 // Thicker border on hover
    }]
};

// Export the data for use in the dashboard
window.dashboardData = window.dashboardData || {};
window.dashboardData.userTypes = userTypesData; 