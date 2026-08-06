#!/bin/bash
# HAIKU Watchdog Script
# Monitors system health and restarts services if needed

LOG_FILE="/var/log/haiku-watchdog.log"
HAIKU_URL="http://localhost:8080"
MAX_SWAP_PERCENT=50
MAX_MEMORY_PERCENT=90

log_message() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') - $1" | tee -a "$LOG_FILE"
}

# Check if HAIKU is responding
check_haiku() {
    if ! curl -s --max-time 5 "$HAIKU_URL" > /dev/null; then
        log_message "ERROR: HAIKU not responding"
        return 1
    fi
    return 0
}

# Check memory usage
check_memory() {
    local mem_percent=$(free | grep Mem | awk '{print int($3/$2 * 100)}')
    local swap_percent=$(free | grep Swap | awk '{if ($2>0) print int($3/$2 * 100); else print 0}')
    
    if [ "$mem_percent" -gt "$MAX_MEMORY_PERCENT" ]; then
        log_message "WARNING: Memory usage at ${mem_percent}%"
    fi
    
    if [ "$swap_percent" -gt "$MAX_SWAP_PERCENT" ]; then
        log_message "WARNING: Swap usage at ${swap_percent}%"
        return 1
    fi
    return 0
}

# Check WiFi errors
check_wifi() {
    local wifi_errors=$(dmesg | tail -50 | grep -c "brcmfmac.*fail")
    if [ "$wifi_errors" -gt 3 ]; then
        log_message "WARNING: Multiple WiFi errors detected"
        return 1
    fi
    return 0
}

# Main monitoring loop
main() {
    log_message "Watchdog started"
    
    # Check HAIKU service
    if ! check_haiku; then
        log_message "Restarting HAIKU service..."
        sudo systemctl restart haiku.service
        sleep 10
        if check_haiku; then
            log_message "HAIKU service restarted successfully"
        else
            log_message "ERROR: HAIKU restart failed"
        fi
    fi
    
    # Check memory
    check_memory
    
    # Check WiFi
    check_wifi
}

main
