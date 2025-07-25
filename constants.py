import os

# --- File System Constants ---
DEFAULT_SOURCE_FILE_EXTENSIONS = {
    ".txt",
    ".md",
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".html",
    ".css",
    ".scss",
    ".json",
    ".xml",
    ".yaml",
    ".yml",
    ".sh",
    ".bat",
    ".java",
    ".c",
    ".cpp",
    ".h",
    ".hpp",
    ".cs",
    ".go",
    ".php",
    ".rb",
    ".rs",
    ".swift",
    ".toml",
    ".ini",
    ".cfg",
    ".sql",
    ".dockerfile",
    "Dockerfile",
    ".gitignore",
    ".csproj",
    ".sln",
    ".pro",
    ".properties",
    ".gradle",
    ".kts",
}
DEFAULT_IGNORE_DIRS = {
    "__pycache__",
    "node_modules",
    ".git",
    ".vscode",
    ".idea",
    "venv",
    ".env",
    "build",
    "dist",
    "target",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "*.egg-info",
    "bin",
    "obj",
}
# --- State Management ---
SETTINGS_FILE = os.path.join(os.path.expanduser("~"), ".llm_prompt_builder_state.json")
MAX_HISTORY_ENTRIES = 50
MAX_SYSTEM_PROMPTS = 50

# --- UI Constants ---
DEFAULT_SYSTEM_PROMPT = "You are a helpful AI assistant."

# --- Prompt Generation ---
PROMPT_SYSTEM_TAG = "system_prompt"
PROMPT_PROJECT_STRUCTURE_TAG = "project_structure"
PROMPT_USER_QUERY_TAG = "user_query"
PROMPT_FILE_CONTEXT_TAG = "file_context"
PROMPT_DOCUMENT_TAG = "document"

# --- Patching Constants ---
PATCH_ACTION_DELETE = "[ACTION: DELETE]"
