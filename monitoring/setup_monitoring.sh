#!/bin/bash
# Setup monitoring on Raspberry Pi

echo "Setting up HAIKU monitoring..."

# Copy watchdog script
sudo cp watchdog.sh /usr/local/bin/haiku-watchdog.sh
sudo chmod +x /usr/local/bin/haiku-watchdog.sh

# Create log directory
sudo mkdir -p /var/log
sudo touch /var/log/haiku-watchdog.log
sudo chown pi:pi /var/log/haiku-watchdog.log

# Add cron job to run every 5 minutes
(crontab -l 2>/dev/null; echo "*/5 * * * * /usr/local/bin/haiku-watchdog.sh") | crontab -

# Setup logrotate to prevent log file growth
sudo tee /etc/logrotate.d/haiku-watchdog > /dev/null << 'EOF'
/var/log/haiku-watchdog.log {
    weekly
    rotate 4
    compress
    missingok
    notifempty
}
EOF

echo "Monitoring setup complete!"
echo "Watchdog will run every 5 minutes"
echo "Check logs with: tail -f /var/log/haiku-watchdog.log"
