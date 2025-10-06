# ============================================================================
# FILE: src/agents/l2_billing.py
# ============================================================================
"""
L2 Billing Agent - Full Phase 2&3 Implementation.

This agent is responsible for:
- Answering invoice questions
- Explaining payment status
- Providing account balance information
- Handling billing disputes
- Detecting and transferring sales issues back to L1
"""

import json
from typing import Dict, Any

from src.agents.base_agent import BaseAgent
from src.models import ConversationState, StructuredLLMOutput, PrimaryIntent, NextAction


class L2BillingAgent(BaseAgent):
    """L2 Billing Agent - Billing specialist with internal transfer capability."""
    
    @property
    def agent_name(self) -> str:
        """Return agent identifier."""
        return "L2_BILLING"
    
    @property
    def agent_type(self) -> str:
        """Return agent classification."""
        return "EXECUTOR"
    
    def process_request(self, state: ConversationState) -> StructuredLLMOutput:
        """
        Process billing inquiry and provide response.
        
        Args:
            state: Current conversation state
            
        Returns:
            StructuredLLMOutput with billing response or transfer decision
        """
        # Format conversation history
        history = self._format_conversation_history(state)
        
        # Get system prompt
        system_prompt = self.get_system_prompt()
        
        # Check if we should route to L1 for sales context
        if self._should_route_to_l1(state):
            return StructuredLLMOutput(
                response_text=(
                    "I notice you're asking about sales-related topics. "
                    "Let me transfer you to the right specialist."
                ),
                confidence_score=0.90,
                primary_intent=PrimaryIntent.BILLING,
                next_action=NextAction.INTERNAL_L1_TRANSFER
            )
        
        # Generate LLM response
        output = self._generate_llm_response(history, system_prompt)
        
        # Validate output actions are appropriate for L2 Billing
        validated_output = self._validate_l2_billing_actions(output)
        
        return validated_output
    
    def _validate_l2_billing_actions(self, output: StructuredLLMOutput) -> StructuredLLMOutput:
        """
        Ensure L2 Billing agent only uses allowed actions.
        
        Args:
            output: LLM output to validate
            
        Returns:
            Validated output with only allowed actions
        """
        allowed_actions = [
            NextAction.RESPOND_TO_CLIENT,
            NextAction.FINISH,
            NextAction.INTERNAL_L1_TRANSFER,
            NextAction.CLARIFY_REQUEST
        ]
        
        if output.next_action not in allowed_actions:
            # Override with safe default
            output.next_action = NextAction.RESPOND_TO_CLIENT
        
        return output
    
    def _should_route_to_l1(self, state: ConversationState) -> bool:
        """
        Determine if internal transfer to L1 is needed for sales context.
        
        Args:
            state: Current conversation state
            
        Returns:
            True if sales context detected, False otherwise
        """
        # Get last user message
        last_message = state.get_last_message()
        
        if not last_message or last_message.get("role") != "user":
            return False
        
        content = last_message.get("content", "").lower()
        
        # Sales keywords that trigger transfer
        sales_keywords = [
            "discount", "discounts", "buy", "purchase", "product", "products",
            "price", "pricing", "upgrade", "deal", "deals", "promotion",
            "sale", "sales", "offer", "special"
        ]
        
        # Check for sales keywords
        for keyword in sales_keywords:
            if keyword in content:
                return True
        
        return False
    
    def calculate_confidence(self, llm_output: str) -> float:
        """
        Parse LLM output for confidence score.
        
        Args:
            llm_output: Raw LLM output string (JSON)
            
        Returns:
            Confidence score (0.0-1.0)
        """
        try:
            output_dict = json.loads(llm_output)
            confidence = output_dict.get("confidence_score", 0.0)
            
            # Validate range
            if not isinstance(confidence, (int, float)):
                return 0.0
            
            return max(0.0, min(1.0, float(confidence)))
            
        except (json.JSONDecodeError, KeyError, ValueError):
            return 0.0