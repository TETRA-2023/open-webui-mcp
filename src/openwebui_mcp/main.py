"""Open WebUI MCP Server - Main entry point.

This MCP server exposes Open WebUI's API as MCP tools, allowing AI assistants
to manage users, groups, models, knowledge bases, files, prompts, memories, and more.

IMPORTANT: All operations use the current user's session token automatically.
When configured with "session" auth in Open WebUI, the user's token is passed
through, ensuring all operations respect their permissions.
"""

import os
import sys
from typing import Any, Optional
from contextvars import ContextVar

from fastmcp import FastMCP, Context
from pydantic import BaseModel, Field

from .client import OpenWebUIClient
