/**
 * Slideshow Manager
 */

class Slideshow {
    constructor() {
        this.currentImg = document.getElementById('current-image');
        this.nextImg = document.getElementById('next-image');
        this.currentBg = document.getElementById('current-bg');
        this.nextBg = document.getElementById('next-bg');
        this.loading = document.getElementById('loading');
        this.interval = 30000; // Default 30 seconds
        this.transition = 'fade';
        this.backgroundStyle = 'blur';
        this.intervalId = null;
        this.isTransitioning = false;
        this.useCurrentSlot = true; // Track which slot is currently visible
        this.lastImageShownAt = Date.now();
        this.watchdogId = null;
        
        this.config = null;
    }

    async init() {
        console.log('Initializing slideshow...');
        
        try {
            // Fetch configuration
            await this.loadConfig();
            
            // Load first image
            await this.loadNextImage();
            this.loading.classList.add('hidden');
            
            // Start slideshow
            this.start();
            
            console.log('Slideshow initialized');
        } catch (error) {
            console.error('Failed to initialize slideshow:', error);
            this.showError('Failed to load slideshow. Retrying...');
            setTimeout(() => this.init(), 15000);
        }
    }

    startWatchdog() {
        if (this.watchdogId) return;
        // Kiosk has no operator: reload the page if images stop changing.
        this.watchdogId = setInterval(() => {
            const maxStall = Math.max(this.interval * 3, 5 * 60 * 1000);
            if (Date.now() - this.lastImageShownAt > maxStall) {
                console.warn('No new image for too long, reloading page');
                window.location.reload();
            }
        }, 60 * 1000);
    }

    async loadConfig() {
        const response = await fetch('/api/config');
        if (!response.ok) {
            throw new Error('Failed to load configuration');
        }
        this.config = await response.json();
        this.interval = this.config.slideshow.interval * 1000;
        this.transition = this.config.slideshow.transition;
        this.backgroundStyle = this.config.slideshow.background_style || 'blur';
    }

    async loadNextImage() {
        if (this.isTransitioning) return;
        
        try {
            const response = await fetch('/api/images/next', { cache: 'no-store' });
            if (!response.ok) {
                throw new Error('Failed to fetch image');
            }
            
            const blob = await response.blob();
            const imageUrl = URL.createObjectURL(blob);
            
            // Preload image before showing
            const img = new Image();
            img.onload = () => {
                this.showImage(imageUrl);
            };
            img.onerror = () => {
                console.error('Failed to load image');
                URL.revokeObjectURL(imageUrl);
                // Try next image after a delay
                setTimeout(() => this.loadNextImage(), 5000);
            };
            img.src = imageUrl;
            
        } catch (error) {
            console.error('Error loading image:', error);
            setTimeout(() => this.loadNextImage(), 5000);
        }
    }

    showImage(imageUrl) {
        if (this.isTransitioning) return;
        this.isTransitioning = true;

        // Use state variable to determine which slot to use (alternate between them)
        let targetImg, targetBg, sourceImg, sourceBg;
        
        if (this.useCurrentSlot) {
            // Show in "current" slot, hide "next" slot
            targetImg = this.currentImg;
            targetBg = this.currentBg;
            sourceImg = this.nextImg;
            sourceBg = this.nextBg;
        } else {
            // Show in "next" slot, hide "current" slot
            targetImg = this.nextImg;
            targetBg = this.nextBg;
            sourceImg = this.currentImg;
            sourceBg = this.currentBg;
        }

        // Toggle for next transition
        this.useCurrentSlot = !this.useCurrentSlot;
        this.lastImageShownAt = Date.now();

        // Set the NEW content on target elements
        // (target should already be hidden from previous transition cleanup)
        targetImg.src = imageUrl;
        
        // Set background on target - THIS IS THE NEW IMAGE
        if (this.backgroundStyle === 'blur') {
            targetBg.style.backgroundImage = `url(${imageUrl})`;
        } else {
            targetBg.style.backgroundImage = '';
        }
        
        // Small delay to ensure image src is set before starting transition
        requestAnimationFrame(() => {
            this.fadeTransition(sourceImg, targetImg, sourceBg, targetBg);
        });
    }

    fadeTransition(sourceImg, targetImg, sourceBg, targetBg) {
        // Step 1: Prepare target elements (new image/bg) - invisible but ready
        targetImg.classList.remove('hidden');
        targetImg.style.opacity = '0';
        targetBg.classList.remove('hidden');
        targetBg.style.opacity = '0';
        
        // Force reflow to ensure opacity is applied
        targetImg.offsetHeight;
        
        // Step 2: Fade OUT source, fade IN target simultaneously
        sourceImg.style.opacity = '0';
        sourceBg.style.opacity = '0';
        targetImg.style.opacity = '1';
        targetBg.style.opacity = '1';
        
        // Step 3: After fade completes, clean up source elements
        setTimeout(() => {
            // Hide source elements
            sourceImg.classList.add('hidden');
            sourceBg.classList.add('hidden');
            
            // Revoke the old blob before clearing src, otherwise it leaks
            const oldSrc = sourceImg.getAttribute('src') || '';
            if (oldSrc.startsWith('blob:')) {
                URL.revokeObjectURL(oldSrc);
            }
            
            // Clear old content to prevent ghosting on next reuse
            sourceImg.removeAttribute('src');
            sourceBg.style.backgroundImage = '';
            
            // Reset opacity for next transition
            sourceImg.style.opacity = '1';
            sourceBg.style.opacity = '1';
            
            this.isTransitioning = false;
        }, 800); // Match CSS transition time
    }

    slideTransition(sourceImg, targetImg, sourceBg, targetBg) {
        // Simple fade transition for now
        // Could implement slide left/right in future
        this.fadeTransition(sourceImg, targetImg, sourceBg, targetBg);
    }

    start() {
        if (this.intervalId) {
            clearInterval(this.intervalId);
        }
        
        this.intervalId = setInterval(() => {
            this.loadNextImage();
        }, this.interval);
        this.startWatchdog();
        
        console.log(`Slideshow started with ${this.interval}ms interval`);
    }

    stop() {
        if (this.intervalId) {
            clearInterval(this.intervalId);
            this.intervalId = null;
        }
        console.log('Slideshow stopped');
    }

    showError(message) {
        this.loading.classList.remove('hidden');
        this.loading.querySelector('p').textContent = message;
        this.loading.querySelector('.spinner').style.display = 'none';
    }
}

// Initialize slideshow when page loads
const slideshow = new Slideshow();
document.addEventListener('DOMContentLoaded', () => {
    slideshow.init();
});

// Export for use by other modules
window.slideshow = slideshow;
