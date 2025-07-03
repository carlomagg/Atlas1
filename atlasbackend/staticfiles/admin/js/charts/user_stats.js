// This file would typically fetch data from your Django backend
// but for now, we'll use sample data

// Sample user registration data
const userData = {
    labels: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'],
    datasets: [{
        label: 'New User Registrations',
        data: [65, 59, 80, 81, 56, 55],
        backgroundColor: 'rgba(54, 162, 235, 0.5)',
        borderColor: 'rgb(54, 162, 235)',
        borderWidth: 1
    }]
};

// Export the data for use in the dashboard
window.dashboardData = window.dashboardData || {};
window.dashboardData.userStats = userData; 