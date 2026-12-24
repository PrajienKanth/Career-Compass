// Career goal progress on the My Goals page
document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.progress-input').forEach(function (input) {
        input.addEventListener('change', function () {
            const goalId = this.dataset.goalId;
            const value = this.value;
            const bar = document.querySelector(`#progress-bar-${goalId}`);
            if (bar) {
                bar.style.width = `${value}%`;
                bar.setAttribute('aria-valuenow', value);
                document.querySelector(`#progress-text-${goalId}`).textContent = `${value}%`;
            }
            fetch(`/career-goal/${goalId}/progress`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': document.querySelector('meta[name="csrf-token"]').content
                },
                body: JSON.stringify({progress: value})
            })
            .then(response => { if (!response.ok) throw new Error(); })
            .catch(() => window.ccPopup('Progress was not saved. Please reload and try again.', 'error'));
        });
    });
});
