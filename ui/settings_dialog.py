import tkinter as tk
from tkinter import ttk, simpledialog, scrolledtext

class SettingsDialog(simpledialog.Dialog):
    """A dialog for editing the list of ignored files and directories."""
    
    def __init__(self, parent, title, ignore_list):
        self.ignore_list_str = "\n".join(sorted(ignore_list))
        super().__init__(parent, title)

    def body(self, master):
        label = ttk.Label(master, text="Ignored names (one per line):", justify=tk.LEFT)
        label.pack(padx=5, pady=5)
        
        self.text = scrolledtext.ScrolledText(master, width=40, height=10, wrap=tk.WORD)
        self.text.pack(padx=5, pady=5, fill=tk.BOTH, expand=True)
        self.text.insert(tk.END, self.ignore_list_str)
        
        return self.text # Set initial focus

    def apply(self):
        """Processes the input and stores it in self.result."""
        raw_list = self.text.get("1.0", "end-1c").split("\n")
        # Return a set of clean, non-empty strings
        self.result = {item.strip() for item in raw_list if item.strip()}
