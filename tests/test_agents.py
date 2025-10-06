# File: tests/test_agents.py
"""
Unit tests for agent implementations.

Tests cover:
- L1 Receptionist classification logic
- L2 Sales agent behavior
- L2 Billing agent with internal transfer
- Confidence calculation
- Action validation
"""

import pytest
import json
from unittest.mock import Mock, MagicMock
from datetime import datetime, timezone

from src.agents.l1_receptionist import L1ReceptionistAgent
from src.agents.l2_sales import L2SalesAgent
from src.agents.l2_billing import L2BillingAgent
from src.models import ConversationState, StructuredLLMOutput, AgentPrompt


class TestL1ReceptionistAgent:
    """Test L1 Receptionist agent functionality."""
    
    @pytest.fixture
    def agent_prompt(self):
        """Create mock agent prompt."""
        return AgentPrompt(
            agent_name="L1_RECEPTIONIST",
            system_prompt="You are L1 Receptionist",
            persona_description="Professional classifier",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
    
    @pytest.fixture
    def mock_coordinator(self):
        """Create mock coordinator."""
        coordinator = Mock()
        coordinator.call_llm = Mock()
        return coordinator
    
    @pytest.fixture
    def agent(self, agent_prompt, mock_coordinator):
        """Create L1 agent instance."""
        return L1ReceptionistAgent(
            name="L1_RECEPTIONIST",
            prompt_data=agent_prompt,
            coordinator=mock_coordinator
        )
    
    def test_agent_properties(self, agent):
        """Test agent properties."""
        assert agent.agent_name == "L1_RECEPTIONIST"
        assert agent.agent_type == "CLASSIFIER"
    
    def test_process_request_calls_llm(self, agent, mock_coordinator):
        """Test process_request calls LLM."""
        state = ConversationState(
            client_id="client_123",
            session_id="session_1",
            current_agent="L1_RECEPTIONIST",
            conversation_history=[{"role": "user", "content": "Hello"}],
            internal_route_flag=False,
            confidence_score=0.0,
            primary_intent="UNKNOWN",
            metadata={}
        )
        
        mock_output = StructuredLLMOutput(
            response_text="Response",
            confidence_score=0.9,
            primary_intent="SALES",
            next_action="ROUTE_SALES"
        )
        
        mock_coordinator.call_llm = Mock(return_value=mock_output)
        
        result = agent.process_request(state)
        
        assert mock_coordinator.call_llm.called
        assert isinstance(result, StructuredLLMOutput)
    
    def test_process_request_adds_context_for_internal_reroute(self, agent, mock_coordinator):
        """Test internal reroute context addition."""
        state = ConversationState(
            client_id="client_123",
            session_id="session_1",
            current_agent="L1_RECEPTIONIST",
            conversation_history=[{"role": "user", "content": "I want a discount"}],
            internal_route_flag=True,  # Internal reroute from L2 Billing
            confidence_score=0.0,
            primary_intent="UNKNOWN",
            metadata={}
        )
        
        mock_output = StructuredLLMOutput(
            response_text="Routing to sales",
            confidence_score=0.9,
            primary_intent="SALES",
            next_action="ROUTE_SALES"
        )
        
        mock_coordinator.call_llm = Mock(return_value=mock_output)
        
        agent.process_request(state)
        
        # Verify system prompt includes internal reroute context
        call_args = mock_coordinator.call_llm.call_args
        system_prompt = call_args[0][1]
        assert "transferred from L2 Billing" in system_prompt
    
    def test_validate_l1_actions_allows_valid_actions(self, agent):
        """Test L1 action validation allows correct actions."""
        output = StructuredLLMOutput(
            response_text="Response",
            confidence_score=0.9,
            primary_intent="SALES",
            next_action="ROUTE_SALES"
        )
        
        validated = agent._validate_l1_actions(output)
        
        assert validated.next_action == "ROUTE_SALES"
    
    def test_validate_l1_actions_rejects_invalid_actions(self, agent):
        """Test L1 action validation rejects invalid actions."""
        output = StructuredLLMOutput(
            response_text="Response",
            confidence_score=0.9,
            primary_intent="SALES",
            next_action="INTERNAL_L1_TRANSFER"  # Not allowed for L1
        )
        
        validated = agent._validate_l1_actions(output)
        
        # Should override with safe action
        assert validated.next_action == "CLARIFY_REQUEST"
        assert validated.confidence_score <= 0.75
    
    def test_calculate_confidence_parses_json(self, agent):
        """Test confidence calculation from JSON."""
        llm_output = json.dumps({
            "confidence_score": 0.87,
            "response_text": "Test",
            "primary_intent": "SALES",
            "next_action": "ROUTE_SALES"
        })
        
        confidence = agent.calculate_confidence(llm_output)
        
        assert confidence == 0.87
    
    def test_calculate_confidence_handles_invalid_json(self, agent):
        """Test confidence calculation with invalid JSON."""
        llm_output = "Not valid JSON"
        
        confidence = agent.calculate_confidence(llm_output)
        
        assert confidence == 0.0
    
    def test_calculate_confidence_clamps_range(self, agent):
        """Test confidence is clamped to valid range."""
        llm_output = json.dumps({"confidence_score": 1.5})
        
        confidence = agent.calculate_confidence(llm_output)
        
        assert 0.0 <= confidence <= 1.0
    
    def test_should_clarify_with_low_confidence(self, agent):
        """Test clarification needed for low confidence."""
        assert agent._should_clarify(0.70, "SALES") is True
        assert agent._should_clarify(0.84, "SALES") is True
    
    def test_should_clarify_with_unknown_intent(self, agent):
        """Test clarification needed for unknown intent."""
        assert agent._should_clarify(0.90, "UNKNOWN") is True
        assert agent._should_clarify(0.95, "CLARIFY") is True
    
    def test_should_not_clarify_with_high_confidence(self, agent):
        """Test no clarification needed for high confidence."""
        assert agent._should_clarify(0.85, "SALES") is False
        assert agent._should_clarify(0.92, "BILLING") is False


class TestL2SalesAgent:
    """Test L2 Sales agent functionality."""
    
    @pytest.fixture
    def agent_prompt(self):
        """Create mock agent prompt."""
        return AgentPrompt(
            agent_name="L2_SALES",
            system_prompt="You are L2 Sales Agent",
            persona_description="Enthusiastic sales specialist",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
    
    @pytest.fixture
    def mock_coordinator(self):
        """Create mock coordinator."""
        coordinator = Mock()
        coordinator.call_llm = Mock()
        return coordinator
    
    @pytest.fixture
    def agent(self, agent_prompt, mock_coordinator):
        """Create L2 Sales agent instance."""
        return L2SalesAgent(
            name="L2_SALES",
            prompt_data=agent_prompt,
            coordinator=mock_coordinator
        )
    
    def test_agent_properties(self, agent):
        """Test agent properties."""
        assert agent.agent_name == "L2_SALES"
        assert agent.agent_type == "EXECUTOR"
    
    def test_process_request_calls_llm(self, agent, mock_coordinator):
        """Test process_request calls LLM."""
        state = ConversationState(
            client_id="client_123",
            session_id="session_1",
            current_agent="L2_SALES",
            conversation_history=[{"role": "user", "content": "What's the price?"}],
            internal_route_flag=False,
            confidence_score=0.0,
            primary_intent="SALES",
            metadata={}
        )
        
        mock_output = StructuredLLMOutput(
            response_text="The price is $100",
            confidence_score=0.95,
            primary_intent="SALES",
            next_action="RESPOND_TO_CLIENT"
        )
        
        mock_coordinator.call_llm = Mock(return_value=mock_output)
        
        result = agent.process_request(state)
        
        assert mock_coordinator.call_llm.called
        assert isinstance(result, StructuredLLMOutput)
    
    def test_validate_l2_sales_actions_allows_valid_actions(self, agent):
        """Test L2 Sales action validation allows correct actions."""
        output = StructuredLLMOutput(
            response_text="Response",
            confidence_score=0.9,
            primary_intent="SALES",
            next_action="RESPOND_TO_CLIENT"
        )
        
        validated = agent._validate_l2_sales_actions(output)
        
        assert validated.next_action == "RESPOND_TO_CLIENT"
    
    def test_validate_l2_sales_actions_rejects_routing(self, agent):
        """Test L2 Sales cannot route to other agents."""
        output = StructuredLLMOutput(
            response_text="Response",
            confidence_score=0.9,
            primary_intent="SALES",
            next_action="ROUTE_BILLING"  # Not allowed for L2 Sales
        )
        
        validated = agent._validate_l2_sales_actions(output)
        
        # Should override with safe action
        assert validated.next_action == "RESPOND_TO_CLIENT"
    
    def test_validate_l2_sales_actions_enforces_sales_intent(self, agent):
        """Test L2 Sales enforces SALES intent."""
        output = StructuredLLMOutput(
            response_text="Response",
            confidence_score=0.9,
            primary_intent="BILLING",  # Wrong intent
            next_action="RESPOND_TO_CLIENT"
        )
        
        validated = agent._validate_l2_sales_actions(output)
        
        # Should override intent
        assert validated.primary_intent == "SALES"
    
    def test_calculate_confidence(self, agent):
        """Test confidence calculation."""
        llm_output = json.dumps({"confidence_score": 0.93})
        
        confidence = agent.calculate_confidence(llm_output)
        
        assert confidence == 0.93


class TestL2BillingAgent:
    """Test L2 Billing agent functionality."""
    
    @pytest.fixture
    def agent_prompt(self):
        """Create mock agent prompt."""
        return AgentPrompt(
            agent_name="L2_BILLING",
            system_prompt="You are L2 Billing Agent",
            persona_description="Detail-oriented billing specialist",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
    
    @pytest.fixture
    def mock_coordinator(self):
        """Create mock coordinator."""
        coordinator = Mock()
        coordinator.call_llm = Mock()
        return coordinator
    
    @pytest.fixture
    def agent(self, agent_prompt, mock_coordinator):
        """Create L2 Billing agent instance."""
        return L2BillingAgent(
            name="L2_BILLING",
            prompt_data=agent_prompt,
            coordinator=mock_coordinator
        )
    
    def test_agent_properties(self, agent):
        """Test agent properties."""
        assert agent.agent_name == "L2_BILLING"
        assert agent.agent_type == "EXECUTOR"
    
    def test_process_request_normal_billing(self, agent, mock_coordinator):
        """Test normal billing request processing."""
        state = ConversationState(
            client_id="client_123",
            session_id="session_1",
            current_agent="L2_BILLING",
            conversation_history=[{"role": "user", "content": "Where's my invoice?"}],
            internal_route_flag=False,
            confidence_score=0.0,
            primary_intent="BILLING",
            metadata={}
        )
        
        mock_output = StructuredLLMOutput(
            response_text="Here's your invoice information",
            confidence_score=0.94,
            primary_intent="BILLING",
            next_action="RESPOND_TO_CLIENT"
        )
        
        mock_coordinator.call_llm = Mock(return_value=mock_output)
        
        result = agent.process_request(state)
        
        assert result.next_action == "RESPOND_TO_CLIENT"
    
    def test_process_request_detects_sales_context(self, agent):
        """Test L2 Billing detects sales context for internal transfer."""
        state = ConversationState(
            client_id="client_123",
            session_id="session_1",
            current_agent="L2_BILLING",
            conversation_history=[
                {"role": "user", "content": "Can I get a discount on my next purchase?"}
            ],
            internal_route_flag=False,
            confidence_score=0.0,
            primary_intent="BILLING",
            metadata={}
        )
        
        result = agent.process_request(state)
        
        # Should detect sales keyword and initiate transfer
        assert result.next_action == "INTERNAL_L1_TRANSFER"
        assert result.confidence_score == 0.90
    
    def test_validate_l2_billing_actions_allows_internal_transfer(self, agent):
        """Test L2 Billing allows internal transfer."""
        output = StructuredLLMOutput(
            response_text="Transferring",
            confidence_score=0.9,
            primary_intent="BILLING",
            next_action="INTERNAL_L1_TRANSFER"
        )
        
        validated = agent._validate_l2_billing_actions(output)
        
        assert validated.next_action == "INTERNAL_L1_TRANSFER"
    
    def test_validate_l2_billing_actions_rejects_invalid_actions(self, agent):
        """Test L2 Billing rejects invalid actions."""
        output = StructuredLLMOutput(
            response_text="Response",
            confidence_score=0.9,
            primary_intent="BILLING",
            next_action="ROUTE_SALES"  # Not allowed
        )
        
        validated = agent._validate_l2_billing_actions(output)
        
        assert validated.next_action == "RESPOND_TO_CLIENT"
    
    def test_should_route_to_l1_with_sales_keywords(self, agent):
        """Test sales keyword detection."""
        state = ConversationState(
            client_id="client_123",
            session_id="session_1",
            current_agent="L2_BILLING",
            conversation_history=[
                {"role": "user", "content": "I want to buy a product"}
            ],
            internal_route_flag=False,
            confidence_score=0.0,
            primary_intent="BILLING",
            metadata={}
        )
        
        assert agent._should_route_to_l1(state) is True
    
    def test_should_route_to_l1_detects_discount(self, agent):
        """Test discount keyword detection."""
        state = ConversationState(
            client_id="client_123",
            session_id="session_1",
            current_agent="L2_BILLING",
            conversation_history=[
                {"role": "user", "content": "Do you have any discounts?"}
            ],
            internal_route_flag=False,
            confidence_score=0.0,
            primary_intent="BILLING",
            metadata={}
        )
        
        assert agent._should_route_to_l1(state) is True
    
    def test_should_route_to_l1_detects_pricing(self, agent):
        """Test pricing keyword detection."""
        state = ConversationState(
            client_id="client_123",
            session_id="session_1",
            current_agent="L2_BILLING",
            conversation_history=[
                {"role": "user", "content": "What's the pricing for upgrades?"}
            ],
            internal_route_flag=False,
            confidence_score=0.0,
            primary_intent="BILLING",
            metadata={}
        )
        
        assert agent._should_route_to_l1(state) is True
    
    def test_should_not_route_for_billing_only(self, agent):
        """Test no routing for pure billing queries."""
        state = ConversationState(
            client_id="client_123",
            session_id="session_1",
            current_agent="L2_BILLING",
            conversation_history=[
                {"role": "user", "content": "Show me my invoice"}
            ],
            internal_route_flag=False,
            confidence_score=0.0,
            primary_intent="BILLING",
            metadata={}
        )
        
        assert agent._should_route_to_l1(state) is False
    
    def test_should_route_returns_false_for_empty_history(self, agent):
        """Test routing check with empty history."""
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
        
        assert agent._should_route_to_l1(state) is False
    
    def test_calculate_confidence(self, agent):
        """Test confidence calculation."""
        llm_output = json.dumps({"confidence_score": 0.88})
        
        confidence = agent.calculate_confidence(llm_output)
        
        assert confidence == 0.88


class TestBaseAgentFunctionality:
    """Test base agent common functionality."""
    
    @pytest.fixture
    def agent_prompt(self):
        """Create mock agent prompt."""
        return AgentPrompt(
            agent_name="L1_RECEPTIONIST",
            system_prompt="Test system prompt",
            persona_description="Test persona",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
    
    @pytest.fixture
    def mock_coordinator(self):
        """Create mock coordinator."""
        return Mock()
    
    @pytest.fixture
    def agent(self, agent_prompt, mock_coordinator):
        """Create agent instance."""
        return L1ReceptionistAgent(
            name="L1_RECEPTIONIST",
            prompt_data=agent_prompt,
            coordinator=mock_coordinator
        )
    
    def test_get_system_prompt(self, agent):
        """Test system prompt retrieval."""
        prompt = agent.get_system_prompt()
        
        assert prompt == "Test system prompt"
    
    def test_get_persona(self, agent):
        """Test persona retrieval."""
        persona = agent.get_persona()
        
        assert persona == "Test persona"
    
    def test_format_conversation_history(self, agent):
        """Test conversation history formatting."""
        state = ConversationState(
            client_id="client_123",
            session_id="session_1",
            current_agent="L1_RECEPTIONIST",
            conversation_history=[
                {"role": "user", "content": "Hello"},
                {"role": "assistant", "content": "Hi there"}
            ],
            internal_route_flag=False,
            confidence_score=0.0,
            primary_intent="UNKNOWN",
            metadata={}
        )
        
        formatted = agent._format_conversation_history(state)
        
        assert len(formatted) == 2
        assert formatted[0]["role"] == "user"
        assert formatted[0]["content"] == "Hello"
        assert formatted[1]["role"] == "assistant"
        assert formatted[1]["content"] == "Hi there"
    
    def test_validate_output_with_valid_dict(self, agent):
        """Test output validation with valid dict."""
        output_dict = {
            "response_text": "Test response",
            "confidence_score": 0.9,
            "primary_intent": "SALES",
            "next_action": "ROUTE_SALES"
        }
        
        validated = agent._validate_output(output_dict)
        
        assert isinstance(validated, StructuredLLMOutput)
        assert validated.confidence_score == 0.9
    
    def test_validate_output_returns_fallback_on_error(self, agent):
        """Test output validation returns fallback on error."""
        invalid_dict = {"invalid": "data"}
        
        validated = agent._validate_output(invalid_dict)
        
        assert isinstance(validated, StructuredLLMOutput)
        assert validated.confidence_score == 0.0
        assert validated.next_action == "CLARIFY_REQUEST"
    
    def test_generate_llm_response_requires_coordinator(self, agent_prompt):
        """Test LLM generation requires coordinator."""
        agent = L1ReceptionistAgent(
            name="L1_RECEPTIONIST",
            prompt_data=agent_prompt,
            coordinator=None  # No coordinator
        )
        
        with pytest.raises(RuntimeError, match="Coordinator not initialized"):
            agent._generate_llm_response([], "System prompt")