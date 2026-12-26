"""Register Vispa Word as a .docx handler for the current Windows user."""

from __future__ import annotations

import sys
from pathlib import Path

from vispa_word.paths import icon_path, project_root


PROG_ID = "VispaWord.docx"
APP_NAME = "Vispa Word"


def launcher_command() -> str:
    root = project_root()
    cmd = root / "Lancer Vispa Word.cmd"
    if cmd.is_file():
        return f'"{cmd}" "%1"'
    python = Path(sys.executable)
    pythonw = python.with_name("pythonw.exe")
    interpreter = pythonw if pythonw.is_file() else python
    return f'"{interpreter}" -m vispa_word "%1"'


def register_docx_handler() -> str:
    if sys.platform != "win32":
        raise RuntimeError("L'association .docx n'est disponible que sous Windows.")

    import winreg

    command = launcher_command()
    classes = r"Software\Classes"

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{classes}\{PROG_ID}") as key:
        winreg.SetValueEx(key, None, 0, winreg.REG_SZ, "Document Vispa Word")
    icon = icon_path()
    icon_value = f"{icon},0" if icon.is_file() else sys.executable
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{classes}\{PROG_ID}\DefaultIcon") as key:
        winreg.SetValueEx(key, None, 0, winreg.REG_SZ, icon_value)
    with winreg.CreateKey(
        winreg.HKEY_CURRENT_USER, rf"{classes}\{PROG_ID}\shell\open\command"
    ) as key:
        winreg.SetValueEx(key, None, 0, winreg.REG_SZ, command)

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{classes}\.docx") as key:
        winreg.SetValueEx(key, None, 0, winreg.REG_SZ, PROG_ID)

    with winreg.CreateKey(
        winreg.HKEY_CURRENT_USER,
        rf"{classes}\.docx\OpenWithProgids",
    ) as key:
        winreg.SetValueEx(key, PROG_ID, 0, winreg.REG_SZ, "")

    return command


def unregister_docx_handler() -> None:
    if sys.platform != "win32":
        return
    import winreg

    def _delete(path: str) -> None:
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
        except OSError:
            pass

    _delete(rf"Software\Classes\{PROG_ID}\shell\open\command")
    _delete(rf"Software\Classes\{PROG_ID}\shell\open")
    _delete(rf"Software\Classes\{PROG_ID}\shell")
    _delete(rf"Software\Classes\{PROG_ID}\DefaultIcon")
    _delete(rf"Software\Classes\{PROG_ID}")
