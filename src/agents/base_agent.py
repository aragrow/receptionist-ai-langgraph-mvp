# ============================================================================
# FILE: src/agents/base_agent.py
# ============================================================================
"""
Abstract base agent class for ReceptiFlow AI.
Defines the contract and common functionality for all agent types.
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from src.models import ConversationState, StructuredLLMOutput, AgentPrompt


class BaseAgent(ABC):
    """
    Abstract base class for all ReceptiFlow AI agents.
    Provides common functionality and enforces implementation contract.
    """
    
    def __init__(
        self,
        name: str,
        prompt_data: AgentPrompt,
        coordinator: Optional[Any] = None
    ):
        """
        Initialize base agent.
        
        Args:
            name: Agent instance name
            prompt_data: AgentPrompt containing system prompt and persona
            coordinator: Reference to WorkerCoordinatorAgent (None in Phase 1)
        """
        self._name = name
        self._prompt_data = prompt_data
        self._coordinator = coordinator
    
    @property
    @abstractmethod
    def agent_name(self) -> str:
        """
        Agent identifier property.
        Must be implemented by subclasses.
        
        Returns:
            Agent name string (e.g., "L1_RECEPTIONIST")
        """
        raise NotImplementedError("Subclasses must implement agent_name property")
    
    @property
    @abstractmethod
    def agent_type(self) -> str:
        """
        Agent classification property.
        Must be implemented by subclasses.
        
        Returns:
            Agent type string (e.g., "CLASSIFIER", "EXECUTOR")
        """
        raise NotImplementedError("Subclasses must implement agent_type property")
    
    @abstractmethod
    def process_request(self, state: ConversationState) -> StructuredLLMOutput:
        """
        Main execution method for processing user requests.
        Must be implemented by subclasses.
        
        Args:
            state: Current conversation state
            
        Returns:
            StructuredLLMOutput with response and routing decision
        """
        raise NotImplementedError("Subclasses must implement process_request method")
    
    @abstractmethod
    def calculate_confidence(self, llm_output: str) -> float:
        """
        Parse LLM output and extract confidence score.
        Must be implemented by subclasses.
        
        Args:
            llm_output: Raw LLM response string
            
        Returns:
            Confidence score (0.0-1.0)
        """
        raise NotImplementedError("Subclasses must implement calculate_confidence method")
    
    def _generate_llm_response(
        self,
        conversation_history: List[Dict[str, str]],
        system_instruction: str
    ) -> StructuredLLMOutput:
        """
        Generate LLM response by delegating to coordinator.
        Stub implementation for Phase 1 (will be functional in Phase 2).
        
        Args:
            conversation_history: List of conversation messages
            system_instruction: System prompt text
            
        Returns:
            StructuredLLMOutput (stub for Phase 1)
        """
        if self._coordinator is None:
            # Phase 1 stub: Return placeholder output
            return StructuredLLMOutput(
                response_text="Coordinator not initialized - Phase 1 stub",
                confidence_score=0.0,
                primary_intent="UNKNOWN",
                next_action="CLARIFY_REQUEST"
            )
        
        # Phase 2+: Actual implementation will call coordinator
        return self._coordinator.call_llm(conversation_history, system_instruction)
    
    def _format_conversation_history(self, state: ConversationState) -> List[Dict[str, str]]:
        """
        Convert conversation state to LLM-compatible format.
        
        Args:
            state: Current conversation state
            
        Returns:
            Formatted conversation history
        """
        return state.conversation_history.copy()
    
    def _validate_output(self, output: Dict[str, Any]) -> StructuredLLMOutput:
        """
        Validate LLM response using Pydantic model.
        
        Args:
            output: Raw output dictionary from LLM
            
        Returns:
            Validated StructuredLLMOutput instance
            
        Raises:
            ValidationError: If output doesn't match schema
        """
        return StructuredLLMOutput.model_validate(output)
    
    def get_system_prompt(self) -> str:
        """
        Retrieve agent's system prompt.
        
        Returns:
            System prompt text
        """
        return self._prompt_data.system_prompt
    
    def get_persona(self) -> str:
        """
        Retrieve agent's persona description.
        
        Returns:
            Persona description text
        """
        return self._prompt_data.persona_description