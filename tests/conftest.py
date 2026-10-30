import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

if sys.platform != "win32":
	# main.py refuses to start off Windows; an in-memory winreg lets the logic be tested anywhere
	import ctypes.wintypes  # noqa: F401 -- imported before sys.platform is faked
	import tkinter  # noqa: F401

	class FakeKey:
		def __init__(self, values):
			self.values = values

		def __enter__(self):
			return self

		def __exit__(self, *_exc):
			return False

	fake = types.ModuleType("winreg")
	fake.HKEY_CURRENT_USER, fake.HKEY_LOCAL_MACHINE = 1, 2
	fake.KEY_READ, fake.KEY_WRITE = 0x20019, 0x20006
	fake.REG_SZ, fake.REG_EXPAND_SZ, fake.REG_BINARY = 1, 2, 3
	fake.store = {}

	def open_key(hive, subkey, _reserved=0, _access=0):
		return FakeKey(fake.store.setdefault((hive, subkey), {}))

	def query_value_ex(key, name):
		if name not in key.values:
			raise FileNotFoundError(name)
		return key.values[name]

	def set_value_ex(key, name, _reserved, value_type, value):
		key.values[name] = (value, value_type)

	fake.OpenKey, fake.QueryValueEx, fake.SetValueEx = open_key, query_value_ex, set_value_ex
	sys.modules["winreg"] = fake

	platform = sys.platform
	sys.platform = "win32"
	try:
		import main  # noqa: F401
	finally:
		sys.platform = platform
