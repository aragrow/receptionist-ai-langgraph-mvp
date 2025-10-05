# ============================================================================
# FILE: src/agents/l1_receptionist.py
# ============================================================================
"""
L1 Receptionist Agent implementation.
Responsible for classifying user intent and routing to appropriate specialist agents.
"""

from src.agents.base_agent import BaseAgent
from src.models import ConversationState, StructuredLLMOutput, PrimaryIntent, NextAction


class L1ReceptionistAgent(BaseAgent):
    """
    L1 Receptionist Agent - First point of contact for customer inquiries.
    Classifies intent as SALES, BILLING, or requests CLARIFICATION.
    """
    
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
        Process user request and determine routing action.
        Stub implementation for Phase 1.
        
        Args:
            state: Current conversation state
            
        Returns:
            StructuredLLMOutput with classification and routing decision
        """
        # Phase 1 stub: Return placeholder response
        return StructuredLLMOutput(
            response_text="L1 Receptionist stub - awaiting Phase 2 implementation",
            confidence_score=1.0,
            primary_intent=PrimaryIntent.CLARIFY,
            next_action=NextAction.CLARIFY_REQUEST
        )
    
    def calculate_confidence(self, llm_output: str) -> float:
        """
        Extract confidence score from LLM output.
        Stub implementation for Phase 1.
        
        Args:
            llm_output: Raw LLM response string
            
        Returns:
            Confidence score (1.0 placeholder for Phase 1)
        """
        # Phase 1 stub: Return fixed confidence
        return 1.0