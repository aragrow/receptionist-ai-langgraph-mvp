# File: src/orchestrator.py
"""
Orchestrator - Central state machine and conversation flow controller.

This class is responsible for:
- Managing conversation state transitions
- Implementing routing rules based on agent outputs
- Handling confidence threshold logic
- Coordinating agent switches
- Managing conversation history
- Enforcing security (JWT validation)
"""

from typing import Dict, Any, Optional
from datetime import datetime, timezone
import uuid

from src.models import ConversationState, StructuredLLMOutput
from src.agents.coordinator import WorkerCoordinatorAgent
from src.utils import ConfigurationManager, LoggingManager
from src.agents.l1_receptionist import L1ReceptionistAgent
from src.agents.l2_sales import L2SalesAgent
from src.agents.l2_billing import L2BillingAgent


class Orchestrator:
    """Central state machine and conversation flow controller."""
    
    def __init__(self, config: ConfigurationManager, logger):
        """
        Initialize the Orchestrator.
        
        Args:
            config: ConfigurationManager instance
            logger: Logger instance
        """
        self.config = config
        self.logger = logger
        self.coordinator = WorkerCoordinatorAgent(config, logger)
        
        # Initialize confidence threshold
        self.confidence_threshold = self.config.get("agents.confidence_threshold", 0.85)
        
        # Initialize agents
        self.agents = self._initialize_agents()
        
        # State storage (in-memory for now)
        self._state_cache: Dict[str, ConversationState] = {}
        
        # Default active agent
        self.default_agent = "L1_RECEPTIONIST"
        
        self.logger.info("Orchestrator initialized successfully")
    
    def _initialize_agents(self) -> Dict[str, Any]:
        """
        Load prompts and instantiate all agent classes.
        
        Returns:
            Dict mapping agent names to instances
        """
        agents = {}
        
        try:
            # Load L1 Receptionist
            l1_prompt = self.coordinator.get_agent_prompt("L1_RECEPTIONIST")
            agents["L1_RECEPTIONIST"] = L1ReceptionistAgent(
                name="L1_RECEPTIONIST",
                prompt_data=l1_prompt,
                coordinator=self.coordinator
            )
            
            # Load L2 Sales Agent
            l2_sales_prompt = self.coordinator.get_agent_prompt("L2_SALES")
            agents["L2_SALES"] = L2SalesAgent(
                name="L2_SALES",
                prompt_data=l2_sales_prompt,
                coordinator=self.coordinator
            )
            
            # Load L2 Billing Agent
            l2_billing_prompt = self.coordinator.get_agent_prompt("L2_BILLING")
            agents["L2_BILLING"] = L2BillingAgent(
                name="L2_BILLING",
                prompt_data=l2_billing_prompt,
                coordinator=self.coordinator
            )
            
            self.logger.info(f"Initialized {len(agents)} agents")
            
            return agents
            
        except Exception as e:
            self.logger.error(f"Error initializing agents: {str(e)}")
            raise
    
    def process_message(self, client_id: str, user_message: str, session_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Main entry point for processing user messages.
        
        Args:
            client_id: Client identifier from JWT
            user_message: User's message text
            session_id: Optional session identifier (will be generated if not provided)
            
        Returns:
            Dict with response data including agent info and routing details
        """
        try:
            # Get or create session
            if not session_id:
                session_id = str(uuid.uuid4())
            
            # Get or create conversation state
            state = self._get_or_create_state(client_id, session_id)
            
            # Add user message to history
            state.add_message("user", user_message)
            
            self.logger.info(
                f"Processing message for client_id={client_id}, session_id={session_id}, "
                f"active_agent={state.current_agent}"
            )
            
            # Get current active agent
            agent = self._get_agent_by_name(state.current_agent)
            
            # Process request through agent
            agent_output = agent.process_request(state)
            
            # Update state with agent response
            state.confidence_score = agent_output.confidence_score
            state.primary_intent = agent_output.primary_intent
            
            # Apply routing rules and update state
            state, system_alert = self.apply_routing_rules(state, agent_output)
            
            # Add agent response to history
            state.add_message("assistant", agent_output.response_text)
            
            # Save state
            self.save_state(session_id, state)
            
            # Prepare response
            response = {
                "success": True,
                "response_text": agent_output.response_text,
                "agent_name": state.current_agent,
                "confidence_score": agent_output.confidence_score,
                "next_action": agent_output.next_action,
                "primary_intent": agent_output.primary_intent,
                "system_alert": system_alert,
                "session_id": session_id,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
            self.logger.info(
                f"Message processed - new_agent={state.current_agent}, "
                f"confidence={agent_output.confidence_score}, action={agent_output.next_action}"
            )
            
            return response
            
        except Exception as e:
            self.logger.error(f"Error processing message: {str(e)}", exc_info=True)
            return {
                "success": False,
                "response_text": "I encountered an error processing your request. Please try again.",
                "agent_name": self.default_agent,
                "confidence_score": 0.0,
                "next_action": "CLARIFY_REQUEST",
                "primary_intent": "UNKNOWN",
                "system_alert": None,
                "session_id": session_id,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
    
    def apply_routing_rules(self, state: ConversationState, agent_output: StructuredLLMOutput) -> tuple[ConversationState, Optional[str]]:
        """
        Implement routing decision logic based on priority order.
        
        Args:
            state: Current conversation state
            agent_output: Agent's structured output
            
        Returns:
            Tuple of (updated_state, system_alert_message)
        """
        system_alert = None
        
        # RULE 1: Confidence Override (Universal)
        if agent_output.confidence_score < self.confidence_threshold:
            self.logger.info(
                f"Low confidence detected ({agent_output.confidence_score:.2f} < {self.confidence_threshold}), "
                f"triggering clarification"
            )
            
            system_alert = (
                f"âš ï¸ ATTENTION: Agent confidence is low ({agent_output.confidence_score:.0%}). "
                f"Please provide more detail."
            )
            
            # Keep current agent, request clarification
            return state, system_alert
        
        # RULE 2: External Transfer (L1 Output)
        if state.current_agent == "L1_RECEPTIONIST":
            if agent_output.next_action == "ROUTE_SALES":
                self.logger.info("L1 routing to L2 Sales Agent")
                state.current_agent = "L2_SALES"
                system_alert = (
                    "â†' System Handover: L1 identified 'Sales' intent. "
                    "Rerouting to L2 Sales Agent."
                )
                
            elif agent_output.next_action == "ROUTE_BILLING":
                self.logger.info("L1 routing to L2 Billing Agent")
                state.current_agent = "L2_BILLING"
                system_alert = (
                    "â†' System Handover: L1 identified 'Billing' intent. "
                    "Rerouting to L2 Billing Agent."
                )
        
        # RULE 3: Internal Transfer (L2 Billing Output)
        elif state.current_agent == "L2_BILLING":
            if agent_output.next_action == "INTERNAL_L1_TRANSFER":
                self.logger.info("L2 Billing initiating internal transfer to L1")
                state.current_agent = "L1_RECEPTIONIST"
                state.internal_route_flag = True
                system_alert = (
                    "â† Internal Handover: L2 Billing requires Sales input. "
                    "Sending back to L1 for classification."
                )
        
        # RULE 4: Client Response (All Agents)
        # If next_action is RESPOND_TO_CLIENT or FINISH, keep current agent
        # No system alert needed for normal responses
        
        return state, system_alert
    
    def _get_agent_by_name(self, agent_name: str) -> Any:
        """
        Retrieve agent instance from registry.
        
        Args:
            agent_name: Name of the agent
            
        Returns:
            Agent instance
            
        Raises:
            ValueError: If agent not found
        """
        agent_name_upper = agent_name.upper()
        
        if agent_name_upper not in self.agents:
            raise ValueError(f"Agent not found: {agent_name}")
        
        return self.agents[agent_name_upper]
    
    def _create_conversation_state(self, client_id: str, session_id: str) -> ConversationState:
        """
        Initialize new conversation state.
        
        Args:
            client_id: Client identifier
            session_id: Session identifier
            
        Returns:
            New ConversationState instance
        """
        state = ConversationState(
            client_id=client_id,
            session_id=session_id,
            current_agent=self.default_agent,
            conversation_history=[],
            internal_route_flag=False,
            confidence_score=0.0,
            primary_intent="UNKNOWN",
            metadata={}
        )
        
        self.logger.debug(f"Created new conversation state for session: {session_id}")
        
        return state
    
    def _get_or_create_state(self, client_id: str, session_id: str) -> ConversationState:
        """
        Retrieve existing state or create new one.
        
        Args:
            client_id: Client identifier
            session_id: Session identifier
            
        Returns:
            ConversationState instance
        """
        # Check cache
        if session_id in self._state_cache:
            state = self._state_cache[session_id]
            
            # Verify client_id matches (security check)
            if state.client_id != client_id:
                self.logger.warning(
                    f"Client_id mismatch for session {session_id}: "
                    f"expected {state.client_id}, got {client_id}"
                )
                # Create new state instead of returning mismatched one
                return self._create_conversation_state(client_id, session_id)
            
            return state
        
        # Create new state
        state = self._create_conversation_state(client_id, session_id)
        self._state_cache[session_id] = state
        
        return state
    
    def authenticate_request(self, token: str) -> str:
        """
        Validate JWT and extract client_id.
        
        Args:
            token: JWT token string
            
        Returns:
            client_id from token
            
        Raises:
            Exception: If token is invalid or expired
        """
        try:
            payload = self.coordinator.validate_jwt(token)
            client_id = payload.get("client_id")
            
            if not client_id:
                raise ValueError("Token missing client_id")
            
            self.logger.debug(f"Request authenticated for client_id: {client_id}")
            
            return client_id
            
        except Exception as e:
            self.logger.error(f"Authentication failed: {str(e)}")
            raise
    
    # ================== STATE MANAGEMENT METHODS ==================
    
    def save_state(self, session_id: str, state: ConversationState) -> None:
        """
        Persist conversation state.
        
        Args:
            session_id: Session identifier
            state: ConversationState to save
        """
        self._state_cache[session_id] = state
        self.logger.debug(f"Saved state for session: {session_id}")
    
    def load_state(self, session_id: str) -> Optional[ConversationState]:
        """
        Retrieve conversation state.
        
        Args:
            session_id: Session identifier
            
        Returns:
            ConversationState if found, None otherwise
        """
        state = self._state_cache.get(session_id)
        
        if state:
            self.logger.debug(f"Loaded state for session: {session_id}")
        else:
            self.logger.debug(f"No state found for session: {session_id}")
        
        return state
    
    def clear_state(self, session_id: str) -> None:
        """
        Remove conversation state.
        
        Args:
            session_id: Session identifier
        """
        if session_id in self._state_cache:
            del self._state_cache[session_id]
            self.logger.info(f"Cleared state for session: {session_id}")
        else:
            self.logger.debug(f"No state to clear for session: {session_id}")