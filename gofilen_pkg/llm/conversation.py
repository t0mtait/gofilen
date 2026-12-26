"""Conversation runner for LLM interactions."""

from typing import Generator, Optional
from .types import Message, Tool, StreamEvent, Role
from .tools import execute_tool, is_destructive
from .client import Client
from ..fs.filer import Filer
import json


MAX_TOOL_ROUNDS = 10


def run_conversation(
    client: Client,
    initial_messages: list[Message],
    tools: list[Tool],
    filer: Filer,
) -> Generator[StreamEvent, tuple[str, bool] | None, None]:
    """
    Drive a full chat turn: stream LLM response, handle tool calls,
    and yield StreamEvents. Supports confirmation for destructive operations.
    
    Yields:
        StreamEvent objects during conversation.
    
    Can receive (tool_name, confirmed) tuples to confirm destructive operations.
    """
    messages = list(initial_messages)

    for round_num in range(MAX_TOOL_ROUNDS):
        # Stream chat response
        content_buf = ""
        raw_tool_calls = []

        for event in client.chat(messages, tools):
            if event.type == "chunk":
                content_buf += event.content
                yield event

            elif event.type == "tool_call_raw":
                raw_tool_calls.append((event.tool_name, event.content))

            elif event.type == "error":
                yield event
                return

        # Commit assistant's text response to history
        if content_buf:
            messages.append(Message(role=Role.ASSISTANT, content=content_buf))

        # If no tool calls, conversation is done
        if not raw_tool_calls:
            yield StreamEvent(type="done", updated_history=messages)
            return

        # Build assistant's tool call message
        from .types import ToolCall
        tool_calls = [ToolCall(function_name=name, arguments=args) for name, args in raw_tool_calls]
        messages.append(Message(role=Role.ASSISTANT, content="", tool_calls=tool_calls))

        # Execute each tool
        for tool_name, tool_args in raw_tool_calls:
            if is_destructive(tool_name):
                # Request confirmation from TUI
                confirm_ch = object()  # Placeholder channel
                event = StreamEvent(
                    type="tool_call",
                    tool_name=tool_name,
                    tool_args=tool_args,
                    confirm_ch=confirm_ch,
                )
                result = yield event
                confirmed = result[1] if result and len(result) > 1 else False

                if not confirmed:
                    yield StreamEvent(type="tool_cancelled", tool_name=tool_name)
                    messages.append(Message(role=Role.TOOL, content="User cancelled this operation."))
                    continue
            else:
                yield StreamEvent(type="tool_call", tool_name=tool_name, tool_args=tool_args)

            # Execute the tool
            result = execute_tool(tool_name, tool_args, filer)
            yield StreamEvent(type="tool_result", tool_name=tool_name, tool_result=result)
            messages.append(Message(role=Role.TOOL, content=result))

    # Max rounds exceeded
    yield StreamEvent(type="done", updated_history=messages)
