"""Textual TUI application for gofilen."""

import json
import threading
from typing import Optional
from rich.console import Console
from textual.app import ComposeResult, App
from textual.containers import Container, Vertical
from textual.widgets import Header, Footer, Static, Input, Label
from textual.binding import Binding

from ..config import Config
from ..fs.filer import Filer
from ..llm.client import Client
from ..llm.types import Role, StreamEvent, Message as LLMMessage
from ..llm.tools import file_tools, is_destructive
from ..llm.conversation import run_conversation



class ChatDisplay(Static):
    """Custom widget to display chat messages."""

    DEFAULT_CSS = """
    ChatDisplay {
        height: 1fr;
        border: solid $accent;
        overflow: auto;
    }
    """

    def __init__(self, id: Optional[str] = None):
        super().__init__(id=id)
        self.console = Console(file=None, force_terminal=True, width=120)
        self.messages = []

    def add_message(self, role: str, content: str, label: Optional[str] = None) -> None:
        """Add a message to the display."""
        self.messages.append((role, content, label))
        self._render()

    def clear(self) -> None:
        """Clear all messages."""
        self.messages.clear()
        self._render()

    def _render(self) -> None:
        """Render chat display."""
        output = []

        for role, content, label in self.messages:
            if role == "system":
                output.append(f"— {content} —\n")
            elif role == "user":
                output.append(f"▶ You\n{content}\n")
            elif role == "assistant":
                output.append(f"◆ AI\n{content}\n")
            elif role == "tool_call":
                try:
                    args = json.loads(content)
                    args_str = json.dumps(args, indent=2)
                except:
                    args_str = content
                output.append(f"⚙  {label}\n{args_str}\n")
            elif role == "tool_result":
                lines = content.split("\n")
                if len(lines) > 20:
                    lines = lines[:20] + [f"… ({len(lines) - 20} more lines)"]
                output.append("\n".join(lines) + "\n")
            elif role == "error":
                output.append(f"✗ {content}\n")

        self.update("\n".join(output))


class ConfirmationPrompt(Static):
    """Modal for confirming destructive operations."""

    DEFAULT_CSS = """
    ConfirmationPrompt {
        align: center middle;
        background: $panel;
        border: solid $accent;
    }
    """

    def __init__(self, tool_name: str, tool_args: str, callback):
        super().__init__()
        self.tool_name = tool_name
        self.tool_args = tool_args
        self.callback = callback

    def render(self) -> str:
        return f"⚠  Confirm {self.tool_name}? (y/n)\n\n{self.tool_args}"


class GofilenApp(App):
    """Main gofilen application."""

    BINDINGS = [
        Binding("ctrl+c,escape", "quit", "Quit"),
        Binding("ctrl+l", "clear", "Clear chat"),
    ]

    CSS = """
    Screen {
        layout: vertical;
    }
    
    #chat {
        height: 1fr;
        border: solid $accent;
    }
    
    #input {
        dock: bottom;
        height: 3;
    }
    
    #footer {
        dock: bottom;
    }
    """

    def __init__(self, config: Config):
        super().__init__()
        self.config = config
        self.filer = None
        self.llm_client = None
        self.history = []
        self.tools = []
        self.thinking = False
        self.streaming_text = ""
        self.confirmation_pending = False
        self.confirmation_callback = None

    def compose(self) -> ComposeResult:
        """Compose the UI."""
        yield Header()
        yield ChatDisplay(id="chat")
        yield Input(placeholder="Type your message here and press Enter to send", id="input")
        yield Footer()

    def on_mount(self) -> None:
        """Initialize after mounting."""
        try:
            self.filer = Filer(self.config.dir)
            self.llm_client = Client(self.config.ollama_url, self.config.model)
            self.tools = file_tools()

            # Build system prompt
            tree = self.filer.tree(3)
            system_prompt = f"""You are an intelligent assistant that manages the user's Filen cloud drive.

CAPABILITIES — when asked "what can you do?" or similar, list these:
- List files and folders (with sizes and modification dates)
- Read the contents of any text file
- Create new files with specified content
- Create new directories (including nested paths)
- Delete files or directories
- Move or rename files and directories
- Copy files
- Show action history (all file operations performed this session)
- Answer questions about the files and their contents

TOOLS AVAILABLE: list_files, read_file, write_file, create_dir, delete, move, copy, get_action_history

RULES:
1. Only call a tool when the user explicitly asks you to do something with their files.
2. For greetings or general questions unrelated to files, respond conversationally — do NOT call any tool.
3. The tools write_file, create_dir, delete, move, and copy will automatically prompt the user for confirmation before executing — you do not need to ask yourself.
4. Do NOT re-fetch the file tree unless the user asks — use the snapshot below as context.
5. When asked about your history or what you've done, call get_action_history.

Current file tree of the Filen drive (up to 3 levels):
{tree}"""

            self.history = [LLMMessage(role=Role.SYSTEM, content=system_prompt)]

            # Initial display message
            chat = self.query_one("#chat", ChatDisplay)
            chat.add_message("system", f"Filen drive: {self.config.dir}  •  model: {self.config.model}")
            chat.add_message("system", "Ready! Type your message and press Enter to send.")

            # Focus input
            self.query_one("#input", Input).focus()

        except Exception as e:
            self.exit(str(e))

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Handle input submission."""
        text = event.value.strip()

        if not text or self.thinking:
            return

        # Get and clear the input
        chat = self.query_one("#chat", ChatDisplay)
        chat.add_message("user", text)
        self.history.append(LLMMessage(role=Role.USER, content=text))

        # Clear the input
        self.query_one("#input", Input).value = ""
        self.thinking = True
        self.streaming_text = ""

        # Start conversation in background thread
        thread = threading.Thread(target=self._run_conversation, daemon=True)
        thread.start()

    def action_clear(self) -> None:
        """Clear the chat."""
        chat = self.query_one("#chat", ChatDisplay)
        chat.clear()
        chat.add_message("system", "Chat cleared.")
        self.history = [self.history[0]]  # Keep system prompt

        textarea.text = ""
        self.thinking = True
        self.streaming_text = ""

        # Start conversation in background thread
        thread = threading.Thread(target=self._run_conversation, daemon=True)
        thread.start()

    def _run_conversation(self) -> None:
        """Run the conversation loop."""
        try:
            chat = self.query_one("#chat", ChatDisplay)

            gen = run_conversation(
                self.llm_client,
                self.history,
                self.tools,
                self.filer,
            )

            for event in gen:
                if event.type == "chunk":
                    self.streaming_text += event.content
                    chat.add_message("assistant", self.streaming_text)

                elif event.type == "tool_call":
                    if event.confirm_ch:
                        # Request confirmation
                        self.confirmation_pending = True

                        def confirm_callback(confirmed):
                            # Send confirmation back to generator
                            pass

                        self.confirmation_callback = confirm_callback
                        chat.add_message("tool_call", event.tool_args, label=event.tool_name)

                    else:
                        chat.add_message("tool_call", event.tool_args, label=event.tool_name)

                elif event.type == "tool_result":
                    chat.add_message("tool_result", event.tool_result)

                elif event.type == "tool_cancelled":
                    chat.add_message("system", f"⊘ {event.tool_name} — cancelled")

                elif event.type == "done":
                    if event.updated_history:
                        self.history = event.updated_history
                    self.thinking = False
                    self.streaming_text = ""

                elif event.type == "error":
                    chat.add_message("error", str(event.error))
                    self.thinking = False

        except Exception as e:
            chat = self.query_one("#chat", ChatDisplay)
            chat.add_message("error", str(e))
            self.thinking = False


def run(config: Config) -> None:
    """Run the Textual application."""
    app = GofilenApp(config)
    app.run()
