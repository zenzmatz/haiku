"""
HAIKU - Configuration Manager
Manages YAML configuration with validation
"""
from pathlib import Path
from typing import Optional
import yaml
from pydantic import BaseModel, Field


class ImmichConfig(BaseModel):
    url: str = "http://localhost:2283"
    api_key: str = ""
    album_id: str = ""


class HomeAssistantConfig(BaseModel):
    url: str = "http://homeassistant.local:8123"
    token: str = ""
    timer_entity: str = "timer.kitchen_timer"
    camera_entity: str = "camera.doorbell"
    doorbell_trigger: str = "binary_sensor.doorbell"
    display_power_entity: Optional[str] = None


class SlideshowConfig(BaseModel):
    interval: int = 30
    transition: str = "fade"
    shuffle: bool = True
    cache_size: int = 5
    background_style: str = "blur"


class DisplayConfig(BaseModel):
    show_timer: bool = True
    show_camera: bool = True
    timer_position: str = "top-right"
    timer_style: str = "both"
    camera_duration: int = 30
    timer_bar_color: str = "#4CAF50"
    timer_text_color: str = "#FFFFFF"
    timer_warning_color: str = "#FF5252"
    show_timer_bar: bool = False


class ServerConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = 8080
    debug: bool = False


class Config(BaseModel):
    immich: ImmichConfig = Field(default_factory=ImmichConfig)
    home_assistant: HomeAssistantConfig = Field(default_factory=HomeAssistantConfig)
    slideshow: SlideshowConfig = Field(default_factory=SlideshowConfig)
    display: DisplayConfig = Field(default_factory=DisplayConfig)
    server: ServerConfig = Field(default_factory=ServerConfig)


class ConfigManager:
    def __init__(self, config_file: str = "config.yaml"):
        self.config_file = Path(config_file)
        self.config: Optional[Config] = None
    
    def load_config(self) -> Config:
        """Load configuration from file or create default"""
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r') as f:
                    data = yaml.safe_load(f)
                self.config = Config(**data)
            except Exception as e:
                print(f"Error loading config: {e}")
                print("Using default configuration")
                self.config = Config()
        else:
            print(f"Config file not found: {self.config_file}")
            print("Using default configuration")
            self.config = Config()
        
        return self.config
    
    def save_config(self, config_data: dict):
        """Save configuration to file"""
        config = Config(**config_data)
        
        with open(self.config_file, 'w') as f:
            yaml.dump(config.model_dump(), f, default_flow_style=False)
        
        self.config = config
    
    def get_config(self) -> Config:
        """Get current configuration"""
        if self.config is None:
            return self.load_config()
        return self.config
