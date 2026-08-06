"""
HAIKU - Immich API Client
Fetches and manages slideshow images from Immich
"""
import asyncio
import logging
import random
from typing import Optional, List
from io import BytesIO

import aiohttp
from PIL import Image, ImageOps

logger = logging.getLogger(__name__)


class ImmichClient:
    def __init__(self, url: str, api_key: str, album_id: str = "", cache_size: int = 5):
        self.url = url.rstrip('/')
        self.api_key = api_key
        self.album_id = album_id
        self.cache_size = cache_size
        
        self.asset_ids: List[str] = []
        self.current_index = 0
        self.image_cache: dict[str, bytes] = {}
        self.session: Optional[aiohttp.ClientSession] = None
        
        self._initialized = False
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                headers={
                    "x-api-key": self.api_key,
                    "Accept": "application/json"
                }
            )
        return self.session
    
    async def initialize(self):
        """Initialize the client by fetching available assets"""
        if self._initialized:
            return
        
        logger.info("Initializing Immich client...")
        
        try:
            session = await self._get_session()
            
            # Immich 3 no longer includes assets in GET /api/albums/{id}.
            # Metadata search supports the same album filter and also handles all assets.
            url = f"{self.url}/api/search/metadata"
            payload = {
                "type": "IMAGE",
                "size": 1000  # Limit for memory constraints
            }
            if self.album_id:
                payload["albumIds"] = [self.album_id]

            async with session.post(url, json=payload) as response:
                if response.status == 200:
                    data = await response.json()
                    assets = data.get('assets', {}).get('items', [])
                    self.asset_ids = [asset['id'] for asset in assets]
                    source = "album" if self.album_id else "library"
                    logger.info(f"Loaded {len(self.asset_ids)} image assets from {source}")
                else:
                    response_text = await response.text()
                    logger.error(
                        "Failed to search Immich assets: %s - %s",
                        response.status,
                        response_text[:500],
                    )
                    raise RuntimeError(f"Failed to search Immich assets: {response.status}")
            
            # Shuffle if needed
            random.shuffle(self.asset_ids)
            
            # Preload first images
            await self._preload_images()
            
            self._initialized = True
            logger.info("Immich client initialized successfully")
        
        except Exception as e:
            logger.error(f"Failed to initialize Immich client: {e}")
            raise
    
    async def _preload_images(self):
        """Preload next few images into cache"""
        if not self.asset_ids:
            return
        
        # Determine which images to preload
        preload_count = min(self.cache_size, len(self.asset_ids))
        preload_indices = []
        
        for i in range(preload_count):
            idx = (self.current_index + i) % len(self.asset_ids)
            asset_id = self.asset_ids[idx]
            if asset_id not in self.image_cache:
                preload_indices.append((idx, asset_id))
        
        # Preload images
        tasks = [self._download_image(asset_id) for _, asset_id in preload_indices]
        await asyncio.gather(*tasks, return_exceptions=True)
        
        # Clean old cache entries if cache is too large
        if len(self.image_cache) > self.cache_size * 2:
            # Keep only recent images
            recent_ids = [
                self.asset_ids[(self.current_index + i) % len(self.asset_ids)]
                for i in range(self.cache_size * 2)
            ]
            self.image_cache = {
                k: v for k, v in self.image_cache.items() 
                if k in recent_ids
            }
    
    async def _download_image(self, asset_id: str) -> Optional[bytes]:
        """Download and optimize an image"""
        if asset_id in self.image_cache:
            return self.image_cache[asset_id]
        
        try:
            session = await self._get_session()
            
            # Get image using modern API endpoint
            # Try preview size first (better quality than thumbnail)
            url = f"{self.url}/api/assets/{asset_id}/original"
            
            async with session.get(url) as response:
                if response.status == 200:
                    image_data = await response.read()
                    
                    # Optimize image size for display (reduce memory usage)
                    try:
                        img = Image.open(BytesIO(image_data))
                        
                        # Apply EXIF orientation to fix rotated images
                        try:
                            img = ImageOps.exif_transpose(img)
                        except Exception as e:
                            logger.debug(f"Could not apply EXIF orientation: {e}")
                        
                        # Resize to max 1920x1080 to save memory
                        max_size = (1920, 1080)
                        img.thumbnail(max_size, Image.Resampling.LANCZOS)
                        
                        # Convert to JPEG with reasonable quality
                        buffer = BytesIO()
                        img.convert('RGB').save(buffer, format='JPEG', quality=85, optimize=True)
                        optimized_data = buffer.getvalue()
                        
                        self.image_cache[asset_id] = optimized_data
                        logger.debug(f"Cached image {asset_id} ({len(optimized_data)} bytes)")
                        return optimized_data
                    
                    except Exception as e:
                        logger.warning(f"Failed to optimize image {asset_id}: {e}")
                        self.image_cache[asset_id] = image_data
                        return image_data
                else:
                    logger.error(f"Failed to download image {asset_id}: {response.status}")
                    return None
        
        except Exception as e:
            logger.error(f"Error downloading image {asset_id}: {e}")
            return None
    
    async def get_next_image(self) -> Optional[bytes]:
        """Get the next image in the slideshow"""
        if not self._initialized:
            await self.initialize()
        
        if not self.asset_ids:
            logger.warning("No assets available")
            return None
        
        # Get current image
        asset_id = self.asset_ids[self.current_index]
        image_data = await self._download_image(asset_id)
        
        # Move to next image
        self.current_index = (self.current_index + 1) % len(self.asset_ids)
        
        # Preload next batch
        asyncio.create_task(self._preload_images())
        
        return image_data
    
    async def close(self):
        """Close the client and cleanup resources"""
        if self.session and not self.session.closed:
            await self.session.close()
        self.image_cache.clear()
