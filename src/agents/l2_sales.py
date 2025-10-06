# ============================================================================
# FILE: src/agents/l2_sales.py
# ============================================================================
"""
L2 Sales Agent - Full Phase 2&3 Implementation.

This agent is responsible for:
- Answering product questions with enthusiasm
- Providing discount information
- Guiding purchase decisions
- Handling pricing inquiries
- Upselling when appropriate
"""

import json
from typing import Dict, Any

from src.agents.base_agent import BaseAgent
from src.models import ConversationState, StructuredLLMOutput, PrimaryIntent, NextAction


class L2SalesAgent(BaseAgent):
    """L2 Sales Agent - Sales specialist."""
    
    @property
    def agent_name(self) -> str:
        """Return agent identifier."""
        return "L2_SALES"
    
    @property
    def agent_type(self) -> str:
        """Return agent classification."""
        return "EXECUTOR"
    
    def process_request(self, state: ConversationState) -> StructuredLLMOutput:
        """
        Process sales inquiry and provide response.
        
        Args:
            state: Current conversation state
            
        Returns:
            StructuredLLMOutput with sales response
        """
        # Format conversation history
        history = self._format_conversation_history(state)
        
        # Get system prompt
        system_prompt = self.get_system_prompt()
        
        # Generate LLM response
        output = self._generate_llm_response(history, system_prompt)
        
        # Validate output actions are appropriate for L2 Sales
        validated_output = self._validate_l2_sales_actions(output)
        
        return validated_output
    
    def _validate_l2_sales_actions(self, output: StructuredLLMOutput) -> StructuredLLMOutput:
        """
        Ensure L2 Sales agent only uses allowed actions.
        
        Args:
            output: LLM output to validate
            
        Returns:
            Validated output with only allowed actions
        """
        allowed_actions = [
            NextAction.RESPOND_TO_CLIENT,
            NextAction.FINISH,
            NextAction.CLARIFY_REQUEST
        ]
        
        # L2 Sales cannot transfer to other agents
        if output.next_action not in allowed_actions:
            # Override with safe default
            output.next_action = NextAction.RESPOND_TO_CLIENT
        
        # Ensure intent stays SALES
        if output.primary_intent != PrimaryIntent.SALES:
            output.primary_intent = PrimaryIntent.SALES
        
        return output
    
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