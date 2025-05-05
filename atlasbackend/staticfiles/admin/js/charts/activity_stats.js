// This file would typically fetch data from your Django backend
// but for now, we'll use sample data

// Sample activity data for the last week
const activityData = {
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

// Export the data for use in the dashboard
window.dashboardData = window.dashboardData || {};
window.dashboardData.activityStats = activityData; 