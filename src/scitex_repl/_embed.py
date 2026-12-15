#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""embed — drop into an IPython shell with clipboard content preloaded.

Confirmed clipboard code runs in the embedded IPython namespace before the
interactive session starts. Clipboard access stays optional on headless hosts.
"""

from __future__ import annotations

import sys
from typing import Any, TextIO

import scitex_logging as slogging

log = slogging.getLogger(__name__)


def embed() -> None:
    """Start an IPython shell, optionally executing clipboard content.

    Prompts the user once for whether the clipboard contents should be
    executed inside the new shell. Requires ``IPython`` and
    ``pyperclip`` — both are declared as ``scitex-repl`` runtime deps.

    Notes
    -----
    - If ``pyperclip`` cannot reach the clipboard (e.g. no display on
      Linux), the prompt still runs but the clipboard content is empty.
    - The shell uses ``InteractiveShellEmbed`` with an explicit local namespace.
    """
    import pyperclip
    from IPython.terminal.embed import InteractiveShellEmbed

    clipboard_content = _read_clipboard(pyperclip)
    execute_clipboard = _ask_to_execute(sys.stdin, sys.stdout)

    namespace: dict = {}
    ipython_shell = InteractiveShellEmbed(user_ns=namespace)
    _run_confirmed_clipboard(ipython_shell, clipboard_content, execute_clipboard)
    # IPython.embed() returns None. Execute the confirmed cell before entering
    # the real shell, and retain its namespace throughout the interactive call.
    ipython_shell(
        header="IPython is now running. Clipboard content was executed if confirmed.",
        local_ns=namespace,
    )


def _read_clipboard(clipboard: Any) -> str:
    """Return the clipboard text, or ``""`` when the clipboard is unreachable."""
    try:
        return clipboard.paste()
    except clipboard.PyperclipException as exc:
        log.error(f"Could not access the clipboard: {exc}")
        return ""


def _ask_to_execute(stdin: TextIO, stdout: TextIO) -> bool:
    """Ask once whether to execute the clipboard; ``True`` only for ``y``."""
    # NOTE (PS-220): this stays on the caller's stdout stream, NOT log.info.
    # It is an interactive prompt consumed by the read below — log.info is
    # level-gated (silent at the default WARN level), which would leave the
    # user staring at a blocked stdin with no visible question.
    stdout.write("Clipboard content loaded. Do you want to execute it? [y/n]\n")
    stdout.flush()
    return stdin.readline().strip().lower() == "y"


def _run_confirmed_clipboard(shell: Any, clipboard_content: str, confirmed: bool) -> None:
    """Run ``clipboard_content`` in ``shell`` only when it is non-empty and confirmed."""
    if clipboard_content and confirmed:
        shell.run_cell(clipboard_content)
