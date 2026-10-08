import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
backend_dir = os.path.join(BASE_DIR, "backend")
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

# Remove the root 'app' from sys.modules so the real app package from backend is imported
root_app_path = os.path.join(BASE_DIR, "app")
for mod_name in list(sys.modules.keys()):
    if mod_name == "app" or mod_name.startswith("app."):
        mod = sys.modules[mod_name]
        mod_file = getattr(mod, "__file__", "")
        if mod_file and root_app_path in mod_file:
            del sys.modules[mod_name]

import importlib
real_main = importlib.import_module("app.main")
app = real_main.app
