# File: src/coordinator.py
"""
WorkerCoordinatorAgent - Central I/O coordinator for database operations and LLM interactions.

This class is responsible for:
- Database CRUD operations with mandatory client_id segregation
- LLM API interaction via Gemini SDK
- Pydantic validation of LLM outputs
- Error handling and logging for all external operations
- Security enforcement (data partitioning)
"""

import json
import time
from typing import Dict, List, Any, Optional
from datetime import datetime, timezone
import google.generativeai as genai
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError, ConnectionFailure
import jwt

from src.models import StructuredLLMOutput, AgentPrompt
from src.utils import ConfigurationManager, LoggingManager


class WorkerCoordinatorAgent:
    """Central coordinator for all external I/O operations."""
    
    def __init__(self, config: ConfigurationManager, logger):
        """
        Initialize the WorkerCoordinatorAgent.
        
        Args:
            config: ConfigurationManager instance
            logger: Logger instance for logging operations
        """
        self.config = config
        self.logger = logger
        self._mongodb_client = None
        self._db = None
        self._gemini_client = None
        self._prompt_cache = {}
        
        self._initialize_mongodb()
        self._initialize_gemini()
    
    def _initialize_mongodb(self) -> None:
        """Establish MongoDB connection."""
        try:
            mongodb_uri = self.config.get("database.mongodb_uri")
            db_name = self.config.get("database.mongodb_database")
            
            self._mongodb_client = MongoClient(
                mongodb_uri,
                serverSelectionTimeoutMS=5000
            )
            
            # Test connection
            self._mongodb_client.admin.command('ping')
            self._db = self._mongodb_client[db_name]
            
            self.logger.info(f"MongoDB connection established to database: {db_name}")
            
        except ConnectionFailure as e:
            self.logger.error(f"Failed to connect to MongoDB: {str(e)}")
            raise
        except Exception as e:
            self.logger.error(f"Error initializing MongoDB: {str(e)}")
            raise
    
    def _initialize_gemini(self) -> None:
        """Initialize Gemini client with API key."""
        try:
            api_key = self.config.get("llm.gemini_api_key")
            genai.configure(api_key=api_key)
            
            model_name = self.config.get("llm.model_name", "gemini-pro")
            self._gemini_client = genai.GenerativeModel(model_name)
            
            self.logger.info(f"Gemini client initialized with model: {model_name}")
            
        except Exception as e:
            self.logger.error(f"Error initializing Gemini client: {str(e)}")
            raise
    
    # ================== DATABASE CRUD METHODS ==================
    
    def create_record(self, client_id: str, collection: str, data: Dict[str, Any]) -> str:
        """
        Insert new document into MongoDB collection.
        
        Args:
            client_id: Client identifier for data segregation
            collection: Collection name
            data: Document data to insert
            
        Returns:
            Inserted document's _id as string
            
        Raises:
            ValueError: If client_id is empty or None
            DuplicateKeyError: If document with same unique key exists
        """
        if not client_id:
            raise ValueError("client_id cannot be empty or None")
        
        try:
            # Inject client_id and timestamps
            document = data.copy()
            document["client_id"] = client_id
            document["created_at"] = datetime.now(timezone.utc)
            document["updated_at"] = datetime.now(timezone.utc)
            
            # Insert document
            result = self._db[collection].insert_one(document)
            doc_id = str(result.inserted_id)
            
            self.logger.info(
                f"Created record in {collection} for client_id={client_id}, _id={doc_id}"
            )
            
            return doc_id
            
        except DuplicateKeyError as e:
            self.logger.warning(
                f"Duplicate key error in {collection} for client_id={client_id}: {str(e)}"
            )
            raise
        except Exception as e:
            self.logger.error(
                f"Error creating record in {collection} for client_id={client_id}: {str(e)}"
            )
            raise
    
    def read_record(self, client_id: str, collection: str, query: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Retrieve documents from MongoDB collection.
        
        Args:
            client_id: Client identifier for data segregation
            collection: Collection name
            query: Query filter (client_id will be automatically added)
            
        Returns:
            List of matching documents
        """
        if not client_id:
            raise ValueError("client_id cannot be empty or None")
        
        try:
            # Inject client_id filter
            filtered_query = self._ensure_client_id_in_query(client_id, query)
            
            # Execute query
            results = list(self._db[collection].find(filtered_query))
            
            self.logger.debug(
                f"Read {len(results)} records from {collection} for client_id={client_id}"
            )
            
            return results
            
        except Exception as e:
            self.logger.error(
                f"Error reading from {collection} for client_id={client_id}: {str(e)}"
            )
            raise
    
    def update_record(self, client_id: str, collection: str, query: Dict[str, Any], updates: Dict[str, Any]) -> int:
        """
        Update existing documents in MongoDB collection.
        
        Args:
            client_id: Client identifier for data segregation
            collection: Collection name
            query: Query filter to match documents
            updates: Update operations (will use $set)
            
        Returns:
            Count of modified documents
        """
        if not client_id:
            raise ValueError("client_id cannot be empty or None")
        
        try:
            # Inject client_id filter
            filtered_query = self._ensure_client_id_in_query(client_id, query)
            
            # Prepare update with timestamp
            update_doc = updates.copy()
            if "client_id" in update_doc:
                del update_doc["client_id"]  # Prevent client_id modification
            
            update_doc["updated_at"] = datetime.now(timezone.utc)
            
            # Execute update
            result = self._db[collection].update_many(
                filtered_query,
                {"$set": update_doc}
            )
            
            self.logger.info(
                f"Updated {result.modified_count} records in {collection} for client_id={client_id}"
            )
            
            return result.modified_count
            
        except Exception as e:
            self.logger.error(
                f"Error updating {collection} for client_id={client_id}: {str(e)}"
            )
            raise
    
    def delete_record(self, client_id: str, collection: str, query: Dict[str, Any]) -> int:
        """
        Delete documents from MongoDB collection.
        
        Args:
            client_id: Client identifier for data segregation
            collection: Collection name
            query: Query filter to match documents
            
        Returns:
            Count of deleted documents
        """
        if not client_id:
            raise ValueError("client_id cannot be empty or None")
        
        try:
            # Inject client_id filter
            filtered_query = self._ensure_client_id_in_query(client_id, query)
            
            # Execute delete
            result = self._db[collection].delete_many(filtered_query)
            
            self.logger.info(
                f"Deleted {result.deleted_count} records from {collection} for client_id={client_id}"
            )
            
            return result.deleted_count
            
        except Exception as e:
            self.logger.error(
                f"Error deleting from {collection} for client_id={client_id}: {str(e)}"
            )
            raise
    
    def _ensure_client_id_in_query(self, client_id: str, query: Dict[str, Any]) -> Dict[str, Any]:
        """
        Add client_id to query filter without modifying original dict.
        
        Args:
            client_id: Client identifier
            query: Original query filter
            
        Returns:
            New dict with client_id filter added
        """
        if query is None:
            query = {}
        
        filtered_query = query.copy()
        filtered_query["client_id"] = client_id
        
        return filtered_query
    
    # ================== LLM HANDLER METHODS ==================
    
    def call_llm(self, conversation_history: List[Dict[str, str]], system_prompt: str) -> StructuredLLMOutput:
        """
        Execute LLM API call and return validated structured output.
        
        Args:
            conversation_history: List of message dicts with 'role' and 'content'
            system_prompt: System instruction for the LLM
            
        Returns:
            Validated StructuredLLMOutput instance
        """
        max_retries = 3
        retry_count = 0
        
        while retry_count < max_retries:
            try:
                # Format messages for Gemini
                formatted_messages = self._format_messages_for_gemini(
                    conversation_history, 
                    system_prompt
                )
                
                # Configure generation parameters
                temperature = self.config.get("llm.temperature", 0.7)
                max_tokens = self.config.get("llm.max_tokens", 1024)
                
                generation_config = {
                    "temperature": temperature,
                    "max_output_tokens": max_tokens,
                }
                
                # Make API call
                self.logger.debug("Calling Gemini API...")
                response = self._gemini_client.generate_content(
                    formatted_messages,
                    generation_config=generation_config
                )
                
                # Extract and parse response
                raw_response = response.text
                self.logger.debug(f"Raw LLM response: {raw_response[:200]}...")
                
                # Parse JSON from response
                output_dict = self._parse_llm_response(raw_response)
                
                # Validate using Pydantic
                validated_output = self._validate_llm_output(output_dict)
                
                self.logger.info(
                    f"LLM call successful - confidence: {validated_output.confidence_score}, "
                    f"intent: {validated_output.primary_intent}, action: {validated_output.next_action}"
                )
                
                return validated_output
                
            except Exception as e:
                retry_count += 1
                self.logger.warning(
                    f"LLM call attempt {retry_count}/{max_retries} failed: {str(e)}"
                )
                
                if retry_count >= max_retries:
                    self.logger.error(f"LLM call failed after {max_retries} attempts")
                    return self._create_fallback_output(
                        f"I'm experiencing technical difficulties. Please try rephrasing your request."
                    )
                
                time.sleep(1 * retry_count)  # Exponential backoff
    
    def _format_messages_for_gemini(self, history: List[Dict[str, str]], system_prompt: str) -> str:
        """
        Format conversation history and system prompt for Gemini API.
        
        Args:
            history: List of message dicts
            system_prompt: System instruction
            
        Returns:
            Formatted prompt string
        """
        formatted = f"{system_prompt}\n\nConversation History:\n"
        
        for msg in history:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            formatted += f"\n{role.upper()}: {content}"
        
        formatted += "\n\nPlease respond with valid JSON following the StructuredLLMOutput schema."
        
        return formatted
    
    def _parse_llm_response(self, raw_response: str) -> Dict[str, Any]:
        """
        Extract JSON from LLM response.
        
        Args:
            raw_response: Raw text response from LLM
            
        Returns:
            Parsed JSON as dict
            
        Raises:
            json.JSONDecodeError: If response is not valid JSON
        """
        # Remove markdown code blocks if present
        response = raw_response.strip()
        
        if response.startswith("```json"):
            response = response[7:]
        elif response.startswith("```"):
            response = response[3:]
        
        if response.endswith("```"):
            response = response[:-3]
        
        response = response.strip()
        
        # Parse JSON
        try:
            return json.loads(response)
        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse LLM JSON response: {str(e)}")
            self.logger.debug(f"Problematic response: {response}")
            raise
    
    def _validate_llm_output(self, output_dict: Dict[str, Any]) -> StructuredLLMOutput:
        """
        Validate LLM output using Pydantic model.
        
        Args:
            output_dict: Dictionary to validate
            
        Returns:
            Validated StructuredLLMOutput instance
        """
        try:
            validated = StructuredLLMOutput.model_validate(output_dict)
            
            # Additional validation
            if not (0.0 <= validated.confidence_score <= 1.0):
                self.logger.warning(
                    f"Confidence score out of range: {validated.confidence_score}, clamping to [0.0, 1.0]"
                )
                validated.confidence_score = max(0.0, min(1.0, validated.confidence_score))
            
            return validated
            
        except Exception as e:
            self.logger.error(f"Pydantic validation failed: {str(e)}")
            return self._create_fallback_output(
                "I couldn't process that properly. Could you rephrase your question?"
            )
    
    def _create_fallback_output(self, error_message: str) -> StructuredLLMOutput:
        """
        Generate safe fallback output on LLM errors.
        
        Args:
            error_message: User-friendly error message
            
        Returns:
            Valid StructuredLLMOutput instance with safe defaults
        """
        return StructuredLLMOutput(
            response_text=error_message,
            confidence_score=0.0,
            primary_intent="UNKNOWN",
            next_action="CLARIFY_REQUEST"
        )
    
    # ================== HELPER METHODS ==================
    
    def get_agent_prompt(self, agent_name: str) -> AgentPrompt:
        """
        Retrieve agent's system prompt from database with caching.
        
        Args:
            agent_name: Name of the agent
            
        Returns:
            AgentPrompt Pydantic model
            
        Raises:
            ValueError: If prompt not found
        """
        # Check cache first
        if agent_name in self._prompt_cache:
            return self._prompt_cache[agent_name]
        
        try:
            # Query database (no client_id needed for prompts)
            result = self._db["prompts"].find_one({"agent_name": agent_name})
            
            if not result:
                raise ValueError(f"No prompt found for agent: {agent_name}")
            
            # Validate with Pydantic
            prompt = AgentPrompt.model_validate(result)
            
            # Cache for future use
            self._prompt_cache[agent_name] = prompt
            
            self.logger.debug(f"Retrieved prompt for agent: {agent_name}")
            
            return prompt
            
        except Exception as e:
            self.logger.error(f"Error retrieving prompt for {agent_name}: {str(e)}")
            raise
    
    def validate_jwt(self, token: str) -> Dict[str, Any]:
        """
        Decode and validate JWT token.
        
        Args:
            token: JWT token string
            
        Returns:
            Decoded payload with claims
            
        Raises:
            jwt.ExpiredSignatureError: If token is expired
            jwt.InvalidTokenError: If token is invalid
        """
        try:
            secret_key = self.config.get("security.jwt_secret_key")
            algorithm = self.config.get("security.jwt_algorithm", "HS256")
            
            # Decode and verify
            payload = jwt.decode(
                token,
                secret_key,
                algorithms=[algorithm]
            )
            
            # Validate required claims
            if "client_id" not in payload:
                raise jwt.InvalidTokenError("Token missing client_id claim")
            
            self.logger.debug(f"JWT validated for client_id: {payload['client_id']}")
            
            return payload
            
        except jwt.ExpiredSignatureError:
            self.logger.warning("JWT token expired")
            raise
        except jwt.InvalidTokenError as e:
            self.logger.warning(f"Invalid JWT token: {str(e)}")
            raise
        except Exception as e:
            self.logger.error(f"Error validating JWT: {str(e)}")
            raise
    
    def health_check(self) -> Dict[str, str]:
        """
        Check connectivity to external services.
        
        Returns:
            Dict with service statuses and response times
        """
        health_status = {}
        
        # Check MongoDB
        try:
            start_time = time.time()
            self._mongodb_client.admin.command('ping')
            mongo_time = (time.time() - start_time) * 1000
            health_status["mongodb"] = f"connected ({mongo_time:.2f}ms)"
        except Exception as e:
            health_status["mongodb"] = f"error: {str(e)}"
        
        # Check Gemini API
        try:
            start_time = time.time()
            # Simple test call
            test_response = self._gemini_client.generate_content(
                "Hello",
                generation_config={"max_output_tokens": 10}
            )
            gemini_time = (time.time() - start_time) * 1000
            health_status["gemini_api"] = f"available ({gemini_time:.2f}ms)"
        except Exception as e:
            health_status["gemini_api"] = f"error: {str(e)}"
        
        return health_status