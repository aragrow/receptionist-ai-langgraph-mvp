# Agentic Receptionist Application Development Plan (Updated)
This plan is broken into five logical, sequential ## Phases. Each ## Phase builds upon the previous one to create a complete, verifiable, and scalable agentic system with a clear Graphic User Interface (GUI).

## Phase 1: Setup, Data Layer, and Base Agent Structure
This ## Phase establishes the foundational environment and the required data persistence and object models, using Pydantic V2 for data validation and modern, timezone-aware datetime objects for auditing.

### 1.1 Project Setup, Dependencies, and Configuration (Updated)
Environment: Python.

Data Models: Pydantic V### 2.

Database: MongoDB (or compatible driver).

LLM Integration: Gemini SDK.

Configuration: MANDATORY: Implement configuration loading using environment variables (e.g., via a .env file) for securing the Gemini API Key, MongoDB Connection String, and the JWT Signing Secret (for token validation).

Authentication: MANDATORY: Include dependencies for handling JWTs (e.g., PyJWT).

Logging: Set up a centralized Python logging utility to track critical events (agent switches, confidence scores, LLM errors).

### 1.2 Data Models and Schemas (Pydantic V2)
Define the core data structures that will be persisted in MongoDB and passed between agents.

Data Model

Persistence (MongoDB Collection)

Key Fields

Auditing

AgentPrompt

prompts

_id (unique ID), agent_name, system_prompt, persona_description

created_at, updated_at (timezone-aware datetime)

Client/Vendor

clients, vendors

_id (unique ID), id (business ID), name, account_status, account_history (JSON string)

created_at, updated_at (timezone-aware datetime)

ConversationState

(Passed between agents/in-memory)

client_id (Extracted from JWT), current_agent, history (list of messages), internal_route_flag

N/A

### 1.3 Core Agent Base Class Creation
Create the fundamental BaseAgent class to enforce structural consistency. Agents will now require the Worker Coordinator instance.
```
class BaseAgent:
    Agents now rely on the Coordinator for all external I/O (LLM, DB)
    def __init__(self, name: str, prompt_data: dict, coordinator):
        # ... initialization (load system prompt, set name)
        self.coordinator = coordinator # Reference to the WorkerCoordinatorAgent

    1. Mandatory method for all agents
    def _generate_llm_response(self, conversation_history: list, system_instruction: str) -> dict:
        """Delegates the LLM API call to the Worker Coordinator."""
        # return self.coordinator.call_llm(conversation_history, system_instruction)

    2. Main execution method (to be overridden)
    def process_request(self, state: ConversationState) -> dict:
        """Processes the request, generates a response, calculates confidence, and determines the next agent."""

    3. Confidence Calculation
    def calculate_confidence(self, llm_output: str) -> float:
        """Parses LLM output (must be designed to output a confidence metric) to return float (0.0 to ### 1.0)."""
```

### 1.4 Initial Data Seeding (New Component)
Create a script (seed_db.py) to initialize the MongoDB database.

Requirement: This script must insert the three required AgentPrompt records (L1, L2 Sales, L2 Billing) into the prompts collection, ensuring each record has a unique _id and correct created_at timestamp.

## Phase 2: Specific Agent Implementation and Confidence Logic
Implement the specific business logic and prompt engineering for each agent.

### 2.1 Agent Inheritance and Responsibilities
L1Receptionist(BaseAgent):

Intent: Primary entry point. Determines intent (Sales, Billing, or Clarify).

Logic: Reroutes to L2 agents if confidence ≥85%. Sends clarification request if confidence <85%. Handles internal reroutes back from L2 agents.

L2SalesAgent(BaseAgent):

Intent: Handles sales inquiries (discounts, new purchases, etc.).

Logic: Can ONLY respond to the client or finish the conversation.

L2BillingAgent(BaseAgent):

Intent: Handles billing inquiries (invoices, account status, payments).

Logic: Can respond to the client, finish, or initiate an internal reroute back to L1 if the request requires Sales input (e.g., discounts).

### 2.2 LLM Prompt Engineering
Design the system prompts to enforce specific, structured JSON output that must contain the response, confidence, and intended action, as detailed in the Intent Determination Strategy below (Phase 2.3).

### 2.3 Intent Determination Strategy and Routing Logic
The agents will determine intent and next action using the LLM's structured output capability to ensure routing is unambiguous and machine-readable.

#### A. Universal Agent Output Schema
All agents must be prompted to return a standardized JSON object that the Orchestrator will consume. The Worker Coordinator will enforce this schema:
```
{
  "response_text": "string (the message for the client)",
  "confidence_score": "float (0.0 to ### 1.0)",
  "primary_intent": "string (one of: SALES, BILLING, CLARIFY, UNKNOWN)",
  "next_action": "string (one of: ROUTE_SALES, ROUTE_BILLING, INTERNAL_L1_TRANSFER, RESPOND_TO_CLIENT, CLARIFY_REQUEST, FINISH)"
}
```


#### B. Agent-Specific Logic
Agent

Core Responsibility

Routing Decisions (Next Action)

L1 Receptionist

Classification & External Routing. Determines if the user's need is Sales, Billing, or requires clarification.

ROUTE_SALES, ROUTE_BILLING, CLARIFY_REQUEST (if confidence fails or intent is vague).

L2 Sales Agent

Execution & Final Response. Handles sales, discounts, and purchase follow-up.

RESPOND_TO_CLIENT, FINISH, or CLARIFY_REQUEST (if confidence fails). Cannot route to L1/Billing.

L2 Billing Agent

Execution & Internal Routing. Handles invoices, payments, and account status.

RESPOND_TO_CLIENT, FINISH, INTERNAL_L1_TRANSFER (if Sales issue is raised), or CLARIFY_REQUEST (if confidence fails).

#### C. Orchestrator Routing Rules (Priority Order)
The Orchestrator applies strict rules based on the JSON output from the agent:

Confidence Override (Universal): If the agent returns confidence_score < 0.85, the Orchestrator ignores the recommended action. The conversation state is updated to send the agent's response_text to the client as a clarification request, and the active_agent remains the current agent.

External Transfer (L1 Output): If the action is ROUTE_SALES or ROUTE_BILLING, the active_agent is switched to the corresponding L2 agent.

Internal Transfer (L2 Billing Output): If the action is INTERNAL_L1_TRANSFER, the active_agent is switched back to the L1Receptionist.

Client Response: If the action is RESPOND_TO_CLIENT or FINISH, the response is displayed, and the active_agent remains unchanged (ready for the next user input).

## Phase 3: Conversation State Manager, Worker Coordinator, and Orchestration
Implement the central engine, the new Coordinator for I/O, and the flow control logic.

### 3.1 State Manager (Orchestrator) (Updated)
Initialization: Instantiates the single WorkerCoordinatorAgent. Loads all agent prompts from MongoDB using the Coordinator, and instantiates all agent classes, passing the Coordinator instance to each one.

Authentication: MANDATORY: Must include a method to decode and validate the incoming JWT (using the secret from config) and extract the client_id claim, which is then passed into the ConversationState.

State Machine: Implements the core logic for transition rules:

L1 → L2 Sales (External route)

L1 → L2 Billing (External route)

L2 Billing → L1 (Internal route)

Agent → Agent (Clarify)

Logging: Must log all state transitions, active agents, and confidence scores.

### 3.2 State Passing Mechanism
Ensure the full ConversationState (including entire history) is passed as the single source of truth when calling agent.process_request(state). This allows agents to maintain context across turns and internal hops.

### 3.3 Worker Coordinator Agent (New Component) (Updated)
The WorkerCoordinatorAgent is a non-conversational utility class responsible for all data and external communication integrity.

Database Handler Methods (db_handler):

Data Segregation: All CRUD methods (create_record, read_record, update_record, delete_record) MUST accept the client_id and include it in the query/document structure to ensure strict data partitioning (i.e., external applications only access records associated with their client_id).

create_record(client_id, collection, data): Handles insertion of new records (e.g., prompts, clients), ensuring _id, created_at/updated_at, and client_id are set correctly.

read_record(client_id, collection, query): Retrieves data, filtering by client_id.

update_record(client_id, collection, query, updates): Updates existing records, filtering by client_id and refreshing updated_at.

delete_record(client_id, collection, query): Deletes records, filtering by client_id.

External/LLM Handler Methods (llm_handler):

call_llm(history, system_prompt): Handles all interaction with the Gemini SDK, including API keys, error handling, and returning the structured JSON output to the calling Agent.

LLM Validation (MVP Critical): MUST use Pydantic V2 to validate the structured JSON output from the LLM. If the LLM returns malformed JSON, the Coordinator must catch the error, log it, and return a standardized fail message (e.g., 0% confidence, CLARIFY_REQUEST action) to the Orchestrator.

Future Extension: Can handle external API calls (e.g., checking a client's status).

## Phase 4: Web Application (Graphic UX) and Orchestration
This Phase implements the GUI and the web server layer to host the Python logic.

### 4.1 Web Server Implementation (Updated)
Implement a simple Python web server (e.g., Flask or similar) to expose a single API endpoint (e.g., /chat) that accepts user input and returns the updated conversation state and new messages.

Authentication Middleware: MANDATORY: Implement a middleware or decorator on the /chat endpoint to:

Require a valid JWT in the request headers (e.g., Authorization: Bearer <token>).

Validate the JWT using the configured secret.

Extract the client_id from the decoded token.

Pass the extracted client_id to the Orchestrator for processing.

Return a 401 Unauthorized response if the token is missing or invalid.

### 4.2 Graphic UX Implementation (Frontend Requirements)
The frontend must adhere to the Transparent Web Chat Interface design to visualize the agent flow clearly:

#### A. Status Panel (Persistent Display)
A dedicated, persistent area must display:

Active Agent: Current agent handling the request (e.g., L2 Billing Agent).

Confidence Meter & Status: A visual indicator showing the latest confidence score and status (Green: PROCEED (>= 85%) or Red/Yellow: CLARIFY (< 85%)).

#### B. Message Distinction and Visualization
User Messages: Right-aligned bubble (e.g., blue background).

Agent Responses: Left-aligned bubble (e.g., light background). Agent name must be displayed above the bubble.

Low Confidence Visualization: If the agent's confidence is low, the response bubble should have a clear yellow/red border and the response text should clearly frame a Clarification Request.

#### C. Rerouting Notifications (System Alerts)
System Alert Bubbles (centered messages, distinct background colors) must be used to show state transitions:

Action

Notification Text Example

Visual Style

L1 REROUTE

→ System Handover: L1 identified 'Sales' intent. Rerouting to L2 Sales Agent.

Centered, green background.

INTERNAL REROUTE

← Internal Handover: L2 Billing requires Sales input. Sending back to L1 for classification.

Centered, blue background.

CLARIFY (Action)

△ ATTENTION: Agent confidence is low (78%). Please provide more detail.

Centered, yellow background, bold text.

## Phase 5: Verification and Test Script
This final ## Phase ensures the system meets all functional and non-functional requirements.

### 5.1 Verification Script Requirements
A test script must be created that simulates three distinct conversational flows:

Direct Sales Intent (L1 → L2 Sales): User asks a clear sales question. (Verify: Confidence ≥85%, correct L2 routing).

Low Confidence Clarification (L1 → L1): User provides vague or ambiguous input. (Verify: Confidence <85%, system sends clarification, agent remains L1).

Complex Internal Reroute (L1 → L2 Billing → L1 → L2 Sales): User asks for an invoice (Billing) and a discount (Sales). (Verify: State is passed, L2 Billing initiates internal transfer back to L1, and L1 correctly routes the secondary intent to L2 Sales).

Security/Segregation Test: Simulate two different client_ids (using two different JWTs) attempting to access conversation data. (Verify: Data is strictly segregated; one client cannot retrieve the other's conversation history).

### 5.2 Confidence and Audit Verification
Verify that the _id, created_at, and updated_at fields are correctly populated for all records in MongoDB.

Verify that the confidence score is calculated and displayed correctly for every agent decision on the GUI.

### Modular File Hierarchy and Responsibilities
Read the PDF Modular File Hierarchy and Responsibilities.pdf