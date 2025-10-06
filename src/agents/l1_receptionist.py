# ============================================================================
# FILE: src/agents/l1_receptionist.py
# ============================================================================
"""
L1 Receptionist Agent - Full Phase 2&3 Implementation.

This agent is responsible for:
- Classifying customer intent as SALES, BILLING, or UNCLEAR
- Calculating confidence scores based on clarity
- Routing to appropriate L2 specialist agents
- Requesting clarification when confidence is low
"""

import json
from typing import Dict, Any

from src.agents.base_agent import BaseAgent
from src.models import ConversationState, StructuredLLMOutput, PrimaryIntent, NextAction


class L1ReceptionistAgent(BaseAgent):
    """L1 Receptionist - Intent classifier and router."""
    
    @property
    def agent_name(self) -> str:
        """Return agent identifier."""
        return "L1_RECEPTIONIST"
    
    @property
    def agent_type(self) -> str:
        """Return agent classification."""
        return "CLASSIFIER"
    
    def process_request(self, state: ConversationState) -> StructuredLLMOutput:
        """
        Process user request and determine routing.
        
        Args:
            state: Current conversation state
            
        Returns:
            StructuredLLMOutput with classification and routing decision
        """
        # Format conversation history
        history = self._format_conversation_history(state)
        
        # Get system prompt
        system_prompt = self.get_system_prompt()
        
        # Add context if this is an internal reroute from L2 Billing
        if state.internal_route_flag:
            system_prompt += (
                "\n\nCONTEXT: This request was transferred from L2 Billing Agent "
                "because it contains sales-related content. Please re-classify the intent."
            )
        
        # Generate LLM response
        output = self._generate_llm_response(history, system_prompt)
        
        # Validate output actions are appropriate for L1
        validated_output = self._validate_l1_actions(output)
        
        return validated_output
    
    def _validate_l1_actions(self, output: StructuredLLMOutput) -> StructuredLLMOutput:
        """
        Ensure L1 agent only uses allowed actions.
        
        Args:
            output: LLM output to validate
            
        Returns:
            Validated output with only allowed actions
        """
        allowed_actions = [
            NextAction.ROUTE_SALES,
            NextAction.ROUTE_BILLING,
            NextAction.CLARIFY_REQUEST
        ]
        
        if output.next_action not in allowed_actions:
            # Override with safe default
            output.next_action = NextAction.CLARIFY_REQUEST
            output.confidence_score = min(output.confidence_score, 0.75)
        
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
    
    def _should_clarify(self, confidence: float, intent: str) -> bool:
        """
        Determine if clarification is needed.
        
        Args:
            confidence: Confidence score
            intent: Classified intent
            
        Returns:
            True if clarification needed, False otherwise
        """
        if confidence < 0.85:
            return True
        
        if intent in [PrimaryIntent.UNKNOWN.value, PrimaryIntent.CLARIFY.value]:
            return True
        
        return False