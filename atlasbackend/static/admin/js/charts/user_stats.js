// This file would typically fetch data from your Django backend
// but for now, we'll use sample data

// Sample user registration data
const userData = {
    labels: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'],
    datasets: [{
        label: 'New User Registrations',
        data: [65, 59, 80, 81, 56, 55],
        backgroundColor: 'rgba(54, 162, 235, 0.4)',  // Semi-transparent blue
        borderColor: 'rgb(54, 162, 235)',
        borderWidth: 2,
        pointBackgroundColor: 'rgb(54, 162, 235)',   // Blue points
        pointBorderColor: '#fff',                    // White border for points
        pointHoverBackgroundColor: '#fff',           // White on hover
        pointHoverBorderColor: 'rgb(54, 162, 235)',  // Blue border on hover
        pointRadius: 5,                              // Larger points
        pointHoverRadius: 7,                         // Even larger on hover
        tension: 0.3,                                // Curved lines
        fill: true                                   // Fill under the line
    }]
};

// Export the data for use in the dashboard
window.dashboardData = window.dashboardData || {};
window.dashboardData.userStats = userData; 