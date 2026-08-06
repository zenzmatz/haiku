/**
 * Countdown Timer Manager
 */

class CountdownTimer {
    constructor() {
        this.overlay = document.getElementById('timer-overlay');
        this.timerText = document.getElementById('timer-text');
        this.timerBar = document.getElementById('timer-bar');
        this.timerBarContainer = document.querySelector('.timer-bar-container');
        this.ws = null;
        this.timerEntity = null;
        this.timerEndTime = null;
        this.timerDuration = null;
        this.updateInterval = null;
        this.barColor = '#4CAF50';
        this.textColor = '#FFFFFF';
        this.warningColor = '#FF5252';
        this.showTimerBar = false;
    }

    async init() {
        console.log('Initializing countdown timer...');
        
        try {
            // Load config
            const response = await fetch('/api/config');
            const config = await response.json();
            
            this.timerEntity = config.home_assistant.timer_entity;
            this.barColor = config.display.timer_bar_color || '#4CAF50';
            this.textColor = config.display.timer_text_color || '#FFFFFF';
            this.warningColor = config.display.timer_warning_color || '#FF5252';
            this.showTimerBar = config.display.show_timer_bar || false;
            
            // Apply colors to CSS variables
            document.documentElement.style.setProperty('--timer-bar-color', this.barColor);
            document.documentElement.style.setProperty('--timer-text-color', this.textColor);
            document.documentElement.style.setProperty('--timer-warning-color', this.warningColor);
            
            // Hide timer bar if disabled
            if (!this.showTimerBar && this.timerBarContainer) {
                this.timerBarContainer.style.display = 'none';
            }
            
            // Connect to WebSocket for real-time updates
            this.connectWebSocket();
            
            console.log('Countdown timer initialized');
        } catch (error) {
            console.error('Failed to initialize countdown timer:', error);
        }
    }

    connectWebSocket() {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${protocol}//${window.location.host}/ws`;
        
        console.log('Connecting to WebSocket:', wsUrl);
        
        this.ws = new WebSocket(wsUrl);
        
        this.ws.onopen = () => {
            console.log('WebSocket connected');
            // Send ping to keep connection alive
            setInterval(() => {
                if (this.ws.readyState === WebSocket.OPEN) {
                    this.ws.send('ping');
                }
            }, 30000);
        };
        
        this.ws.onmessage = (event) => {
            const data = JSON.parse(event.data);
            if (data.type === 'ha_update' && data.entity_id === this.timerEntity) {
                this.handleTimerUpdate(data.state);
            }
        };
        
        this.ws.onerror = (error) => {
            console.error('WebSocket error:', error);
        };
        
        this.ws.onclose = () => {
            console.log('WebSocket closed, reconnecting...');
            setTimeout(() => this.connectWebSocket(), 5000);
        };
    }

    handleTimerUpdate(state) {
        console.log('Timer state update:', state);
        
        if (state.state === 'active') {
            // Timer is running
            const finishesAt = state.attributes.finishes_at;
            const duration = state.attributes.duration;
            if (finishesAt) {
                this.timerEndTime = new Date(finishesAt);
                // Duration is in format like "0:05:00" (HH:MM:SS)
                if (duration) {
                    const parts = duration.split(':').map(p => parseInt(p));
                    this.timerDuration = parts[0] * 3600 + parts[1] * 60 + parts[2];
                }
                this.startCountdown();
            }
        } else if (state.state === 'idle' || state.state === 'paused') {
            // Timer is stopped or paused
            this.stopCountdown();
        }
    }

    startCountdown() {
        // Show overlay
        this.overlay.classList.remove('hidden');
        
        // Clear existing interval
        if (this.updateInterval) {
            clearInterval(this.updateInterval);
        }
        
        // Update countdown every second
        this.updateInterval = setInterval(() => {
            this.updateCountdown();
        }, 1000);
        
        // Update immediately
        this.updateCountdown();
        
        console.log('Countdown started');
    }

    stopCountdown() {
        // Hide overlay
        this.overlay.classList.add('hidden');
        
        // Clear interval
        if (this.updateInterval) {
            clearInterval(this.updateInterval);
            this.updateInterval = null;
        }
        
        console.log('Countdown stopped');
    }

    updateCountdown() {
        if (!this.timerEndTime) return;
        
        const now = new Date();
        const remaining = this.timerEndTime - now;
        
        if (remaining <= 0) {
            // Timer finished
            this.timerText.textContent = '00:00';
            this.updateProgressBar(0, 1);
            this.stopCountdown();
            return;
        }
        
        // Calculate minutes and seconds
        const totalSeconds = Math.floor(remaining / 1000);
        const minutes = Math.floor(totalSeconds / 60);
        const seconds = totalSeconds % 60;
        
        // Format time
        const timeStr = `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
        this.timerText.textContent = timeStr;
        
        // Update progress bar (inverted - empties as time runs out)
        if (this.timerDuration) {
            this.updateProgressBar(totalSeconds, this.timerDuration);
        }
        
        // Apply warning/critical classes
        this.timerText.classList.remove('warning', 'critical');
        this.timerBar.classList.remove('warning', 'critical');
        if (totalSeconds <= 10) {
            this.timerText.classList.add('critical');
            this.timerBar.classList.add('critical');
        } else if (totalSeconds <= 60) {
            this.timerText.classList.add('warning');
            this.timerBar.classList.add('warning');
        }
    }

    updateProgressBar(remaining, total) {
        // Update horizontal bar width based on remaining time
        const progress = (remaining / total) * 100;
        this.timerBar.style.width = `${progress}%`;
    }
}

// Initialize when page loads
const countdownTimer = new CountdownTimer();
document.addEventListener('DOMContentLoaded', () => {
    countdownTimer.init();
});

// Export for use by other modules
window.countdownTimer = countdownTimer;
