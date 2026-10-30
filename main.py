"""
Created by MattFor on 15/05/2025

Copyright © 2026 by MattFor.

This software is provided under a **Proprietary License**.
Please refer to the `LICENSE` file in this repository for the full terms.
"""

import contextlib
import ctypes
import datetime
import json
import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Optional

if sys.platform != "win32":
	raise SystemExit(
		"PATH Editor only runs on Windows.\n"
		"It edits the Windows registry (the HKCU and HKLM \"Environment\" keys), which does not exist on this platform."
	)

import winreg
from ctypes import wintypes

PATH_SCOPES = {
	"user": (winreg.HKEY_CURRENT_USER, "Environment"),
	"system": (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
}


def is_admin():
	"""Checks if the program is running with administrator privileges"""
	try:
		return bool(ctypes.windll.shell32.IsUserAnAdmin())
	except (AttributeError, OSError):
		return False


def enable_dpi_awareness():
	"""Stops Windows from bitmap stretching the window on high DPI displays"""
	try:
		ctypes.windll.shcore.SetProcessDpiAwareness(1)
	except (AttributeError, OSError):
		# shcore.dll only exists from Windows 8.1 onwards
		with contextlib.suppress(AttributeError, OSError):
			ctypes.windll.user32.SetProcessDPIAware()


def get_path(scope):
	"""Gets the raw value of the PATH variable for the given scope ("user" or "system")"""
	hive, subkey = PATH_SCOPES[scope]

	with winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ) as key:
		try:
			value, value_type = winreg.QueryValueEx(key, "Path")
		except FileNotFoundError:
			return ""

	if not isinstance(value, str):
		raise OSError(f"Path is stored as registry type {value_type}, not as text, so it cannot be edited here")

	return value


def set_path(scope, path_value):
	"""Sets the value of the PATH variable for the given scope, bypassing the 2047 character limit of the Windows GUI"""
	hive, subkey = PATH_SCOPES[scope]

	with winreg.OpenKey(hive, subkey, 0, winreg.KEY_WRITE | winreg.KEY_READ) as key:
		winreg.SetValueEx(key, "Path", 0, winreg.REG_EXPAND_SZ, path_value)


def broadcast_environment_change():
	"""Notifies the system about environment variable changes, returns True if the broadcast succeeded"""
	# Constants for sending WM_SETTINGCHANGE
	HWND_BROADCAST = 0xFFFF
	WM_SETTINGCHANGE = 0x001A
	SMTO_ABORTIFHUNG = 0x0002

	try:
		send_message_timeout = ctypes.windll.user32.SendMessageTimeoutW

		# Without argtypes, ctypes would pass the window handle as a 32 bit int
		send_message_timeout.argtypes = (
			wintypes.HWND,
			wintypes.UINT,
			wintypes.WPARAM,
			wintypes.LPCWSTR,
			wintypes.UINT,
			wintypes.UINT,
			ctypes.POINTER(ctypes.c_size_t),
		)
		send_message_timeout.restype = wintypes.LPARAM

		result = ctypes.c_size_t()
		return bool(
			send_message_timeout(
				HWND_BROADCAST, WM_SETTINGCHANGE, 0, "Environment", SMTO_ABORTIFHUNG, 5000, ctypes.byref(result)
			)
		)
	except (AttributeError, OSError):
		return False


def normalize_entry(entry):
	"""Cleans up a single PATH entry for display and storage"""
	# Directory dialogues hand back forward slashes, registry wants backslashes
	return entry.strip().replace('/', '\\')


def canonical_entry(entry):
	"""Builds a comparison key for a PATH entry, since Windows paths are case-insensitive"""
	return normalize_entry(entry).rstrip('\\').casefold()


def split_path(path_value):
	"""Splits a raw PATH value into entries, dropping the empty pieces"""
	return [entry for entry in (normalize_entry(part) for part in path_value.split(';')) if entry]


def valid_entries(raw_entries):
	"""Normalizes entries and drops the invalid ones, returns (entries, number skipped)"""
	entries = [normalize_entry(raw) for raw in raw_entries]
	valid = [entry for entry in entries if describe_invalid_entry(entry) is None]
	return valid, len(entries) - len(valid)


def describe_invalid_entry(entry):
	"""Returns a message explaining why a PATH entry is invalid, or None if it is valid"""
	if not entry:
		return "The path cannot be empty."

	if ';' in entry:
		return "A PATH entry cannot contain a semicolon, because that is the character separating entries."

	if any(character in entry for character in ('\x00', '\r', '\n')):
		return "A PATH entry cannot contain line breaks or null characters."

	return None


class PathEditor:
	def __init__(self, root):
		self.root = root
		root.title(f"PATH Editor{' (Administrator)' if is_admin() else ''}")
		root.geometry("700x500")
		root.minsize(600, 400)
		root.protocol("WM_DELETE_WINDOW", self.close)

		# Tracks whether the list differs from what is stored in the registry
		self.dirty = False
		# (scope, raw registry value) as last loaded or saved, to notice changes made by other programs
		self.loaded = ("user", None)

		selector_frame = ttk.Frame(root, padding="10")
		selector_frame.pack(fill=tk.X)

		ttk.Label(selector_frame, text="Select PATH variable type:").pack(side=tk.LEFT, padx=(0, 10))

		self.var_type = tk.StringVar(value="user")
		# The scope that is currently loaded, kept so a cancelled switch can be undone
		self.loaded_type = "user"

		ttk.Radiobutton(
			selector_frame, text="User", variable=self.var_type, value="user", command=self.change_type
		).pack(side=tk.LEFT, padx=(0, 10))
		ttk.Radiobutton(
			selector_frame, text="System", variable=self.var_type, value="system", command=self.change_type
		).pack(side=tk.LEFT)

		main_frame = ttk.Frame(root, padding="10")
		main_frame.pack(fill=tk.BOTH, expand=True)

		path_frame = ttk.LabelFrame(main_frame, text="Paths in PATH Variable", padding="10")
		path_frame.pack(fill=tk.BOTH, expand=True)

		list_frame = ttk.Frame(path_frame)
		list_frame.pack(fill=tk.BOTH, expand=True)

		scrollbar = ttk.Scrollbar(list_frame)
		scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

		# exportselection=False keeps the highlighted row selected when an entry field takes focus
		self.path_listbox = tk.Listbox(list_frame, selectmode=tk.SINGLE, font=("Consolas", 10), exportselection=False)
		self.path_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
		self.path_listbox.bind("<Double-Button-1>", lambda _event: self.edit_path())

		self.path_listbox.config(yscrollcommand=scrollbar.set)
		scrollbar.config(command=self.path_listbox.yview)

		button_frame = ttk.Frame(path_frame)
		button_frame.pack(fill=tk.X, pady=(10, 0))

		ttk.Button(button_frame, text="Add", command=self.add_path).pack(side=tk.LEFT, padx=(0, 5))
		ttk.Button(button_frame, text="Edit", command=self.edit_path).pack(side=tk.LEFT, padx=(0, 5))
		ttk.Button(button_frame, text="Delete", command=self.delete_path).pack(side=tk.LEFT, padx=(0, 5))
		ttk.Button(button_frame, text="Up", command=lambda: self.move_path(-1)).pack(side=tk.LEFT, padx=(0, 5))
		ttk.Button(button_frame, text="Down", command=lambda: self.move_path(1)).pack(side=tk.LEFT)

		backup_frame = ttk.Frame(root, padding="10")
		backup_frame.pack(fill=tk.X)

		ttk.Button(backup_frame, text="Save PATH to File", command=self.export_path).pack(side=tk.LEFT, padx=(0, 5))
		ttk.Button(backup_frame, text="Restore from File", command=self.import_path).pack(side=tk.LEFT)

		bottom_frame = ttk.Frame(root, padding="10")
		bottom_frame.pack(fill=tk.X)

		ttk.Button(bottom_frame, text="Save", command=self.save_path).pack(side=tk.RIGHT, padx=(5, 0))
		ttk.Button(bottom_frame, text="Cancel", command=self.close).pack(side=tk.RIGHT)

		self.load_path()

	def get_entries(self):
		"""Returns every entry currently shown in the list"""
		return [self.path_listbox.get(index) for index in range(self.path_listbox.size())]

	def set_entries(self, entries):
		"""Replaces the contents of the list"""
		self.path_listbox.delete(0, tk.END)

		for entry in entries:
			self.path_listbox.insert(tk.END, entry)

	def find_duplicate(self, entry, ignore_index=None):
		"""Returns the index of an existing entry equivalent to the given one, or None"""
		key = canonical_entry(entry)

		for index, existing in enumerate(self.get_entries()):
			if index != ignore_index and canonical_entry(existing) == key:
				return index

		return None

	def select_index(self, index):
		"""Selects and scrolls to a row in the list"""
		if not 0 <= index < self.path_listbox.size():
			return

		self.path_listbox.selection_clear(0, tk.END)
		self.path_listbox.selection_set(index)
		self.path_listbox.activate(index)
		self.path_listbox.see(index)

	def get_selected_index(self, action):
		"""Returns the selected row index, or None after telling the user to select one"""
		selected = self.path_listbox.curselection()

		if not selected:
			messagebox.showinfo("Information", f"Select a path to {action}")
			return None

		return selected[0]

	def warn_if_not_admin(self):
		"""Warns that the system PATH cannot be written without elevation, returns True if the caller should continue"""
		if is_admin():
			return True

		return messagebox.askyesno(
			"Administrator Privileges Required",
			"The program is running without administrator privileges, so changes to the system PATH cannot be saved.\n\n"
			"Continue anyway?",
		)

	def confirm_discard(self, question):
		"""Asks the user before throwing away unsaved changes, returns True if it is fine to continue"""
		if not self.dirty:
			return True

		return messagebox.askyesno("Unsaved Changes", f"There are unsaved changes to the PATH variable.\n\n{question}")

	def change_type(self):
		"""Switches between the user and system PATH variable"""
		new_type = self.var_type.get()

		if new_type == self.loaded_type:
			return

		if not self.confirm_discard("Discard them and load the other PATH variable?"):
			self.var_type.set(self.loaded_type)
			return

		self.load_path()

		if new_type == "system":
			self.warn_if_not_admin()

	def load_path(self):
		"""Loads the current value of the PATH variable"""
		scope = self.var_type.get()

		self.loaded_type = scope
		self.dirty = False

		try:
			path_value = get_path(scope)
		except OSError as error:
			self.loaded = (scope, None)
			self.set_entries([])
			messagebox.showerror("Error", f"Failed to load PATH variable: {error}")
			return

		self.loaded = (scope, path_value)
		self.set_entries(split_path(path_value))

	def prompt_for_path(self, title, initial=""):
		"""Shows a modal dialogue for typing or browsing to a PATH entry, returns the entry or None"""
		dialog = tk.Toplevel(self.root)
		dialog.title(title)
		dialog.transient(self.root)
		dialog.resizable(True, False)

		chosen: dict[str, Optional[str]] = {"value": None}

		body = ttk.Frame(dialog, padding="10")
		body.pack(fill=tk.BOTH, expand=True)
		body.columnconfigure(1, weight=1)

		ttk.Label(body, text="Path:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))

		path_var = tk.StringVar(value=initial)
		path_entry = ttk.Entry(body, width=60, textvariable=path_var)
		path_entry.grid(row=0, column=1, sticky=tk.EW)

		def browse_path():
			directory = filedialog.askdirectory(title="Select Directory", parent=dialog)
			if directory:
				path_var.set(normalize_entry(directory))

		ttk.Button(body, text="Browse...", command=browse_path).grid(row=0, column=2, padx=(5, 0))

		ttk.Label(
			body, text="Variable references such as %JAVA_HOME%\\bin are kept as written.", foreground="grey"
		).grid(row=1, column=0, columnspan=3, sticky=tk.W, pady=(5, 0))

		button_frame = ttk.Frame(body)
		button_frame.grid(row=2, column=0, columnspan=3, sticky=tk.E, pady=(10, 0))

		def confirm(_event=None):
			value = normalize_entry(path_var.get())
			problem = describe_invalid_entry(value)

			if problem:
				messagebox.showerror("Invalid Path", problem, parent=dialog)
				return

			chosen["value"] = value
			dialog.destroy()

		ttk.Button(button_frame, text="OK", command=confirm).pack(side=tk.RIGHT, padx=(5, 0))
		ttk.Button(button_frame, text="Cancel", command=dialog.destroy).pack(side=tk.RIGHT)

		dialog.bind("<Return>", confirm)
		dialog.bind("<Escape>", lambda _event: dialog.destroy())

		path_entry.focus_set()
		path_entry.selection_range(0, tk.END)

		dialog.update_idletasks()
		x = self.root.winfo_rootx() + (self.root.winfo_width() - dialog.winfo_reqwidth()) // 2
		y = self.root.winfo_rooty() + (self.root.winfo_height() - dialog.winfo_reqheight()) // 3
		dialog.geometry(f"+{max(x, 0)}+{max(y, 0)}")

		dialog.grab_set()
		self.root.wait_window(dialog)

		return chosen["value"]

	def add_path(self):
		"""Adds a new path to the PATH variable"""
		new_path = self.prompt_for_path("Add Path")

		if not new_path:
			return

		if self.find_duplicate(new_path) is not None:
			messagebox.showinfo("Information", "The specified path is already added to the PATH variable")
			return

		self.path_listbox.insert(tk.END, new_path)
		self.select_index(self.path_listbox.size() - 1)
		self.dirty = True

	def edit_path(self):
		"""Edits the selected path"""
		index = self.get_selected_index("edit")

		if index is None:
			return

		new_path = self.prompt_for_path("Edit Path", self.path_listbox.get(index))

		if not new_path or new_path == self.path_listbox.get(index):
			return

		if self.find_duplicate(new_path, ignore_index=index) is not None:
			messagebox.showinfo("Information", "The specified path is already added to the PATH variable")
			return

		self.path_listbox.delete(index)
		self.path_listbox.insert(index, new_path)
		self.select_index(index)
		self.dirty = True

	def delete_path(self):
		"""Deletes the selected path"""
		index = self.get_selected_index("delete")

		if index is None:
			return

		if not messagebox.askyesno(
			"Confirmation", f"Are you sure you want to delete this path?\n\n{self.path_listbox.get(index)}"
		):
			return

		self.path_listbox.delete(index)

		# Keep a neighbouring row selected so several entries can be deleted in a row
		self.select_index(min(index, self.path_listbox.size() - 1))
		self.dirty = True

	def move_path(self, direction):
		"""Moves the selected path up or down"""
		index = self.get_selected_index("move")

		if index is None:
			return

		# Determine a new position
		new_index = index + direction

		# Check if the new position is outside the list bounds
		if new_index < 0 or new_index >= self.path_listbox.size():
			return

		# Save the current path
		path = self.path_listbox.get(index)

		# Delete the current path and insert it at the new position
		self.path_listbox.delete(index)
		self.path_listbox.insert(new_index, path)

		# Select the path at the new position
		self.select_index(new_index)
		self.dirty = True

	def save_path(self):
		"""Saves changes to the PATH variable"""
		scope = self.var_type.get()

		# Drop anything that would produce an empty entry
		entries = [entry for entry in (normalize_entry(entry) for entry in self.get_entries()) if entry]

		if not entries and not messagebox.askyesno(
			"Warning",
			"The list is empty, so saving will clear the PATH variable completely.\n\n"
			"This can stop programs and the command line from working. Continue?",
		):
			return

		if scope == "system":
			if not self.warn_if_not_admin():
				return

			if not messagebox.askyesno(
				"Confirmation",
				f"Overwrite the system PATH variable with {len(entries)} entries?\n\n"
				"This affects every user on this computer. Consider using \"Save PATH to File\" first.",
			):
				return

		loaded_scope, loaded_value = self.loaded

		if loaded_scope == scope and loaded_value is not None:
			try:
				changed = get_path(scope) != loaded_value
			except OSError:
				changed = False

			if changed and not messagebox.askyesno(
				"PATH Changed",
				"Another program changed this PATH variable after it was loaded, and saving replaces its changes too.\n\n"
				"Save anyway?",
			):
				return

		# Join paths into a single string
		path_value = ';'.join(entries)

		try:
			set_path(scope, path_value)
		except PermissionError:
			messagebox.showerror(
				"Error",
				"Failed to save PATH variable: access denied.\n\n"
				"Restart the program as an administrator to change the system PATH.",
			)
			return
		except OSError as error:
			messagebox.showerror("Error", f"Failed to save PATH variable: {error}")
			return

		self.set_entries(entries)
		self.loaded_type = scope
		self.loaded = (scope, path_value)
		self.dirty = False

		notified = broadcast_environment_change()

		message = "PATH variable successfully updated"

		if notified:
			message += "\n\nAlready running programs keep their old PATH until they are restarted."
		else:
			message += "\n\nThe system could not be notified of the change, so you may need to sign out and back in."

		messagebox.showinfo("Success", message)

	def export_path(self):
		"""Saves the current PATH value to a file"""
		scope = self.var_type.get()

		# Get the current date and time
		now = datetime.datetime.now()
		date_time_str = now.strftime("%Y-%m-%d_%H-%M-%S")

		# Determine prefix based on variable type: the username for the User PATH
		prefix = os.environ.get("USERNAME", "user") if scope == "user" else "sys"

		# Format default filename
		default_filename = f"PATH_backup_{prefix}_{date_time_str}.json"

		# Open save file dialogue
		filepath = filedialog.asksaveasfilename(
			title="Save PATH to file",
			defaultextension=".json",
			initialfile=default_filename,
			filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
		)

		if not filepath:
			return

		try:
			registry_value = get_path(scope)
		except OSError:
			registry_value = None

		try:
			paths = self.get_entries()

			data = {
				"path_value": ';'.join(paths),
				"path_entries": paths,
				"registry_value": registry_value,
				"backup_date": now.isoformat(),
				"path_type": scope,
				"version": "1.1",
			}

			with open(filepath, 'w', encoding="utf-8") as file:
				json.dump(data, file, indent=4, ensure_ascii=False)

			messagebox.showinfo("Success", f"PATH backup successfully saved to file:\n{filepath}")
		except OSError as error:
			messagebox.showerror("Error", f"Failed to save PATH to file: {error}")

	def import_path(self):
		"""Loads the PATH value from a file"""
		if not self.confirm_discard("Discard them and restore from a file?"):
			return

		filepath = filedialog.askopenfilename(
			title="Load PATH from file", filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
		)

		if not filepath:
			return

		try:
			with open(filepath, encoding="utf-8-sig") as file:
				data = json.load(file)
		except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
			messagebox.showerror("Error", f"Failed to load PATH from file: {error}")
			return

		if not isinstance(data, dict) or not isinstance(data.get("path_entries"), list):
			messagebox.showerror("Error", "Failed to load PATH from file: invalid PATH backup file format")
			return

		if not all(isinstance(entry, str) for entry in data["path_entries"]):
			messagebox.showerror("Error", "Failed to load PATH from file: \"path_entries\" must only contain text")
			return

		entries, skipped = valid_entries(data["path_entries"])

		# Saved with unsaved edits on screen: the registry value of that moment can be restored instead
		registry_value = data.get("registry_value")

		if isinstance(registry_value, str):
			original, original_skipped = valid_entries(split_path(registry_value))

			if original != entries:
				choice = messagebox.askyesnocancel(
					"Backup with Unsaved Changes",
					"This backup was saved while the list had changes that were not saved to the registry.\n\n"
					"Yes: restore the list as it was shown\n"
					"No: restore the PATH as it was in the registry\n"
					"Cancel: restore nothing",
				)

				if choice is None:
					return

				if not choice:
					entries, skipped = original, original_skipped

		try:
			backup_date = datetime.datetime.fromisoformat(data["backup_date"]).strftime("%d.%m.%Y %H:%M:%S")
		except (KeyError, TypeError, ValueError):
			backup_date = "unknown"

		path_type = data.get("path_type") if data.get("path_type") in PATH_SCOPES else None
		path_type_label = {"user": "User", "system": "System", None: "not specified"}[path_type]

		confirm_msg = f"Backup creation date: {backup_date}\nPATH type: {path_type_label}\nEntries: {len(entries)}\n"

		if skipped:
			confirm_msg += f"Skipped invalid entries: {skipped}\n"

		confirm_msg += "\nRestore this PATH copy?"

		if not messagebox.askyesno("Restoration Confirmation", confirm_msg):
			return

		# Set PATH type, note that assigning the variable does not fire the radio button command, so the list loaded below is not overwritten
		if path_type:
			self.var_type.set(path_type)
			self.loaded_type = path_type

		self.set_entries(entries)
		self.select_index(0)
		self.dirty = True

		if self.var_type.get() == "system":
			self.warn_if_not_admin()

		messagebox.showinfo("Success", "PATH backup loaded from file.\n\nClick \"Save\" to write it to the registry.")

	def close(self):
		if self.confirm_discard("Close without saving?"):
			self.root.destroy()


if __name__ == "__main__":
	enable_dpi_awareness()

	root = tk.Tk()
	app = PathEditor(root)
	root.mainloop()
