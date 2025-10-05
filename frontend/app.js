// File: frontend/app.js

/**
 * ReceptiFlow AI - Frontend JavaScript Application
 * Phase 0: Basic chat interface with API integration
 */

// ==================== Application State ====================
let isProcessing = false;

// ==================== DOM Elements ====================
const chatMessages = document.getElementById('chat-messages');
const userInput = document.getElementById('user-input');
const sendButton = document.getElementById('send-button');
const activeAgentDisplay = document.getElementById('active-agent');
const confidenceBar = document.getElementById('confidence-bar');
const confidenceValue = document.getElementById('confidence-value');
const statusBadge = document.getElementById('status-badge');

// ==================== Event Listeners ====================
document.addEventListener('DOMContentLoaded', () => {
    initializeApp();
});

sendButton.addEventListener('click', () => {
    handleSendMessage();
});

userInput.addEventListener('keypress', (e) => {
    handleKeyPress(e);
});

// ==================== Initialization ====================
function initializeApp() {
    // Focus on input field
    userInput.focus();
    
    // Display welcome message (already in HTML)
    console.log('ReceptiFlow AI initialized - Phase 0');
}

// ==================== Event Handlers ====================
function handleSendMessage() {
    const message = userInput.value.trim();
    
    if (!message || isProcessing) {
        return;
    }
    
    // Disable input during processing
    setProcessingState(true);
    
    // Display user message immediately
    appendMessage('user', message, {});
    
    // Clear input
    userInput.value = '';
    
    // Send message to API
    sendChatMessage(message);
}

function handleKeyPress(e) {
    if (e.key === 'Enter') {
        handleSendMessage();
    }
}

// ==================== API Communication ====================
async function sendChatMessage(message) {
    try {
        const response = await fetch('/chat', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                message: message
            })
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const data = await response.json();
        handleChatResponse(data);
        
    } catch (error) {
        console.error('Error sending message:', error);
        appendSystemAlert('error', 'Failed to send message. Please try again.');
    } finally {
        setProcessingState(false);
    }
}

function handleChatResponse(data) {
    // Extract response data
    const agentResponse = data.message || 'No response received';
    const agentName = data.agent || 'Unknown';
    const confidence = data.confidence || 0.0;
    
    // Update status panel
    updateStatusPanel({
        agent: agentName,
        confidence: confidence,
        status: 'Ready'
    });
    
    // Display agent message
    appendMessage('agent', agentResponse, {
        agent_name: agentName,
        confidence: confidence,
        timestamp: data.timestamp
    });
    
    // Scroll to bottom
    scrollToBottom();
}

// ==================== UI Update Functions ====================
function updateStatusPanel(data) {
    // Update active agent
    if (data.agent) {
        activeAgentDisplay.textContent = formatAgentName(data.agent);
    }
    
    // Update confidence meter
    if (data.confidence !== undefined) {
        updateConfidenceMeter(data.confidence);
    }
    
    // Update status badge
    if (data.status) {
        updateStatusBadge(data.status);
    }
}

function updateConfidenceMeter(confidence) {
    const percentage = Math.round(confidence * 100);
    
    // Update bar width
    confidenceBar.style.width = `${percentage}%`;
    
    // Update percentage text
    confidenceValue.textContent = `${percentage}%`;
    
    // Update color based on threshold
    if (confidence >= 0.85) {
        confidenceBar.style.backgroundColor = '#10b981'; // Green
    } else if (confidence >= 0.75) {
        confidenceBar.style.backgroundColor = '#f59e0b'; // Yellow
    } else {
        confidenceBar.style.backgroundColor = '#ef4444'; // Red
    }
}

function updateStatusBadge(status) {
    statusBadge.textContent = status;
    
    // Remove all status classes
    statusBadge.classList.remove('processing', 'error', 'disconnected');
    
    // Add appropriate class
    if (status === 'Processing') {
        statusBadge.classList.add('processing');
    } else if (status === 'Error') {
        statusBadge.classList.add('error');
    } else if (status === 'Disconnected') {
        statusBadge.classList.add('disconnected');
    }
}

function appendMessage(type, content, metadata) {
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${type}-message`;
    
    if (type === 'agent') {
        // Agent message with header
        const header = document.createElement('div');
        header.className = 'message-header';
        header.textContent = metadata.agent_name || 'Agent';
        messageDiv.appendChild(header);
        
        // Check for low confidence
        if (metadata.confidence && metadata.confidence < 0.85) {
            messageDiv.classList.add('low-confidence');
        }
    }
    
    // Message content
    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    contentDiv.textContent = content;
    messageDiv.appendChild(contentDiv);
    
    // Add confidence warning if low
    if (type === 'agent' && metadata.confidence && metadata.confidence < 0.85) {
        const warningDiv = document.createElement('div');
        warningDiv.className = 'confidence-warning';
        warningDiv.textContent = `⚠️ Confidence: ${Math.round(metadata.confidence * 100)}%`;
        messageDiv.appendChild(warningDiv);
    }
    
    // Timestamp
    const timestamp = document.createElement('div');
    timestamp.className = 'message-timestamp';
    timestamp.textContent = formatTimestamp(metadata.timestamp || new Date().toISOString());
    messageDiv.appendChild(timestamp);
    
    // Append to chat
    chatMessages.appendChild(messageDiv);
    scrollToBottom();
}

function appendSystemAlert(alertType, message) {
    const alertDiv = document.createElement('div');
    alertDiv.className = `system-alert alert-${alertType}`;
    
    // Icon
    const icon = document.createElement('div');
    icon.className = 'alert-icon';
    icon.textContent = getAlertIcon(alertType);
    alertDiv.appendChild(icon);
    
    // Message
    const messageDiv = document.createElement('div');
    messageDiv.className = 'alert-message';
    messageDiv.textContent = message;
    alertDiv.appendChild(messageDiv);
    
    // Append to chat
    chatMessages.appendChild(alertDiv);
    scrollToBottom();
}

function scrollToBottom() {
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function setProcessingState(processing) {
    isProcessing = processing;
    
    if (processing) {
        userInput.disabled = true;
        sendButton.disabled = true;
        updateStatusBadge('Processing');
    } else {
        userInput.disabled = false;
        sendButton.disabled = false;
        updateStatusBadge('Ready');
        userInput.focus();
    }
}

// ==================== Utility Functions ====================
function formatAgentName(agentName) {
    const agentNameMap = {
        'L1_RECEPTIONIST': 'L1 Receptionist',
        'L2_SALES': 'L2 Sales Agent',
        'L2_BILLING': 'L2 Billing Agent'
    };
    
    return agentNameMap[agentName] || agentName;
}

function formatTimestamp(isoString) {
    try {
        const date = new Date(isoString);
        return date.toLocaleTimeString('en-US', {
            hour: 'numeric',
            minute: '2-digit',
            hour12: true
        });
    } catch (error) {
        return '--:--';
    }
}

function getAlertIcon(alertType) {
    const iconMap = {
        'route-sales': '→',
        'route-billing': '→',
        'internal-transfer': '←',
        'clarify': '⚠️',
        'info': 'ℹ️',
        'error': '❌'
    };
    
    return iconMap[alertType] || 'ℹ️';
}