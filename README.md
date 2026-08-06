# HAIKU
## Home Assistant Immich Kiosk Unified

A smart photo frame application that displays an Immich slideshow with Home Assistant integration for countdown timers and camera feeds.

## Features

- 📸 **Immich Slideshow**: Display photos from your Immich albums
- ⏱️ **Home Assistant Timer**: Show countdown overlay when timers are active
- 📹 **Camera Feed**: Display camera feed when doorbell is triggered (optional)
- 🎛️ **Web Configuration**: Easy web-based configuration interface
- 💾 **Memory Optimized**: Designed for Raspberry Pi 3B (500MB RAM)

## Requirements

- Raspberry Pi 3B (or better) with **up-to-date Raspberry Pi OS**
- **Python 3.9 or newer** (check with `python3 --version`)
- Running Immich instance
- Home Assistant instance
- Chromium browser (for kiosk mode)

⚠️ **Important:** If you have Python 3.5-3.8, you need to update your Raspberry Pi OS or install a newer Python version.

## Installation

1. Clone or copy this project to your Raspberry Pi:
```bash
cd ~
# Copy the haiku folder here
```

2. Run the installation script:
```bash
cd haiku
chmod +x install.sh
./install.sh
```

3. Configure the application:
```bash
cp config.yaml.example config.yaml
nano config.yaml
```

4. Start the service:
```bash
sudo systemctl start haiku
sudo systemctl enable haiku
```

5. Access the web configuration:
- Open browser: `http://localhost:8080/config`
- Or from another device: `http://raspberry-ip:8080/config`

6. Set up kiosk mode in Chromium:
```bash
# Add to autostart
mkdir -p ~/.config/lxsession/LXDE-pi
nano ~/.config/lxsession/LXDE-pi/autostart
```

Add this line:
```
@chromium --kiosk --noerrdialogs --disable-infobars --no-first-run --fast --fast-start --disable-features=TranslateUI --disk-cache-dir=/dev/null --password-store=basic http://localhost:8080
```

## Configuration

Edit `config.yaml` or use the web interface at `http://localhost:8080/config`

### Example Configuration

```yaml
immich:
  url: "http://your-truenas-ip:2283"
  api_key: "your-immich-api-key"
  album_id: ""  # Leave empty to use all photos, or specify album ID

home_assistant:
  url: "http://homeassistant.local:8123"
  token: "your-long-lived-access-token"
  timer_entity: "timer.kitchen_timer"  # Timer entity to monitor
  camera_entity: "camera.doorbell"  # Camera to show on doorbell ring
  doorbell_trigger: "binary_sensor.doorbell"  # Sensor that triggers camera

slideshow:
  interval: 30  # Seconds between photos
  transition: "fade"  # fade, slide, or none
  shuffle: true
  cache_size: 5  # Number of images to preload (keep low for 500MB RAM)

display:
  show_timer: true
  show_camera: true
  timer_position: "top-right"  # top-right, top-left, bottom-right, bottom-left
  camera_duration: 30  # Seconds to show camera feed

server:
  host: "0.0.0.0"
  port: 8080
  debug: false
```

## Usage

### Kiosk Mode
The application is designed to run in a fullscreen browser (kiosk mode) on your Raspberry Pi.

### Web Interface
Access the configuration page from any browser:
- `http://raspberry-ip:8080/config`

### API Endpoints
- `GET /` - Slideshow display
- `GET /config` - Configuration interface
- `POST /api/config` - Update configuration
- `GET /api/config` - Get current configuration
- `GET /api/images` - Get next slideshow image
- `WebSocket /ws` - Real-time Home Assistant updates

## Troubleshooting

### High Memory Usage
- Reduce `cache_size` in config.yaml
- Use smaller images in Immich
- Restart the service: `sudo systemctl restart haiku`

### Slideshow Not Loading
- Check Immich URL and API key
- Verify network connectivity
- Check logs: `sudo journalctl -u haiku -f`

### Home Assistant Not Connecting
- Verify Home Assistant URL and token
- Check that WebSocket port (8123) is accessible
- Ensure long-lived access token has correct permissions

## Development

Run in development mode:
```bash
python main.py
```

The server will start at `http://localhost:8080` with auto-reload enabled.

## License

MIT License - See LICENSE file

## Credits

Inspired by Immich Kiosk and Immich Frame projects.

**HAIKU** = **H**ome **A**ssistant **I**mmich **K**iosk **U**nified
