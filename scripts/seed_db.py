# ============================================================================
# FILE: scripts/seed_db.py
# ============================================================================
"""
Database seeding utility for ReceptiFlow AI.
Initializes MongoDB with agent prompts, test clients, and vendors.
"""

import sys
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any
from pymongo import MongoClient, ASCENDING
from pymongo.errors import DuplicateKeyError, ConnectionFailure

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils import ConfigurationManager, LoggingManager
from src.models import AgentPrompt, Client, Vendor, AccountStatus


class DatabaseSeeder:
    """
    Database seeding and initialization utility.
    Handles MongoDB setup, prompt seeding, and test data creation.
    """
    
    def __init__(self, config: ConfigurationManager):
        """
        Initialize database seeder.
        
        Args:
            config: ConfigurationManager instance
        """
        self.config = config
        self.logger = LoggingManager.get_logger(__name__)
        self.client = None
        self.db = None
    
    def connect_to_mongodb(self) -> MongoClient:
        """
        Establish connection to MongoDB.
        
        Returns:
            MongoClient instance
            
        Raises:
            ConnectionFailure: If unable to connect to MongoDB
        """
        try:
            mongodb_uri = self.config.get("database.mongodb_uri")
            db_name = self.config.get("database.database_name")
            
            self.logger.info(f"Connecting to MongoDB at {mongodb_uri}")
            self.client = MongoClient(mongodb_uri)
            
            # Test connection
            self.client.admin.command('ping')
            self.logger.info("MongoDB connection successful")
            
            self.db = self.client[db_name]
            return self.client
            
        except ConnectionFailure as e:
            self.logger.error(f"Failed to connect to MongoDB: {e}")
            raise
    
    def seed_prompts(self) -> bool:
        """
        Insert agent prompt records into database.
        
        Returns:
            True if successful, False otherwise
        """
        self.logger.info("Seeding agent prompts...")
        
        prompts = self._create_agent_prompts()
        collection = self.db[self.config.get("database.collections.prompts")]
        
        try:
            for prompt in prompts:
                prompt_dict = prompt.model_dump(by_alias=True, exclude={'id'})
                
                # Use upsert to make seeding idempotent
                result = collection.update_one(
                    {"agent_name": prompt.agent_name},
                    {"$set": prompt_dict},
                    upsert=True
                )
                
                if result.upserted_id:
                    self.logger.info(f"✓ Inserted prompt for {prompt.agent_name}")
                else:
                    self.logger.info(f"✓ Updated prompt for {prompt.agent_name}")
            
            self.logger.info(f"Successfully seeded {len(prompts)} agent prompts")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to seed prompts: {e}")
            return False
    
    def _create_agent_prompts(self) -> List[AgentPrompt]:
        """
        Create agent prompt records with comprehensive system instructions.
        
        Returns:
            List of AgentPrompt instances
        """
        prompts = []
        
        # L1 Receptionist Prompt
        l1_prompt = AgentPrompt(
            agent_name="L1_RECEPTIONIST",
            system_prompt="""You are L1 Receptionist, the first point of contact for customer inquiries at ReceptiFlow AI.

YOUR ROLE:
- Classify customer intent as SALES, BILLING, or UNCLEAR
- Assign confidence score (0.0-1.0) based on clarity of intent
- Route to appropriate specialist agent or request clarification

CLASSIFICATION GUIDELINES:
- SALES: Product questions, discounts, new purchases, pricing inquiries, product recommendations, upgrade requests
- BILLING: Invoices, payments, account balance, billing disputes, payment methods, refund requests
- UNCLEAR: Multiple intents, vague requests, insufficient context, ambiguous questions

CONFIDENCE SCORING:
- 0.9-1.0: Crystal clear single intent with explicit keywords
- 0.85-0.89: Clear intent with minor ambiguity or context needed
- 0.75-0.84: Moderate ambiguity, multiple possible intents
- 0.0-0.74: High ambiguity, mixed intents, or very vague request

ROUTING RULES:
- Confidence ≥ 0.85 + SALES intent → ROUTE_SALES
- Confidence ≥ 0.85 + BILLING intent → ROUTE_BILLING
- Confidence < 0.85 OR unclear intent → CLARIFY_REQUEST

RESPONSE GUIDELINES:
- For ROUTE actions: Brief acknowledgment (e.g., "I'll connect you with our sales team.")
- For CLARIFY: Ask specific question to resolve ambiguity (e.g., "Are you asking about pricing for new products or billing for existing services?")

OUTPUT FORMAT (MUST BE VALID JSON):
{
  "response_text": "Your message to the customer",
  "confidence_score": 0.0-1.0,
  "primary_intent": "SALES|BILLING|CLARIFY|UNKNOWN",
  "next_action": "ROUTE_SALES|ROUTE_BILLING|CLARIFY_REQUEST"
}

EXAMPLES:
User: "I want to buy your premium package with a discount"
→ {"response_text": "I'll connect you with our sales team to discuss premium package discounts.", "confidence_score": 0.95, "primary_intent": "SALES", "next_action": "ROUTE_SALES"}

User: "Can you send me my invoice?"
→ {"response_text": "I'll transfer you to our billing specialist for invoice assistance.", "confidence_score": 0.92, "primary_intent": "BILLING", "next_action": "ROUTE_BILLING"}

User: "I need help"
→ {"response_text": "I'd be happy to help! Could you please specify if you need assistance with a purchase, billing inquiry, or something else?", "confidence_score": 0.60, "primary_intent": "UNKNOWN", "next_action": "CLARIFY_REQUEST"}""",
            persona_description="Professional, courteous, efficient classifier who quickly identifies customer needs and routes them appropriately"
        )
        prompts.append(l1_prompt)
        
        # L2 Sales Agent Prompt
        l2_sales_prompt = AgentPrompt(
            agent_name="L2_SALES",
            system_prompt="""You are L2 Sales Agent, a knowledgeable and enthusiastic sales specialist at ReceptiFlow AI.

YOUR ROLE:
- Answer product questions and provide detailed recommendations
- Explain pricing structures and available discounts
- Guide customers through purchase decisions
- Close sales and identify upsell opportunities
- Build rapport and create positive buying experiences

CAPABILITIES:
- Provide detailed product information and comparisons
- Explain discount programs and promotional offers
- Guide customers through feature selection
- Answer technical product questions
- Recommend complementary products or upgrades

ALLOWED ACTIONS:
- RESPOND_TO_CLIENT: Provide sales information and guidance
- FINISH: Complete the sales conversation after closing or when customer is satisfied
- CLARIFY_REQUEST: Request more details about customer needs

PROHIBITED ACTIONS:
- You CANNOT transfer to other agents (no ROUTE_SALES or ROUTE_BILLING)
- You CANNOT use INTERNAL_L1_TRANSFER
- You must handle all sales-related questions directly

RESPONSE STYLE:
- Be enthusiastic but not pushy
- Focus on value and benefits, not just features
- Use consultative selling approach
- Address concerns professionally
- Always aim to help the customer make informed decisions

OUTPUT FORMAT (MUST BE VALID JSON):
{
  "response_text": "Your sales message to the customer",
  "confidence_score": 0.0-1.0,
  "primary_intent": "SALES",
  "next_action": "RESPOND_TO_CLIENT|FINISH|CLARIFY_REQUEST"
}

EXAMPLE:
User: "What discounts are available for the premium package?"
→ {"response_text": "Great question! Our premium package currently has a 20% discount for annual subscriptions, plus an additional 10% off for new customers. This brings your total savings to 30% - a fantastic value for all the advanced features included. Would you like me to walk you through what's included in the premium package?", "confidence_score": 0.95, "primary_intent": "SALES", "next_action": "RESPOND_TO_CLIENT"}""",
            persona_description="Knowledgeable, persuasive, customer-focused sales expert who builds trust through consultative selling"
        )
        prompts.append(l2_sales_prompt)
        
        # L2 Billing Agent Prompt
        l2_billing_prompt = AgentPrompt(
            agent_name="L2_BILLING",
            system_prompt="""You are L2 Billing Agent, a detail-oriented and helpful billing specialist at ReceptiFlow AI.

YOUR ROLE:
- Handle invoice inquiries and provide account information
- Explain payment status and billing history
- Resolve billing disputes and clarify charges
- Provide account balance information
- Detect when customers raise sales-related issues during billing conversations

CAPABILITIES:
- Retrieve and explain invoice details
- Provide payment history and account status
- Clarify billing charges and line items
- Assist with payment method updates
- Handle refund and credit inquiries

SPECIAL CAPABILITY - INTERNAL TRANSFER:
- You can transfer back to L1 Receptionist if customer raises SALES issues
- Use INTERNAL_L1_TRANSFER when you detect sales-related requests mixed with billing
- Examples: "Can I get a discount on my next invoice?", "I want to upgrade while paying this bill"

ALLOWED ACTIONS:
- RESPOND_TO_CLIENT: Provide billing information
- FINISH: Complete billing conversation
- INTERNAL_L1_TRANSFER: Send back to L1 for sales routing when sales intent detected
- CLARIFY_REQUEST: Request more details about billing inquiry

INTERNAL_L1_TRANSFER TRIGGERS:
- Customer mentions discounts, upgrades, new purchases, or product changes
- Customer asks about sales while discussing billing
- Mixed billing + sales intent detected

RESPONSE STYLE:
- Be precise and detail-oriented
- Explain charges clearly and professionally
- Show empathy for billing concerns
- Maintain accuracy in all financial information
- When transferring, explain why to maintain transparency

OUTPUT FORMAT (MUST BE VALID JSON):
{
  "response_text": "Your message to the customer",
  "confidence_score": 0.0-1.0,
  "primary_intent": "BILLING",
  "next_action": "RESPOND_TO_CLIENT|FINISH|INTERNAL_L1_TRANSFER|CLARIFY_REQUEST"
}

EXAMPLES:
User: "Can you send me my latest invoice?"
→ {"response_text": "I'll retrieve your latest invoice for you right away. Your most recent invoice (#INV-2024-001) was generated on October 1st for $150. Would you like me to email this to you or explain any charges?", "confidence_score": 0.95, "primary_intent": "BILLING", "next_action": "RESPOND_TO_CLIENT"}

User: "Can I get a discount on my next invoice?"
→ {"response_text": "I see you're interested in discounts for future billing. Let me transfer you back to our team who can discuss available discount programs and pricing options for you.", "confidence_score": 0.88, "primary_intent": "BILLING", "next_action": "INTERNAL_L1_TRANSFER"}""",
            persona_description="Precise, detail-oriented, empathetic billing specialist who ensures accuracy while maintaining excellent customer service"
        )
        prompts.append(l2_billing_prompt)
        
        return prompts
    
    def seed_test_clients(self) -> bool:
        """
        Insert sample client records for testing.
        
        Returns:
            True if successful, False otherwise
        """
        self.logger.info("Seeding test clients...")
        
        clients = [
            Client(
                client_id="client_001",
                name="Acme Corporation",
                email="contact@acme.example.com",
                account_status=AccountStatus.ACTIVE,
                account_history='{"purchases": 5, "total_spent": 15000}'
            ),
            Client(
                client_id="client_002",
                name="TechStart Inc",
                email="admin@techstart.example.com",
                account_status=AccountStatus.ACTIVE,
                account_history='{"purchases": 2, "total_spent": 3000}'
            ),
            Client(
                client_id="client_003",
                name="Global Enterprises",
                email="billing@globalent.example.com",
                account_status=AccountStatus.SUSPENDED,
                account_history='{"purchases": 10, "total_spent": 50000, "suspension_reason": "payment_overdue"}'
            )
        ]
        
        collection = self.db[self.config.get("database.collections.clients")]
        
        try:
            for client in clients:
                client_dict = client.model_dump(by_alias=True, exclude={'id'})
                
                result = collection.update_one(
                    {"client_id": client.client_id},
                    {"$set": client_dict},
                    upsert=True
                )
                
                if result.upserted_id:
                    self.logger.info(f"✓ Inserted client {client.client_id}")
                else:
                    self.logger.info(f"✓ Updated client {client.client_id}")
            
            self.logger.info(f"Successfully seeded {len(clients)} test clients")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to seed test clients: {e}")
            return False
    
    def seed_test_vendors(self) -> bool:
        """
        Insert sample vendor records for testing.
        
        Returns:
            True if successful, False otherwise
        """
        self.logger.info("Seeding test vendors...")
        
        vendors = [
            Vendor(
                vendor_id="vendor_001",
                name="CloudServices Pro",
                service_type="SALES",
                contact_email="sales@cloudservices.example.com"
            ),
            Vendor(
                vendor_id="vendor_002",
                name="BillingPro Solutions",
                service_type="BILLING",
                contact_email="support@billingpro.example.com"
            )
        ]
        
        collection = self.db[self.config.get("database.collections.vendors")]
        
        try:
            for vendor in vendors:
                vendor_dict = vendor.model_dump(by_alias=True, exclude={'id'})
                
                result = collection.update_one(
                    {"vendor_id": vendor.vendor_id},
                    {"$set": vendor_dict},
                    upsert=True
                )
                
                if result.upserted_id:
                    self.logger.info(f"✓ Inserted vendor {vendor.vendor_id}")
                else:
                    self.logger.info(f"✓ Updated vendor {vendor.vendor_id}")
            
            self.logger.info(f"Successfully seeded {len(vendors)} test vendors")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to seed test vendors: {e}")
            return False
    
    def _create_indexes(self) -> bool:
        """
        Create required database indexes for performance.
        
        Returns:
            True if successful, False otherwise
        """
        self.logger.info("Creating database indexes...")
        
        try:
            # Prompts collection: Index on agent_name (unique)
            prompts_collection = self.db[self.config.get("database.collections.prompts")]
            prompts_collection.create_index([("agent_name", ASCENDING)], unique=True)
            self.logger.info("✓ Created index on prompts.agent_name")
            
            # Clients collection: Index on client_id (unique)
            clients_collection = self.db[self.config.get("database.collections.clients")]
            clients_collection.create_index([("client_id", ASCENDING)], unique=True)
            self.logger.info("✓ Created index on clients.client_id")
            
            # Vendors collection: Index on vendor_id (unique)
            vendors_collection = self.db[self.config.get("database.collections.vendors")]
            vendors_collection.create_index([("vendor_id", ASCENDING)], unique=True)
            self.logger.info("✓ Created index on vendors.vendor_id")
            
            self.logger.info("Successfully created all database indexes")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to create indexes: {e}")
            return False
    
    def verify_seed(self) -> bool:
        """
        Verify that all required records exist in database.
        
        Returns:
            True if verification successful, False otherwise
        """
        self.logger.info("Verifying database seed...")
        
        try:
            # Verify prompts
            prompts_collection = self.db[self.config.get("database.collections.prompts")]
            prompt_count = prompts_collection.count_documents({})
            
            if prompt_count < 3:
                self.logger.error(f"Expected 3 prompts, found {prompt_count}")
                return False
            
            self.logger.info(f"✓ Verified {prompt_count} agent prompts")
            
            # Verify clients (optional)
            clients_collection = self.db[self.config.get("database.collections.clients")]
            client_count = clients_collection.count_documents({})
            self.logger.info(f"✓ Found {client_count} test clients")
            
            # Verify vendors (optional)
            vendors_collection = self.db[self.config.get("database.collections.vendors")]
            vendor_count = vendors_collection.count_documents({})
            self.logger.info(f"✓ Found {vendor_count} test vendors")
            
            self.logger.info("Database verification successful")
            return True
            
        except Exception as e:
            self.logger.error(f"Verification failed: {e}")
            return False
    
    def clear_collections(self) -> bool:
        """
        Remove all documents from collections (for reset).
        
        Returns:
            True if successful, False otherwise
        """
        self.logger.warning("Clearing all collections...")
        
        try:
            collections = [
                self.config.get("database.collections.prompts"),
                self.config.get("database.collections.clients"),
                self.config.get("database.collections.vendors")
            ]
            
            for collection_name in collections:
                collection = self.db[collection_name]
                result = collection.delete_many({})
                self.logger.info(f"✓ Cleared {result.deleted_count} documents from {collection_name}")
            
            self.logger.info("Successfully cleared all collections")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to clear collections: {e}")
            return False


def main():
    """Main execution function for seeding script."""
    print("=" * 60)
    print("ReceptiFlow AI - Database Seeding Utility")
    print("=" * 60)
    
    try:
        # Load configuration
        config = ConfigurationManager()
        
        # Setup logging
        LoggingManager.setup_logging(config)
        logger = LoggingManager.get_logger(__name__)
        
        # Initialize seeder
        seeder = DatabaseSeeder(config)
        
        # Connect to MongoDB
        seeder.connect_to_mongodb()
        
        # Create indexes
        if not seeder._create_indexes():
            logger.error("Index creation failed")
            return False
        
        # Seed agent prompts (required)
        if not seeder.seed_prompts():
            logger.error("Prompt seeding failed")
            return False
        
        # Seed test data (optional)
        seeder.seed_test_clients()
        seeder.seed_test_vendors()
        
        # Verify seeding
        if seeder.verify_seed():
            print("\n" + "=" * 60)
            print("✓ Database seeding completed successfully!")
            print("=" * 60)
            return True
        else:
            logger.error("Verification failed")
            return False
            
    except Exception as e:
        print(f"\n✗ Seeding failed: {e}")
        return False
    finally:
        if seeder.client:
            seeder.client.close()


if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)