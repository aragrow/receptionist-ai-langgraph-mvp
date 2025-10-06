
# File: tests/conftest.py
"""
Pytest configuration and fixtures.
Adds parent directory to path for imports.

# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/test_coordinator.py -v

# Run with coverage
pytest tests/ --cov=src --cov-report=html

"""

import sys
from pathlib import Path

# Add parent directory to path so we can import src modules
parent_dir = Path(__file__).parent.parent
sys.path.insert(0, str(parent_dir))