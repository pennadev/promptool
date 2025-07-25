import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

# pip install ttkthemes
from ttkthemes import ThemedTk
from constants import CHECKED_CHAR, UNCHECKED_CHAR

class MainWindow(ThemedTk):
    """
    The main window (View) of the application.
    Responsible for creating widgets and displaying data.
    Delegates all actions to the controller.
    """
    def __init__(self, controller):
        super().__init__()
        self.controller = controller

        self.set_theme("arc")
        self._setup_styles()

        self.title("LLM Codebase Prompt Builder")
        self.geometry("1200x800")
        
        # --- Variables ---
        self.token_limit = tk.IntVar(value=32000)
        self.filter_var = tk.StringVar()
        self.filter_var.trace_add("write", self.controller.on_filter_changed)
        self.include_tree_var = tk.BooleanVar(value=True)

        self._create_widgets()

        self.protocol("WM_DELETE_WINDOW", self.controller.on_closing)

    def _setup_styles(self):
        self.style = ttk.Style()
        self.style.configure("Warning.TLabel", foreground="#E53935", font=("Segoe UI", 10, "bold"))
        self.style.configure("Success.TLabel", foreground="#43A047", font=("Segoe UI", 10, "bold"))
        self.style.configure("Accent.TButton", font=("Segoe UI", 10, "bold"))

    def _create_widgets(self):
        paned_window = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        paned_window.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        left_frame = self._create_left_pane(paned_window)
        right_frame = self._create_right_pane(paned_window)
        
        paned_window.add(left_frame, weight=2)
        paned_window.add(right_frame, weight=3)

    def _create_left_pane(self, parent):
        frame = ttk.Frame(parent)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(3, weight=1)

        # Top buttons
        top_button_frame = ttk.Frame(frame)
        top_button_frame.grid(row=0, column=0, sticky="ew", pady=(0, 5))
        top_button_frame.columnconfigure(0, weight=1)
        top_button_frame.columnconfigure(1, weight=1)
        ttk.Button(top_button_frame, text="Select Directory", command=self.controller.prompt_for_directory).grid(row=0, column=0, sticky="ew", padx=(0, 2))
        ttk.Button(top_button_frame, text="Refresh", command=self.controller.refresh_tree).grid(row=0, column=1, sticky="ew", padx=(2, 2))
        ttk.Button(top_button_frame, text="Settings", command=self.controller.open_settings).grid(row=0, column=2, sticky="e")

        # Filter
        filter_frame = ttk.LabelFrame(frame, text="Filter Files")
        filter_frame.grid(row=1, column=0, sticky="ew", pady=(5,5))
        filter_frame.columnconfigure(0, weight=1)
        ttk.Entry(filter_frame, textvariable=self.filter_var).grid(row=0, column=0, sticky="ew", padx=5, pady=5)

        # Check/Uncheck buttons
        check_button_frame = ttk.Frame(frame)
        check_button_frame.grid(row=2, column=0, sticky="ew", pady=(0,5))
        check_button_frame.columnconfigure(0, weight=1)
        check_button_frame.columnconfigure(1, weight=1)
        ttk.Button(check_button_frame, text="Check Visible", command=lambda: self.controller.toggle_visible_items(True)).grid(row=0, column=0, sticky="ew", padx=(0, 2))
        ttk.Button(check_button_frame, text="Uncheck Visible", command=lambda: self.controller.toggle_visible_items(False)).grid(row=0, column=1, sticky="ew", padx=(2, 0))

        # Treeview
        self.tree = ttk.Treeview(frame, columns=("state", "tokens"), show="tree headings")
        self.tree.heading("#0", text="File / Folder")
        self.tree.heading("state", text="Select")
        self.tree.heading("tokens", text="Tokens")
        self.tree.column("#0", stretch=tk.YES, minwidth=250)
        self.tree.column("state", width=60, anchor="center", stretch=tk.NO)
        self.tree.column("tokens", width=100, anchor="e", stretch=tk.NO)
        self.tree.grid(row=3, column=0, sticky="nsew")
        self.tree.bind("<Button-1>", self.controller.on_tree_click)
        return frame

    def _create_right_pane(self, parent):
        frame = ttk.Frame(parent)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(3, weight=1)

        # Actions
        actions_frame = ttk.Frame(frame)
        actions_frame.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        actions_frame.columnconfigure(1, weight=1)
        self.total_tokens_label = ttk.Label(actions_frame, text="Estimated Tokens: 0")
        self.total_tokens_label.grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(actions_frame, text="Warn >").grid(row=1, column=0, sticky="w", padx=(0,5))
        token_limit_entry = ttk.Entry(actions_frame, textvariable=self.token_limit, width=8)
        token_limit_entry.grid(row=1, column=1, sticky="w")
        token_limit_entry.bind("<KeyRelease>", lambda e: self.controller.update_total_token_count())

        # History
        history_frame = ttk.LabelFrame(frame, text="History")
        history_frame.grid(row=1, column=0, sticky="ew", pady=(10, 5))
        history_frame.columnconfigure(0, weight=1)
        self.history_combobox = ttk.Combobox(history_frame, state="readonly")
        self.history_combobox.grid(row=0, column=0, sticky="ew", padx=5, pady=5)
        self.history_combobox.bind("<<ComboboxSelected>>", self.controller.on_history_select)
        ttk.Button(history_frame, text="Delete", command=self.controller.delete_history_entry).grid(row=0, column=1, sticky="e", padx=(0, 5), pady=5)

        # Instructions
        ttk.Label(frame, text="LLM Instructions:").grid(row=2, column=0, sticky="w", pady=(5, 5))
        self.instructions_text = scrolledtext.ScrolledText(frame, wrap=tk.WORD, height=10)
        self.instructions_text.grid(row=3, column=0, sticky="nsew", pady=(0, 10))

        # Generation
        generate_frame = ttk.LabelFrame(frame, text="Generate Prompt")
        generate_frame.grid(row=4, column=0, sticky="ew")
        generate_frame.columnconfigure(0, weight=1)
        ttk.Checkbutton(generate_frame, text="Include file tree in prompt", variable=self.include_tree_var).grid(row=0, column=0, sticky="w", padx=5, pady=5)
        ttk.Button(generate_frame, text="Copy File Tree Only", command=self.controller.copy_file_tree).grid(row=1, column=0, sticky="ew", padx=5, pady=(0,5))
        ttk.Button(generate_frame, text="Generate & Copy Full Prompt", command=self.controller.generate_and_copy, style="Accent.TButton").grid(row=2, column=0, sticky="ew", ipady=5, padx=5, pady=(0,5))
        return frame
    
    # --- Public Methods (for Controller) ---
    def set_window_title(self, title: str):
        self.title(title)
        
    def clear_tree(self):
        self.tree.delete(*self.tree.get_children())
        
    def insert_tree_item(self, parent_id, item_id, text, values, open_state):
        return self.tree.insert(parent_id, "end", iid=item_id, text=text, values=values, open=open_state)
    
    def update_tree_item(self, item_id, values):
        if self.tree.exists(item_id):
            self.tree.item(item_id, values=values)
            
    def get_tree_item_values(self, item_id):
        return self.tree.item(item_id, "values")
        
    def get_tree_children(self, item_id):
        return self.tree.get_children(item_id)

    def set_instructions(self, text: str):
        self.instructions_text.delete("1.0", tk.END)
        self.instructions_text.insert(tk.END, text)

    def get_instructions(self) -> str:
        return self.instructions_text.get("1.0", "end-1c")

    def update_token_label(self, total_tokens: int):
        is_over_limit = False
        try:
            limit = self.token_limit.get()
            if total_tokens > limit:
                is_over_limit = True
        except tk.TclError:
            pass # Invalid int in entry, use default style
            
        style = "Warning.TLabel" if is_over_limit else "Success.TLabel"
        self.total_tokens_label.config(text=f"Estimated Tokens: {total_tokens:,}", style=style)

    def update_history_dropdown(self, display_values: list):
        self.history_combobox.set('')
        self.history_combobox['values'] = display_values
        if display_values:
            self.history_combobox.set(display_values[0]) # select most recent
            
    def get_selected_history_display_text(self):
        return self.history_combobox.get()
        
    def show_info(self, title, message):
        messagebox.showinfo(title, message, parent=self)

    def show_warning(self, title, message):
        messagebox.showwarning(title, message, parent=self)
        
    def show_error(self, title, message):
        messagebox.showerror(title, message, parent=self)

    def ask_yes_no(self, title, message):
        return messagebox.askyesno(title, message, parent=self)

    def get_directory_path(self, initial_dir):
        return filedialog.askdirectory(initialdir=initial_dir)

    def run(self):
        self.mainloop()
