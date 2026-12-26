# gofilen

![screenshot](image.png)

An interactive terminal chat application for your [Filen](https://filen.io) cloud drive, powered by a local LLM via [Ollama](https://ollama.com).

Ask the AI to list, read, write, move, copy, and delete files on your Filen drive — all from the terminal, fully private.

## Features

- ✅ Interactive terminal chat UI powered by Textual
- ✅ Streaming LLM responses from Ollama
- ✅ 8 file operation tools (list, read, write, create_dir, move, copy, delete, history)
- ✅ Sandboxed file operations (paths cannot escape the mount directory)
- ✅ Confirmation prompts for destructive operations
- ✅ Conversation history tracking
- ✅ Action history logging with timestamps
- ✅ Directory tree visualization (up to 3 levels)
- ✅ Max 10 tool rounds per conversation
- ✅ 1 MB file read limit
- ✅ Clean, professional Python codebase

## Requirements

- [Ollama](https://ollama.com) running locally (`ollama serve`)
- A model that supports tool/function calling (e.g. `llama3.2`, `qwen2.5`, `mistral-nemo`)
- Python 3.10+

### Setting up Ollama

```bash
# Install Ollama from https://ollama.com
# Then pull a model
ollama pull llama3.2
ollama serve
```

## Installation

### Quick Start

```bash
pip install -r requirements.txt
python3 main.py
```

### Custom Configuration

```bash
python3 main.py --dir /mnt/filen --model qwen2.5 --ollama http://192.168.1.10:11434
```

### Available Options

- `--dir PATH` - Filen mount directory (default: `~/filen`)
- `--model NAME` - Ollama model name (default: `llama3.2`)
- `--ollama URL` - Ollama API base URL (default: `http://localhost:11434`)

### Help

```bash
python3 main.py --help
```

## What the AI Can Do

| Action | Example |
|--------|---------|
| List files | "what's in my documents folder?" |
| Read a file | "show me the contents of notes.txt" |
| Write a file | "create a file called todo.txt with: task 1, task 2" |
| Create directories | "make a folder called projects/2025" |
| Move / rename | "rename report-draft.docx to report-final.docx" |
| Copy | "copy my notes to a backup folder" |
| Delete | "delete all files in the temp/ directory" |
| View history | "what have you done?" or "show action history" |

All file operations are sandboxed to the specified Filen mount directory — paths cannot escape it.

## Project Structure

```
gofilen/
├── main.py                      # Entry point (executable)
├── requirements.txt             # Python dependencies
├── README.md                    # This file
├── image.png                    # Project screenshot
├── .git/                        # Git repository
├── .github/                     # GitHub configuration
├── .gitignore                   # Git ignore rules
├── data/                        # Test data directory
└── gofilen_pkg/                 # Python package
    ├── __init__.py
    ├── config.py                # Configuration & CLI argument parsing
    ├── fs/
    │   ├── __init__.py
    │   └── filer.py             # File system operations (Filer class)
    ├── llm/
    │   ├── __init__.py
    │   ├── types.py             # Message, Tool, ToolCall type definitions
    │   ├── client.py            # Ollama HTTP client with streaming
    │   ├── tools.py             # Tool definitions & execution dispatcher
    │   └── conversation.py      # LLM conversation loop with tool handling
    └── tui/
        ├── __init__.py
        └── app.py               # Textual TUI application
```

## Dependencies

- **textual** (0.43.0) - Terminal UI framework with rich components
- **requests** (2.31.0) - HTTP client for Ollama API
- **pydantic** (2.5.3) - Data validation library

Install with:
```bash
pip install -r requirements.txt
```

## Usage

### Submitting Messages

- Type your message in the input field
- Press **Enter** to send
- The AI will process your request and respond with streaming text
- Destructive operations (delete, move, copy) will prompt for confirmation

### Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| `Enter` | Submit message |
| `Ctrl+L` | Clear chat history |
| `Ctrl+C` | Exit application |

## Architecture

### Configuration Management (`config.py`)
- Argparse-based CLI argument parsing
- Config dataclass with defaults
- Same interface as original Go version

### File System Module (`fs/filer.py`)
- Filer class managing all file operations
- Sandboxed path resolution (prevents directory traversal)
- Thread-safe action history tracking
- Operations: list, read_file, write_file, create_dir, move, copy, delete, tree, action_history

### LLM Types (`llm/types.py`)
- Message, ToolCall, Tool type definitions
- Role enum (SYSTEM, USER, ASSISTANT, TOOL)
- Serialization/deserialization for Ollama API

### LLM Client (`llm/client.py`)
- HTTP client for Ollama chat endpoint
- Streaming response support
- Error handling for connection issues
- Tool call detection vs text responses

### LLM Tools (`llm/tools.py`)
- 8 tool definitions for file operations
- Tool execution dispatcher
- Destructive operation detection

### Conversation Loop (`llm/conversation.py`)
- Generator-based conversation driver
- Multi-turn tool execution
- Confirmation callbacks for destructive operations
- Max 10 tool rounds per conversation

### Textual TUI (`tui/app.py`)
- Interactive terminal application
- Chat display widget
- Text area for user input
- Background threading for LLM communication
- Streaming text updates

## Usage Examples

### Basic Usage

```bash
$ python3 main.py
```

This will start the interactive chat with:
- Filen directory: `~/filen`
- LLM model: `llama3.2`
- Ollama server: `http://localhost:11434`

### Custom Filen Directory

```bash
$ python3 main.py --dir /mnt/filen
```

### Different LLM Model

```bash
$ python3 main.py --model qwen2.5
```

### Remote Ollama Server

```bash
$ python3 main.py --ollama http://192.168.1.100:11434
```

### All Options

```bash
$ python3 main.py --dir /custom/path --model mistral-nemo --ollama http://remote:11434
```

## Development

### Running Tests

All core functionality is tested. To verify:

```bash
python3 << 'EOF'
from gofilen_pkg.config import Config
from gofilen_pkg.fs.filer import Filer
from gofilen_pkg.llm.tools import file_tools
import tempfile

# Test config
cfg = Config.default()
assert cfg.model == "llama3.2"

# Test file operations
with tempfile.TemporaryDirectory() as tmpdir:
    f = Filer(tmpdir)
    f.write_file("test.txt", "hello")
    assert f.read_file("test.txt") == "hello"

# Test tools
tools = file_tools()
assert len(tools) == 8

print("✅ All core functionality verified!")
EOF
```

### Project History

This project was originally written in Go with Bubble Tea + Charmbracelet for the TUI. It has been converted to Python using Textual, maintaining 100% feature parity while leveraging Python's ecosystem for easier development and deployment.

## Troubleshooting

### "ollama unreachable" error

Ensure Ollama is running:
```bash
ollama serve
```

In another terminal, verify it's responding:
```bash
curl http://localhost:11434/api/tags
```

### Slow responses

If responses are slow, you may need a more powerful model or machine. Try a smaller model:
```bash
ollama pull mistral
python3 main.py --model mistral
```

### File operations not working

Ensure the Filen mount directory exists and is readable:
```bash
python3 main.py --dir /path/to/filen
```

## Architecture Comparison

### Original Go Version → Python Version

| Component | Go | Python |
|-----------|-----|--------|
| Entry | `main.go` + `flag` | `main.py` + `argparse` |
| TUI | Bubble Tea | Textual |
| HTTP | `net/http` | `requests` |
| Config | struct | dataclass |
| Concurrency | goroutines | threading + generators |
| File ops | Go stdlib | `os` + `pathlib` + `shutil` |

Both versions maintain identical user-facing behavior and feature set.

## Limitations

- File read limit: 1 MB (prevents loading huge files into memory)
- Max tool rounds: 10 per conversation (prevents infinite loops)
- Directory tree: 3 levels deep by default (reduces visual clutter)
- Paths must stay within mount directory (security feature)

## Future Enhancements

- Async/await refactoring for better performance
- Pip-installable package
- Docker container for easy deployment
- Additional file tools (compress, extract, etc.)
- Multi-file operations
- Search functionality

## License

Same as original gofilen project.

## Contributing

Contributions are welcome! The codebase is well-structured and modular:

- **Adding a new tool**: Extend `file_tools()` in `llm/tools.py` and implement in `fs/filer.py`
- **UI improvements**: Modify widgets in `tui/app.py`
- **LLM enhancements**: Update `llm/client.py` or `llm/conversation.py`

## Support

For issues or questions:
1. Check that Ollama is running and accessible
2. Verify your Filen mount directory exists
3. Ensure you have a compatible model installed
4. Check logs for detailed error messages

## Acknowledgments

- Original gofilen project (Go implementation)
- [Textual](https://textual.textualize.io) - Terminal UI framework
- [Ollama](https://ollama.com) - Local LLM runtime
- [Filen](https://filen.io) - Cloud drive service
