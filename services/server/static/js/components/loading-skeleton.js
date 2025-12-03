/**
 * Loading Skeleton - Display loading states for charts
 * Provides visual feedback while data is being fetched
 */

/**
 * Show a loading skeleton for a chart
 * @param {string|HTMLElement} element - Element ID or DOM element
 * @param {Object} options - Customization options
 */
function showChartSkeleton(element, options = {}) {
    const el = typeof element === 'string' ? document.getElementById(element) : element;
    if (!el) {
        console.error('Element not found for skeleton');
        return;
    }

    const barCount = options.barCount || 8;
    const heights = options.heights || [60, 80, 45, 90, 70, 85, 55, 75];

    el.innerHTML = `
    <div class="chart-skeleton" style="padding: 20px; height: 100%; display: flex; flex-direction: column;">
      <div class="skeleton-title" style="width: ${options.titleWidth || '40%'}; height: 20px; background: linear-gradient(90deg, rgba(255,255,255,0.05) 25%, rgba(255,255,255,0.1) 50%, rgba(255,255,255,0.05) 75%); background-size: 200% 100%; animation: shimmer 1.5s infinite; border-radius: 4px; margin-bottom: 20px;"></div>
      <div class="skeleton-bars" style="display: flex; align-items: flex-end; gap: ${options.gap || '10px'}; flex: 1;">
        ${heights.slice(0, barCount).map(h => `
          <div style="flex: 1; height: ${h}%; background: linear-gradient(90deg, rgba(255,255,255,0.05) 25%, rgba(255,255,255,0.1) 50%, rgba(255,255,255,0.05) 75%); background-size: 200% 100%; animation: shimmer 1.5s infinite; border-radius: 4px 4px 0 0;"></div>
        `).join('')}
      </div>
    </div>
  `;

    // Add shimmer animation if not already present
    if (!document.getElementById('skeleton-styles')) {
        const style = document.createElement('style');
        style.id = 'skeleton-styles';
        style.textContent = `
      @keyframes shimmer {
        0% { background-position: -200% 0; }
        100% { background-position: 200% 0; }
      }
    `;
        document.head.appendChild(style);
    }
}

/**
 * Show a loading skeleton for a table
 * @param {string|HTMLElement} element - Element ID or DOM element
 * @param {Object} options - Customization options
 */
function showTableSkeleton(element, options = {}) {
    const el = typeof element === 'string' ? document.getElementById(element) : element;
    if (!el) {
        console.error('Element not found for skeleton');
        return;
    }

    const rowCount = options.rowCount || 5;
    const colCount = options.colCount || 4;

    let html = '<div class="table-skeleton" style="padding: 12px;">';

    for (let i = 0; i < rowCount; i++) {
        html += '<div style="display: flex; gap: 12px; margin-bottom: 12px;">';
        for (let j = 0; j < colCount; j++) {
            const width = options.colWidths ? options.colWidths[j] : `${80 + Math.random() * 20}%`;
            html += `<div style="flex: 1; height: 16px; background: linear-gradient(90deg, rgba(255,255,255,0.05) 25%, rgba(255,255,255,0.1) 50%, rgba(255,255,255,0.05) 75%); background-size: 200% 100%; animation: shimmer 1.5s infinite; border-radius: 4px; width: ${width};"></div>`;
        }
        html += '</div>';
    }

    html += '</div>';
    el.innerHTML = html;
}

/**
 * Show a loading skeleton for a gauge chart
 * @param {string|HTMLElement} element - Element ID or DOM element
 */
function showGaugeSkeleton(element) {
    const el = typeof element === 'string' ? document.getElementById(element) : element;
    if (!el) {
        console.error('Element not found for skeleton');
        return;
    }

    el.innerHTML = `
    <div class="gauge-skeleton" style="display: flex; align-items: center; justify-content: center; height: 100%;">
      <div style="width: 120px; height: 120px; border-radius: 50%; border: 8px solid rgba(255,255,255,0.05); border-top-color: rgba(255,255,255,0.1); animation: spin 1s linear infinite;"></div>
    </div>
  `;

    // Add spin animation if not already present
    if (!document.getElementById('gauge-skeleton-styles')) {
        const style = document.createElement('style');
        style.id = 'gauge-skeleton-styles';
        style.textContent = `
      @keyframes spin {
        to { transform: rotate(360deg); }
      }
    `;
        document.head.appendChild(style);
    }
}

/**
 * Show a generic loading spinner
 * @param {string|HTMLElement} element - Element ID or DOM element
 * @param {string} message - Optional loading message
 */
function showLoadingSpinner(element, message = 'Loading...') {
    const el = typeof element === 'string' ? document.getElementById(element) : element;
    if (!el) {
        console.error('Element not found for spinner');
        return;
    }

    el.innerHTML = `
    <div class="loading-spinner" style="display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100%; gap: 16px;">
      <div style="width: 40px; height: 40px; border-radius: 50%; border: 4px solid rgba(99,102,241,0.2); border-top-color: #6366f1; animation: spin 0.8s linear infinite;"></div>
      <div style="color: #94a3b8; font-size: 0.9rem;">${message}</div>
    </div>
  `;
}

// Export functions
window.showChartSkeleton = showChartSkeleton;
window.showTableSkeleton = showTableSkeleton;
window.showGaugeSkeleton = showGaugeSkeleton;
window.showLoadingSpinner = showLoadingSpinner;
