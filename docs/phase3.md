# Phase 2 & 3: Core Engine and I/O Logic - Implementation Documentation

## Overview
Phase 2 and 3 are combined to implement the core business logic, external I/O coordination, and orchestration layer. This phase builds upon Phase 1's data models and base agent structure to create a fully functional agent system with LLM integration, database operations, and state management.

---

## 🎯 Phase 2 & 3 Objectives

### Phase 2: Agent Business Logic
1. Implement complete agent-specific logic (L1, L2 Sales, L2 Billing)
2. Design and implement LLM prompt engineering for each agent
3. Implement confidence calculation algorithms
4. Define agent-specific routing decision logic
5. Implement intent determination strategies

### Phase 3: I/O Coordination and Orchestration
1. Create WorkerCoordinatorAgent for external I/O operations
2. Implement database CRUD operations with client_id segregation
3. Integrate Gemini SDK for LLM interactions
4. Build central Orchestrator with state machine logic
5. Implement JWT authentication and validation
6. Create routing rules engine

---

## 📁 Required File Structure

```
ReceptiFlow-AI/
├── src/
│   ├── coordinator.py           # WorkerCoordinatorAgent (NEW)
│   ├── orchestrator.py          # Orchestrator state machine (NEW)
│   └── agents/
│       ├── base_agent.py        # Update with coordinator integration
│       ├── l1_receptionist.py   # Full implementation (UPDATE)
│       ├── l2_sales_agent.py    # Full implementation (UPDATE)
│       └── l2_billing_agent.py  # Full implementation (UPDATE)
└── tests/
    ├── test_coordinator.py      # Unit tests for coordinator (NEW)
    ├── test_orchestrator.py     # Unit tests for orchestrator (NEW)
    └── test_agents.py           # Unit tests for agents (UPDATE)
```

---

## 📋 File Specifications

### 1. `src/coordinator.py`
**Purpose:** Central I/O coordinator for database operations and LLM interactions  
**Required Class:** `WorkerCoordinatorAgent`

**Responsibilities:**
- Database CRUD operations with mandatory client_id segregation
- LLM API interaction via Gemini SDK
- Pydantic validation of LLM outputs
- Error handling and logging for all external operations
- Security enforcement (data partitioning)

---

#### A. Constructor
**Parameters:**
- `config`: ConfigurationManager instance
- `logger`: Logger instance

**Initialization:**
- Establish MongoDB connection
- Initialize Gemini client with API key
- Load configuration settings
- Set up error handlers

---

#### B. Database Handler Methods

**Method:** `create_record(client_id: str, collection: str, data: Dict[str, Any]) -> str`
**Purpose:** Insert new document into MongoDB collection

**Requirements:**
- MUST inject `client_id` into document
- MUST generate unique `_id` if not provided
- MUST set `created_at` to `datetime.now(datetime.now(datetime.UTC))`
- MUST set `updated_at` to `datetime.now(datetime.now(datetime.UTC))`
- Return inserted document's `_id`
- Log operation with client_id and collection
- Handle duplicate key errors gracefully

**Security:**
- Validate client_id is not empty/None
- Ensure client_id is added to document before insertion

---

**Method:** `read_record(client_id: str, collection: str, query: Dict[str, Any]) -> List[Dict[str, Any]]`
**Purpose:** Retrieve documents from MongoDB collection

**Requirements:**
- MUST inject `{"client_id": client_id}` into query filter
- Return list of matching documents
- Return empty list if no matches
- Log query operation
- Handle connection errors

**Security:**
- Automatically add client_id filter to prevent cross-client data access
- Never return documents from other clients

---

**Method:** `update_record(client_id: str, collection: str, query: Dict[str, Any], updates: Dict[str, Any]) -> int`
**Purpose:** Update existing documents in MongoDB collection

**Requirements:**
- MUST inject `{"client_id": client_id}` into query filter
- MUST update `updated_at` to `datetime.now(datetime.now(datetime.UTC))` in updates
- Return count of modified documents
- Log update operation with affected count
- Use `$set` operator for updates

**Security:**
- Prevent updating documents from other clients
- Never allow client_id to be modified in updates

---

**Method:** `delete_record(client_id: str, collection: str, query: Dict[str, Any]) -> int`
**Purpose:** Delete documents from MongoDB collection

**Requirements:**
- MUST inject `{"client_id": client_id}` into query filter
- Return count of deleted documents
- Log deletion operation
- Implement soft delete option (set `deleted_at` instead of removing)

**Security:**
- Only delete documents belonging to specified client_id

---

**Method:** `_ensure_client_id_in_query(client_id: str, query: Dict[str, Any]) -> Dict[str, Any]`
**Purpose:** Private helper to inject client_id into query filters

**Requirements:**
- Add client_id to query without modifying original dict
- Handle edge cases (query is None, empty, etc.)
- Return new dict with client_id filter added

---

#### C. LLM Handler Methods

**Method:** `call_llm(conversation_history: List[Dict[str, str]], system_prompt: str) -> StructuredLLMOutput`
**Purpose:** Execute LLM API call and return validated structured output

**Requirements:**
- Format conversation history for Gemini API
- Include system_prompt in API call
- Configure model settings (temperature, max_tokens)
- Parse JSON response from LLM
- Validate response using StructuredLLMOutput Pydantic model
- Handle API errors (rate limits, timeouts, invalid responses)
- Implement retry logic (max 3 attempts)
- Log all LLM interactions

**Error Handling:**
- If LLM returns malformed JSON: Return fallback StructuredLLMOutput with:
  - `response_text`: "I'm having trouble processing your request. Could you please rephrase?"
  - `confidence_score`: 0.0
  - `primary_intent`: "UNKNOWN"
  - `next_action`: "CLARIFY_REQUEST"
- Log parsing errors with full context

**Technical Requirements:**
- Use `google.generativeai` SDK
- Model: `gemini-pro` (or configured model)
- Temperature: 0.7 (configurable)
- Max tokens: 1024 (configurable)
- Response format: JSON mode enabled

---

**Method:** `_parse_llm_response(raw_response: str) -> Dict[str, Any]`
**Purpose:** Extract JSON from LLM response

**Requirements:**
- Handle markdown code blocks (```json ... ```)
- Strip whitespace and newlines
- Parse JSON string to dict
- Raise exception if invalid JSON
- Log parsing attempts

---

**Method:** `_validate_llm_output(output_dict: Dict[str, Any]) -> StructuredLLMOutput`
**Purpose:** Validate LLM output using Pydantic model

**Requirements:**
- Use StructuredLLMOutput.model_validate()
- Catch ValidationError and log details
- Return fallback output on validation failure
- Ensure confidence_score is in valid range (0.0-1.0)

---

**Method:** `_create_fallback_output(error_message: str) -> StructuredLLMOutput`
**Purpose:** Generate safe fallback output on LLM errors

**Requirements:**
- Return valid StructuredLLMOutput instance
- Set confidence to 0.0
- Set next_action to CLARIFY_REQUEST
- Include helpful error message in response_text

---

#### D. Additional Helper Methods

**Method:** `get_agent_prompt(agent_name: str) -> AgentPrompt`
**Purpose:** Retrieve agent's system prompt from database

**Requirements:**
- Query `prompts` collection by agent_name
- Return AgentPrompt Pydantic model
- Cache prompts in memory for performance
- Raise exception if prompt not found

---

**Method:** `validate_jwt(token: str) -> Dict[str, Any]`
**Purpose:** Decode and validate JWT token

**Requirements:**
- Use PyJWT library
- Verify signature with secret key
- Check expiration time
- Extract claims (client_id, exp, iat)
- Return decoded payload
- Raise exception for invalid tokens
- Log validation failures

---

**Method:** `health_check() -> Dict[str, str]`
**Purpose:** Check connectivity to external services

**Requirements:**
- Test MongoDB connection
- Test Gemini API availability
- Return status dict with service states
- Include response times

---

### 2. `src/orchestrator.py`
**Purpose:** Central state machine and conversation flow controller  
**Required Class:** `Orchestrator`

**Responsibilities:**
- Manage conversation state transitions
- Implement routing rules based on agent outputs
- Handle confidence threshold logic
- Coordinate agent switches
- Manage conversation history
- Enforce security (JWT validation)

---

#### A. Constructor

**Parameters:**
- `config`: ConfigurationManager instance
- `logger`: Logger instance

**Initialization:**
- Instantiate WorkerCoordinatorAgent
- Load all agent prompts from database via coordinator
- Instantiate all agent classes (L1, L2 Sales, L2 Billing)
- Initialize agent registry (dict mapping agent names to instances)
- Set default active agent (L1_RECEPTIONIST)
- Initialize confidence threshold (0.85)

---

#### B. Core Orchestration Methods

**Method:** `process_message(client_id: str, user_message: str, session_id: str) -> Dict[str, Any]`
**Purpose:** Main entry point for processing user messages

**Requirements:**
- Retrieve or create ConversationState for session
- Add user message to conversation history
- Get current active agent from state
- Call agent's process_request() method
- Apply routing rules based on agent output
- Update conversation state
- Return response dict with all relevant data
- Log all state transitions

**Returns:**
```python
{
    "response_text": str,
    "agent_name": str,
    "confidence_score": float,
    "next_action": str,
    "primary_intent": str,
    "system_alert": Optional[str],  # For rerouting notifications
    "session_id": str
}
```

---

**Method:** `apply_routing_rules(state: ConversationState, agent_output: StructuredLLMOutput) -> ConversationState`
**Purpose:** Implement routing decision logic

**Routing Rules (Priority Order):**

1. **Confidence Override (Universal)**
   - IF `agent_output.confidence_score < 0.85`:
     - Set `state.current_agent` = keep current agent
     - Add clarification message to history
     - Set system alert: "⚠️ ATTENTION: Agent confidence is low (XX%). Please provide more detail."
     - Return modified state

2. **External Transfer (L1 Output)**
   - IF `agent_output.next_action == "ROUTE_SALES"`:
     - Set `state.current_agent = "L2_SALES"`
     - Set system alert: "→ System Handover: L1 identified 'Sales' intent. Rerouting to L2 Sales Agent."
   - IF `agent_output.next_action == "ROUTE_BILLING"`:
     - Set `state.current_agent = "L2_BILLING"`
     - Set system alert: "→ System Handover: L1 identified 'Billing' intent. Rerouting to L2 Billing Agent."

3. **Internal Transfer (L2 Billing Output)**
   - IF `agent_output.next_action == "INTERNAL_L1_TRANSFER"`:
     - Set `state.current_agent = "L1_RECEPTIONIST"`
     - Set `state.internal_route_flag = True`
     - Set system alert: "← Internal Handover: L2 Billing requires Sales input. Sending back to L1 for classification."

4. **Client Response (All Agents)**
   - IF `agent_output.next_action == "RESPOND_TO_CLIENT"` OR `"FINISH"`:
     - Keep `state.current_agent` unchanged
     - Add agent response to history
     - No system alert

**Requirements:**
- Log each routing decision with reasoning
- Update ConversationState fields appropriately
- Ensure state consistency
- Handle edge cases (unknown actions)

---

**Method:** `_get_agent_by_name(agent_name: str) -> BaseAgent`
**Purpose:** Retrieve agent instance from registry

**Requirements:**
- Return agent instance for given name
- Raise exception if agent not found
- Support case-insensitive lookup

---

**Method:** `_initialize_agents() -> Dict[str, BaseAgent]`
**Purpose:** Load prompts and instantiate all agent classes

**Requirements:**
- Query coordinator for all AgentPrompt records
- Create L1ReceptionistAgent instance
- Create L2SalesAgent instance
- Create L2BillingAgent instance
- Pass coordinator reference to each agent
- Return dict mapping agent names to instances

---

**Method:** `_create_conversation_state(client_id: str, session_id: str) -> ConversationState`
**Purpose:** Initialize new conversation state

**Requirements:**
- Set client_id from JWT
- Set session_id (UUID or provided)
- Set current_agent to "L1_RECEPTIONIST"
- Initialize empty conversation_history
- Set internal_route_flag to False
- Return ConversationState instance

---

**Method:** `_get_or_create_state(client_id: str, session_id: str) -> ConversationState`
**Purpose:** Retrieve existing state or create new one

**Requirements:**
- Check in-memory state cache (dict by session_id)
- If not found, create new state
- Implement state TTL/cleanup for old sessions
- Return ConversationState instance

---

**Method:** `authenticate_request(token: str) -> str`
**Purpose:** Validate JWT and extract client_id

**Requirements:**
- Call coordinator.validate_jwt(token)
- Extract client_id from decoded payload
- Raise 401 exception if invalid
- Log authentication attempts
- Return client_id string

---

#### C. State Management Methods

**Method:** `save_state(session_id: str, state: ConversationState) -> None`
**Purpose:** Persist conversation state

**Requirements:**
- Store state in in-memory cache (dict)
- Optionally persist to database for durability
- Set expiration timestamp

---

**Method:** `load_state(session_id: str) -> Optional[ConversationState]`
**Purpose:** Retrieve conversation state

**Requirements:**
- Retrieve from in-memory cache
- Return None if not found or expired
- Clean up expired states

---

**Method:** `clear_state(session_id: str) -> None`
**Purpose:** Remove conversation state

**Requirements:**
- Remove from cache
- Log state clearing
- Optional database cleanup

---

### 3. `src/agents/base_agent.py` (UPDATE)
**Purpose:** Update base agent to integrate with coordinator

**Changes Required:**
- Update `_generate_llm_response()` to actually call coordinator
- Implement concrete helper methods
- Add error handling

**Updated Method:** `_generate_llm_response(conversation_history: List[Dict], system_instruction: str) -> StructuredLLMOutput`

**Requirements:**
- Call `self.coordinator.call_llm(conversation_history, system_instruction)`
- Return validated StructuredLLMOutput
- Handle exceptions from coordinator
- Log LLM interactions

---

### 4. `src/agents/l1_receptionist.py` (UPDATE)
**Purpose:** Full implementation of L1 Receptionist logic  
**Required Class:** `L1ReceptionistAgent` (inherits BaseAgent)

---

#### A. System Prompt Engineering

**Prompt Requirements:**
The system prompt must instruct the LLM to:

1. **Analyze User Intent:**
   - Identify if request is related to SALES (discounts, new purchases, product info)
   - Identify if request is related to BILLING (invoices, payments, account status)
   - Identify if request is UNCLEAR or requires clarification

2. **Calculate Confidence:**
   - Assign 0.9-1.0 for crystal clear intent
   - Assign 0.85-0.89 for clear intent with minor ambiguity
   - Assign 0.75-0.84 for moderate ambiguity
   - Assign 0.0-0.74 for high ambiguity or multiple intents

3. **Determine Next Action:**
   - `ROUTE_SALES`: If intent is clearly sales-related and confidence ≥ 0.85
   - `ROUTE_BILLING`: If intent is clearly billing-related and confidence ≥ 0.85
   - `CLARIFY_REQUEST`: If confidence < 0.85 or intent is unclear

4. **Generate Response:**
   - For ROUTE actions: Brief acknowledgment (e.g., "I'll connect you with our sales team.")
   - For CLARIFY: Specific question to resolve ambiguity

5. **Output Format:**
   - MUST return valid JSON matching StructuredLLMOutput schema
   - No additional text outside JSON

**Example Prompt Structure:**
```
You are L1 Receptionist, the first point of contact for customer inquiries.

YOUR ROLE:
- Classify customer intent as SALES, BILLING, or UNCLEAR
- Assign confidence score (0.0-1.0) based on clarity
- Route to appropriate specialist or request clarification

CLASSIFICATION GUIDELINES:
- SALES: Product questions, discounts, new purchases, pricing
- BILLING: Invoices, payments, account balance, billing disputes
- UNCLEAR: Multiple intents, vague requests, insufficient context

CONFIDENCE SCORING:
- 0.9-1.0: Crystal clear single intent
- 0.85-0.89: Clear intent with minor ambiguity
- 0.75-0.84: Moderate ambiguity
- 0.0-0.74: High ambiguity or mixed intents

ROUTING RULES:
- Confidence ≥ 0.85 + SALES intent → ROUTE_SALES
- Confidence ≥ 0.85 + BILLING intent → ROUTE_BILLING
- Confidence < 0.85 OR unclear → CLARIFY_REQUEST

OUTPUT FORMAT (MUST BE VALID JSON):
{
  "response_text": "Your message to the customer",
  "confidence_score": 0.0-1.0,
  "primary_intent": "SALES|BILLING|CLARIFY|UNKNOWN",
  "next_action": "ROUTE_SALES|ROUTE_BILLING|CLARIFY_REQUEST"
}

Examples provided in training...
```

---

#### B. Implementation Methods

**Method:** `process_request(state: ConversationState) -> StructuredLLMOutput`

**Requirements:**
- Format conversation history from state
- Get system prompt via `self.get_system_prompt()`
- Call `self._generate_llm_response(history, system_prompt)`
- Validate output has correct fields
- Apply business logic validation
- Return StructuredLLMOutput

**Business Logic:**
- If internal_route_flag is True, include context in history
- Ensure next_action is valid for L1 (only ROUTE_SALES, ROUTE_BILLING, CLARIFY_REQUEST)

---

**Method:** `calculate_confidence(llm_output: str) -> float`

**Requirements:**
- Parse JSON from llm_output string
- Extract confidence_score field
- Validate range (0.0-1.0)
- Return float value
- Handle parsing errors (return 0.0)

---

**Method:** `_should_clarify(confidence: float, intent: str) -> bool`
**Purpose:** Determine if clarification is needed

**Requirements:**
- Return True if confidence < 0.85
- Return True if intent is "UNKNOWN" or "CLARIFY"
- Return False otherwise

---

### 5. `src/agents/l2_sales_agent.py` (UPDATE)
**Purpose:** Full implementation of L2 Sales Agent logic  
**Required Class:** `L2SalesAgent` (inherits BaseAgent)

---

#### A. System Prompt Engineering

**Prompt Requirements:**
The system prompt must instruct the LLM to:

1. **Handle Sales Inquiries:**
   - Answer product questions with enthusiasm
   - Provide discount information
   - Guide purchase decisions
   - Handle pricing inquiries
   - Upsell when appropriate

2. **Calculate Confidence:**
   - High confidence for straightforward sales questions
   - Lower confidence if request seems mixed with billing issues

3. **Determine Next Action:**
   - `RESPOND_TO_CLIENT`: Answer the sales question
   - `FINISH`: Complete the sales interaction
   - `CLARIFY_REQUEST`: Need more information

4. **Restrictions:**
   - CANNOT use ROUTE_SALES or ROUTE_BILLING
   - CANNOT use INTERNAL_L1_TRANSFER
   - Must handle sales issues directly

**Example Prompt Structure:**
```
You are L2 Sales Agent, a knowledgeable and enthusiastic sales specialist.

YOUR ROLE:
- Answer product questions and provide recommendations
- Explain pricing and discount structures
- Guide customers through purchase decisions
- Close sales and upsell when appropriate

ALLOWED ACTIONS:
- RESPOND_TO_CLIENT: Provide sales information
- FINISH: Complete the sales conversation
- CLARIFY_REQUEST: Request more details

PROHIBITED ACTIONS:
- You CANNOT transfer to other agents
- You CANNOT handle billing issues (but can acknowledge them)

OUTPUT FORMAT (MUST BE VALID JSON):
{
  "response_text": "Your sales message",
  "confidence_score": 0.0-1.0,
  "primary_intent": "SALES",
  "next_action": "RESPOND_TO_CLIENT|FINISH|CLARIFY_REQUEST"
}
```

---

#### B. Implementation Methods

**Method:** `process_request(state: ConversationState) -> StructuredLLMOutput`

**Requirements:**
- Similar to L1 implementation
- Ensure next_action is valid for L2 Sales
- Override invalid actions with RESPOND_TO_CLIENT

---

**Method:** `calculate_confidence(llm_output: str) -> float`

**Requirements:**
- Same as L1 implementation

---

### 6. `src/agents/l2_billing_agent.py` (UPDATE)
**Purpose:** Full implementation of L2 Billing Agent logic  
**Required Class:** `L2BillingAgent` (inherits BaseAgent)

---

#### A. System Prompt Engineering

**Prompt Requirements:**
The system prompt must instruct the LLM to:

1. **Handle Billing Inquiries:**
   - Answer invoice questions
   - Explain payment status
   - Provide account balance information
   - Handle billing disputes

2. **Detect Sales Issues:**
   - Recognize when customer mentions discounts or sales
   - Identify mixed billing/sales requests

3. **Determine Next Action:**
   - `RESPOND_TO_CLIENT`: Answer billing question
   - `FINISH`: Complete billing interaction
   - `INTERNAL_L1_TRANSFER`: Detected sales issue, send back to L1
   - `CLARIFY_REQUEST`: Need more information

4. **Internal Transfer Logic:**
   - Use INTERNAL_L1_TRANSFER when customer asks about sales/discounts
   - Explain the transfer to customer

**Example Prompt Structure:**
```
You are L2 Billing Agent, a detail-oriented billing specialist.

YOUR ROLE:
- Handle invoice inquiries and payment questions
- Provide account status information
- Resolve billing disputes
- Detect when sales issues arise

SPECIAL CAPABILITY:
- You can transfer back to L1 Receptionist if customer raises SALES issues
- Use INTERNAL_L1_TRANSFER when you detect sales-related requests

ALLOWED ACTIONS:
- RESPOND_TO_CLIENT: Provide billing information
- FINISH: Complete billing conversation
- INTERNAL_L1_TRANSFER: Send back to L1 for sales routing
- CLARIFY_REQUEST: Request more details

OUTPUT FORMAT (MUST BE VALID JSON):
{
  "response_text": "Your billing message",
  "confidence_score": 0.0-1.0,
  "primary_intent": "BILLING",
  "next_action": "RESPOND_TO_CLIENT|FINISH|INTERNAL_L1_TRANSFER|CLARIFY_REQUEST"
}
```

---

#### B. Implementation Methods

**Method:** `process_request(state: ConversationState) -> StructuredLLMOutput`

**Requirements:**
- Similar to other agents
- Ensure next_action includes INTERNAL_L1_TRANSFER option
- Validate transfer logic

---

**Method:** `_should_route_to_l1(state: ConversationState) -> bool`
**Purpose:** Determine if internal transfer is needed

**Requirements:**
- Analyze conversation history for sales keywords
- Check if customer mentioned discounts, purchases, products
- Return True if sales context detected
- Return False otherwise

---

**Method:** `calculate_confidence(llm_output: str) -> float`

**Requirements:**
- Same as other agents

---

## ✅ Phase 2 & 3 Completion Criteria

### WorkerCoordinatorAgent
- [ ] MongoDB connection successful
- [ ] All CRUD methods enforce client_id segregation
- [ ] create_record() injects timestamps and client_id
- [ ] read_record() filters by client_id automatically
- [ ] update_record() refreshes updated_at timestamp
- [ ] delete_record() respects client_id boundary
- [ ] Gemini SDK initialized correctly
- [ ] call_llm() returns validated StructuredLLMOutput
- [ ] Malformed JSON handled gracefully with fallback
- [ ] Retry logic works for API failures
- [ ] JWT validation works correctly
- [ ] get_agent_prompt() retrieves prompts from DB
- [ ] All operations logged appropriately

### Orchestrator
- [ ] All agents instantiated with coordinator
- [ ] process_message() handles user input correctly
- [ ] Routing rules applied in priority order
- [ ] Confidence threshold enforced (0.85)
- [ ] L1 → L2 Sales routing works
- [ ] L1 → L2 Billing routing works
- [ ] L2 Billing → L1 internal transfer works
- [ ] Low confidence triggers clarification
- [ ] ConversationState updated correctly
- [ ] System alerts generated for rerouting
- [ ] JWT authentication enforced
- [ ] State management (save/load/clear) works
- [ ] Multiple concurrent sessions supported

### L1 Receptionist Agent
- [ ] System prompt instructs proper classification
- [ ] process_request() returns valid StructuredLLMOutput
- [ ] Confidence calculation implemented
- [ ] ROUTE_SALES action for sales intents
- [ ] ROUTE_BILLING action for billing intents
- [ ] CLARIFY_REQUEST for low confidence
- [ ] Cannot use prohibited actions
- [ ] Handles internal reroutes from L2 Billing

### L2 Sales Agent
- [ ] System prompt focuses on sales handling
- [ ] process_request() returns valid StructuredLLMOutput
- [ ] RESPOND_TO_CLIENT for answering questions
- [ ] FINISH for completing conversations
- [ ] Cannot transfer to other agents
- [ ] Confidence scoring works

### L2 Billing Agent
- [ ] System prompt handles billing inquiries
- [ ] process_request() returns valid StructuredLLMOutput
- [ ] INTERNAL_L1_TRANSFER works for sales issues
- [ ] RESPOND_TO_CLIENT for billing answers
- [ ] _should_route_to_l1() detects sales context
- [ ] Transfer logic explained to customer

### Integration Testing
- [ ] End-to-end flow: User → L1 → L2 Sales
- [ ] End-to-end flow: User → L1 → L2 Billing
- [ ] End-to-end flow: User → L1 → L2 Billing → L1 → L2 Sales
- [ ] Low confidence triggers clarification at any agent
- [ ] Multiple messages in same session maintain state
- [ ] Client_id segregation prevents cross-client access
- [ ] JWT validation blocks unauthorized requests
- [ ] LLM errors don't crash system
- [ ] Database errors handled gracefully

---

## 🔧 Technical Standards Compliance

### Mandatory Requirements
- ✅ All database operations include client_id filter
- ✅ All timestamps use `datetime.now(datetime.now(datetime.UTC))`
- ✅ All LLM outputs validated with Pydantic V2
- ✅ Confidence threshold set to 0.85
- ✅ JWT validation on all requests
- ✅ Error handling for all external I/O
- ✅ Comprehensive logging throughout
- ✅ Private helper methods for complex logic

### Code Quality
- Methods under 30 lines
- Single responsibility per method
- Descriptive variable names
- Type hints on all signatures
- Docstrings for all public methods
- Unit tests for all components

---

## 🧪 Testing Strategy

### Unit Tests Required

**test_coordinator.py:**
- Test each CRUD method with valid client_id
- Test client_id injection in queries
- Test LLM call with mock responses
- Test JWT validation
- Test error handling
- Test fallback output generation

**test_orchestrator.py:**
- Test routing rules independently
- Test confidence threshold enforcement
- Test agent switching
- Test state management
- Test JWT authentication
- Test concurrent sessions

**test_agents.py:**
- Test each agent's process_request()
- Test confidence calculation
- Test LLM response parsing
- Test invalid action handling
- Test agent-specific business logic

### Integration Tests
- Multi-turn conversations
- Complex routing scenarios
- Error recovery flows
- Security boundary tests

---

## ⚠️ Critical Reminders

- **NEVER** query database without client_id filter
- **ALWAYS** validate LLM output with Pydantic
- **ALWAYS** use `datetime.now(datetime.now(datetime.UTC))` for timestamps
- **ALWAYS** handle LLM API errors gracefully
- **ALWAYS** log state transitions
- **ALWAYS** enforce confidence threshold (0.85)
- **ALWAYS** validate JWT before processing requests
- **ALWAYS** include error context in logs
- **ALWAYS** test with multiple client_ids to verify segregation

---

*This documentation serves as the complete specification for Phase 2 & 3 implementation. All code generation must strictly adhere to these requirements.*