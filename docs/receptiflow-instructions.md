# ReceptiFlow AI - Implementation Instructions

## Project Overview
**ReceptiFlow AI** is an agentic receptionist application that uses AI to intelligently route and handle customer inquiries through a hierarchical agent system.

---

## Key Architecture Components

### 1. Agent Hierarchy (3 Levels)
- **L1 Receptionist**: Primary entry point, classifies intent (Sales/Billing/Clarify)
- **L2 Sales Agent**: Handles sales inquiries, discounts, purchases
- **L2 Billing Agent**: Handles invoices, payments, account status; can route back to L1
- **Worker Coordinator**: Manages backend services (Database, Email, API workers)

### 2. Core Technical Requirements
- **Language**: Python
- **Data Models**: Pydantic V2
- **Database**: MongoDB (with strict client_id segregation)
- **LLM**: Gemini SDK
- **Authentication**: JWT-based (mandatory)
- **Time Handling**: `datetime.now(datetime.now(datetime.UTC))` (not deprecated `utcnow()`)

### 3. Critical Design Patterns
- **Single Responsibility Principle**: Each class has one focused purpose
- **Modular Architecture**: Each class in its own file
- **Confidence-Based Routing**: Agents return structured JSON with confidence scores (0.0-1.0)
- **State Machine**: Orchestrator manages transitions based on confidence and intent

### 4. Agent Output Schema (Universal)
All agents must return this structured JSON format:
```json
{
  "response_text": "string (the message for the client)",
  "confidence_score": "float (0.0 to 1.0)",
  "primary_intent": "string (SALES|BILLING|CLARIFY|UNKNOWN)",
  "next_action": "string (ROUTE_SALES|ROUTE_BILLING|INTERNAL_L1_TRANSFER|RESPOND_TO_CLIENT|CLARIFY_REQUEST|FINISH)"
}
```

### 5. Routing Rules (Priority Order)
The Orchestrator applies these rules in order:

1. **Confidence Override (< 0.85)**: 
   - Ignore recommended action
   - Send clarification request to client
   - Keep current agent active

2. **External Transfer (L1 Output)**:
   - `ROUTE_SALES` → Switch to L2 Sales Agent
   - `ROUTE_BILLING` → Switch to L2 Billing Agent

3. **Internal Transfer (L2 Billing Output)**:
   - `INTERNAL_L1_TRANSFER` → Switch back to L1 Receptionist

4. **Client Response**:
   - `RESPOND_TO_CLIENT` or `FINISH` → Display response, keep current agent

### 6. File Structure (8 Core Files)

| File | Purpose | Key Components |
|------|---------|----------------|
| `utils.py` | Configuration & Logging | `load_config()`, `setup_logging()` |
| `models.py` | Data Structures | Pydantic V2 Models (ConversationState, AgentPrompt, StructuredLLMOutput) |
| `coordinator.py` | External I/O & Security | WorkerCoordinatorAgent |
| `agents.py` | Agent Business Logic | BaseAgent, L1Receptionist, L2SalesAgent, L2BillingAgent |
| `orchestrator.py` | Flow Control & State Machine | Orchestrator Class |
| `server.py` | Application Entry Point | Flask/Web Server, JWT Auth Middleware |
| `seed_db.py` | Utility Script | `seed_prompts()` function |
| `test_script.py` | Verification Script | `run_tests()`, Flow Simulations |

### 7. Data Models (Pydantic V2)

#### AgentPrompt (MongoDB: `prompts` collection)
- `_id` (unique ID)
- `agent_name`
- `system_prompt`
- `persona_description`
- `created_at`, `updated_at` (timezone-aware datetime)

#### Client/Vendor (MongoDB: `clients`, `vendors` collections)
- `_id` (unique ID)
- `id` (business ID)
- `name`
- `account_status`
- `account_history` (JSON string)
- `created_at`, `updated_at` (timezone-aware datetime)

#### ConversationState (In-memory, passed between agents)
- `client_id` (extracted from JWT)
- `current_agent`
- `history` (list of messages)
- `internal_route_flag`

### 8. Security Requirements (MANDATORY)

#### JWT Authentication
- All `/chat` endpoints MUST validate JWT in request headers
- Extract `client_id` from decoded token
- Return 401 Unauthorized if token missing/invalid

#### Data Segregation
- ALL database operations MUST include `client_id` in queries
- Worker Coordinator enforces data partitioning
- Database methods: `create_record()`, `read_record()`, `update_record()`, `delete_record()`
- Each method accepts `client_id` as first parameter

### 9. Worker Coordinator Agent Responsibilities

#### Database Handler Methods
```python
def create_record(client_id, collection, data):
    """Insert with _id, created_at/updated_at, and client_id"""
    
def read_record(client_id, collection, query):
    """Retrieve data, filtering by client_id"""
    
def update_record(client_id, collection, query, updates):
    """Update records, filtering by client_id, refresh updated_at"""
    
def delete_record(client_id, collection, query):
    """Delete records, filtering by client_id"""
```

#### LLM Handler Methods
```python
def call_llm(history, system_prompt):
    """
    - Handle Gemini SDK interaction
    - Return structured JSON output
    - MUST validate with Pydantic V2
    - If malformed JSON: return 0% confidence + CLARIFY_REQUEST
    """
```

### 10. Frontend Requirements (Transparent Web Chat Interface)

#### A. Status Panel (Persistent Display)
- **Active Agent**: Current agent name (e.g., "L2 Billing Agent")
- **Confidence Meter**: Visual indicator with status
  - Green: PROCEED (≥ 85%)
  - Red/Yellow: CLARIFY (< 85%)

#### B. Message Distinction
- **User Messages**: Right-aligned, blue background
- **Agent Responses**: Left-aligned, light background, agent name above
- **Low Confidence**: Yellow/red border on clarification requests

#### C. System Alerts (Rerouting Notifications)
Centered messages with distinct backgrounds:

| Action | Notification Example | Style |
|--------|---------------------|-------|
| L1 REROUTE | → System Handover: L1 identified 'Sales' intent. Rerouting to L2 Sales Agent. | Green background |
| INTERNAL REROUTE | ← Internal Handover: L2 Billing requires Sales input. Sending back to L1. | Blue background |
| CLARIFY | ▲ ATTENTION: Agent confidence is low (78%). Please provide more detail. | Yellow background, bold |

---

## Development Phases

### Phase 1: Foundations and Data Layer
**Files to CREATE:**
- `utils.py` - Configuration loading and logging setup
- `models.py` - All Pydantic V2 schemas for I/O and state
- `agents.py` - Define empty structural BaseAgent class only
- `seed_db.py` - Script to populate prompts collection

**Deliverables:**
- Configuration system operational
- All data models defined
- Database seeding capability

### Phase 2 & 3: Core Engine and I/O Logic
**Files to CREATE:**
- `coordinator.py` - DB access, JWT validation, LLM calls, Pydantic output validation
- `orchestrator.py` - Central state machine and routing rules

**Files to UPDATE:**
- `agents.py` - Fully implement L1, L2 Sales, and L2 Billing agents

**Deliverables:**
- Worker Coordinator operational
- Orchestrator implements routing rules
- All agents functional with confidence logic

### Phase 4: Web Application and Security
**Files to CREATE:**
- `server.py` - Web server, `/chat` endpoint, JWT authentication middleware

**Deliverables:**
- API endpoints operational
- JWT authentication enforced
- Frontend integration ready

### Phase 5: Verification
**Files to CREATE:**
- `test_script.py` - Simulate complex conversation flows and verify data segregation

**Test Scenarios:**
1. Direct Sales Intent (L1 → L2 Sales)
2. Low Confidence Clarification (L1 → L1)
3. Complex Internal Reroute (L1 → L2 Billing → L1 → L2 Sales)
4. Security/Segregation Test (Two different client_ids)

---

## Agent-Specific Logic

### L1 Receptionist
- **Responsibility**: Classification & External Routing
- **Routing Decisions**: 
  - `ROUTE_SALES` (confidence ≥ 85%)
  - `ROUTE_BILLING` (confidence ≥ 85%)
  - `CLARIFY_REQUEST` (confidence < 85% or vague intent)

### L2 Sales Agent
- **Responsibility**: Execution & Final Response
- **Routing Decisions**: 
  - `RESPOND_TO_CLIENT`
  - `FINISH`
  - `CLARIFY_REQUEST` (if confidence fails)
- **Cannot**: Route to L1 or Billing

### L2 Billing Agent
- **Responsibility**: Execution & Internal Routing
- **Routing Decisions**: 
  - `RESPOND_TO_CLIENT`
  - `FINISH`
  - `INTERNAL_L1_TRANSFER` (if Sales issue raised)
  - `CLARIFY_REQUEST` (if confidence fails)

---

## Coding Standards

### Mandatory Rules
1. **Time Handling**: Use `datetime.now(datetime.now(datetime.UTC))` exclusively
2. **Data Models**: All models use Pydantic V2
3. **File Structure**: Each class in its own file
4. **Method Simplicity**: Complex methods broken into private helper methods
5. **Code Wrapper**: All code snippets wrapped in class definitions

### Class Design
```python
class BaseAgent:
    """Abstract base for all agents"""
    def __init__(self, name: str, prompt_data: dict, coordinator):
        self.name = name
        self.coordinator = coordinator  # Reference to WorkerCoordinatorAgent
        
    def _generate_llm_response(self, conversation_history: list, system_instruction: str) -> dict:
        """Delegates LLM API call to Worker Coordinator"""
        return self.coordinator.call_llm(conversation_history, system_instruction)
    
    def process_request(self, state: ConversationState) -> dict:
        """Main execution method (to be overridden)"""
        raise NotImplementedError
        
    def calculate_confidence(self, llm_output: str) -> float:
        """Parse LLM output to return confidence (0.0 to 1.0)"""
        raise NotImplementedError
```

---

## Key Success Criteria

✅ Confidence-based routing works correctly (< 0.85 triggers clarification)  
✅ Data segregation by client_id enforced in all DB operations  
✅ JWT authentication mandatory on all API endpoints  
✅ LLM output validated with Pydantic V2  
✅ All timestamps use timezone-aware datetime  
✅ GUI visualizes agent flow transparently  
✅ Agent state passed correctly through transitions  
✅ Internal routing (L2 Billing → L1) functions properly  

---

## Business Context

### Value Proposition
- **Cost Savings**: 97-98% reduction vs. human staffing
- **24/7 Availability**: 99.97% uptime vs. 94.2% with humans
- **Accuracy**: 99.7% vs. 85% human average
- **Scalability**: Unlimited simultaneous conversations
- **Revenue Protection**: Capture opportunities outside business hours

### Use Cases
- Legal firms: After-hours case intake
- Healthcare: Patient appointment scheduling
- Property management: Emergency triage
- Professional services: Lead qualification
- Multi-location businesses: Consistent brand experience

---

## Implementation Timeline

| Phase | Duration | Investment |
|-------|----------|-----------|
| Phase 1: Foundations | 2-3 weeks | 40 hours staff time |
| Phase 2-3: Core Engine | 3-4 weeks | 60 hours staff time + $2,400 setup |
| Phase 4: Web App | 2-3 weeks | 40 hours staff time |
| Phase 5: Verification | 1-2 weeks | 32 hours staff time |
| **Total** | **8-12 weeks** | **$11,000** |

**Expected First-Month Savings**: $35,000+  
**Payback Period**: 10 days

---

## Next Steps

1. **Start with Phase 1**: Create `utils.py` and `models.py`
2. **Validate Configuration**: Ensure .env file setup with API keys
3. **Initialize Database**: Run `seed_db.py` to populate prompts
4. **Build Incrementally**: Test each phase before proceeding
5. **Use Simulator**: Model workflows before coding

---

## Critical Reminders

⚠️ **NEVER** use deprecated `datetime.now(datetime.UTC)now()`  
⚠️ **ALWAYS** filter database queries by `client_id`  
⚠️ **ALWAYS** validate JWT on API endpoints  
⚠️ **ALWAYS** use Pydantic V2 for data validation  
⚠️ **ALWAYS** break complex methods into helper functions  
⚠️ **ALWAYS** implement confidence threshold checks (0.85)  

---

*This document serves as the master reference for ReceptiFlow AI implementation. All code generation must adhere to these specifications.*