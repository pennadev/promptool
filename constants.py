import os

# --- File System Constants ---
TEXT_EXTENSIONS = {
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
}
DEFAULT_IGNORE_DIRS = {
    "__pycache__",
    "node_modules",
    ".git",
    ".vscode",
    "venv",
    ".env",
    "build",
    "dist",
    
}

# --- State Management ---
SETTINGS_FILE = os.path.join(os.path.expanduser("~"), ".llm_prompt_builder_state.json")
MAX_HISTORY_ENTRIES = 50

# --- UI Constants (Tkinter-specific constants removed) ---

# --- Prompt Generation ---
PROMPT_PROJECT_STRUCTURE_TAG = "project_structure"
PROMPT_USER_QUERY_TAG = "user_query"
PROMPT_FILE_CONTEXT_TAG = "file_context"
PROMPT_DOCUMENT_TAG = "document"
