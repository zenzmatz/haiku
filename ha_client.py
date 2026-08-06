"""
HAIKU - Home Assistant WebSocket Client
Real-time entity updates via WebSocket API
"""
import asyncio
import logging
import json
from typing import Optional, Callable, Dict, Any
from datetime import datetime

import aiohttp

logger = logging.getLogger(__name__)


class HomeAssistantClient:
    def __init__(
        self,
        url: str,
        token: str,
        timer_entity: str,
        camera_entity: str,
        doorbell_trigger: str,
        display_power_entity: Optional[str] = None,
        on_state_change: Optional[Callable] = None
    ):
        self.url = url.rstrip('/')
        self.token = token
        self.timer_entity = timer_entity
        self.camera_entity = camera_entity
        self.doorbell_trigger = doorbell_trigger
        self.display_power_entity = display_power_entity
        self.on_state_change = on_state_change
        
        self.ws: Optional[aiohttp.ClientWebSocketResponse] = None
        self.session: Optional[aiohttp.ClientSession] = None
        self.message_id = 1
        self.connected = False
        
        self.states: Dict[str, Dict[str, Any]] = {}
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                headers={
                    "Authorization": f"Bearer {self.token}",
                    "Content-Type": "application/json"
                }
            )
        return self.session
    
    async def get_state(self, entity_id: str) -> Dict[str, Any]:
        """Get current state of an entity via REST API"""
        try:
            session = await self._get_session()
            url = f"{self.url}/api/states/{entity_id}"
            
            async with session.get(url) as response:
                if response.status == 200:
                    state = await response.json()
                    self.states[entity_id] = state
                    return state
                else:
                    logger.error(f"Failed to get state for {entity_id}: {response.status}")
                    return {}
        except Exception as e:
            logger.error(f"Error getting state for {entity_id}: {e}")
            return {}
    
    async def get_camera_stream_url(self) -> str:
        """Get the camera stream URL"""
        # For Home Assistant camera entities, construct the proxy URL
        # Format: /api/camera_proxy/camera.entity_name
        # Note: Auth is done via Authorization header, not URL parameter
        return f"{self.url}/api/camera_proxy/{self.camera_entity}"
    
    async def connect(self):
        """Connect to Home Assistant WebSocket API"""
        logger.info("Connecting to Home Assistant WebSocket...")
        
        try:
            session = await self._get_session()
            ws_url = self.url.replace('http://', 'ws://').replace('https://', 'wss://')
            ws_url = f"{ws_url}/api/websocket"
            
            self.ws = await session.ws_connect(ws_url)
            
            # Receive auth required message
            msg = await self.ws.receive_json()
            if msg['type'] != 'auth_required':
                raise Exception(f"Unexpected message: {msg}")
            
            # Send auth
            await self.ws.send_json({
                'type': 'auth',
                'access_token': self.token
            })
            
            # Receive auth result
            msg = await self.ws.receive_json()
            if msg['type'] != 'auth_ok':
                raise Exception(f"Auth failed: {msg}")
            
            logger.info("Connected to Home Assistant WebSocket")
            self.connected = True
            
            # Subscribe to state changes
            await self._subscribe_to_entities()
            
            # Start message loop
            asyncio.create_task(self._message_loop())
        
        except Exception as e:
            logger.error(f"Failed to connect to Home Assistant: {e}")
            self.connected = False
            # Retry connection after delay
            await asyncio.sleep(10)
            asyncio.create_task(self.connect())
    
    async def _subscribe_to_entities(self):
        """Subscribe to entity state changes"""
        entities = [self.timer_entity, self.doorbell_trigger, self.display_power_entity]
        
        for entity in entities:
            if entity:
                await self.ws.send_json({
                    'id': self.message_id,
                    'type': 'subscribe_events',
                    'event_type': 'state_changed',
                })
                self.message_id += 1
        
        logger.info(f"Subscribed to entities: {entities}")
    
    async def _message_loop(self):
        """Process incoming WebSocket messages"""
        try:
            async for msg in self.ws:
                if msg.type == aiohttp.WSMsgType.TEXT:
                    data = json.loads(msg.data)
                    await self._handle_message(data)
                elif msg.type == aiohttp.WSMsgType.CLOSED:
                    logger.warning("WebSocket closed")
                    break
                elif msg.type == aiohttp.WSMsgType.ERROR:
                    logger.error(f"WebSocket error: {msg}")
                    break
        except Exception as e:
            logger.error(f"Error in message loop: {e}")
        finally:
            self.connected = False
            logger.info("Disconnected from Home Assistant, reconnecting...")
            await asyncio.sleep(5)
            asyncio.create_task(self.connect())
    
    async def _handle_message(self, data: dict):
        """Handle incoming WebSocket message"""
        if data.get('type') == 'event':
            event = data.get('event', {})
            if event.get('event_type') == 'state_changed':
                event_data = event.get('data', {})
                entity_id = event_data.get('entity_id')
                new_state = event_data.get('new_state')
                
                # Check if it's one of our monitored entities
                if entity_id in [self.timer_entity, self.doorbell_trigger, self.display_power_entity]:
                    logger.info(f"State changed: {entity_id} -> {new_state.get('state')}")
                    self.states[entity_id] = new_state
                    
                    # Note: Display power control is now handled by the Pi client (display-control.py)
                    # The backend no longer controls the display directly
                    
                    # Notify callback
                    if self.on_state_change:
                        await self.on_state_change(entity_id, new_state)
    
    # Display control method removed - now handled by Pi client (display-control.py)
    # The backend only monitors the state, it doesn't control the display hardware
    
    async def disconnect(self):
        """Disconnect from Home Assistant"""
        self.connected = False
        if self.ws and not self.ws.closed:
            await self.ws.close()
        if self.session and not self.session.closed:
            await self.session.close()
        logger.info("Disconnected from Home Assistant")
