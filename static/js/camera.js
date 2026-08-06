/**
 * Camera Feed Manager
 */

class CameraFeed {
    constructor() {
        this.overlay = document.getElementById('camera-overlay');
        this.cameraImg = document.getElementById('camera-feed');
        this.ws = null;
        this.doorbellEntity = null;
        this.cameraEntity = null;
        this.displayDuration = 30000; // Default 30 seconds
        this.hideTimeout = null;
        this.refreshInterval = null;
        this.streamUrl = null;
        this.token = null;
    }

    async init() {
        console.log('Initializing camera feed...');
        
        try {
            // Load config
            const response = await fetch('/api/config');
            const config = await response.json();
            
            if (!config.display.show_camera) {
                console.log('Camera feed disabled in config');
                return;
            }
            
            this.doorbellEntity = config.home_assistant.doorbell_trigger;
            this.cameraEntity = config.home_assistant.camera_entity;
            this.displayDuration = config.display.camera_duration * 1000;
            
            // Get camera stream URL
            await this.loadStreamUrl();
            
            // Connect to WebSocket for real-time updates
            this.connectWebSocket();
            
            console.log('Camera feed initialized');
        } catch (error) {
            console.error('Failed to initialize camera feed:', error);
        }
    }

    async loadStreamUrl() {
        try {
            const response = await fetch('/api/camera/stream');
            if (response.ok) {
                const data = await response.json();
                this.streamUrl = data.url;
                console.log('Camera stream URL loaded');
            }
        } catch (error) {
            console.error('Failed to load camera stream URL:', error);
        }
    }

    connectWebSocket() {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${protocol}//${window.location.host}/ws`;
        
        console.log('Connecting to WebSocket for camera:', wsUrl);
        
        this.ws = new WebSocket(wsUrl);
        
        this.ws.onopen = () => {
            console.log('Camera WebSocket connected');
        };
        
        this.ws.onmessage = (event) => {
            const data = JSON.parse(event.data);
            if (data.type === 'ha_update' && data.entity_id === this.doorbellEntity) {
                this.handleDoorbellUpdate(data.state);
            }
        };
        
        this.ws.onerror = (error) => {
            console.error('Camera WebSocket error:', error);
        };
        
        this.ws.onclose = () => {
            console.log('Camera WebSocket closed, reconnecting...');
            setTimeout(() => this.connectWebSocket(), 5000);
        };
    }

    handleDoorbellUpdate(state) {
        console.log('Doorbell state update:', state);
        
        // Check if doorbell is pressed (state is 'on')
        if (state.state === 'on') {
            this.showCamera();
        }
    }

    showCamera() {
        if (!this.streamUrl) {
            console.warn('Camera stream URL not available');
            return;
        }
        
        console.log('Showing camera feed:', this.streamUrl);
        
        // Clear existing hide timeout
        if (this.hideTimeout) {
            clearTimeout(this.hideTimeout);
        }
        
        // Set camera source with timestamp to get fresh snapshot
        // Note: We can't set Authorization header on <img> tags
        // So we need to fetch the image and create a blob URL
        this.updateCameraImage();
        
        // Refresh the snapshot every 1 second while visible
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
        }
        
        this.refreshInterval = setInterval(() => {
            this.updateCameraImage();
        }, 1000);
        
        // Show overlay
        this.overlay.classList.remove('hidden');
        
        // Auto-hide after duration
        this.hideTimeout = setTimeout(() => {
            this.hideCamera();
        }, this.displayDuration);
    }

    async updateCameraImage() {
        try {
            // Use our backend proxy to avoid CORS issues
            const url = `/api/camera/snapshot?t=${Date.now()}`;
            
            console.log('Fetching camera image from backend proxy:', url);
            
            const response = await fetch(url);
            
            console.log('Camera fetch response:', response.status, response.statusText);
            
            if (response.ok) {
                const blob = await response.blob();
                const imageUrl = URL.createObjectURL(blob);
                
                console.log('Camera image loaded, blob URL:', imageUrl);
                
                // Revoke old blob URL if exists
                if (this.cameraImg.src.startsWith('blob:')) {
                    URL.revokeObjectURL(this.cameraImg.src);
                }
                
                this.cameraImg.src = imageUrl;
            } else {
                console.error('Camera fetch failed:', response.status, response.statusText);
                const text = await response.text();
                console.error('Response body:', text);
            }
        } catch (error) {
            console.error('Failed to update camera image:', error);
        }
    }

    hideCamera() {
        console.log('Hiding camera feed');
        
        // Stop refreshing
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
            this.refreshInterval = null;
        }
        
        // Hide overlay
        this.overlay.classList.add('hidden');
        
        // Revoke blob URL and clear camera source
        if (this.cameraImg.src.startsWith('blob:')) {
            URL.revokeObjectURL(this.cameraImg.src);
        }
        this.cameraImg.src = '';
        
        if (this.hideTimeout) {
            clearTimeout(this.hideTimeout);
            this.hideTimeout = null;
        }
    }
}

// Initialize when page loads
const cameraFeed = new CameraFeed();
document.addEventListener('DOMContentLoaded', () => {
    cameraFeed.init();
});

// Export for use by other modules
window.cameraFeed = cameraFeed;
