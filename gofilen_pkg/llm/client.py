"""Ollama HTTP client for LLM communication."""

import json
import requests
from typing import Generator
from .types import Message, Tool, StreamEvent, Role


class Client:
    """Minimal Ollama HTTP client for streaming chat."""

    def __init__(self, base_url: str, model: str):
        """Initialize Ollama client."""
        self.base_url = base_url
        self.model = model
        self.session = requests.Session()

    def chat(self, messages: list[Message], tools: list[Tool]) -> Generator[StreamEvent, None, None]:
        """
        Stream a chat request to Ollama and yield StreamEvents.
        
        Yields:
            StreamEvent objects with type "chunk", "tool_call_raw", "error", or end of stream.
        """
        payload = {
            "model": self.model,
            "messages": [m.to_dict() for m in messages],
            "tools": [t.to_dict() for t in tools],
            "stream": True,
        }

        try:
            response = self.session.post(
                f"{self.base_url}/api/chat",
                json=payload,
                stream=True,
                timeout=300,
            )
            response.raise_for_status()
        except requests.RequestException as e:
            if "Connection refused" in str(e) or "ConnectionRefusedError" in str(e):
                yield StreamEvent(type="error", error=Exception("ollama unreachable: " + str(e)))
            else:
                yield StreamEvent(type="error", error=e)
            return

        try:
            for line in response.iter_lines():
                if not line:
                    continue

                try:
                    data = json.loads(line)
                except json.JSONDecodeError:
                    continue

                msg = data.get("message", {})
                content = msg.get("content", "")
                tool_calls = msg.get("tool_calls", [])

                # Handle tool calls
                if tool_calls:
                    for tc in tool_calls:
                        func = tc.get("function", {})
                        name = func.get("name", "")
                        args = func.get("arguments", "")
                        yield StreamEvent(
                            type="tool_call_raw",
                            tool_name=name,
                            content=args,
                        )
                    # Tool calls imply done
                    return

                # Handle text content
                if content:
                    yield StreamEvent(type="chunk", content=content)

                if data.get("done"):
                    return

        except Exception as e:
            yield StreamEvent(type="error", error=e)
