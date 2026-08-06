#!/usr/bin/env python3
"""
HAIKU - Home Assistant Immich Kiosk Unified
Main FastAPI Application
"""
import asyncio
import logging
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from config_manager import ConfigManager
from immich_client import ImmichClient
from ha_client import HomeAssistantClient

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(title="HAIKU - Home Assistant Immich Kiosk Unified", version="1.0.0")

# CORS middleware for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global clients
config_manager = ConfigManager()
immich_client: Optional[ImmichClient] = None
ha_client: Optional[HomeAssistantClient] = None

# Store for WebSocket connections
websocket_connections: list[WebSocket] = []


@app.on_event("startup")
async def startup_event():
    """Initialize clients on startup"""
    global immich_client, ha_client
    
    logger.info("Starting HAIKU...")
    
    # Load configuration
    config = config_manager.load_config()
    
    # Initialize Immich client
    immich_client = ImmichClient(
        url=config.immich.url,
        api_key=config.immich.api_key,
        album_id=config.immich.album_id,
        cache_size=config.slideshow.cache_size
    )
    
    # Initialize Home Assistant client
    ha_client = HomeAssistantClient(
        url=config.home_assistant.url,
        token=config.home_assistant.token,
        timer_entity=config.home_assistant.timer_entity,
        camera_entity=config.home_assistant.camera_entity,
        doorbell_trigger=config.home_assistant.doorbell_trigger,
        display_power_entity=config.home_assistant.display_power_entity,
        on_state_change=broadcast_ha_update
    )
    
    # Connect to Home Assistant
    asyncio.create_task(ha_client.connect())
    
    logger.info("Startup complete")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("Shutting down...")
    if ha_client:
        await ha_client.disconnect()


async def broadcast_ha_update(entity_id: str, state: dict):
    """Broadcast Home Assistant state changes to all connected WebSockets"""
    message = {
        "type": "ha_update",
        "entity_id": entity_id,
        "state": state
    }
    
    # Remove disconnected clients
    disconnected = []
    for ws in websocket_connections:
        try:
            await ws.send_json(message)
        except Exception:
            disconnected.append(ws)
    
    for ws in disconnected:
        websocket_connections.remove(ws)


@app.get("/", response_class=HTMLResponse)
async def index():
    """Serve the main slideshow page"""
    html_file = Path(__file__).parent / "static" / "index.html"
    if not html_file.exists():
        raise HTTPException(status_code=500, detail="index.html not found")
    return html_file.read_text()


@app.get("/config", response_class=HTMLResponse)
async def config_page():
    """Serve the configuration page"""
    html_file = Path(__file__).parent / "templates" / "config.html"
    if not html_file.exists():
        raise HTTPException(status_code=500, detail="config.html not found")
    return html_file.read_text()


@app.get("/api/config")
async def get_config():
    """Get current configuration"""
    config = config_manager.load_config()
    return config.model_dump()


@app.post("/api/config")
async def update_config(config_data: dict):
    """Update configuration"""
    try:
        config_manager.save_config(config_data)
        logger.info("Configuration updated, restarting clients...")
        
        # Restart application (in production, use systemd restart)
        # For now, just reload config
        global immich_client, ha_client
        config = config_manager.load_config()
        
        # Reinitialize clients
        immich_client = ImmichClient(
            url=config.immich.url,
            api_key=config.immich.api_key,
            album_id=config.immich.album_id,
            cache_size=config.slideshow.cache_size
        )
        
        if ha_client:
            await ha_client.disconnect()
        
        ha_client = HomeAssistantClient(
            url=config.home_assistant.url,
            token=config.home_assistant.token,
            timer_entity=config.home_assistant.timer_entity,
            camera_entity=config.home_assistant.camera_entity,
            doorbell_trigger=config.home_assistant.doorbell_trigger,
            display_power_entity=config.home_assistant.display_power_entity,
            on_state_change=broadcast_ha_update
        )
        
        asyncio.create_task(ha_client.connect())
        
        return {"status": "success", "message": "Configuration updated"}
    except Exception as e:
        logger.error(f"Failed to update config: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/images/next")
async def get_next_image():
    """Get the next image for the slideshow"""
    if not immich_client:
        raise HTTPException(status_code=503, detail="Immich client not initialized")
    
    try:
        image_data = await immich_client.get_next_image()
        if image_data is None:
            raise HTTPException(status_code=404, detail="No images available")
        
        return StreamingResponse(
            iter([image_data]),
            media_type="image/jpeg",
            headers={
                "Cache-Control": "no-cache, no-store, must-revalidate",
                "Pragma": "no-cache",
                "Expires": "0"
            }
        )
    except Exception as e:
        logger.error(f"Failed to get next image: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/camera/stream")
async def get_camera_stream():
    """Get camera stream URL from Home Assistant"""
    if not ha_client:
        raise HTTPException(status_code=503, detail="Home Assistant client not initialized")
    
    try:
        stream_url = await ha_client.get_camera_stream_url()
        return {"url": stream_url}
    except Exception as e:
        logger.error(f"Failed to get camera stream: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/camera/snapshot")
async def get_camera_snapshot():
    """Proxy camera snapshot from Home Assistant to avoid CORS issues"""
    if not ha_client:
        raise HTTPException(status_code=503, detail="Home Assistant client not initialized")
    
    try:
        import aiohttp
        from fastapi.responses import Response
        
        # Get the camera URL
        camera_url = await ha_client.get_camera_stream_url()
        
        # Fetch the image from Home Assistant with proper auth
        async with aiohttp.ClientSession() as session:
            headers = {
                'Authorization': f'Bearer {ha_client.token}'
            }
            async with session.get(camera_url, headers=headers) as response:
                if response.status == 200:
                    image_data = await response.read()
                    return Response(content=image_data, media_type="image/jpeg")
                else:
                    error_text = await response.text()
                    logger.error(f"Failed to fetch camera image: {response.status} - {error_text}")
                    raise HTTPException(status_code=response.status, detail=error_text)
    except Exception as e:
        logger.error(f"Failed to proxy camera snapshot: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/ha/state/{entity_id}")
async def get_ha_state(entity_id: str):
    """Get current state of a Home Assistant entity"""
    if not ha_client:
        raise HTTPException(status_code=503, detail="Home Assistant client not initialized")
    
    try:
        state = await ha_client.get_state(entity_id)
        return state
    except Exception as e:
        logger.error(f"Failed to get HA state: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time updates"""
    await websocket.accept()
    websocket_connections.append(websocket)
    logger.info(f"WebSocket connected. Total connections: {len(websocket_connections)}")
    
    try:
        # Send initial states
        if ha_client:
            config = config_manager.load_config()
            
            # Send timer state
            if config.home_assistant.timer_entity:
                timer_state = await ha_client.get_state(config.home_assistant.timer_entity)
                await websocket.send_json({
                    "type": "ha_update",
                    "entity_id": config.home_assistant.timer_entity,
                    "state": timer_state
                })
            
            # Send doorbell state
            if config.home_assistant.doorbell_trigger:
                doorbell_state = await ha_client.get_state(config.home_assistant.doorbell_trigger)
                await websocket.send_json({
                    "type": "ha_update",
                    "entity_id": config.home_assistant.doorbell_trigger,
                    "state": doorbell_state
                })
        
        # Keep connection alive
        while True:
            data = await websocket.receive_text()
            # Handle ping/pong or other messages if needed
            if data == "ping":
                await websocket.send_json({"type": "pong"})
    
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        if websocket in websocket_connections:
            websocket_connections.remove(websocket)


# Mount static files
static_path = Path(__file__).parent / "static"
if static_path.exists():
    app.mount("/static", StaticFiles(directory=str(static_path)), name="static")


if __name__ == "__main__":
    import uvicorn
    
    config = config_manager.load_config()
    
    uvicorn.run(
        "main:app",
        host=config.server.host,
        port=config.server.port,
        reload=config.server.debug,
        log_level="debug" if config.server.debug else "info"
    )
