// Simple script to handle tab persistence
document.addEventListener('DOMContentLoaded', function() {
    // Activate the correct tab based on URL hash
    const hash = window.location.hash;
    if (hash) {
        const tabTrigger = new bootstrap.Tab(document.querySelector(`[data-bs-target="${hash}"]`));
        tabTrigger.show();
    }

    // Update URL hash when a tab is shown
    const tabEls = document.querySelectorAll('button[data-bs-toggle="tab"]');
    tabEls.forEach(tabEl => {
        tabEl.addEventListener('shown.bs.tab', function(event) {
            window.location.hash = event.target.getAttribute('data-bs-target');
        });
    });
});
