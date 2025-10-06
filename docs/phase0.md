# Phase 0: Flask API & Chat Window Setup - Implementation Documentation

## Overview
This phase establishes the foundational web server and frontend chat interface for the ReceptiFlow AI system. This is a prerequisite setup phase before implementing the core agent architecture.

---

## 🎯 Phase 0 Objectives

1. Create basic Flask web server with placeholder endpoints
2. Implement simple HTML/CSS/JS chat interface
3. Establish project structure and configuration templates
4. Set up development environment requirements
5. Provide health check and basic API connectivity

---

## 📁 Required File Structure

```
ReceptiFlow-AI/
├── .env.example                 # Environment variables template
├── requirements.txt             # Python dependencies
├── README.md                    # Project documentation
├── src/
│   ├── __init__.py             # Package initialization
│   └── server.py               # Flask web server
└── frontend/
    ├── index.html              # Chat interface HTML
    ├── styles.css              # UI styling
    └── app.js                  # Frontend JavaScript
```

---

## 📋 File Specifications

### 1. `.env.example`
**Purpose:** Template for environment configuration  
**Required Variables:**
- `LLM__GOOGLE_API_KEY`: API key for Google Gemini LLM
- `MONGODB_URI`: MongoDB connection string
- `MONGODB_DATABASE`: Database name
- `JWT_SECRET_KEY`: Secret key for JWT token signing
- `JWT_ALGORITHM`: JWT algorithm (default: HS256)
- `JWT_EXPIRATION_HOURS`: Token expiration time
- `FLASK_ENV`: Development or production environment
- `FLASK_DEBUG`: Debug mode flag
- `FLASK_HOST`: Server host address
- `FLASK_PORT`: Server port number
- `LOG_LEVEL`: Logging level (INFO, DEBUG, etc.)
- `LOG_FILE`: Log file path

### 2. `requirements.txt`
**Purpose:** Python package dependencies  
**Required Packages:**
- Flask 3.0.0 (web framework)
- Flask-CORS 4.0.0 (cross-origin support)
- pymongo 4.6.1 (MongoDB driver)
- motor 3.3.2 (async MongoDB driver)
- pydantic 2.5.3 (data validation)
- pydantic-settings 2.1.0 (settings management)
- google-generativeai 0.3.2 (Gemini SDK)
- PyJWT 2.8.0 (JWT handling)
- cryptography 41.0.7 (encryption)
- python-dotenv 1.0.0 (environment management)
- python-dateutil 2.8.2 (date utilities)
- pytz 2023.3 (timezone handling)
- pytest 7.4.3 (testing framework)
- pytest-asyncio 0.21.1 (async testing)
- pytest-cov 4.1.0 (code coverage)
- requests 2.31.0 (HTTP library)

### 3. `README.md`
**Purpose:** Project documentation and quick start guide  
**Required Sections:**
- Project title and description
- Current phase status (Phase 0)
- Quick start instructions
- Project structure overview
- Architecture overview (brief)
- Technical stack listing
- Next steps (Phases 1-5)

### 4. `src/__init__.py`
**Purpose:** Package initialization  
**Required Content:**
- Package docstring
- Version number (`__version__ = "0.1.0"`)
- Phase identifier (`__phase__ = "Phase 0 - Setup"`)

### 5. `src/server.py`
**Purpose:** Flask web server with basic API endpoints  
**Required Class:** `ReceptiFlowServer`

**Class Methods:**
- `__init__()`: Initialize Flask app, set template/static folders, enable CORS, register routes
- `_register_routes()`: Define route handlers
- `run()`: Start the Flask server with configurable host/port

**Required Routes:**
- `GET /`: Serve main chat interface (index.html)
- `POST /chat`: Placeholder chat endpoint (returns mock response with status, message, agent, confidence, timestamp)
- `GET /health`: Health check endpoint (returns status and phase info)

**Technical Requirements:**
- Use `datetime.now(datetime.now(datetime.UTC))` for timestamps (not deprecated `utcnow()`)
- Template folder: `../frontend`
- Static folder: `../frontend`
- Return JSON responses for API endpoints
- Include timestamp in ISO format for all responses

### 6. `frontend/index.html`
**Purpose:** Main chat interface UI  
**Required Sections:**

**A. Status Panel (Persistent Display)**
- Active Agent display (default: "L1 Receptionist")
- Confidence meter (visual bar with percentage)
- Status badge (Ready/Processing/Error)

**B. Chat Container**
- Chat header with title and subtitle
- Scrollable message area
- System welcome message on load

**C. Chat Input**
- Text input field with placeholder
- Send button
- Auto-focus on input field

**UI Requirements:**
- Responsive design
- Clear visual distinction between user and agent messages
- System alerts should be centered with distinct styling
- Confidence meter should use color coding (green ≥85%, yellow/red <85%)

### 7. `frontend/styles.css`
**Purpose:** UI styling and visual design  
**Required Styles:**

**A. Layout**
- Full-height container with flexbox
- Two-column layout (status panel + chat)
- Responsive breakpoints for mobile

**B. Status Panel**
- Fixed position or sticky header
- Clear visual hierarchy for status items
- Confidence meter with animated bar
- Color-coded status badges

**C. Chat Messages**
- User messages: right-aligned, blue background
- Agent messages: left-aligned, light gray background
- System alerts: centered, distinct background colors
- Message headers showing agent name
- Smooth scrolling behavior

**D. Input Area**
- Fixed bottom position
- Flex layout for input + button
- Focus states and hover effects
- Disabled state styling

**E. Color Scheme**
- Professional, clean design
- High contrast for readability
- Confidence indicators: Green (≥85%), Yellow/Red (<85%)
- System alerts: Green (success), Blue (info), Yellow (warning)

### 8. `frontend/app.js`
**Purpose:** Frontend JavaScript logic  
**Required Functions:**

**A. Event Handlers**
- `handleSendMessage()`: Capture user input, send to /chat endpoint, display response
- `handleKeyPress()`: Send message on Enter key
- Button click listener for send action

**B. UI Update Functions**
- `updateStatusPanel()`: Update active agent, confidence meter, status badge
- `appendMessage()`: Add message bubble to chat (user/agent/system)
- `updateConfidenceMeter()`: Animate confidence bar and update percentage
- `scrollToBottom()`: Auto-scroll chat to latest message

**C. API Communication**
- `sendChatMessage()`: POST request to /chat endpoint
- Error handling for network failures
- Loading state management

**D. Initialization**
- Add event listeners on DOM load
- Focus input field on page load
- Display welcome message

**Technical Requirements:**
- Use Fetch API for HTTP requests
- Handle JSON responses
- Implement proper error handling
- Use modern ES6+ JavaScript syntax
- No external dependencies (vanilla JS only)

---

## ✅ Phase 0 Completion Criteria

- [ ] All 8 files created with correct structure
- [ ] Flask server starts without errors
- [ ] Health endpoint returns 200 OK
- [ ] Chat interface loads in browser
- [ ] Send button triggers API call
- [ ] Placeholder response displays in chat
- [ ] Status panel shows default values
- [ ] No console errors in browser
- [ ] Requirements.txt includes all dependencies
- [ ] .env.example has all required variables
- [ ] README.md provides clear setup instructions

---

## 🚀 Quick Start Instructions

1. **Install Dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure Environment:**
   ```bash
   cp .env.example .env
   # Edit .env with actual values
   ```

3. **Run Server:**
   ```bash
   python src/server.py
   ```

4. **Access Interface:**
   Open browser to `http://localhost:5000`

---

## 🔄 Next Steps After Phase 0

Once Phase 0 is complete and verified:

- **Phase 1:** Implement data models (Pydantic V2), utilities, base agent structure, MongoDB setup
- **Phase 2:** Develop agent business logic (L1, L2 Sales, L2 Billing)
- **Phase 3:** Build orchestrator and state machine
- **Phase 4:** Integrate full web application with JWT authentication
- **Phase 5:** Testing and verification

---

## 📝 Implementation Notes

- This phase focuses on **infrastructure setup only**
- No actual agent logic is implemented yet
- Placeholder responses simulate future agent behavior
- All timestamps must use `datetime.now(datetime.now(datetime.UTC))`
- Follow single responsibility principle for all classes
- Keep methods simple and focused
- Each class should reside in its own file (except for Phase 0 simplicity)

---

## ⚠️ Critical Reminders

- Do NOT use deprecated `datetime.now(datetime.UTC)now()`
- Use Pydantic V2 syntax (preparation for Phase 1)
- CORS must be enabled for local development
- All JSON responses must include timestamps
- Error handling should be implemented for API calls
- UI should be accessible and keyboard-navigable

---

*This documentation serves as the specification for Phase 0 implementation. All code generation must adhere to these requirements.*