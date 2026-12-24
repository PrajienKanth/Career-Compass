document.addEventListener('DOMContentLoaded', function() {
    if (typeof Chart === 'undefined') { return; }  // Chart.js did not load (offline or blocked)
    // Progress Chart (Dashboard)
    const progressCtx = document.getElementById('progressChart');
    if (progressCtx) {
        const progressLabels = progressCtx.dataset.labels ? JSON.parse(progressCtx.dataset.labels) : [];
        const progressData = progressCtx.dataset.values ? JSON.parse(progressCtx.dataset.values) : [];
        
        new Chart(progressCtx, {
            type: 'bar',
            data: {
                labels: progressLabels,
                datasets: [{
                    label: 'Goal Progress',
                    data: progressData,
                    backgroundColor: 'rgba(111, 66, 193, 0.2)',
                    borderColor: '#6f42c1',
                    borderWidth: 2,
                    pointBackgroundColor: '#6f42c1',
                    pointBorderColor: '#fff',
                    pointHoverBackgroundColor: '#fff',
                    pointHoverBorderColor: '#6f42c1',
                    tension: 0.4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: {
                        beginAtZero: true,
                        max: 100,
                        title: {
                            display: true,
                            text: 'Completion (%)'
                        }
                    },
                    x: {
                        title: {
                            display: true,
                            text: 'Career Goals'
                        }
                    }
                },
                plugins: {
                    legend: {
                        display: false
                    },
                    tooltip: {
                        mode: 'index',
                        intersect: false
                    }
                }
            }
        });
    }

    // Course Completion Chart (Dashboard)
    const courseCompletionCtx = document.getElementById('courseCompletionChart');
    if (courseCompletionCtx) {
        const completed = parseInt(courseCompletionCtx.dataset.completed) || 0;
        const inProgress = parseInt(courseCompletionCtx.dataset.inProgress) || 0;
        const planned = parseInt(courseCompletionCtx.dataset.planned) || 0;
        
        new Chart(courseCompletionCtx, {
            type: 'pie',
            data: {
                labels: ['Completed', 'In Progress', 'Not Enrolled'],
                datasets: [{
                    data: [completed, inProgress, planned],
                    backgroundColor: ['#28a745', '#ffc107', '#e9ecef'],
                    borderWidth: 0
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom'
                    }
                }
            }
        });
    }
});
