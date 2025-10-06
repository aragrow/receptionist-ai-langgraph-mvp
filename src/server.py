# File: src/server.py

from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
from datetime import datetime
from typing import Dict, Any


class ReceptiFlowServer:
    """
    Flask web server for ReceptiFlow AI system.
    
    Phase 0 implementation provides basic API endpoints and serves
    the chat interface. Full orchestration integration will be added
    in Phase 4.
    """
    
    def __init__(self):
        """Initialize Flask application with basic configuration."""
        self.app = Flask(
            __name__,
            template_folder='../frontend',
            static_folder='../frontend'
        )
        
        # Enable CORS for local development
        CORS(self.app)
        
        # Register routes
        self._register_routes()
    
    def _register_routes(self) -> None:
        """Register all Flask route handlers."""
        self.app.route('/', methods=['GET'])(self.index)
        self.app.route('/chat', methods=['POST'])(self.chat)
        self.app.route('/health', methods=['GET'])(self.health)
    
    def index(self):
        """
        Serve the main chat interface.
        
        Returns:
            Rendered HTML template for the chat interface
        """
        return render_template('index.html')
    
    def chat(self) -> Dict[str, Any]:
        """
        Handle chat messages (placeholder implementation).
        
        In Phase 4, this will integrate with the Orchestrator.
        
        Returns:
            JSON response with mock agent data
        """
        data = request.get_json()
        user_message = data.get('message', '')
        
        # Placeholder response simulating future agent behavior
        response = {
            'status': 'success',
            'message': f'Echo: {user_message}',
            'agent': 'L1_RECEPTIONIST',
            'confidence': 0.95,
            'timestamp': datetime.now(datetime.now(datetime.UTC)).isoformat()
        }
        
        return jsonify(response)
    
    def health(self) -> Dict[str, Any]:
        """
        Health check endpoint.
        
        Returns:
            JSON response with service status and phase information
        """
        response = {
            'status': 'healthy',
            'phase': 'Phase 0 - Setup',
            'timestamp': datetime.now(datetime.now(datetime.UTC)).isoformat()
        }
        
        return jsonify(response)
    
    def run(self, host: str = '0.0.0.0', port: int = 5000, debug: bool = True) -> None:
        """
        Start the Flask development server.
        
        Args:
            host: Server host address
            port: Server port number
            debug: Enable debug mode
        """
        print("=" * 60)
        print("ReceptiFlow AI - Flask Server")
        print("Phase 0: Basic Setup")
        print("=" * 60)
        print(f"\nServer starting on http://{host}:{port}")
        print("Press CTRL+C to stop the server\n")
        
        self.app.run(host=host, port=port, debug=debug)


if __name__ == '__main__':
    server = ReceptiFlowServer()
    server.run()