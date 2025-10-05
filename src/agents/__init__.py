# ============================================================================
# FILE: src/agents/__init__.py
# ============================================================================
"""
ReceptiFlow AI Agent Package.

This package contains the agent architecture for the ReceptiFlow AI system:
- BaseAgent: Abstract base class defining the agent contract
- L1ReceptionistAgent: First-line classifier for intent determination
- L2SalesAgent: Specialized sales inquiry handler
- L2BillingAgent: Specialized billing inquiry handler

Agent Hierarchy:
    BaseAgent (ABC)
    ├── L1ReceptionistAgent (CLASSIFIER)
    └── L2 Agents (EXECUTOR)
        ├── L2SalesAgent
        └── L2BillingAgent
"""

from src.agents.base_agent import BaseAgent
from src.agents.l1_receptionist import L1ReceptionistAgent
from src.agents.l2_sales_agent import L2SalesAgent
from src.agents.l2_billing_agent import L2BillingAgent

__all__ = [
    'BaseAgent',
    'L1ReceptionistAgent',
    'L2SalesAgent',
    'L2BillingAgent'
]