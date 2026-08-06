#!/usr/bin/env python3
"""
HAIKU Display Control for Raspberry Pi
Monitors Home Assistant entity and controls display power
"""

import asyncio
import json
import logging
import subprocess
import sys
from pathlib import Path

import aiohttp
import yaml

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DisplayController:
    def __init__(self, config_path: str = "config-pi.yaml"):
        self.config = self.load_config(config_path)
        self.ha_url = self.config['home_assistant']['url'].rstrip('/')
        self.ha_token = self.config['home_assistant']['token']
        self.display_entity = self.config['home_assistant']['display_power_entity']
        self.ws = None
        self.session = None
        
    def load_config(self, config_path: str) -> dict:
        """Load configuration from YAML file"""
        try:
            with open(config_path, 'r') as f:
                return yaml.safe_load(f)
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
            sys.exit(1)
    
    def control_display(self, state: str):
        """Control display power using wlr-randr"""
        try:
            action = "--on" if state == "on" else "--off"
            cmd = [
                'sudo', '-u', 'pi', 'env',
                'XDG_RUNTIME_DIR=/run/user/1000',
                'wlr-randr', '--output', 'HDMI-A-1', action
            ]
            
            subprocess.run(cmd, check=True, timeout=5)
            logger.info(f"Display turned {state.upper()}")
        except subprocess.TimeoutExpired:
            logger.error(f"Display control timeout")
        except Exception as e:
            logger.error(f"Display control failed: {e}")
    
    async def handle_state_change(self, entity_id: str, new_state: str):
        """Handle Home Assistant state changes"""
        if entity_id != self.display_entity:
            return
            
        logger.info(f"State changed: {entity_id} -> {new_state}")
        self.control_display(new_state)
    
    async def connect_websocket(self):
        """Connect to Home Assistant WebSocket"""
        ws_url = self.ha_url.replace('http://', 'ws://').replace('https://', 'wss://') + '/api/websocket'
        
        logger.info(f"Connecting to Home Assistant WebSocket: {ws_url}")
        
        async with aiohttp.ClientSession() as self.session:
            async with self.session.ws_connect(ws_url, heartbeat=30) as self.ws:
                # Receive auth required message
                msg = await self.ws.receive_json()
                logger.info(f"Received: {msg['type']}")
                
                # Send auth
                await self.ws.send_json({
                    "type": "auth",
                    "access_token": self.ha_token
                })
                
                # Wait for auth result
                msg = await self.ws.receive_json()
                if msg['type'] != 'auth_ok':
                    logger.error(f"Authentication failed: {msg}")
                    return
                
                logger.info("Authenticated with Home Assistant")
                
                # Subscribe to state changes
                await self.ws.send_json({
                    "id": 1,
                    "type": "subscribe_events",
                    "event_type": "state_changed"
                })
                
                # Wait for subscription confirmation
                msg = await self.ws.receive_json()
                logger.info(f"Subscribed to state changes")
                
                # Get initial state
                await self.ws.send_json({
                    "id": 2,
                    "type": "get_states"
                })
                
                msg = await self.ws.receive_json()
                if msg.get('success'):
                    for state in msg.get('result', []):
                        if state['entity_id'] == self.display_entity:
                            initial_state = state['state']
                            logger.info(f"Initial display state: {initial_state}")
                            self.control_display(initial_state)
                            break
                
                # Listen for events
                logger.info(f"Monitoring entity: {self.display_entity}")
                
                async for msg in self.ws:
                    if msg.type == aiohttp.WSMsgType.TEXT:
                        data = json.loads(msg.data)
                        
                        if data.get('type') == 'event':
                            event = data.get('event', {})
                            if event.get('event_type') == 'state_changed':
                                event_data = event.get('data', {})
                                entity_id = event_data.get('entity_id')
                                new_state_obj = event_data.get('new_state', {})
                                new_state = new_state_obj.get('state')
                                
                                if entity_id == self.display_entity and new_state:
                                    await self.handle_state_change(entity_id, new_state)
                    
                    elif msg.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                        logger.warning("WebSocket connection closed")
                        break
    
    async def run(self):
        """Main run loop with auto-reconnect"""
        while True:
            try:
                await self.connect_websocket()
            except Exception as e:
                logger.error(f"WebSocket error: {e}")
            
            logger.info("Reconnecting in 5 seconds...")
            await asyncio.sleep(5)


if __name__ == "__main__":
    controller = DisplayController()
    asyncio.run(controller.run())
