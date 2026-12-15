"""Exercise the embed/less helpers against real IPython, real streams and a real pager.

No mocks (PA-306): the embed helpers take their collaborators as arguments, and
``less`` runs in a child interpreter with a real terminal IPython shell and the system
``less`` (which behaves like ``cat`` when stdout is not a terminal).
"""

import io
import os
import subprocess
import sys
import textwrap

import pyperclip
import pytest
from IPython.terminal.embed import InteractiveShellEmbed

from scitex_repl._embed import (
    _ask_to_execute,
    _read_clipboard,
    _run_confirmed_clipboard,
)


@pytest.mark.parametrize(
    "reply,expected", [(" Y \n", True), ("n\n", False), ("", False)]
)
def test_ask_to_execute_is_true_only_for_y(reply, expected):
    # Arrange
    stdin, stdout = io.StringIO(reply), io.StringIO()

    # Act
    confirmed = _ask_to_execute(stdin, stdout)

    # Assert
    assert confirmed is expected


def test_ask_to_execute_shows_the_question_before_reading():
    # Arrange
    stdin, stdout = io.StringIO("y\n"), io.StringIO()

    # Act
    _ask_to_execute(stdin, stdout)

    # Assert
    assert (
        stdout.getvalue()
        == "Clipboard content loaded. Do you want to execute it? [y/n]\n"
    )


@pytest.mark.parametrize("confirmed,expected", [(True, 42), (False, None)])
def test_confirmed_clipboard_runs_in_the_shell_namespace(confirmed, expected):
    # Arrange
    namespace = {}
    shell = InteractiveShellEmbed(user_ns=namespace)

    # Act
    _run_confirmed_clipboard(shell, "clipboard_result = 6 * 7", confirmed)

    # Assert
    assert namespace.get("clipboard_result") == expected


class _UnreachableClipboard:
    """A clipboard backend whose paste fails the way pyperclip does on a headless host."""

    PyperclipException = pyperclip.PyperclipException

    @staticmethod
    def paste():
        raise pyperclip.PyperclipException("synthetic unavailable clipboard")


def test_unreachable_clipboard_reads_as_empty():
    # Arrange
    clipboard = _UnreachableClipboard()

    # Act
    content = _read_clipboard(clipboard)

    # Assert
    assert content == ""


def _run_less_in_child(tmp_path, with_shell):
    """Run ``less()`` in a fresh interpreter whose temp dir is ``tmp_path / 'tmp'``."""
    tmpdir = tmp_path / "tmp"
    tmpdir.mkdir()
    code = textwrap.dedent(
        f"""
        if {with_shell!r}:
            from IPython.terminal.interactiveshell import TerminalInteractiveShell
            TerminalInteractiveShell.instance()
        from scitex_repl import less
        try:
            less("first line\\nsecond line\\n")
        except RuntimeError as exc:
            print("RuntimeError:", exc)
        """
    )
    env = {**os.environ, "TMPDIR": str(tmpdir), "LESS": "", "PAGER": "less"}
    proc = subprocess.run(
        [sys.executable, "-c", code],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )
    return proc, tmpdir


def test_pager_shows_the_exact_text_and_removes_its_file(tmp_path):
    # Arrange
    with_shell = True

    # Act
    proc, tmpdir = _run_less_in_child(tmp_path, with_shell)

    # Assert
    assert (proc.stdout, sorted(tmpdir.iterdir())) == ("first line\nsecond line\n", [])


def test_pager_without_ipython_refuses_before_creating_a_tempfile(tmp_path):
    # Arrange
    with_shell = False

    # Act
    proc, tmpdir = _run_less_in_child(tmp_path, with_shell)

    # Assert
    assert (proc.stdout.strip(), sorted(tmpdir.iterdir())) == (
        "RuntimeError: less() requires an active IPython shell",
        [],
    )
