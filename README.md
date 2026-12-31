# PATH Variable Editor

[![CI](https://github.com/MattFor/path-variable-editor/actions/workflows/ci.yml/badge.svg)](https://github.com/MattFor/path-variable-editor/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/MattFor/path-variable-editor)](https://github.com/MattFor/path-variable-editor/releases/latest)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-lightgrey.svg)](LICENSE)
![|](https://img.shields.io/badge/-6e7681?style=flat)
[![Discord](https://img.shields.io/badge/Discord-5865F2?logo=discord&logoColor=white)](https://discord.gg/T2yNra8A9x)
[![Ko-fi](https://img.shields.io/badge/Ko--fi-FF5E5B?logo=kofi&logoColor=white)](https://ko-fi.com/mattfor)

A simple Python-based GUI tool for managing your Windows PATH environment variable with a friendly way to view,
add, edit, delete, and reorder individual entries in both the User and System PATH variables, with an inbuilt ability to
handle >2047 character PATHs.

![Windows 11 refuses to save a PATH over 2047 characters; PATH Editor opens the same PATH, adds the entry and saves it](docs/images/showcase.png)

**Created by:** MattFor - mattfor@relaxy.xyz

Keep getting the error in the first picture? I'm here to fix that!

## Features

- View User and System PATH entries in a clear, list format.
- Add new directories to the PATH, either by browsing to them or by typing them.
- Edit existing PATH entries (double-click an entry to edit it).
- Delete unwanted PATH entries.
- Reorder PATH entries (move up/down).
- Save and restore PATH configurations to/from a JSON file.
- Checks for administrator privileges when selecting or saving the System PATH.
- Keeps variable references such as `%JAVA_HOME%\bin` intact instead of expanding them.

## Requirements

- Python 3.7 or higher (with Tkinter included).
- Windows operating system.

## Install

The [latest release](https://github.com/MattFor/path-variable-editor/releases/latest) has a ready-to-run
`pathedit.exe`. To run the script instead:

1. Ensure you have Python installed. If you encountered issues with Tkinter previously, make sure to select the "tcl/tk"
   or "GUI support" option when installing or modifying your Python installation.
2. Save the provided Python script as `main.py`.
3. (Optional but Recommended) Create a Python virtual environment in the project directory:
   ```bash
   python -m venv .venv
   ```
4. Activate the virtual environment:

- On Windows Command Prompt:
  ```bash
  .venv\Scripts\activate
  ```
- On Windows PowerShell:
  ```powershell
  .venv\Scripts\Activate
  ```

5. No external Python packages are strictly required beyond the standard library (`tkinter`, `os`, `json`, `datetime`,
   `winreg`, `ctypes`).

## Usage

1. Open your terminal.
2. Navigate to the directory that has `main.py`.
3. If you created a virtual environment, activate it (see Install steps).
4. Run the script using your Python interpreter:

   ```bash
   python main.py
   ```

   If you compiled it to an executable using PyInstaller (`pyinstaller --onefile --noconsole main.py`)

   [**Which I HIGHLY recommend btw**], you can run the executable directly from the `dist` folder.

5. Select whether you want to edit the "User" or "System" PATH variable using the radio buttons.
6. Use the buttons ("Add", "Edit", "Delete", "Up", "Down") to manage the PATH entries in the list.
7. Use "Save PATH to File" and "Restore from File" for backup purposes. A backup file also stores the raw registry value
   as it was at the moment of export, so a backup saved while the list had unsaved edits asks on restore whether to
   restore the edited list or the PATH as it was in the registry.
8. Click "Save" to apply your changes to the selected PATH variable. Note that modifying the System PATH requires
   administrator privileges.
9. Click "Cancel" to close the application without saving.

Nothing is written to the registry until you click "Save". If another program (an installer, say) changed the PATH
after it was loaded, saving asks first, because it would replace that change. Already running programs keep their old
PATH until they are restarted, even though the change is broadcast to the system.

### Notes on entries

- A single entry cannot contain a semicolon, since that is the character Windows uses to separate PATH entries. Such
  entries are rejected rather than silently splitting your PATH in two.
- Entries are compared case-insensitively and ignoring trailing backslashes when checking for duplicates, matching how
  Windows treats paths.
- Entries are stored as `REG_EXPAND_SZ`, so `%VAR%` references keep working.

## License

Proprietary, all rights reserved, see [LICENSE](LICENSE). By [MattFor](https://github.com/MattFor).
