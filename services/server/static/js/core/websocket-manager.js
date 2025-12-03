/**
 * WebSocket Manager - Handles WebSocket connections with auto-reconnect
 * Provides centralized WebSocket management for real-time updates
 */

class WebSocketManager {
    constructor() {
        this.connections = new Map();
        this.reconnectAttempts = new Map();
        this.maxReconnectAttempts = 5;
        this.callbacks = new Map();
    }

    /**
     * Subscribe to a WebSocket channel
     * @param {string} channel - Channel name (e.g., 'metrics', 'actions')
     * @param {Function} callback - Callback function for messages
     * @param {Object} options - Additional options
     */
    subscribe(channel, callback, options = {}) {
        if (this.connections.has(channel)) {
            console.warn(`Already subscribed to ${channel}`);
            return;
        }

        this.callbacks.set(channel, callback);
        this._connect(channel, options);
    }

    /**
     * Internal connection method
     */
    _connect(channel, options = {}) {
        const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
        const ws = new WebSocket(`${protocol}//${location.host}/ws/${channel}`);

        ws.onopen = () => {
            console.log(`✓ WebSocket connected: ${channel}`);
            this.reconnectAttempts.set(channel, 0);
            if (options.onOpen) options.onOpen();
        };

        ws.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                const callback = this.callbacks.get(channel);
                if (callback) callback(data);
            } catch (e) {
                console.error(`Error parsing WebSocket message from ${channel}:`, e);
                // If not JSON, pass raw data
                const callback = this.callbacks.get(channel);
                if (callback) callback(event.data);
            }
        };

        ws.onerror = (error) => {
            console.error(`WebSocket error on ${channel}:`, error);
            if (options.onError) options.onError(error);
        };

        ws.onclose = () => {
            console.log(`WebSocket closed: ${channel}`);
            this.connections.delete(channel);

            // Attempt reconnection with exponential backoff
            const attempts = this.reconnectAttempts.get(channel) || 0;
            if (attempts < this.maxReconnectAttempts) {
                this.reconnectAttempts.set(channel, attempts + 1);
                const delay = Math.min(1000 * Math.pow(2, attempts), 30000);

                console.log(`Reconnecting to ${channel} in ${delay}ms (attempt ${attempts + 1}/${this.maxReconnectAttempts})`);

                setTimeout(() => {
                    this._connect(channel, options);
                }, delay);
            } else {
                console.error(`Max reconnection attempts reached for ${channel}`);
                if (options.onMaxReconnect) options.onMaxReconnect();
            }
        };

        this.connections.set(channel, ws);
    }

    /**
     * Unsubscribe from a channel
     * @param {string} channel - Channel name
     */
    unsubscribe(channel) {
        const ws = this.connections.get(channel);
        if (ws) {
            ws.close();
            this.connections.delete(channel);
            this.callbacks.delete(channel);
            this.reconnectAttempts.delete(channel);
            console.log(`Unsubscribed from ${channel}`);
        }
    }

    /**
     * Unsubscribe from all channels
     */
    unsubscribeAll() {
        this.connections.forEach((ws, channel) => {
            ws.close();
        });
        this.connections.clear();
        this.callbacks.clear();
        this.reconnectAttempts.clear();
        console.log('Unsubscribed from all channels');
    }

    /**
     * Send message to a channel
     * @param {string} channel - Channel name
     * @param {*} data - Data to send (will be JSON stringified)
     */
    send(channel, data) {
        const ws = this.connections.get(channel);
        if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send(typeof data === 'string' ? data : JSON.stringify(data));
        } else {
            console.warn(`Cannot send to ${channel}: connection not open`);
        }
    }

    /**
     * Check if connected to a channel
     * @param {string} channel - Channel name
     */
    isConnected(channel) {
        const ws = this.connections.get(channel);
        return ws && ws.readyState === WebSocket.OPEN;
    }
}

// Create global instance
window.wsManager = new WebSocketManager();

// Clean up on page unload
window.addEventListener('beforeunload', () => {
    window.wsManager.unsubscribeAll();
});
