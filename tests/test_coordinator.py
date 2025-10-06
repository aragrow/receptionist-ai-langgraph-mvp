# File: tests/test_coordinator.py
"""
Unit tests for WorkerCoordinatorAgent.

Tests cover:
- Database CRUD operations with client_id segregation
- LLM API interaction and validation
- JWT token validation
- Error handling and fallback outputs
"""

import pytest
import json
from datetime import datetime, timezone
from unittest.mock import Mock, MagicMock, patch

from src.agents.coordinator import WorkerCoordinatorAgent
from src.models import StructuredLLMOutput, AgentPrompt
from src.utils import ConfigurationManager, LoggingManager


class TestCoordinatorDatabaseOperations:
    """Test database CRUD operations."""
    
    @pytest.fixture
    def mock_config(self):
        """Create mock configuration."""
        config = Mock(spec=ConfigurationManager)
        config.get = Mock(side_effect=self._mock_config_get)
        return config
    
    def _mock_config_get(self, key, default=None):
        """Mock configuration values."""
        config_values = {
            "database.mongodb_uri": "mongodb://localhost:27017",
            "database.mongodb_database": "test_db",
            "llm.gemini_api_key": "test_api_key",
            "llm.model_name": "gemini-pro",
            "llm.temperature": 0.7,
            "llm.max_tokens": 1024,
            "security.jwt_secret_key": "test_secret",
            "security.jwt_algorithm": "HS256"
        }
        return config_values.get(key, default)
    
    @pytest.fixture
    def mock_logger(self):
        """Create mock logger."""
        return Mock()
    
    @pytest.fixture
    def coordinator(self, mock_config, mock_logger):
        """Create coordinator with mocked dependencies."""
        with patch('src.agents.coordinator.MongoClient'), \
             patch('src.agents.coordinator.genai'):
            coord = WorkerCoordinatorAgent(mock_config, mock_logger)
            coord._db = MagicMock()
            return coord
    
    def test_create_record_injects_client_id(self, coordinator):
        """Test that create_record injects client_id."""
        coordinator._db["test_collection"].insert_one = Mock(
            return_value=Mock(inserted_id="12345")
        )
        
        data = {"field": "value"}
        result = coordinator.create_record("client_123", "test_collection", data)
        
        # Verify client_id was injected
        call_args = coordinator._db["test_collection"].insert_one.call_args[0][0]
        assert call_args["client_id"] == "client_123"
        assert "created_at" in call_args
        assert "updated_at" in call_args
        assert result == "12345"
    
    def test_create_record_rejects_empty_client_id(self, coordinator):
        """Test that create_record rejects empty client_id."""
        with pytest.raises(ValueError, match="client_id cannot be empty"):
            coordinator.create_record("", "test_collection", {})
    
    def test_read_record_filters_by_client_id(self, coordinator):
        """Test that read_record automatically filters by client_id."""
        coordinator._db["test_collection"].find = Mock(
            return_value=[{"_id": "1", "client_id": "client_123"}]
        )
        
        query = {"status": "active"}
        results = coordinator.read_record("client_123", "test_collection", query)
        
        # Verify client_id was added to query
        call_args = coordinator._db["test_collection"].find.call_args[0][0]
        assert call_args["client_id"] == "client_123"
        assert call_args["status"] == "active"
        assert len(results) == 1
    
    def test_update_record_refreshes_updated_at(self, coordinator):
        """Test that update_record refreshes updated_at timestamp."""
        coordinator._db["test_collection"].update_many = Mock(
            return_value=Mock(modified_count=2)
        )
        
        updates = {"field": "new_value"}
        count = coordinator.update_record("client_123", "test_collection", {}, updates)
        
        # Verify updated_at was added
        call_args = coordinator._db["test_collection"].update_many.call_args[0][1]
        assert "updated_at" in call_args["$set"]
        assert count == 2
    
    def test_update_record_prevents_client_id_modification(self, coordinator):
        """Test that update_record removes client_id from updates."""
        coordinator._db["test_collection"].update_many = Mock(
            return_value=Mock(modified_count=1)
        )
        
        updates = {"client_id": "hacker_client", "field": "value"}
        coordinator.update_record("client_123", "test_collection", {}, updates)
        
        # Verify client_id was removed from updates
        call_args = coordinator._db["test_collection"].update_many.call_args[0][1]
        assert "client_id" not in call_args["$set"]
        assert "field" in call_args["$set"]
    
    def test_delete_record_filters_by_client_id(self, coordinator):
        """Test that delete_record filters by client_id."""
        coordinator._db["test_collection"].delete_many = Mock(
            return_value=Mock(deleted_count=3)
        )
        
        count = coordinator.delete_record("client_123", "test_collection", {"status": "old"})
        
        # Verify client_id was added to query
        call_args = coordinator._db["test_collection"].delete_many.call_args[0][0]
        assert call_args["client_id"] == "client_123"
        assert count == 3


class TestCoordinatorLLMOperations:
    """Test LLM interaction and validation."""
    
    @pytest.fixture
    def coordinator(self):
        """Create coordinator with mocked LLM."""
        with patch('src.agents.coordinator.MongoClient'), \
             patch('src.agents.coordinator.genai'):
            config = Mock()
            config.get = Mock(side_effect=lambda k, d=None: {
                "database.mongodb_uri": "mongodb://localhost:27017",
                "database.mongodb_database": "test_db",
                "llm.gemini_api_key": "test_key",
                "llm.model_name": "gemini-pro",
                "llm.temperature": 0.7,
                "llm.max_tokens": 1024
            }.get(k, d))
            
            logger = Mock()
            coord = WorkerCoordinatorAgent(config, logger)
            coord._gemini_client = MagicMock()
            return coord
    
    def test_call_llm_returns_valid_output(self, coordinator):
        """Test successful LLM call with valid JSON."""
        mock_response = Mock()
        mock_response.text = json.dumps({
            "response_text": "Hello!",
            "confidence_score": 0.95,
            "primary_intent": "SALES",
            "next_action": "ROUTE_SALES"
        })
        
        coordinator._gemini_client.generate_content = Mock(return_value=mock_response)
        
        history = [{"role": "user", "content": "I want to buy something"}]
        result = coordinator.call_llm(history, "You are a helpful assistant")
        
        assert isinstance(result, StructuredLLMOutput)
        assert result.confidence_score == 0.95
        assert result.primary_intent == "SALES"
        assert result.next_action == "ROUTE_SALES"
    
    def test_call_llm_handles_markdown_json(self, coordinator):
        """Test LLM response with markdown code blocks."""
        mock_response = Mock()
        mock_response.text = """```json
        {
            "response_text": "Test",
            "confidence_score": 0.8,
            "primary_intent": "BILLING",
            "next_action": "RESPOND_TO_CLIENT"
        }
        ```"""
        
        coordinator._gemini_client.generate_content = Mock(return_value=mock_response)
        
        result = coordinator.call_llm([], "System prompt")
        
        assert isinstance(result, StructuredLLMOutput)
        assert result.primary_intent == "BILLING"
    
    def test_call_llm_returns_fallback_on_invalid_json(self, coordinator):
        """Test fallback output when LLM returns invalid JSON."""
        mock_response = Mock()
        mock_response.text = "This is not JSON"
        
        coordinator._gemini_client.generate_content = Mock(return_value=mock_response)
        
        result = coordinator.call_llm([], "System prompt")
        
        assert isinstance(result, StructuredLLMOutput)
        assert result.confidence_score == 0.0
        assert result.next_action == "CLARIFY_REQUEST"
    
    def test_call_llm_retries_on_failure(self, coordinator):
        """Test retry logic on API failures."""
        coordinator._gemini_client.generate_content = Mock(
            side_effect=[Exception("API Error"), Exception("API Error"), Mock(text='{"response_text": "Success", "confidence_score": 0.9, "primary_intent": "SALES", "next_action": "ROUTE_SALES"}')]
        )
        
        with patch('time.sleep'):  # Don't actually sleep during tests
            result = coordinator.call_llm([], "System prompt")
        
        assert coordinator._gemini_client.generate_content.call_count == 3
        assert result.response_text == "Success"
    
    def test_call_llm_returns_fallback_after_max_retries(self, coordinator):
        """Test fallback after exhausting retries."""
        coordinator._gemini_client.generate_content = Mock(
            side_effect=Exception("API Error")
        )
        
        with patch('time.sleep'):
            result = coordinator.call_llm([], "System prompt")
        
        assert coordinator._gemini_client.generate_content.call_count == 3
        assert result.confidence_score == 0.0
        assert result.next_action == "CLARIFY_REQUEST"


class TestCoordinatorJWTValidation:
    """Test JWT token validation."""
    
    @pytest.fixture
    def coordinator(self):
        """Create coordinator for JWT testing."""
        with patch('src.agents.coordinator.MongoClient'), \
             patch('src.agents.coordinator.genai'):
            config = Mock()
            config.get = Mock(side_effect=lambda k, d=None: {
                "database.mongodb_uri": "mongodb://localhost:27017",
                "database.mongodb_database": "test_db",
                "llm.gemini_api_key": "test_key",
                "security.jwt_secret_key": "test_secret",
                "security.jwt_algorithm": "HS256"
            }.get(k, d))
            
            logger = Mock()
            return WorkerCoordinatorAgent(config, logger)
    
    def test_validate_jwt_with_valid_token(self, coordinator):
        """Test JWT validation with valid token."""
        with patch('jwt.decode') as mock_decode:
            mock_decode.return_value = {
                "client_id": "client_123",
                "exp": 9999999999,
                "iat": 1234567890
            }
            
            payload = coordinator.validate_jwt("valid_token")
            
            assert payload["client_id"] == "client_123"
            mock_decode.assert_called_once()
    
    def test_validate_jwt_raises_on_missing_client_id(self, coordinator):
        """Test JWT validation fails when client_id missing."""
        with patch('jwt.decode') as mock_decode:
            mock_decode.return_value = {"exp": 9999999999}
            
            with pytest.raises(Exception, match="client_id"):
                coordinator.validate_jwt("invalid_token")
    
    def test_validate_jwt_raises_on_expired_token(self, coordinator):
        """Test JWT validation fails on expired token."""
        import jwt as pyjwt
        
        with patch('jwt.decode') as mock_decode:
            mock_decode.side_effect = pyjwt.ExpiredSignatureError("Token expired")
            
            with pytest.raises(pyjwt.ExpiredSignatureError):
                coordinator.validate_jwt("expired_token")
    
    def test_validate_jwt_raises_on_invalid_token(self, coordinator):
        """Test JWT validation fails on invalid token."""
        import jwt as pyjwt
        
        with patch('jwt.decode') as mock_decode:
            mock_decode.side_effect = pyjwt.InvalidTokenError("Invalid token")
            
            with pytest.raises(pyjwt.InvalidTokenError):
                coordinator.validate_jwt("invalid_token")


class TestCoordinatorHelperMethods:
    """Test helper methods."""
    
    @pytest.fixture
    def coordinator(self):
        """Create coordinator for testing."""
        with patch('src.agents.coordinator.MongoClient'), \
             patch('src.agents.coordinator.genai'):
            config = Mock()
            config.get = Mock(return_value="test_value")
            logger = Mock()
            coord = WorkerCoordinatorAgent(config, logger)
            coord._db = MagicMock()
            return coord
    
    def test_get_agent_prompt_caches_results(self, coordinator):
        """Test agent prompt caching."""
        mock_prompt_data = {
            "agent_name": "L1_RECEPTIONIST",
            "system_prompt": "Test prompt",
            "persona_description": "Test persona",
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        }
        
        coordinator._db["prompts"].find_one = Mock(return_value=mock_prompt_data)
        
        # First call
        prompt1 = coordinator.get_agent_prompt("L1_RECEPTIONIST")
        
        # Second call should use cache
        prompt2 = coordinator.get_agent_prompt("L1_RECEPTIONIST")
        
        # Database should only be queried once
        assert coordinator._db["prompts"].find_one.call_count == 1
        assert prompt1.agent_name == prompt2.agent_name
    
    def test_get_agent_prompt_raises_on_not_found(self, coordinator):
        """Test error when prompt not found."""
        coordinator._db["prompts"].find_one = Mock(return_value=None)
        
        with pytest.raises(ValueError, match="No prompt found"):
            coordinator.get_agent_prompt("NONEXISTENT_AGENT")
    
    def test_ensure_client_id_in_query(self, coordinator):
        """Test client_id injection into queries."""
        query = {"status": "active"}
        filtered = coordinator._ensure_client_id_in_query("client_123", query)
        
        assert filtered["client_id"] == "client_123"
        assert filtered["status"] == "active"
        assert "client_id" not in query  # ✅ Checks key doesn't exist
    
    def test_ensure_client_id_in_empty_query(self, coordinator):
        """Test client_id injection with empty query."""
        filtered = coordinator._ensure_client_id_in_query("client_123", None)
        
        assert filtered["client_id"] == "client_123"
        assert len(filtered) == 1
    
    def test_health_check_returns_status(self, coordinator):
        """Test health check functionality."""
        coordinator._mongodb_client.admin.command = Mock()
        coordinator._gemini_client.generate_content = Mock(return_value=Mock(text="OK"))
        
        status = coordinator.health_check()
        
        assert "mongodb" in status
        assert "gemini_api" in status
        assert "connected" in status["mongodb"] or "error" in status["mongodb"]


class TestCoordinatorErrorHandling:
    """Test error handling scenarios."""
    
    @pytest.fixture
    def coordinator(self):
        """Create coordinator for error testing."""
        with patch('src.agents.coordinator.MongoClient'), \
             patch('src.agents.coordinator.genai'):
            config = Mock()
            config.get = Mock(return_value="test_value")
            logger = Mock()
            coord = WorkerCoordinatorAgent(config, logger)
            coord._db = MagicMock()
            coord._gemini_client = MagicMock()
            return coord
    
    def test_create_record_logs_duplicate_key_error(self, coordinator):
        """Test handling of duplicate key errors."""
        from pymongo.errors import DuplicateKeyError
        
        coordinator._db["test_collection"].insert_one = Mock(
            side_effect=DuplicateKeyError("Duplicate key")
        )
        
        with pytest.raises(DuplicateKeyError):
            coordinator.create_record("client_123", "test_collection", {"_id": "duplicate"})
    
    def test_read_record_handles_connection_failure(self, coordinator):
        """Test handling of database connection failures."""
        coordinator._db["test_collection"].find = Mock(
            side_effect=Exception("Connection lost")
        )
        
        with pytest.raises(Exception, match="Connection lost"):
            coordinator.read_record("client_123", "test_collection", {})
    
    def test_create_fallback_output_returns_safe_values(self, coordinator):
        """Test fallback output generation."""
        fallback = coordinator._create_fallback_output("Error occurred")
        
        assert isinstance(fallback, StructuredLLMOutput)
        assert fallback.confidence_score == 0.0
        assert fallback.next_action == "CLARIFY_REQUEST"
        assert fallback.primary_intent == "UNKNOWN"
        assert "Error occurred" in fallback.response_text