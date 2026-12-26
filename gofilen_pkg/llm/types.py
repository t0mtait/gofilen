"""LLM types and data structures."""

from dataclasses import dataclass, field
from typing import Optional, Any
from enum import Enum


class Role(str, Enum):
    """Role in LLM conversation."""
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


@dataclass
class ToolCall:
    """Represents a function call made by the LLM."""
    function_name: str
    arguments: str  # JSON string


@dataclass
class Message:
    """A single turn in the conversation history."""
    role: Role
    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Convert to API format."""
        data = {
            "role": self.role.value,
            "content": self.content,
        }
        if self.tool_calls:
            data["tool_calls"] = [
                {
                    "function": {
                        "name": tc.function_name,
                        "arguments": tc.arguments,
                    }
                }
                for tc in self.tool_calls
            ]
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "Message":
        """Create from API format."""
        role = Role(data["role"])
        content = data.get("content", "")
        tool_calls = []
        
        if "tool_calls" in data:
            for tc in data["tool_calls"]:
                tool_calls.append(ToolCall(
                    function_name=tc["function"]["name"],
                    arguments=tc["function"]["arguments"],
                ))
        
        return cls(role=role, content=content, tool_calls=tool_calls)


@dataclass
class PropertySchema:
    """Describes a single tool argument."""
    type: str
    description: str

    def to_dict(self) -> dict:
        return {"type": self.type, "description": self.description}


@dataclass
class ToolParameters:
    """JSON Schema for a tool's arguments."""
    type: str = "object"
    required: list[str] = field(default_factory=list)
    properties: dict[str, PropertySchema] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "type": self.type,
            "required": self.required,
            "properties": {k: v.to_dict() for k, v in self.properties.items()},
        }


@dataclass
class ToolFunction:
    """Describes a tool's name, purpose, and parameter schema."""
    name: str
    description: str
    parameters: ToolParameters

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters.to_dict(),
        }


@dataclass
class Tool:
    """Defines a function the LLM can call."""
    type: str = "function"
    function: Optional[ToolFunction] = None

    def to_dict(self) -> dict:
        return {
            "type": self.type,
            "function": self.function.to_dict() if self.function else {},
        }


@dataclass
class StreamEvent:
    """Event emitted by the conversation runner."""
    type: str  # "chunk" | "tool_call" | "tool_result" | "tool_cancelled" | "done" | "error"
    content: str = ""
    tool_name: str = ""
    tool_args: str = ""
    tool_result: str = ""
    error: Optional[Exception] = None
    updated_history: Optional[list[Message]] = None
    confirm_ch: Optional[Any] = None  # Channel for confirmation
