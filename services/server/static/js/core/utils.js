/**
 * Utility functions for common operations
 */

/**
 * Format bytes to human-readable format
 * @param {number} bytes - Bytes value
 * @param {number} decimals - Number of decimal places
 */
function formatBytes(bytes, decimals = 2) {
    if (bytes === 0) return '0 Bytes';

    const k = 1024;
    const dm = decimals < 0 ? 0 : decimals;
    const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB'];

    const i = Math.floor(Math.log(bytes) / Math.log(k));

    return parseFloat((bytes / Math.pow(k, i)).toFixed(dm)) + ' ' + sizes[i];
}

/**
 * Format bits per second to human-readable format
 * @param {number} bps - Bits per second
 * @param {number} decimals - Number of decimal places
 */
function formatBps(bps, decimals = 2) {
    if (bps === 0) return '0 bps';

    const k = 1000;
    const dm = decimals < 0 ? 0 : decimals;
    const sizes = ['bps', 'Kbps', 'Mbps', 'Gbps', 'Tbps'];

    const i = Math.floor(Math.log(bps) / Math.log(k));

    return parseFloat((bps / Math.pow(k, i)).toFixed(dm)) + ' ' + sizes[i];
}

/**
 * Debounce function calls
 * @param {Function} func - Function to debounce
 * @param {number} wait - Wait time in milliseconds
 */
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

/**
 * Throttle function calls
 * @param {Function} func - Function to throttle
 * @param {number} limit - Time limit in milliseconds
 */
function throttle(func, limit) {
    let inThrottle;
    return function (...args) {
        if (!inThrottle) {
            func.apply(this, args);
            inThrottle = true;
            setTimeout(() => inThrottle = false, limit);
        }
    };
}

/**
 * Deep clone an object
 * @param {*} obj - Object to clone
 */
function deepClone(obj) {
    return JSON.parse(JSON.stringify(obj));
}

/**
 * Generate a random ID
 * @param {number} length - Length of ID
 */
function generateId(length = 8) {
    return Math.random().toString(36).substring(2, length + 2);
}

/**
 * Escape HTML to prevent XSS
 * @param {string} str - String to escape
 */
function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

/**
 * Format number with thousands separator
 * @param {number} num - Number to format
 */
function formatNumber(num) {
    return num.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',');
}

/**
 * Get color based on value and thresholds
 * @param {number} value - Value to check
 * @param {Object} thresholds - Threshold configuration
 */
function getColorByValue(value, thresholds = { low: 70, high: 90 }) {
    if (value < thresholds.low) return '#22c55e'; // green
    if (value < thresholds.high) return '#f59e0b'; // yellow
    return '#ef4444'; // red
}

/**
 * Parse query string parameters
 */
function getQueryParams() {
    const params = {};
    const queryString = window.location.search.substring(1);
    const pairs = queryString.split('&');

    pairs.forEach(pair => {
        const [key, value] = pair.split('=');
        if (key) {
            params[decodeURIComponent(key)] = decodeURIComponent(value || '');
        }
    });

    return params;
}

/**
 * Show toast notification
 * @param {string} message - Message to display
 * @param {string} type - Type: 'ok', 'err', 'info'
 * @param {number} duration - Duration in milliseconds
 */
function showToast(message, type = 'info', duration = 5000) {
    const container = document.getElementById('toasts');
    if (!container) {
        console.warn('Toast container not found');
        return;
    }

    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);

    // Animate in with GSAP if available
    if (typeof gsap !== 'undefined') {
        gsap.from(toast, {
            x: 100,
            opacity: 0,
            duration: 0.3,
            ease: 'back.out(1.7)'
        });

        // Auto-dismiss
        setTimeout(() => {
            gsap.to(toast, {
                opacity: 0,
                x: 100,
                duration: 0.3,
                onComplete: () => toast.remove()
            });
        }, duration);
    } else {
        // Fallback without animation
        setTimeout(() => {
            toast.style.opacity = '0';
            toast.style.transition = 'opacity 0.3s';
            setTimeout(() => toast.remove(), 300);
        }, duration);
    }
}

// Export utilities
window.utils = {
    formatBytes,
    formatBps,
    debounce,
    throttle,
    deepClone,
    generateId,
    escapeHtml,
    formatNumber,
    getColorByValue,
    getQueryParams,
    showToast
};
