// This file would typically fetch data from your Django backend
// but for now, we'll use sample data

// Sample agent application data
const agentData = {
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

// Export the data for use in the dashboard
window.dashboardData = window.dashboardData || {};
window.dashboardData.agentStats = agentData; 