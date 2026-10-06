"""Test settings, applied before any `app` import.

- DATABASE_URL → a throwaway SQLite file, so API tests never touch PostgreSQL.
- GROQ_API_KEY → empty, so an accidental LLM call fails loudly instead of calling Groq
  (API tests replace the Groq-backed pipeline functions with fakes).
load_dotenv() never overrides variables that are already set, so backend/.env is ignored here.
"""
import os
import tempfile
from pathlib import Path

_tmp = Path(tempfile.mkdtemp(prefix="tra-tests-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_tmp / 'test.db').as_posix()}"
os.environ["GROQ_API_KEY"] = ""
