# ============================================================================
# FILE: src/utils.py
# ============================================================================
"""
Configuration and logging utilities for ReceptiFlow AI.
Provides centralized configuration management and logging infrastructure.
"""

import os
import yaml
import logging
from pathlib import Path
from typing import Any, Optional, Dict
from logging.handlers import RotatingFileHandler
from dotenv import load_dotenv


class ConfigurationManager:
    """
    Singleton configuration manager for loading and accessing application settings.
    Supports YAML configuration files with environment variable overrides.
    """
    
    _instance: Optional['ConfigurationManager'] = None
    _config: Dict[str, Any] = {}
    
    def __new__(cls):
        """Implement singleton pattern."""
        if cls._instance is None:
            cls._instance = super(ConfigurationManager, cls).__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Initialize configuration manager."""
        if not self._config:
            self.load_config()
    
    def load_config(self, config_path: str = "config/config.yaml") -> None:
        """
        Load configuration from YAML file and merge with environment variables.
        
        Args:
            config_path: Path to YAML configuration file
            
        Raises:
            FileNotFoundError: If config file doesn't exist
            yaml.YAMLError: If config file is invalid
        """
        # Load environment variables from .env file
        load_dotenv()
        
        # Load YAML configuration
        config_file = Path(config_path)
        if not config_file.exists():
            raise FileNotFoundError(f"Configuration file not found: {config_path}")
        
        with open(config_file, 'r') as f:
            self._config = yaml.safe_load(f)
        
        # Merge environment variables
        self._merge_env_vars()
        
        # Validate required configuration
        self.validate_config()
    
    def _merge_env_vars(self) -> None:
        """
        Override YAML configuration values with environment variables.
        Recursively replaces ${VAR_NAME} placeholders with environment values.
        """
        self._config = self._replace_env_vars(self._config)
    
    def _replace_env_vars(self, obj: Any) -> Any:
        """
        Recursively replace environment variable placeholders.
        
        Args:
            obj: Configuration object (dict, list, str, or primitive)
            
        Returns:
            Object with environment variables replaced
        """
        if isinstance(obj, dict):
            return {k: self._replace_env_vars(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._replace_env_vars(item) for item in obj]
        elif isinstance(obj, str) and obj.startswith('${') and obj.endswith('}'):
            env_var = obj[2:-1]
            return os.getenv(env_var, obj)
        else:
            return obj
    
    def get(self, key_path: str, default: Any = None) -> Any:
        """
        Retrieve configuration value using dot notation.
        
        Args:
            key_path: Dot-separated path to configuration key (e.g., "database.mongodb_uri")
            default: Default value if key not found
            
        Returns:
            Configuration value or default
            
        Example:
            >>> config.get("database.mongodb_uri")
            'mongodb://localhost:27017/'
        """
        keys = key_path.split('.')
        value = self._config
        
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        
        return value
    
    def validate_config(self) -> None:
        """
        Validate that all required configuration keys exist.
        
        Raises:
            ValueError: If required configuration is missing
        """
        required_keys = [
            "database.mongodb_uri",
            "database.database_name",
            "llm.api_key",
            "llm.model_name",
            "agents.confidence_threshold",
            "logging.level",
            "logging.file_path",
            "authentication.jwt.secret_key",
            "authentication.jwt.algorithm"
        ]
        
        missing_keys = []
        for key in required_keys:
            if self.get(key) is None:
                missing_keys.append(key)
        
        if missing_keys:
            raise ValueError(f"Missing required configuration keys: {', '.join(missing_keys)}")


class LoggingManager:
    """
    Centralized logging manager for ReceptiFlow AI.
    Configures file and console handlers with rotation support.
    """
    
    _initialized: bool = False
    
    @staticmethod
    def setup_logging(config: ConfigurationManager) -> None:
        """
        Configure the Python logging system with file and console handlers.
        
        Args:
            config: ConfigurationManager instance
        """
        if LoggingManager._initialized:
            return
        
        # Get logging configuration
        log_level = config.get("logging.level", "INFO")
        log_file = config.get("logging.file_path", "logs/receptiflow.log")
        log_format = config.get("logging.format", "[%(asctime)s] %(levelname)s [%(name)s] %(message)s")
        
        # Create logs directory if it doesn't exist
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Configure root logger
        root_logger = logging.getLogger()
        root_logger.setLevel(getattr(logging, log_level.upper()))
        
        # Remove existing handlers
        root_logger.handlers.clear()
        
        # Add file handler
        file_handler = LoggingManager._create_file_handler(log_file, log_format, config)
        root_logger.addHandler(file_handler)
        
        # Add console handler
        console_handler = LoggingManager._create_console_handler(log_format)
        root_logger.addHandler(console_handler)
        
        LoggingManager._initialized = True
    
    @staticmethod
    def _create_file_handler(log_file: str, log_format: str, config: ConfigurationManager) -> RotatingFileHandler:
        """
        Create a rotating file handler for logging.
        
        Args:
            log_file: Path to log file
            log_format: Log message format
            config: ConfigurationManager instance
            
        Returns:
            Configured RotatingFileHandler
        """
        max_bytes = config.get("logging.rotation.max_bytes", 10485760)  # 10MB
        backup_count = config.get("logging.rotation.backup_count", 5)
        
        handler = RotatingFileHandler(
            log_file,
            maxBytes=max_bytes,
            backupCount=backup_count
        )
        handler.setLevel(logging.DEBUG)
        handler.setFormatter(logging.Formatter(log_format))
        
        return handler
    
    @staticmethod
    def _create_console_handler(log_format: str) -> logging.StreamHandler:
        """
        Create a console handler for logging.
        
        Args:
            log_format: Log message format
            
        Returns:
            Configured StreamHandler
        """
        handler = logging.StreamHandler()
        handler.setLevel(logging.INFO)
        handler.setFormatter(logging.Formatter(log_format))
        
        return handler
    
    @staticmethod
    def get_logger(name: str) -> logging.Logger:
        """
        Get a logger instance for a specific module.
        
        Args:
            name: Logger name (typically __name__)
            
        Returns:
            Configured Logger instance
        """
        return logging.getLogger(name)