// Main JavaScript for Cinespa App

// Initialize tooltips
document.addEventListener('DOMContentLoaded', function() {
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    var tooltipList = tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
});

// SocketIO connection with error handling
let socket;
try {
    socket = io();
    
    // Listen for real-time updates
    socket.on('task_updated', function(data) {
        console.log('Task updated:', data);
        // You can add specific UI updates here
        // For example, refresh the task list
        if (window.loadTasks) {
            window.loadTasks();
        }
    });
    
    socket.on('connect', function() {
        console.log('Connected to server');
        hideConnectionError();
    });
    
    socket.on('disconnect', function() {
        console.log('Disconnected from server');
        showConnectionError('Connection lost. Reconnecting...');
    });
    
    socket.on('connect_error', function() {
        showConnectionError('Unable to connect to server. Please check your connection.');
    });
} catch (error) {
    console.error('SocketIO connection error:', error);
}

// Show loading indicator
function showLoading() {
    const loadingSpinner = document.getElementById('loading-overlay');
    if (loadingSpinner) {
        loadingSpinner.style.display = 'flex';
    }
}

// Hide loading indicator
function hideLoading() {
    const loadingSpinner = document.getElementById('loading-overlay');
    if (loadingSpinner) {
        loadingSpinner.style.display = 'none';
    }
}

// Show connection error
function showConnectionError(message) {
    // Remove existing connection errors
    const existingErrors = document.querySelectorAll('.connection-error');
    existingErrors.forEach(el => el.remove());
    
    const errorDiv = document.createElement('div');
    errorDiv.className = 'alert alert-warning alert-dismissible fade show position-fixed top-0 start-50 translate-middle-x m-3 connection-error';
    errorDiv.style.zIndex = '9999';
    errorDiv.innerHTML = `
        <i class="fas fa-exclamation-triangle me-2"></i>
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    document.body.appendChild(errorDiv);
}

// Hide connection error
function hideConnectionError() {
    const connectionErrors = document.querySelectorAll('.connection-error');
    connectionErrors.forEach(el => el.remove());
}

// Function to show notifications
function showNotification(message, type = 'info') {
    // Remove any existing notifications of the same type
    const existingNotifications = document.querySelectorAll(`.notification-${type}`);
    existingNotifications.forEach(el => el.remove());
    
    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type} alert-dismissible fade show position-fixed notification-${type}`;
    alertDiv.style.bottom = '20px';
    alertDiv.style.right = '20px';
    alertDiv.style.zIndex = '9999';
    alertDiv.style.maxWidth = '300px';
    alertDiv.innerHTML = `
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    
    document.body.appendChild(alertDiv);
    
    // Auto-dismiss after 5 seconds
    setTimeout(() => {
        if (alertDiv.parentNode) {
            alertDiv.parentNode.removeChild(alertDiv);
        }
    }, 5000);
}

// Fetch with timeout
async function fetchWithTimeout(url, options = {}, timeout = 10000) {
    const controller = new AbortController();
    const id = setTimeout(() => controller.abort(), timeout);
    
    try {
        const response = await fetch(url, {
            ...options,
            signal: controller.signal
        });
        clearTimeout(id);
        
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }
        
        return response;
    } catch (error) {
        clearTimeout(id);
        if (error.name === 'AbortError') {
            throw new Error('Request timed out');
        }
        throw error;
    }
}

// Form validation
function validateForm(formId) {
    const form = document.getElementById(formId);
    if (form) {
        form.addEventListener('submit', function(e) {
            let isValid = true;
            
            // Check required fields
            const requiredFields = form.querySelectorAll('[required]');
            requiredFields.forEach(field => {
                if (!field.value.trim()) {
                    field.classList.add('is-invalid');
                    isValid = false;
                } else {
                    field.classList.remove('is-invalid');
                }
            });
            
            if (!isValid) {
                e.preventDefault();
                showNotification('Please fill in all required fields', 'danger');
            }
        });
    }
}

// Initialize form validation for modals
document.addEventListener('DOMContentLoaded', function() {
    validateForm('addTaskForm');
    validateForm('editTaskForm');
});

// Theme toggle (light/dark mode)
function toggleTheme() {
    const body = document.body;
    body.classList.toggle('dark-mode');
    
    // Save preference to localStorage
    if (body.classList.contains('dark-mode')) {
        localStorage.setItem('theme', 'dark');
    } else {
        localStorage.setItem('theme', 'light');
    }
}

// Check for saved theme preference
document.addEventListener('DOMContentLoaded', function() {
    const savedTheme = localStorage.getItem('theme');
    if (savedTheme === 'dark') {
        document.body.classList.add('dark-mode');
    }
});

// Enhanced table functionality
function enhanceTable(tableId) {
    const table = document.getElementById(tableId);
    if (!table) return;
    
    // Add search functionality
    const searchInput = document.createElement('input');
    searchInput.type = 'text';
    searchInput.className = 'form-control mb-3';
    searchInput.placeholder = 'Search tasks...';
    searchInput.id = `${tableId}-search`;
    table.parentNode.insertBefore(searchInput, table);
    
    searchInput.addEventListener('keyup', function() {
        const searchTerm = this.value.toLowerCase();
        const rows = table.querySelectorAll('tbody tr');
        
        rows.forEach(row => {
            const text = row.textContent.toLowerCase();
            row.style.display = text.includes(searchTerm) ? '' : 'none';
        });
    });
}

// Initialize enhanced tables
document.addEventListener('DOMContentLoaded', function() {
    enhanceTable('tasks-table');
});

// Confirmation for delete actions
document.addEventListener('click', function(e) {
    if (e.target.closest('.delete-task')) {
        if (!confirm('Are you sure you want to delete this task?')) {
            e.preventDefault();
        }
    }
});

// Check if online
function isOnline() {
    return navigator.onLine;
}

// Handle online/offline events
window.addEventListener('online', function() {
    showNotification('You are back online!', 'success');
    // Reload data if needed
    if (window.loadTasks) {
        window.loadTasks();
    }
});

window.addEventListener('offline', function() {
    showNotification('You are offline. Some features may not work.', 'warning');
});

// Check backend health
async function checkBackendHealth() {
    try {
        const response = await fetchWithTimeout('/api/health', {}, 5000);
        if (!response.ok) {
            showNotification('Server connection unstable. Some features may not work.', 'warning');
        }
        return response.ok;
    } catch (error) {
        showNotification('Unable to connect to server. Please check your internet connection.', 'danger');
        return false;
    }
}

// Periodic health check
setInterval(checkBackendHealth, 30000); // Check every 30 seconds

// Simple in-memory cache
const cache = new Map();
const CACHE_DURATION = 5 * 60 * 1000; // 5 minutes

function getCached(key) {
    const item = cache.get(key);
    if (!item) return null;
    
    if (Date.now() - item.timestamp > CACHE_DURATION) {
        cache.delete(key);
        return null;
    }
    
    return item.data;
}

function setCached(key, data) {
    cache.set(key, {
        data: data,
        timestamp: Date.now()
    });
}

// Enhanced task loading with caching
async function loadTasks() {
    showLoading();
    
    try {
        const response = await fetchWithTimeout('/api/tasks');
        const tasks = await response.json();
        setCached('tasks', tasks);
        
        // Update UI with tasks
        const tasksTable = document.getElementById('tasks-table');
        if (tasksTable) {
            renderTasks(tasks);
        }
        
        hideLoading();
        return tasks;
    } catch (error) {
        console.error('Error loading tasks:', error);
        showNotification('Failed to load tasks. Please try again.', 'danger');
        hideLoading();
        throw error;
    }
}

// Render tasks to table
function renderTasks(tasks) {
    const tasksTable = document.getElementById('tasks-table');
    if (!tasksTable) return;
    
    const tbody = tasksTable.querySelector('tbody');
    if (!tbody) return;
    
    tbody.innerHTML = '';
    
    tasks.forEach(task => {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td>${escapeHtml(task.title)}</td>
            <td>${escapeHtml(task.project_id || 'N/A')}</td>
            <td>${escapeHtml(task.assigned_to || 'Unassigned')}</td>
            <td><span class="badge bg-${getStatusClass(task.status)}">${escapeHtml(task.status)}</span></td>
            <td><span class="badge bg-${getPriorityClass(task.priority)}">${escapeHtml(task.priority)}</span></td>
            <td>${escapeHtml(task.due_date)}</td>
            <td>
                <button class="btn btn-sm btn-outline-primary edit-task" data-id="${escapeHtml(task.id)}">
                    <i class="fas fa-edit"></i>
                </button>
                <button class="btn btn-sm btn-outline-danger delete-task" data-id="${escapeHtml(task.id)}">
                    <i class="fas fa-trash"></i>
                </button>
            </td>
        `;
        tbody.appendChild(row);
    });
    
    // Add event listeners
    document.querySelectorAll('.edit-task').forEach(button => {
        button.addEventListener('click', function() {
            const taskId = this.getAttribute('data-id');
            if (window.editTask) {
                window.editTask(taskId);
            }
        });
    });
    
    document.querySelectorAll('.delete-task').forEach(button => {
        button.addEventListener('click', function() {
            const taskId = this.getAttribute('data-id');
            if (confirm('Are you sure you want to delete this task?')) {
                if (window.deleteTask) {
                    window.deleteTask(taskId);
                }
            }
        });
    });
}

// Helper functions
function getStatusClass(status) {
    switch(status) {
        case 'Completed': return 'success';
        case 'In Progress': return 'warning';
        case 'To Do': return 'secondary';
        case 'Blocked': return 'danger';
        default: return 'secondary';
    }
}

function getPriorityClass(priority) {
    switch(priority) {
        case 'High': return 'danger';
        case 'Medium': return 'warning';
        case 'Low': return 'success';
        default: return 'secondary';
    }
}

function escapeHtml(text) {
    if (!text) return '';
    const map = {
        '&': '&amp;',
        '<': '<',
        '>': '>',
        '"': '&quot;',
        "'": '&#039;'
    };
    return text.toString().replace(/[&<>"']/g, function(m) { return map[m]; });
}

// Track page load performance
window.addEventListener('load', function() {
    setTimeout(function() {
        try {
            const perfData = performance.getEntriesByType('navigation')[0];
            if (perfData) {
                console.log('Page Load Time:', perfData.loadEventEnd - perfData.loadEventStart, 'ms');
            }
        } catch (error) {
            console.error('Performance tracking error:', error);
        }
    }, 0);
});

// Export functions for global access
window.showLoading = showLoading;
window.hideLoading = hideLoading;
window.showNotification = showNotification;
window.loadTasks = loadTasks;
window.fetchWithTimeout = fetchWithTimeout;