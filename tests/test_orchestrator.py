# File: tests/test_orchestrator.py
"""
Unit tests for Orchestrator.

Tests cover:
- Message processing flow
- Routing rules and priority
- Confidence threshold enforcement
- Agent switching logic
- State management
- JWT authentication
"""

import pytest
from unittest.mock import Mock, MagicMock, patch
from datetime import datetime

from src.agents.orchestrator import Orchestrator
from src.models import ConversationState, StructuredLLMOutput
from src.utils import ConfigurationManager


class TestOrchestratorInitialization:
    """Test orchestrator initialization."""
    
    @pytest.fixture
    def mock_config(self):
        """Create mock configuration."""
        config = Mock(spec=ConfigurationManager)
        config.get = Mock(side_effect=lambda k, d=None: {
            "agents.confidence_threshold": 0.85,
            "database.mongodb_uri": "mongodb://localhost:27017",
            "database.mongodb_database": "test_db",
            "llm.gemini_api_key": "test_key",
            "security.jwt_secret_key": "secret"
        }.get(k, d))
        return config
    
    @pytest.fixture
    def mock_logger(self):
        """Create mock logger."""
        return Mock()
    
    def test_orchestrator_initializes_agents(self, mock_config, mock_logger):
        """Test that orchestrator initializes all agents."""
        with patch('src.agents.orchestrator.WorkerCoordinatorAgent'), \
             patch('src.agents.orchestrator.L1ReceptionistAgent'), \
             patch('src.agents.orchestrator.L2SalesAgent'), \
             patch('src.agents.orchestrator.L2BillingAgent'):
            
            orchestrator = Orchestrator(mock_config, mock_logger)
            
            assert "L1_RECEPTIONIST" in orchestrator.agents
            assert "L2_SALES" in orchestrator.agents
            assert "L2_BILLING" in orchestrator.agents
    
    def test_orchestrator_sets_confidence_threshold(self, mock_config, mock_logger):
        """Test confidence threshold configuration."""
        with patch('src.agents.orchestrator.WorkerCoordinatorAgent'), \
             patch('src.agents.orchestrator.L1ReceptionistAgent'), \
             patch('src.agents.orchestrator.L2SalesAgent'), \
             patch('src.agents.orchestrator.L2BillingAgent'):
            
            orchestrator = Orchestrator(mock_config, mock_logger)
            
            assert orchestrator.confidence_threshold == 0.85


class TestOrchestratorMessageProcessing:
    """Test message processing flow."""
    
    @pytest.fixture
    def orchestrator(self):
        """Create orchestrator with mocked components."""
        config = Mock()
        config.get = Mock(side_effect=lambda k, d=None: {
            "agents.confidence_threshold": 0.85
        }.get(k, d))
        logger = Mock()
        
        with patch('src.agents.orchestrator.WorkerCoordinatorAgent'):
            orch = Orchestrator(config, logger)
            
            # Mock agents
            orch.agents = {
                "L1_RECEPTIONIST": Mock(),
                "L2_SALES": Mock(),
                "L2_BILLING": Mock()
            }
            
            return orch
    
    def test_process_message_creates_new_session(self, orchestrator):
        """Test new session creation."""
        mock_output = StructuredLLMOutput(
            response_text="Hello!",
            confidence_score=0.9,
            primary_intent="SALES",
            next_action="ROUTE_SALES"
        )
        
        orchestrator.agents["L1_RECEPTIONIST"].process_request = Mock(return_value=mock_output)
        
        result = orchestrator.process_message("client_123", "I want to buy something")
        
        assert result["success"] is True
        assert "session_id" in result
        assert result["agent_name"] == "L2_SALES"  # Should have routed
    
    def test_process_message_uses_existing_session(self, orchestrator):
        """Test using existing session."""
        mock_output = StructuredLLMOutput(
            response_text="Response",
            confidence_score=0.9,
            primary_intent="SALES",
            next_action="RESPOND_TO_CLIENT"
        )
        
        orchestrator.agents["L2_SALES"].process_request = Mock(return_value=mock_output)
        
        # First message
        result1 = orchestrator.process_message("client_123", "Message 1")
        session_id = result1["session_id"]
        
        # Set agent to L2_SALES for second message
        orchestrator._state_cache[session_id].current_agent = "L2_SALES"
        
        # Second message with same session
        result2 = orchestrator.process_message("client_123", "Message 2", session_id)
        
        assert result2["session_id"] == session_id
        assert len(orchestrator._state_cache[session_id].conversation_history) > 0
    
    def test_process_message_adds_to_history(self, orchestrator):
        """Test conversation history tracking."""
        mock_output = StructuredLLMOutput(
            response_text="Response",
            confidence_score=0.9,
            primary_intent="SALES",
            next_action="RESPOND_TO_CLIENT"
        )
        
        orchestrator.agents["L1_RECEPTIONIST"].process_request = Mock(return_value=mock_output)
        
        result = orchestrator.process_message("client_123", "Hello")
        session_id = result["session_id"]
        
        state = orchestrator._state_cache[session_id]
        
        # Should have user message and assistant response
        assert len(state.conversation_history) == 2
        assert state.conversation_history[0]["role"] == "user"
        assert state.conversation_history[1]["role"] == "assistant"
    
    def test_process_message_handles_errors_gracefully(self, orchestrator):
        """Test error handling in message processing."""
        orchestrator.agents["L1_RECEPTIONIST"].process_request = Mock(
            side_effect=Exception("Processing error")
        )
        
        result = orchestrator.process_message("client_123", "Test message")
        
        assert result["success"] is False
        assert result["confidence_score"] == 0.0
        assert "error" in result["response_text"].lower()


class TestOrchestratorRoutingRules:
    """Test routing rule implementation."""
    
    @pytest.fixture
    def orchestrator(self):
        """Create orchestrator for routing tests."""
        config = Mock()
        config.get = Mock(return_value=0.85)
        logger = Mock()
        
        with patch('src.agents.orchestrator.WorkerCoordinatorAgent'):
            return Orchestrator(config, logger)
    
    def test_routing_rule_1_low_confidence_override(self, orchestrator):
        """Test Rule 1: Low confidence triggers clarification."""
        state = ConversationState(
            client_id="client_123",
            session_id="session_1",
            current_agent="L1_RECEPTIONIST",
            conversation_history=[],
            internal_route_flag=False,
            confidence_score=0.0,
            primary_intent="UNKNOWN",
            metadata={}
        )
        
        agent_output = StructuredLLMOutput(
            response_text="Response",
            confidence_score=0.75,  # Below threshold
            primary_intent="SALES",
            next_action="ROUTE_SALES"
        )
        
        updated_state, alert = orchestrator.apply_routing_rules(state, agent_output)
        
        # Agent should not change
        assert updated_state.current_agent == "L1_RECEPTIONIST"
        assert alert is not None
        assert "low" in alert.lower()
        assert "0.75" in alert or "75%" in alert
    
    def test_routing_rule_2_l1_to_sales(self, orchestrator):
        """Test Rule 2: L1 routes to L2 Sales."""
        state = ConversationState(
            client_id="client_123",
            session_id="session_1",
            current_agent="L1_RECEPTIONIST",
            conversation_history=[],
            internal_route_flag=False,
            confidence_score=0.0,
            primary_intent="UNKNOWN",
            metadata={}
        )
        
        agent_output = StructuredLLMOutput(
            response_text="Routing to sales",
            confidence_score=0.92,  # Above threshold
            primary_intent="SALES",
            next_action="ROUTE_SALES"
        )
        
        updated_state, alert = orchestrator.apply_routing_rules(state, agent_output)
        
        assert updated_state.current_agent == "L2_SALES"
        assert alert is not None
        assert "Sales" in alert
        assert "â†'" in alert
    
    def test_routing_rule_2_l1_to_billing(self, orchestrator):
        """Test Rule 2: L1 routes to L2 Billing."""
        state = ConversationState(
            client_id="client_123",
            session_id="session_1",
            current_agent="L1_RECEPTIONIST",
            conversation_history=[],
            internal_route_flag=False,
            confidence_score=0.0,
            primary_intent="UNKNOWN",
            metadata={}
        )
        
        agent_output = StructuredLLMOutput(
            response_text="Routing to billing",
            confidence_score=0.88,
            primary_intent="BILLING",
            next_action="ROUTE_BILLING"
        )
        
        updated_state, alert = orchestrator.apply_routing_rules(state, agent_output)
        
        assert updated_state.current_agent == "L2_BILLING"
        assert alert is not None
        assert "Billing" in alert
    
    def test_routing_rule_3_internal_transfer(self, orchestrator):
        """Test Rule 3: L2 Billing internal transfer to L1."""
        state = ConversationState(
            client_id="client_123",
            session_id="session_1",
            current_agent="L2_BILLING",
            conversation_history=[],
            internal_route_flag=False,
            confidence_score=0.0,
            primary_intent="BILLING",
            metadata={}
        )
        
        agent_output = StructuredLLMOutput(
            response_text="Transferring back",
            confidence_score=0.90,
            primary_intent="BILLING",
            next_action="INTERNAL_L1_TRANSFER"
        )
        
        updated_state, alert = orchestrator.apply_routing_rules(state, agent_output)
        
        assert updated_state.current_agent == "L1_RECEPTIONIST"
        assert updated_state.internal_route_flag is True
        assert alert is not None
        assert "Internal" in alert or "â†" in alert
    
    def test_routing_rule_4_respond_to_client(self, orchestrator):
        """Test Rule 4: Normal response keeps agent."""
        state = ConversationState(
            client_id="client_123",
            session_id="session_1",
            current_agent="L2_SALES",
            conversation_history=[],
            internal_route_flag=False,
            confidence_score=0.0,
            primary_intent="SALES",
            metadata={}
        )
        
        agent_output = StructuredLLMOutput(
            response_text="Here's the information",
            confidence_score=0.95,
            primary_intent="SALES",
            next_action="RESPOND_TO_CLIENT"
        )
        
        updated_state, alert = orchestrator.apply_routing_rules(state, agent_output)
        
        assert updated_state.current_agent == "L2_SALES"
        assert alert is None
    
    def test_routing_priority_confidence_overrides_routing(self, orchestrator):
        """Test that confidence check has highest priority."""
        state = ConversationState(
            client_id="client_123",
            session_id="session_1",
            current_agent="L1_RECEPTIONIST",
            conversation_history=[],
            internal_route_flag=False,
            confidence_score=0.0,
            primary_intent="UNKNOWN",
            metadata={}
        )
        
        agent_output = StructuredLLMOutput(
            response_text="Response",
            confidence_score=0.70,  # Low confidence
            primary_intent="SALES",
            next_action="ROUTE_SALES"  # Would normally route
        )
        
        updated_state, alert = orchestrator.apply_routing_rules(state, agent_output)
        
        # Should NOT route due to low confidence
        assert updated_state.current_agent == "L1_RECEPTIONIST"
        assert "low" in alert.lower()


class TestOrchestratorStateManagement:
    """Test state management operations."""
    
    @pytest.fixture
    def orchestrator(self):
        """Create orchestrator for state tests."""
        config = Mock()
        config.get = Mock(return_value=0.85)
        logger = Mock()
        
        with patch('src.agents.orchestrator.WorkerCoordinatorAgent'):
            return Orchestrator(config, logger)
    
    def test_create_conversation_state(self, orchestrator):
        """Test state creation."""
        state = orchestrator._create_conversation_state("client_123", "session_1")
        
        assert state.client_id == "client_123"
        assert state.session_id == "session_1"
        assert state.current_agent == "L1_RECEPTIONIST"
        assert len(state.conversation_history) == 0
        assert state.internal_route_flag is False
    
    def test_get_or_create_state_creates_new(self, orchestrator):
        """Test state creation when not exists."""
        state = orchestrator._get_or_create_state("client_123", "new_session")
        
        assert state.session_id == "new_session"
        assert "new_session" in orchestrator._state_cache
    
    def test_get_or_create_state_retrieves_existing(self, orchestrator):
        """Test retrieving existing state."""
        # Create initial state
        state1 = orchestrator._get_or_create_state("client_123", "existing_session")
        state1.confidence_score = 0.99
        
        # Retrieve same state
        state2 = orchestrator._get_or_create_state("client_123", "existing_session")
        
        assert state2.confidence_score == 0.99
        assert state1 is state2
    
    def test_get_or_create_state_validates_client_id(self, orchestrator):
        """Test client_id validation in state retrieval."""
        # Create state for client_123
        orchestrator._get_or_create_state("client_123", "session_1")
        
        # Try to access with different client_id
        state = orchestrator._get_or_create_state("client_456", "session_1")
        
        # Should create new state instead of returning mismatched one
        assert state.client_id == "client_456"
    
    def test_save_state(self, orchestrator):
        """Test state persistence."""
        state = ConversationState(
            client_id="client_123",
            session_id="session_1",
            current_agent="L1_RECEPTIONIST",
            conversation_history=[],
            internal_route_flag=False,
            confidence_score=0.9,
            primary_intent="SALES",
            metadata={}
        )
        
        orchestrator.save_state("session_1", state)
        
        assert "session_1" in orchestrator._state_cache
        assert orchestrator._state_cache["session_1"].confidence_score == 0.9
    
    def test_load_state(self, orchestrator):
        """Test state loading."""
        state = ConversationState(
            client_id="client_123",
            session_id="session_1",
            current_agent="L2_SALES",
            conversation_history=[],
            internal_route_flag=False,
            confidence_score=0.85,
            primary_intent="SALES",
            metadata={}
        )
        
        orchestrator._state_cache["session_1"] = state
        
        loaded = orchestrator.load_state("session_1")
        
        assert loaded is not None
        assert loaded.current_agent == "L2_SALES"
    
    def test_load_state_returns_none_if_not_found(self, orchestrator):
        """Test loading non-existent state."""
        loaded = orchestrator.load_state("nonexistent_session")
        
        assert loaded is None
    
    def test_clear_state(self, orchestrator):
        """Test state clearing."""
        state = ConversationState(
            client_id="client_123",
            session_id="session_1",
            current_agent="L1_RECEPTIONIST",
            conversation_history=[],
            internal_route_flag=False,
            confidence_score=0.0,
            primary_intent="UNKNOWN",
            metadata={}
        )
        
        orchestrator._state_cache["session_1"] = state
        
        orchestrator.clear_state("session_1")
        
        assert "session_1" not in orchestrator._state_cache


class TestOrchestratorAuthentication:
    """Test JWT authentication."""
    
    @pytest.fixture
    def orchestrator(self):
        """Create orchestrator for auth tests."""
        config = Mock()
        config.get = Mock(return_value=0.85)
        logger = Mock()
        
        with patch('src.agents.orchestrator.WorkerCoordinatorAgent') as mock_coord_class:
            mock_coord = Mock()
            mock_coord_class.return_value = mock_coord
            
            orch = Orchestrator(config, logger)
            orch.coordinator = mock_coord
            
            return orch
    
    def test_authenticate_request_extracts_client_id(self, orchestrator):
        """Test successful authentication."""
        orchestrator.coordinator.validate_jwt = Mock(return_value={
            "client_id": "client_123",
            "exp": 9999999999
        })
        
        client_id = orchestrator.authenticate_request("valid_token")
        
        assert client_id == "client_123"
    
    def test_authenticate_request_raises_on_invalid_token(self, orchestrator):
        """Test authentication failure."""
        orchestrator.coordinator.validate_jwt = Mock(
            side_effect=Exception("Invalid token")
        )
        
        with pytest.raises(Exception, match="Invalid token"):
            orchestrator.authenticate_request("invalid_token")
    
    def test_authenticate_request_raises_on_missing_client_id(self, orchestrator):
        """Test authentication failure when client_id missing."""
        orchestrator.coordinator.validate_jwt = Mock(return_value={
            "exp": 9999999999
        })
        
        with pytest.raises(ValueError, match="client_id"):
            orchestrator.authenticate_request("token_without_client_id")


class TestOrchestratorHelperMethods:
    """Test helper methods."""
    
    @pytest.fixture
    def orchestrator(self):
        """Create orchestrator for helper tests."""
        config = Mock()
        config.get = Mock(return_value=0.85)
        logger = Mock()
        
        with patch('src.agents.orchestrator.WorkerCoordinatorAgent'):
            orch = Orchestrator(config, logger)
            orch.agents = {
                "L1_RECEPTIONIST": Mock(),
                "L2_SALES": Mock(),
                "L2_BILLING": Mock()
            }
            return orch
    
    def test_get_agent_by_name(self, orchestrator):
        """Test agent retrieval by name."""
        agent = orchestrator._get_agent_by_name("L1_RECEPTIONIST")
        
        assert agent is orchestrator.agents["L1_RECEPTIONIST"]
    
    def test_get_agent_by_name_case_insensitive(self, orchestrator):
        """Test case-insensitive agent retrieval."""
        agent = orchestrator._get_agent_by_name("l1_receptionist")
        
        assert agent is orchestrator.agents["L1_RECEPTIONIST"]
    
    def test_get_agent_by_name_raises_on_not_found(self, orchestrator):
        """Test error when agent not found."""
        with pytest.raises(ValueError, match="Agent not found"):
            orchestrator._get_agent_by_name("NONEXISTENT_AGENT")