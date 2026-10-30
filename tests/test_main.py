import contextlib
import sys
import winreg

import pytest

import main


def test_entries_are_normalized():
	assert main.normalize_entry("  C:/Tools/bin \t") == "C:\\Tools\\bin"
	assert main.normalize_entry("%JAVA_HOME%\\bin") == "%JAVA_HOME%\\bin"


def test_duplicates_ignore_case_and_trailing_backslashes():
	assert main.canonical_entry("C:\\Tools\\") == main.canonical_entry("c:/tools")
	assert main.canonical_entry("C:\\Tools") != main.canonical_entry("C:\\Tools2")


@pytest.mark.parametrize("entry", ["", "a;b", "a\nb", "a\rb", "a\x00b"])
def test_invalid_entries_are_described(entry):
	assert main.describe_invalid_entry(entry)


def test_valid_entry_has_no_problem():
	assert main.describe_invalid_entry("C:\\Program Files\\Zażółć 日本") is None


def test_split_drops_empty_pieces_and_keeps_references():
	assert main.split_path(";C:\\a;;%SystemRoot%\\system32; ;C:/b;") == ["C:\\a", "%SystemRoot%\\system32", "C:\\b"]
	assert main.split_path("") == []


def test_valid_entries_counts_what_it_drops():
	assert main.valid_entries(["C:/a", "", "x;y", " C:\\b "]) == (["C:\\a", "C:\\b"], 2)


def test_long_values_survive_a_split_and_join():
	entries = [f"C:\\Program Files\\Tool {index}\\bin" for index in range(200)]
	value = ";".join(entries)
	assert len(value) > 2047
	assert main.split_path(value) == entries


@pytest.fixture
def scratch_scope(monkeypatch):
	"""The "user" scope pointed at a throwaway key, so the real PATH is never touched"""
	subkey = r"Software\PathEditorTest"

	if sys.platform == "win32":
		with contextlib.suppress(OSError):
			winreg.DeleteKey(winreg.HKEY_CURRENT_USER, subkey)
		winreg.CreateKey(winreg.HKEY_CURRENT_USER, subkey).Close()
	else:
		winreg.store.clear()

	monkeypatch.setitem(main.PATH_SCOPES, "user", (winreg.HKEY_CURRENT_USER, subkey))
	yield "user"

	if sys.platform == "win32":
		winreg.DeleteKey(winreg.HKEY_CURRENT_USER, subkey)


def test_missing_value_reads_as_empty(scratch_scope):
	assert main.get_path(scratch_scope) == ""


def test_long_value_round_trips_unexpanded_as_expand_sz(scratch_scope):
	value = ";".join(["%SystemRoot%\\system32"] + [f"C:\\Tools\\{index:04}" for index in range(300)])
	assert len(value) > 2047

	main.set_path(scratch_scope, value)

	assert main.get_path(scratch_scope) == value
	with winreg.OpenKey(*main.PATH_SCOPES[scratch_scope]) as key:
		assert winreg.QueryValueEx(key, "Path")[1] == winreg.REG_EXPAND_SZ


def test_non_text_value_is_refused(scratch_scope):
	with winreg.OpenKey(*main.PATH_SCOPES[scratch_scope], 0, winreg.KEY_WRITE) as key:
		winreg.SetValueEx(key, "Path", 0, winreg.REG_BINARY, b"\x00\x01")

	with pytest.raises(OSError, match="not as text"):
		main.get_path(scratch_scope)


@pytest.mark.skipif(sys.platform != "win32", reason="needs user32")
def test_settings_change_is_broadcast():
	assert main.broadcast_environment_change()
