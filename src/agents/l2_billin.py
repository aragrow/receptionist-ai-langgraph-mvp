# ============================================================================
# FILE: src/agents/l2_billing_agent.py
# ============================================================================
"""
L2 Billing Agent implementation.
Handles billing inquiries, invoices, payments, and account status.
Can initiate internal transfer back to L1 for sales-related issues.
"""

from src.agents.base_agent import BaseAgent
from src.models import ConversationState, StructuredLLMOutput, PrimaryIntent, NextAction


class L2BillingAgent(BaseAgent):
    """
    L2 Billing Agent - Specialized billing specialist.
    Handles invoices, payments, account balance, and billing disputes.
    Can transfer back to L1 when sales issues are detected.
    """
    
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
        Stub implementation for Phase 1.
        
        Args:
            state: Current conversation state
            
        Returns:
            StructuredLLMOutput with billing response
        """
        # Phase 1 stub: Return placeholder response
        return StructuredLLMOutput(
            response_text="L2 Billing Agent stub - awaiting Phase 2 implementation",
            confidence_score=1.0,
            primary_intent=PrimaryIntent.BILLING,
            next_action=NextAction.RESPOND_TO_CLIENT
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
    
    def _should_route_to_l1(self, state: ConversationState) -> bool:
        """
        Determine if internal transfer to L1 is needed.
        Stub implementation for Phase 1.
        
        Args:
            state: Current conversation state
            
        Returns:
            False (placeholder for Phase 1)
        """
        # Phase 1 stub: Return False
        # Phase 2+: Will analyze conversation for sales context
        return False