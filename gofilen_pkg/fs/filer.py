"""File system operations for gofilen."""

import os
import shutil
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field
from datetime import datetime
from threading import Lock
import io


MAX_READ_SIZE = 1 << 20  # 1 MB


@dataclass
class ActionRecord:
    """Log of a single tool execution."""
    time: datetime
    tool: str
    args: str
    result: str


class Filer:
    """Manages file operations on the Filen drive."""

    def __init__(self, base: str):
        """Initialize Filer with a base directory."""
        self.base = str(Path(base).resolve())
        self.actions: list[ActionRecord] = []
        self.mu = Lock()

    def _record_action(self, tool: str, args: str, result: str) -> None:
        """Record a file operation for history."""
        with self.mu:
            self.actions.append(ActionRecord(
                time=datetime.now(),
                tool=tool,
                args=args,
                result=result,
            ))

    def _resolve(self, rel: str) -> str:
        """Resolve a relative path, ensuring it stays within base directory."""
        if not rel or rel in (".", "/"):
            return self.base

        rel = rel.lstrip("/")
        target = str((Path(self.base) / rel).resolve())

        # Check if target is within base directory
        if target != self.base and not target.startswith(self.base + os.sep):
            raise ValueError("path escapes Filen mount directory")

        return target

    def list(self, path: str) -> str:
        """List files and directories at the given path."""
        try:
            target = self._resolve(path)
        except ValueError as e:
            return f"Error: {e}"

        try:
            entries = sorted(os.listdir(target))
        except OSError as e:
            return f"Error: {e}"

        if not entries:
            return "(empty directory)"

        # Format output table
        output = io.StringIO()
        output.write(f"{'name':<40}  {'size':<10}  {('modified')}\n")
        output.write("-" * 65 + "\n")

        for name in entries:
            full_path = os.path.join(target, name)
            try:
                stat = os.stat(full_path)
                is_dir = os.path.isdir(full_path)

                if is_dir:
                    display_name = name + "/"
                    try:
                        item_count = len(os.listdir(full_path))
                        size_str = f"{item_count} items"
                    except OSError:
                        size_str = "dir"
                else:
                    display_name = name
                    size_str = self._format_size(stat.st_size)

                mod_time = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
                output.write(f"{display_name:<40}  {size_str:<10}  {mod_time}\n")
            except OSError:
                output.write(f"{name:<40}\n")

        return output.getvalue()

    def read_file(self, path: str) -> str:
        """Read and return the contents of a text file."""
        try:
            target = self._resolve(path)
        except ValueError as e:
            return f"Error: {e}"

        try:
            stat = os.stat(target)
        except OSError as e:
            return f"Error: {e}"

        if os.path.isdir(target):
            return "Error: path is a directory; use list_files instead"

        if stat.st_size > MAX_READ_SIZE:
            return f"Error: file too large to read inline ({stat.st_size} bytes); max is {MAX_READ_SIZE}"

        try:
            with open(target, "r", encoding="utf-8", errors="replace") as f:
                return f.read()
        except Exception as e:
            return f"Error: {e}"

    def write_file(self, path: str, content: str) -> str:
        """Create or overwrite a file with the given content."""
        try:
            target = self._resolve(path)
        except ValueError as e:
            return f"Error: {e}"

        try:
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "w", encoding="utf-8") as f:
                f.write(content)
            result = f"written {len(content)} bytes to {path}"
            self._record_action("write_file", path, result)
            return result
        except Exception as e:
            return f"Error: {e}"

    def create_dir(self, path: str) -> str:
        """Create a directory (and any missing parents)."""
        try:
            target = self._resolve(path)
        except ValueError as e:
            return f"Error: {e}"

        try:
            os.makedirs(target, exist_ok=True)
            result = f"created directory: {path}"
            self._record_action("create_dir", path, result)
            return result
        except Exception as e:
            return f"Error: {e}"

    def delete(self, path: str) -> str:
        """Delete a file or directory (and all its contents)."""
        try:
            target = self._resolve(path)
        except ValueError as e:
            return f"Error: {e}"

        if target == self.base:
            return "Error: cannot delete the Filen mount root"

        try:
            if os.path.isdir(target):
                shutil.rmtree(target)
            else:
                os.remove(target)
            result = f"deleted: {path}"
            self._record_action("delete", path, result)
            return result
        except Exception as e:
            return f"Error: {e}"

    def move(self, src: str, dst: str) -> str:
        """Move or rename a file or directory."""
        try:
            src_abs = self._resolve(src)
            dst_abs = self._resolve(dst)
        except ValueError as e:
            return f"Error: {e}"

        try:
            os.makedirs(os.path.dirname(dst_abs), exist_ok=True)
            shutil.move(src_abs, dst_abs)
            result = f"moved {src} → {dst}"
            self._record_action("move", f"{src} → {dst}", result)
            return result
        except Exception as e:
            return f"Error: {e}"

    def copy(self, src: str, dst: str) -> str:
        """Copy a file within the Filen drive."""
        try:
            src_abs = self._resolve(src)
            dst_abs = self._resolve(dst)
        except ValueError as e:
            return f"Error: {e}"

        try:
            stat = os.stat(src_abs)
            if os.path.isdir(src_abs):
                return "Error: cannot copy a directory"
            
            os.makedirs(os.path.dirname(dst_abs), exist_ok=True)
            shutil.copy2(src_abs, dst_abs)
            result = f"copied {src} → {dst}"
            self._record_action("copy", f"{src} → {dst}", result)
            return result
        except Exception as e:
            return f"Error: {e}"

    def action_history(self) -> str:
        """Return a human-readable log of all executed file operations."""
        with self.mu:
            if not self.actions:
                return "No file operations have been performed yet."

            output = io.StringIO()
            for i, action in enumerate(self.actions, 1):
                time_str = action.time.strftime("%H:%M:%S")
                output.write(f"{i}. [{time_str}] {action.tool}({action.args}) → {action.result}\n")
            return output.getvalue()

    def tree(self, max_depth: int = 3) -> str:
        """Return a visual tree of the Filen mount up to max_depth levels."""
        output = io.StringIO()
        self._walk_tree(self.base, "", 0, max_depth, output)
        result = output.getvalue()
        return result if result else "(empty)"

    def _walk_tree(self, path: str, indent: str, depth: int, max_depth: int, output: io.StringIO) -> None:
        """Recursively walk directory tree."""
        if depth > max_depth:
            return

        try:
            entries = sorted(os.listdir(path))
        except OSError:
            return

        for i, name in enumerate(entries):
            is_last = i == len(entries) - 1
            prefix = "└── " if is_last else "├── "
            child_indent = indent + ("    " if is_last else "│   ")

            full_path = os.path.join(path, name)
            if os.path.isdir(full_path):
                name += "/"

            output.write(f"{indent}{prefix}{name}\n")

            if os.path.isdir(full_path) and depth < max_depth:
                self._walk_tree(full_path, child_indent, depth + 1, max_depth, output)

    @staticmethod
    def _format_size(size: int) -> str:
        """Format byte size as human-readable string."""
        if size < 1024:
            return f"{size} B"
        elif size < 1024 * 1024:
            return f"{size / 1024:.1f} KB"
        elif size < 1024 * 1024 * 1024:
            return f"{size / (1024 * 1024):.1f} MB"
        else:
            return f"{size / (1024 * 1024 * 1024):.1f} GB"
