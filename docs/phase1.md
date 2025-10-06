# Phase 1: Foundations and Data Layer - Implementation Documentation

## Overview
This phase establishes the foundational data models, configuration management, logging infrastructure, and base agent architecture. All components must use Pydantic V2 for data validation and timezone-aware datetime objects for auditing.

---

## 🎯 Phase 1 Objectives

1. Implement configuration loading system with environment variables
2. Set up centralized logging infrastructure
3. Define all Pydantic V2 data models for database and state management
4. Create base agent architecture with abstract classes
5. Implement MongoDB database seeding script
6. Establish project-wide utilities and helpers

---

## 📁 Required File Structure

```
ReceptiFlow-AI/
├── config/
│   └── config.yaml              # Application configuration settings
├── src/
│   ├── __init__.py
│   ├── utils.py                 # Configuration & logging utilities
│   ├── models.py                # Pydantic V2 data models
│   └── agents/
│       ├── __init__.py
│       ├── base_agent.py        # Abstract base agent class
│       ├── l1_receptionist.py   # L1 agent (stub)
│       ├── l2_sales_agent.py    # L2 Sales agent (stub)
│       └── l2_billing_agent.py  # L2 Billing agent (stub)
├── scripts/
│   ├── __init__.py
│   └── seed_db.py               # Database seeding utility
└── logs/
    └── .gitkeep                 # Ensure logs directory exists
```

---

## 📋 File Specifications

### 1. `config/config.yaml`
**Purpose:** Application-wide configuration settings  
**Required Sections:**

**A. Database Configuration**
- MongoDB connection settings
- Database name
- Collection names (prompts, clients, vendors, conversations)
- Connection pool settings
- Timeout configurations

**B. LLM Configuration**
- Gemini API settings
- Model name/version
- Temperature settings
- Max token limits
- Retry configurations

**C. Agent Configuration**
- Confidence threshold (0.85)
- Max conversation history length
- Response timeout settings
- Agent names and identifiers

**D. Logging Configuration**
- Log levels (DEBUG, INFO, WARNING, ERROR)
- Log file paths
- Rotation settings
- Format specifications

**E. Authentication Configuration**
- JWT settings (algorithm, expiration)
- Token refresh settings

---

### 2. `src/utils.py`
**Purpose:** Configuration loading and logging setup utilities  
**Required Class:** `ConfigurationManager`

**Class Methods:**
- `__init__()`: Initialize configuration manager
- `load_config()`: Load from config.yaml and environment variables
- `get()`: Retrieve configuration value by key path (e.g., "database.mongodb_uri")
- `validate_config()`: Ensure all required configuration keys exist
- `_merge_env_vars()`: Override YAML config with environment variables

**Required Class:** `LoggingManager`

**Class Methods:**
- `__init__()`: Initialize logging manager
- `setup_logging()`: Configure Python logging system
- `get_logger()`: Return configured logger instance for a module
- `_create_file_handler()`: Create rotating file handler
- `_create_console_handler()`: Create console output handler
- `_get_log_format()`: Return log format string

**Technical Requirements:**
- Use `python-dotenv` for .env file loading
- Use `PyYAML` for YAML parsing
- Support nested configuration access with dot notation
- Implement singleton pattern for configuration manager
- Use `logging.handlers.RotatingFileHandler` for log rotation
- Create logs directory if it doesn't exist
- Default log format: `[%(asctime)s] %(levelname)s [%(name)s] %(message)s`

---

### 3. `src/models.py`
**Purpose:** All Pydantic V2 data models  
**Required Models:**

#### A. `AgentPrompt` (MongoDB: `prompts` collection)
**Fields:**
- `id`: Optional[str] (MongoDB _id, alias for "_id")
- `agent_name`: str (unique identifier: "L1_RECEPTIONIST", "L2_SALES", "L2_BILLING")
- `system_prompt`: str (full system instruction text)
- `persona_description`: str (agent personality/behavior description)
- `created_at`: datetime (timezone-aware, default: datetime.now(datetime.now(datetime.UTC)))
- `updated_at`: datetime (timezone-aware, default: datetime.now(datetime.now(datetime.UTC)))

**Model Configuration:**
- Allow population by field name and alias
- JSON schema extra properties allowed
- Validate on assignment

#### B. `Client` (MongoDB: `clients` collection)
**Fields:**
- `id`: Optional[str] (MongoDB _id, alias for "_id")
- `client_id`: str (business identifier, indexed)
- `name`: str (client company/person name)
- `email`: str (validated email format)
- `account_status`: str (enum: "ACTIVE", "SUSPENDED", "CLOSED")
- `account_history`: str (JSON string containing historical data)
- `created_at`: datetime (timezone-aware)
- `updated_at`: datetime (timezone-aware)

**Validators:**
- Email format validation
- Account status enum validation

#### C. `Vendor` (MongoDB: `vendors` collection)
**Fields:**
- `id`: Optional[str] (MongoDB _id, alias for "_id")
- `vendor_id`: str (business identifier, indexed)
- `name`: str (vendor company name)
- `service_type`: str (e.g., "SALES", "BILLING", "SUPPORT")
- `contact_email`: str (validated email)
- `created_at`: datetime (timezone-aware)
- `updated_at`: datetime (timezone-aware)

#### D. `ConversationState` (In-memory, not persisted)
**Fields:**
- `client_id`: str (extracted from JWT)
- `current_agent`: str (current active agent name)
- `conversation_history`: List[Dict[str, str]] (list of {role, content} messages)
- `internal_route_flag`: bool (indicates internal L2→L1 transfer)
- `confidence_score`: float (last calculated confidence, 0.0-1.0)
- `primary_intent`: str (SALES, BILLING, CLARIFY, UNKNOWN)
- `session_id`: str (unique session identifier)
- `metadata`: Dict[str, Any] (additional context)

**Methods:**
- `add_message()`: Append message to history
- `get_last_message()`: Retrieve most recent message
- `clear_history()`: Reset conversation history
- `set_agent()`: Update current active agent

#### E. `StructuredLLMOutput` (LLM Response Schema)
**Fields:**
- `response_text`: str (message to display to client)
- `confidence_score`: float (0.0 to 1.0, validates range)
- `primary_intent`: str (enum: SALES, BILLING, CLARIFY, UNKNOWN)
- `next_action`: str (enum: ROUTE_SALES, ROUTE_BILLING, INTERNAL_L1_TRANSFER, RESPOND_TO_CLIENT, CLARIFY_REQUEST, FINISH)

**Validators:**
- Confidence score must be between 0.0 and 1.0
- Intent must be valid enum value
- Action must be valid enum value

**Technical Requirements for All Models:**
- Use Pydantic V2 syntax exclusively
- All datetime fields must use timezone-aware objects
- Implement `model_validate()` for validation
- Use `Field()` for field metadata and constraints
- Implement `model_dump()` for serialization
- Use `@field_validator` for custom validation
- Implement `ConfigDict` for model configuration

---

### 4. `src/agents/__init__.py`
**Purpose:** Agent package initialization  
**Required Content:**
- Import all agent classes
- Define `__all__` list for public exports
- Package docstring explaining agent hierarchy

---

### 5. `src/agents/base_agent.py`
**Purpose:** Abstract base class for all agents  
**Required Class:** `BaseAgent` (ABC)

**Abstract Properties:**
- `agent_name`: str (agent identifier)
- `agent_type`: str (agent classification)

**Constructor Parameters:**
- `name`: str (agent instance name)
- `prompt_data`: AgentPrompt (system prompt and persona)
- `coordinator`: Optional (reference to WorkerCoordinatorAgent, None in Phase 1)

**Abstract Methods:**
- `process_request(state: ConversationState) -> StructuredLLMOutput`: Main execution method (must override)
- `calculate_confidence(llm_output: str) -> float`: Parse LLM output for confidence (must override)

**Concrete Methods:**
- `_generate_llm_response(conversation_history: List[Dict], system_instruction: str) -> Dict`: Delegates to coordinator (stub for Phase 1)
- `_format_conversation_history(state: ConversationState) -> List[Dict]`: Convert state to LLM-compatible format
- `_validate_output(output: Dict) -> StructuredLLMOutput`: Validate LLM response using Pydantic
- `get_system_prompt() -> str`: Return agent's system prompt
- `get_persona() -> str`: Return agent's persona description

**Technical Requirements:**
- Use `abc.ABC` and `@abstractmethod` decorators
- Raise `NotImplementedError` in abstract methods
- Include comprehensive docstrings
- Implement defensive programming with type hints
- Use private methods (prefix `_`) for internal helpers

---

### 6. `src/agents/l1_receptionist.py`
**Purpose:** L1 Receptionist agent (stub implementation)  
**Required Class:** `L1ReceptionistAgent` (inherits BaseAgent)

**Class Attributes:**
- `agent_name`: "L1_RECEPTIONIST"
- `agent_type`: "CLASSIFIER"

**Method Stubs:**
- `process_request(state: ConversationState) -> StructuredLLMOutput`: Return placeholder response
- `calculate_confidence(llm_output: str) -> float`: Return 1.0 (placeholder)

**Stub Behavior:**
- Return fixed StructuredLLMOutput with:
  - `response_text`: "L1 Receptionist stub - awaiting Phase 2 implementation"
  - `confidence_score`: 1.0
  - `primary_intent`: "CLARIFY"
  - `next_action`: "CLARIFY_REQUEST"

---

### 7. `src/agents/l2_sales_agent.py`
**Purpose:** L2 Sales agent (stub implementation)  
**Required Class:** `L2SalesAgent` (inherits BaseAgent)

**Class Attributes:**
- `agent_name`: "L2_SALES"
- `agent_type`: "EXECUTOR"

**Method Stubs:**
- `process_request(state: ConversationState) -> StructuredLLMOutput`: Return placeholder response
- `calculate_confidence(llm_output: str) -> float`: Return 1.0 (placeholder)

**Stub Behavior:**
- Return fixed StructuredLLMOutput with:
  - `response_text`: "L2 Sales Agent stub - awaiting Phase 2 implementation"
  - `confidence_score`: 1.0
  - `primary_intent`: "SALES"
  - `next_action`: "RESPOND_TO_CLIENT"

---

### 8. `src/agents/l2_billing_agent.py`
**Purpose:** L2 Billing agent (stub implementation)  
**Required Class:** `L2BillingAgent` (inherits BaseAgent)

**Class Attributes:**
- `agent_name`: "L2_BILLING"
- `agent_type`: "EXECUTOR"

**Method Stubs:**
- `process_request(state: ConversationState) -> StructuredLLMOutput`: Return placeholder response
- `calculate_confidence(llm_output: str) -> float`: Return 1.0 (placeholder)
- `_should_route_to_l1(state: ConversationState) -> bool`: Determine if internal transfer needed (placeholder)

**Stub Behavior:**
- Return fixed StructuredLLMOutput with:
  - `response_text`: "L2 Billing Agent stub - awaiting Phase 2 implementation"
  - `confidence_score`: 1.0
  - `primary_intent`: "BILLING"
  - `next_action`: "RESPOND_TO_CLIENT"

---

### 9. `scripts/__init__.py`
**Purpose:** Scripts package initialization  
**Required Content:**
- Package docstring
- Import seed_db functions

---

### 10. `scripts/seed_db.py`
**Purpose:** Database initialization and seeding utility  
**Required Class:** `DatabaseSeeder`

**Class Methods:**
- `__init__(config: ConfigurationManager)`: Initialize with config
- `connect_to_mongodb() -> MongoClient`: Establish database connection
- `seed_prompts() -> bool`: Insert AgentPrompt records
- `seed_test_clients() -> bool`: Insert sample Client records (optional)
- `seed_test_vendors() -> bool`: Insert sample Vendor records (optional)
- `verify_seed() -> bool`: Verify all records exist
- `clear_collections() -> bool`: Remove all documents (for reset)
- `_create_indexes() -> bool`: Create required database indexes

**Seeding Requirements:**

**A. Agent Prompts (3 required records)**

1. **L1 Receptionist Prompt**
   - `agent_name`: "L1_RECEPTIONIST"
   - `system_prompt`: Comprehensive instruction for intent classification
   - `persona_description`: "Professional, courteous, efficient classifier"

2. **L2 Sales Agent Prompt**
   - `agent_name`: "L2_SALES"
   - `system_prompt`: Instruction for handling sales inquiries
   - `persona_description`: "Knowledgeable, persuasive, customer-focused sales expert"

3. **L2 Billing Agent Prompt**
   - `agent_name`: "L2_BILLING"
   - `system_prompt`: Instruction for handling billing/invoice inquiries
   - `persona_description`: "Precise, detail-oriented, helpful billing specialist"

**B. Test Data (Optional but Recommended)**
- 2-3 sample Client records with different account statuses
- 1-2 sample Vendor records

**Database Indexes:**
- `clients` collection: Index on `client_id` (unique)
- `vendors` collection: Index on `vendor_id` (unique)
- `prompts` collection: Index on `agent_name` (unique)

**Technical Requirements:**
- Use `pymongo` for database operations
- Implement proper error handling and logging
- Use transactions where appropriate
- Ensure idempotent seeding (can run multiple times safely)
- All timestamps must use `datetime.now(datetime.now(datetime.UTC))`
- Log each seeding operation with result
- Provide CLI interface for running seed script

**Script Execution:**
```python
if __name__ == '__main__':
    # Load configuration
    # Initialize seeder
    # Execute seeding operations
    # Report results
```

---

## ✅ Phase 1 Completion Criteria

### Configuration & Utilities
- [ ] `config.yaml` loads successfully
- [ ] Environment variables override YAML settings
- [ ] Configuration validates required keys
- [ ] Logging system initializes without errors
- [ ] Logs directory created automatically
- [ ] Log rotation configured properly

### Data Models
- [ ] All 5 Pydantic models defined with V2 syntax
- [ ] AgentPrompt model validates correctly
- [ ] Client model validates email format
- [ ] ConversationState methods work correctly
- [ ] StructuredLLMOutput validates confidence range
- [ ] All datetime fields use timezone-aware objects
- [ ] Models serialize/deserialize properly

### Agent Architecture
- [ ] BaseAgent is abstract and non-instantiable
- [ ] L1ReceptionistAgent inherits correctly
- [ ] L2SalesAgent inherits correctly
- [ ] L2BillingAgent inherits correctly
- [ ] All agents return StructuredLLMOutput
- [ ] Stub implementations return valid responses

### Database Seeding
- [ ] MongoDB connection successful
- [ ] 3 AgentPrompt records inserted
- [ ] Database indexes created
- [ ] Seed script is idempotent
- [ ] Verification function confirms seeding
- [ ] Clear function removes test data
- [ ] All operations logged properly

### Integration Testing
- [ ] Configuration loads from both YAML and .env
- [ ] Logger writes to file and console
- [ ] Models validate sample data successfully
- [ ] Agent stubs instantiate without errors
- [ ] Database seeding completes successfully
- [ ] No deprecated datetime methods used
- [ ] All type hints are accurate

---

## 🔧 Technical Standards Compliance

### Mandatory Requirements
- ✅ Use `datetime.now(datetime.now(datetime.UTC))` exclusively (NOT `utcnow()`)
- ✅ All data models use Pydantic V2 syntax
- ✅ Each class in its own dedicated file
- ✅ Abstract base class is non-instantiable
- ✅ Single responsibility per class/method
- ✅ Private helper methods prefixed with `_`
- ✅ Comprehensive docstrings for all classes/methods
- ✅ Type hints on all function signatures

### Code Quality Standards
- Methods should be simple and focused (max 20 lines)
- Complex logic broken into private helper methods
- Defensive programming with validation
- Proper error handling with specific exceptions
- Meaningful variable and method names
- No magic numbers or hard-coded values

---

## 🧪 Testing Checklist

### Unit Tests (to be created in Phase 1)
- [ ] Test configuration loading (valid/invalid YAML)
- [ ] Test environment variable override
- [ ] Test logger initialization
- [ ] Test each Pydantic model validation
- [ ] Test model serialization/deserialization
- [ ] Test ConversationState message operations
- [ ] Test BaseAgent abstract enforcement
- [ ] Test agent stub responses
- [ ] Test database connection
- [ ] Test prompt seeding
- [ ] Test index creation

---

## 📝 Agent System Prompt Guidelines

When creating system prompts in `seed_db.py`, ensure they:

### L1 Receptionist Prompt Should:
- Instruct to classify user intent (SALES, BILLING, CLARIFY)
- Emphasize confidence calculation methodology
- Specify output must be structured JSON
- Include examples of each intent category
- Clarify when to request clarification (confidence < 0.85)
- Define routing rules clearly

### L2 Sales Agent Prompt Should:
- Focus on sales, discounts, new purchases
- Emphasize product knowledge and persuasion
- Specify cannot route to other agents
- Include handling objections and upselling
- Define when to finish conversation

### L2 Billing Agent Prompt Should:
- Focus on invoices, payments, account status
- Emphasize accuracy and detail orientation
- Specify can initiate INTERNAL_L1_TRANSFER
- Define conditions for transferring to L1
- Include examples of mixed Sales/Billing requests

---

## 🔄 Integration Points for Future Phases

### Phase 2 Dependencies
- Agent stubs will be replaced with full LLM integration
- `coordinator` parameter will be utilized
- `_generate_llm_response()` will become functional

### Phase 3 Dependencies
- ConversationState will be managed by Orchestrator
- WorkerCoordinatorAgent will be injected into agents
- Database operations will go through coordinator

### Phase 4 Dependencies
- Configuration will include JWT settings
- Logging will track API requests
- Models will validate incoming requests

---

## ⚠️ Critical Reminders

- **NEVER** use deprecated `datetime.now(datetime.UTC)now()`
- **ALWAYS** use Pydantic V2 syntax (not V1)
- **ALWAYS** use timezone-aware datetime objects
- **ALWAYS** validate data with Pydantic models
- **ALWAYS** implement abstract methods in subclasses
- **ALWAYS** use private methods for internal logic
- **ALWAYS** include comprehensive error handling
- **ALWAYS** log significant operations
- **ALWAYS** ensure seeding is idempotent
- **ALWAYS** create indexes for frequently queried fields

---

*This documentation serves as the complete specification for Phase 1 implementation. All code generation must strictly adhere to these requirements.*