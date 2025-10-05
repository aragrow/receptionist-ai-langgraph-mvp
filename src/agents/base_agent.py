# File: src/agents/base_agent.py
"""
BaseAgent - Abstract base class for all agents.

This class defines the core contract that all specialized agents must implement.
It provides common functionality for LLM interaction, conversation formatting,
and output validation.
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional

from src.models import ConversationState, StructuredLLMOutput, AgentPrompt


class BaseAgent(ABC):
    """Abstract base class for all agent types."""
    
    def __init__(self, name: str, prompt_data: AgentPrompt, coordinator: Optional[Any] = None):
        """
        Initialize the base agent.
        
        Args:
            name: Agent instance name
            prompt_data: AgentPrompt containing system prompt and persona
            coordinator: WorkerCoordinatorAgent instance for I/O operations
        """
        self._name = name
        self._prompt_data = prompt_data
        self.coordinator = coordinator
    
    @property
    @abstractmethod
    def agent_name(self) -> str:
        """Agent identifier (must be overridden)."""
        pass
    
    @property
    @abstractmethod
    def agent_type(self) -> str:
        """Agent classification (must be overridden)."""
        pass
    
    @abstractmethod
    def process_request(self, state: ConversationState) -> StructuredLLMOutput:
        """
        Main execution method - must be implemented by subclasses.
        
        Args:
            state: Current conversation state
            
        Returns:
            StructuredLLMOutput with agent's response and routing decision
        """
        raise NotImplementedError("Subclasses must implement process_request()")
    
    @abstractmethod
    def calculate_confidence(self, llm_output: str) -> float:
        """
        Parse LLM output for confidence score.
        
        Args:
            llm_output: Raw LLM output string
            
        Returns:
            Confidence score (0.0-1.0)
        """
        raise NotImplementedError("Subclasses must implement calculate_confidence()")
    
    # ================== CONCRETE HELPER METHODS ==================
    
    def _generate_llm_response(self, conversation_history: List[Dict], system_instruction: str) -> StructuredLLMOutput:
        """
        Generate LLM response by delegating to coordinator.
        
        Args:
            conversation_history: List of message dicts with 'role' and 'content'
            system_instruction: System prompt for the LLM
            
        Returns:
            Validated StructuredLLMOutput
        """
        if not self.coordinator:
            raise RuntimeError("Coordinator not initialized - cannot generate LLM response")
        
        return self.coordinator.call_llm(conversation_history, system_instruction)
    
    def _format_conversation_history(self, state: ConversationState) -> List[Dict]:
        """
        Convert conversation state to LLM-compatible format.
        
        Args:
            state: Current conversation state
            
        Returns:
            List of message dicts formatted for LLM
        """
        formatted_history = []
        
        for message in state.conversation_history:
            formatted_history.append({
                "role": message.get("role", "user"),
                "content": message.get("content", "")
            })
        
        return formatted_history
    
    def _validate_output(self, output: Dict) -> StructuredLLMOutput:
        """
        Validate LLM response using Pydantic.
        
        Args:
            output: Dict to validate
            
        Returns:
            Validated StructuredLLMOutput
        """
        try:
            return StructuredLLMOutput.model_validate(output)
        except Exception as e:
            # Return safe fallback
            return StructuredLLMOutput(
                response_text="I need more information to help you properly.",
                confidence_score=0.0,
                primary_intent="UNKNOWN",
                next_action="CLARIFY_REQUEST"
            )
    
    def get_system_prompt(self) -> str:
        """
        Return agent's system prompt.
        
        Returns:
            System prompt string
        """
        return self._prompt_data.system_prompt
    
    def get_persona(self) -> str:
        """
        Return agent's persona description.
        
        Returns:
            Persona description string
        """
        return self._prompt_data.persona_description