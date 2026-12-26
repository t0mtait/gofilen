"""Tool definitions and execution for file operations."""

import json
from typing import Callable
from .types import Tool, ToolFunction, ToolParameters, PropertySchema
from ..fs.filer import Filer


def file_tools() -> list[Tool]:
    """Return the tool definitions the LLM can use to manage the Filen drive."""
    return [
        Tool(function=ToolFunction(
            name="list_files",
            description="List files and directories at the given path in the Filen cloud drive.",
            parameters=ToolParameters(
                required=["path"],
                properties={
                    "path": PropertySchema(
                        type="string",
                        description="Directory path relative to the Filen drive root. Use '.' for the root.",
                    ),
                },
            ),
        )),
        Tool(function=ToolFunction(
            name="read_file",
            description="Read and return the text contents of a file from the Filen cloud drive.",
            parameters=ToolParameters(
                required=["path"],
                properties={
                    "path": PropertySchema(
                        type="string",
                        description="File path relative to the Filen drive root.",
                    ),
                },
            ),
        )),
        Tool(function=ToolFunction(
            name="write_file",
            description="Create or overwrite a file in the Filen cloud drive with the given text content.",
            parameters=ToolParameters(
                required=["path", "content"],
                properties={
                    "path": PropertySchema(
                        type="string",
                        description="File path to create or overwrite.",
                    ),
                    "content": PropertySchema(
                        type="string",
                        description="Text content to write.",
                    ),
                },
            ),
        )),
        Tool(function=ToolFunction(
            name="create_dir",
            description="Create a directory (and any missing parents) in the Filen cloud drive.",
            parameters=ToolParameters(
                required=["path"],
                properties={
                    "path": PropertySchema(
                        type="string",
                        description="Directory path to create.",
                    ),
                },
            ),
        )),
        Tool(function=ToolFunction(
            name="delete",
            description="Delete a file or directory (and all its contents) from the Filen cloud drive.",
            parameters=ToolParameters(
                required=["path"],
                properties={
                    "path": PropertySchema(
                        type="string",
                        description="Path of the file or directory to delete.",
                    ),
                },
            ),
        )),
        Tool(function=ToolFunction(
            name="move",
            description="Move or rename a file or directory within the Filen cloud drive.",
            parameters=ToolParameters(
                required=["src", "dst"],
                properties={
                    "src": PropertySchema(
                        type="string",
                        description="Source path.",
                    ),
                    "dst": PropertySchema(
                        type="string",
                        description="Destination path.",
                    ),
                },
            ),
        )),
        Tool(function=ToolFunction(
            name="copy",
            description="Copy a file within the Filen cloud drive.",
            parameters=ToolParameters(
                required=["src", "dst"],
                properties={
                    "src": PropertySchema(
                        type="string",
                        description="Source file path.",
                    ),
                    "dst": PropertySchema(
                        type="string",
                        description="Destination file path.",
                    ),
                },
            ),
        )),
        Tool(function=ToolFunction(
            name="get_action_history",
            description="Return a log of all file operations performed this session. Call this when the user asks what you have done, your history, or what changed.",
            parameters=ToolParameters(
                required=[],
                properties={},
            ),
        )),
    ]


def is_destructive(tool_name: str) -> bool:
    """Check if a tool modifies, creates, or deletes files."""
    return tool_name in ("write_file", "create_dir", "delete", "move", "copy")


def execute_tool(name: str, args_json: str, filer: Filer) -> str:
    """Dispatch a tool call to the underlying Filer."""
    try:
        args = json.loads(args_json)
    except json.JSONDecodeError:
        return f"Error: invalid tool arguments: {args_json}"

    try:
        if name == "list_files":
            return filer.list(args.get("path", "."))
        elif name == "read_file":
            return filer.read_file(args.get("path", ""))
        elif name == "write_file":
            return filer.write_file(args.get("path", ""), args.get("content", ""))
        elif name == "create_dir":
            return filer.create_dir(args.get("path", ""))
        elif name == "delete":
            return filer.delete(args.get("path", ""))
        elif name == "move":
            return filer.move(args.get("src", ""), args.get("dst", ""))
        elif name == "copy":
            return filer.copy(args.get("src", ""), args.get("dst", ""))
        elif name == "get_action_history":
            return filer.action_history()
        else:
            return f"Error: unknown tool: {name}"
    except Exception as e:
        return f"Error: {e}"
