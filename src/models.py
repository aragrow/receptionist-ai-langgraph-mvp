# ============================================================================
# FILE: src/models.py
# ============================================================================
"""
Pydantic V2 data models for ReceptiFlow AI.
Defines all data structures for database entities, state management, and LLM outputs.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, field_validator, EmailStr, ConfigDict
from enum import Enum


class AccountStatus(str, Enum):
    """Client account status enumeration."""
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    CLOSED = "CLOSED"


class PrimaryIntent(str, Enum):
    """Primary intent classification enumeration."""
    SALES = "SALES"
    BILLING = "BILLING"
    CLARIFY = "CLARIFY"
    UNKNOWN = "UNKNOWN"


class NextAction(str, Enum):
    """Next action enumeration for agent routing."""
    ROUTE_SALES = "ROUTE_SALES"
    ROUTE_BILLING = "ROUTE_BILLING"
    INTERNAL_L1_TRANSFER = "INTERNAL_L1_TRANSFER"
    RESPOND_TO_CLIENT = "RESPOND_TO_CLIENT"
    CLARIFY_REQUEST = "CLARIFY_REQUEST"
    FINISH = "FINISH"


class AgentPrompt(BaseModel):
    """
    Agent system prompt configuration stored in MongoDB.
    Contains the system instruction and persona for each agent type.
    """
    
    model_config = ConfigDict(
        populate_by_name=True,
        arbitrary_types_allowed=True,
        json_schema_extra={
            "example": {
                "agent_name": "L1_RECEPTIONIST",
                "system_prompt": "You are a professional receptionist...",
                "persona_description": "Professional, courteous, efficient classifier"
            }
        }
    )
    
    id: Optional[str] = Field(default=None, alias="_id")
    agent_name: str = Field(..., description="Unique agent identifier")
    system_prompt: str = Field(..., description="Complete system instruction text")
    persona_description: str = Field(..., description="Agent personality and behavior description")
    created_at: datetime = Field(default_factory=lambda: datetime.now(datetime.now(datetime.UTC)))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(datetime.now(datetime.UTC)))
    
    @field_validator('agent_name')
    @classmethod
    def validate_agent_name(cls, v: str) -> str:
        """Validate agent name is one of the expected values."""
        valid_names = ["L1_RECEPTIONIST", "L2_SALES", "L2_BILLING"]
        if v not in valid_names:
            raise ValueError(f"Agent name must be one of: {', '.join(valid_names)}")
        return v


class Client(BaseModel):
    """
    Client entity stored in MongoDB.
    Represents a customer with account information and history.
    """
    
    model_config = ConfigDict(
        populate_by_name=True,
        arbitrary_types_allowed=True
    )
    
    id: Optional[str] = Field(default=None, alias="_id")
    client_id: str = Field(..., description="Business identifier (indexed)")
    name: str = Field(..., description="Client company or person name")
    email: EmailStr = Field(..., description="Client email address")
    account_status: AccountStatus = Field(default=AccountStatus.ACTIVE)
    account_history: str = Field(default="{}", description="JSON string containing historical data")
    created_at: datetime = Field(default_factory=lambda: datetime.now(datetime.now(datetime.UTC)))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(datetime.now(datetime.UTC)))


class Vendor(BaseModel):
    """
    Vendor entity stored in MongoDB.
    Represents a service provider or partner vendor.
    """
    
    model_config = ConfigDict(
        populate_by_name=True,
        arbitrary_types_allowed=True
    )
    
    id: Optional[str] = Field(default=None, alias="_id")
    vendor_id: str = Field(..., description="Business identifier (indexed)")
    name: str = Field(..., description="Vendor company name")
    service_type: str = Field(..., description="Type of service provided")
    contact_email: EmailStr = Field(..., description="Vendor contact email")
    created_at: datetime = Field(default_factory=lambda: datetime.now(datetime.now(datetime.UTC)))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(datetime.now(datetime.UTC)))


class ConversationState(BaseModel):
    """
    In-memory conversation state (not persisted to database).
    Tracks the current state of a conversation session.
    """
    
    model_config = ConfigDict(arbitrary_types_allowed=True)
    
    client_id: str = Field(..., description="Client identifier from JWT")
    current_agent: str = Field(default="L1_RECEPTIONIST", description="Currently active agent name")
    conversation_history: List[Dict[str, str]] = Field(default_factory=list, description="List of {role, content} messages")
    internal_route_flag: bool = Field(default=False, description="Indicates internal L2→L1 transfer")
    confidence_score: float = Field(default=0.0, description="Last calculated confidence (0.0-1.0)")
    primary_intent: str = Field(default="UNKNOWN", description="Last detected intent")
    session_id: str = Field(..., description="Unique session identifier")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional context data")
    
    def add_message(self, role: str, content: str) -> None:
        """
        Append a message to the conversation history.
        
        Args:
            role: Message role ('user' or 'assistant')
            content: Message content text
        """
        self.conversation_history.append({
            "role": role,
            "content": content
        })
    
    def get_last_message(self) -> Optional[Dict[str, str]]:
        """
        Retrieve the most recent message from history.
        
        Returns:
            Last message dict or None if history is empty
        """
        if not self.conversation_history:
            return None
        return self.conversation_history[-1]
    
    def clear_history(self) -> None:
        """Reset the conversation history to empty list."""
        self.conversation_history = []
    
    def set_agent(self, agent_name: str) -> None:
        """
        Update the currently active agent.
        
        Args:
            agent_name: Name of the agent to activate
        """
        self.current_agent = agent_name


class StructuredLLMOutput(BaseModel):
    """
    Structured output schema for LLM responses.
    All agents must return this format for consistent processing.
    """
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "response_text": "I'll connect you with our sales team.",
                "confidence_score": 0.92,
                "primary_intent": "SALES",
                "next_action": "ROUTE_SALES"
            }
        }
    )
    
    response_text: str = Field(..., description="Message to display to client")
    confidence_score: float = Field(..., description="Confidence level (0.0-1.0)", ge=0.0, le=1.0)
    primary_intent: PrimaryIntent = Field(..., description="Detected intent category")
    next_action: NextAction = Field(..., description="Recommended next action")
    
    @field_validator('confidence_score')
    @classmethod
    def validate_confidence_range(cls, v: float) -> float:
        """Ensure confidence score is within valid range."""
        if not 0.0 <= v <= 1.0:
            raise ValueError("Confidence score must be between 0.0 and 1.0")
        return v