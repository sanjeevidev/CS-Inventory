// Main JavaScript for Inventory Management System

document.addEventListener('DOMContentLoaded', function() {
    // Initialize tooltips
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'))
    var tooltipList = tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl)
    })
    
    // Auto-dismiss alerts after 5 seconds
    const alerts = document.querySelectorAll('.alert')
    alerts.forEach(alert => {
        setTimeout(() => {
            const bsAlert = new bootstrap.Alert(alert)
            bsAlert.close()
        }, 5000)
    })
    
    // Confirm before delete actions
    const deleteForms = document.querySelectorAll('form[action*="delete"]')
    deleteForms.forEach(form => {
        form.addEventListener('submit', function(e) {
            if (!confirm('Are you sure you want to delete this item?')) {
                e.preventDefault()
            }
        })
    })

    // Removed this block to restrict auto search while typing 
    // // Enable live search
    // const searchInputs = document.querySelectorAll('input[type="search"]')
    // searchInputs.forEach(input => {
    //     input.addEventListener('input', debounce(function() {
    //         if (this.value.length > 2 || this.value.length === 0) {
    //             this.form.submit()
    //         }
    //     }, 1000))
    // })

    // Sidebar toggle functionality
    const sidebar = document.querySelector('.dashboard-sidebar');
    const sidebarToggle = document.querySelector('.sidebar-header .material-symbols-outlined');

    if (sidebar && sidebarToggle) {
        // Load collapsed state from localStorage
        const savedState = localStorage.getItem('sidebar-collapsed');
        if (savedState === 'true') {
            sidebar.classList.add('collapsed');
        }

        // Toggle and save state on click
        sidebarToggle.addEventListener('click', function() {
            sidebar.classList.toggle('collapsed');
            const isCollapsed = sidebar.classList.contains('collapsed');
            localStorage.setItem('sidebar-collapsed', isCollapsed);
        });
    }
    // if (sidebar && sidebarToggle) {
    //     sidebarToggle.addEventListener('click', function() {
    //         sidebar.classList.toggle('collapsed');
            
    //         // Save state in memory
    //         const isCollapsed = sidebar.classList.contains('collapsed');
    //         window.sidebarState = { collapsed: isCollapsed };
    //     });

    //     // Restore state on page load if it exists
    //     if (window.sidebarState && window.sidebarState.collapsed) {
    //         sidebar.classList.add('collapsed');
    //     }
    // }
})

// Debounce function to limit how often a function can run
function debounce(func, wait) {
    let timeout
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout)
            func.apply(this, args)
        }
        clearTimeout(timeout)
        timeout = setTimeout(later, wait)
    }
}

// Flash message utility
function showFlashMessage(message, category = 'info') {
    // Implementation for showing flash messages
    console.log(`[${category}] ${message}`)
}

// Handle active states in sidebar
document.addEventListener('DOMContentLoaded', function() {
    // Get current path and set active state
    const currentPath = window.location.pathname;
    const navItems = document.querySelectorAll('.nav-item');
    
    navItems.forEach(item => {
        const href = item.getAttribute('href');
        if (href === '/' && currentPath === '/') {
            item.classList.add('active');
        } else if (href !== '/' && currentPath.startsWith(href)) {
            item.classList.add('active');
        } else {
            item.classList.remove('active');
        }
    });
    
    // Update page title based on active nav item
    const activeNav = document.querySelector('.nav-item.active');
    if (activeNav) {
        const pageTitle = activeNav.querySelector('span:last-child').textContent;
        document.querySelector('.header-title').textContent = pageTitle;
    }
});