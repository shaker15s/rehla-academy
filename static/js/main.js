document.addEventListener('DOMContentLoaded', function () {
    // Toggle comment reply forms
    const replyButtons = document.querySelectorAll('.reply-toggle');
    replyButtons.forEach(function (button) {
        button.addEventListener('click', function () {
            const targetId = button.getAttribute('data-target');
            const form = document.getElementById(targetId);
            if (form) {
                form.classList.toggle('hidden');
                if (!form.classList.contains('hidden')) {
                    const textarea = form.querySelector('textarea');
                    if (textarea) textarea.focus();
                }
            }
        });
    });

    // Highlight active nav link
    const currentPath = window.location.pathname;
    document.querySelectorAll('.nav-links a').forEach(function (link) {
        const href = link.getAttribute('href');
        if (href && currentPath.startsWith(href) && href !== '/') {
            link.classList.add('active');
        }
    });

    // Auto-hide flash messages after 4 seconds
    const alerts = document.querySelectorAll('.alert');
    if (alerts.length > 0) {
        setTimeout(function () {
            alerts.forEach(function (el) {
                el.style.opacity = '0';
                setTimeout(function () {
                    el.remove();
                }, 300);
            });
        }, 4000);
    }
});
