"""
Universal Database Migrator GUI
Supports migration between: PostgreSQL, MSSQL, MySQL, MariaDB, SQLite, Oracle*, MongoDB*
* Optional - requires additional libraries

Features:
- Migrate data between any supported database pair
- Create native backup after migration
- Progress logging and error handling
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import threading
import queue
import os
from datetime import datetime

# Import our modules
from db_connectors import get_connector, get_available_databases, ORACLE_AVAILABLE, MONGODB_AVAILABLE
from type_mappings import convert_type
from web_migrator import WebMigrator
from ai_helper import AIHelper


class UniversalMigratorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Universal Database Migrator")
        self.root.geometry("900x800")
        self.root.minsize(800, 700)
        
        # Style
        style = ttk.Style()
        style.theme_use('clam')
        
        # Configure styles
        style.configure('Header.TLabel', font=('Segoe UI', 12, 'bold'))
        style.configure('Success.TLabel', foreground='green')
        style.configure('Error.TLabel', foreground='red')
        
        # Database type options
        self.db_types = ['PostgreSQL', 'MSSQL', 'MySQL', 'MariaDB', 'SQLite']
        if ORACLE_AVAILABLE:
            self.db_types.append('Oracle')
        if MONGODB_AVAILABLE:
            self.db_types.append('MongoDB')
        
        # Variables
        self.source_type_var = tk.StringVar(value='MSSQL')
        self.target_type_var = tk.StringVar(value='PostgreSQL')
        
        # Source connection variables
        self.src_host_var = tk.StringVar(value='localhost')
        self.src_port_var = tk.StringVar(value='1433')
        self.src_db_var = tk.StringVar(value='barabd_db')
        self.src_user_var = tk.StringVar(value='sa')
        self.src_pass_var = tk.StringVar()
        self.src_auth_var = tk.StringVar(value='Windows')
        self.src_file_var = tk.StringVar()  # For SQLite
        
        # Target connection variables
        self.tgt_host_var = tk.StringVar(value='localhost')
        self.tgt_port_var = tk.StringVar(value='5432')
        self.tgt_db_var = tk.StringVar(value='new_database')
        self.tgt_user_var = tk.StringVar(value='postgres')
        self.tgt_pass_var = tk.StringVar(value='0000')
        self.tgt_auth_var = tk.StringVar(value='Windows')  # Windows or SQL Server auth
        self.tgt_file_var = tk.StringVar()  # For SQLite
        
        # Backup options
        self.create_backup_var = tk.BooleanVar(value=False)
        self.backup_path_var = tk.StringVar()
        self.backup_format_var = tk.StringVar(value='Native')
        
        # Advanced migration options
        self.advanced_mode_var = tk.BooleanVar(value=False)
        self.migrate_pk_var = tk.BooleanVar(value=True)
        self.migrate_fk_var = tk.BooleanVar(value=True)
        self.migrate_indexes_var = tk.BooleanVar(value=True)
        self.migrate_views_var = tk.BooleanVar(value=True)
        self.migrate_procs_var = tk.BooleanVar(value=False)  # Off by default
        
        # Migrate to Web options
        self.web_migrate_var = tk.BooleanVar(value=False)
        self.web_zip_path_var = tk.StringVar()
        self.web_output_path_var = tk.StringVar()
        
        # Reliability options
        self.verify_migration_var = tk.BooleanVar(value=True)  # Verify row counts
        self.save_log_var = tk.BooleanVar(value=True)  # Save to log file
        self.fast_mode_var = tk.BooleanVar(value=False)  # Fast migration (parallel + bulk)
        self.log_file_path = None
        self.log_file = None
        
        # AI Assistant options
        self.ai_enabled_var = tk.BooleanVar(value=False)
        self.ai_provider_var = tk.StringVar(value='Gemini')
        self.ai_api_key_var = tk.StringVar()
        self.ai_helper = None
        
        # Setup UI
        self.setup_ui()
        
        # Log queue for thread-safe logging
        self.log_queue = queue.Queue()
        self.root.after(100, self.process_log_queue)
    
    def setup_ui(self):
        # Main container with scrollbar
        main_canvas = tk.Canvas(self.root)
        scrollbar = ttk.Scrollbar(self.root, orient="vertical", command=main_canvas.yview)
        scrollable_frame = ttk.Frame(main_canvas, padding="10")
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: main_canvas.configure(scrollregion=main_canvas.bbox("all"))
        )
        
        main_canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        main_canvas.configure(yscrollcommand=scrollbar.set)
        
        # Pack scrollbar components
        scrollbar.pack(side="right", fill="y")
        main_canvas.pack(side="left", fill="both", expand=True)
        
        # Bind mousewheel
        def _on_mousewheel(event):
            main_canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        main_canvas.bind_all("<MouseWheel>", _on_mousewheel)
        
        # Title
        title_frame = ttk.Frame(scrollable_frame)
        title_frame.pack(fill=tk.X, pady=(0, 10))
        ttk.Label(title_frame, text="🔄 Universal Database Migrator", 
                  style='Header.TLabel', font=('Segoe UI', 16, 'bold')).pack()
        ttk.Label(title_frame, text="Migrate data between different database systems",
                  foreground='gray').pack()
        
        # === SOURCE DATABASE ===
        self.source_frame = ttk.LabelFrame(scrollable_frame, text="📤 Source Database", padding="10")
        self.source_frame.pack(fill=tk.X, pady=5)
        
        # Database type selector
        type_frame = ttk.Frame(self.source_frame)
        type_frame.pack(fill=tk.X, pady=(0, 10))
        ttk.Label(type_frame, text="Database Type:").pack(side=tk.LEFT, padx=(0, 10))
        src_type_combo = ttk.Combobox(type_frame, textvariable=self.source_type_var,
                                       values=self.db_types, state='readonly', width=15)
        src_type_combo.pack(side=tk.LEFT)
        src_type_combo.bind('<<ComboboxSelected>>', lambda e: self.update_source_fields())
        
        # Connection fields container
        self.src_fields_frame = ttk.Frame(self.source_frame)
        self.src_fields_frame.pack(fill=tk.X)
        self.update_source_fields()
        
        # === TARGET DATABASE ===
        self.target_frame = ttk.LabelFrame(scrollable_frame, text="📥 Target Database", padding="10")
        self.target_frame.pack(fill=tk.X, pady=5)
        
        # Database type selector
        type_frame2 = ttk.Frame(self.target_frame)
        type_frame2.pack(fill=tk.X, pady=(0, 10))
        ttk.Label(type_frame2, text="Database Type:").pack(side=tk.LEFT, padx=(0, 10))
        tgt_type_combo = ttk.Combobox(type_frame2, textvariable=self.target_type_var,
                                       values=self.db_types, state='readonly', width=15)
        tgt_type_combo.pack(side=tk.LEFT)
        tgt_type_combo.bind('<<ComboboxSelected>>', lambda e: self.on_target_type_changed())
        
        # Connection fields container
        self.tgt_fields_frame = ttk.Frame(self.target_frame)
        self.tgt_fields_frame.pack(fill=tk.X)
        self.update_target_fields()
        
        # === BACKUP OPTIONS ===
        backup_frame = ttk.LabelFrame(scrollable_frame, text="💾 Backup Options", padding="10")
        backup_frame.pack(fill=tk.X, pady=5)
        
        cb_frame = ttk.Frame(backup_frame)
        cb_frame.pack(fill=tk.X)
        ttk.Checkbutton(cb_frame, text="Create backup after migration",
                        variable=self.create_backup_var,
                        command=self.toggle_backup_path).pack(side=tk.LEFT)
        
        self.backup_path_frame = ttk.Frame(backup_frame)
        self.backup_path_frame.pack(fill=tk.X, pady=(10, 0))
        
        # Backup format selector
        format_frame = ttk.Frame(self.backup_path_frame)
        format_frame.pack(fill=tk.X, pady=(0, 5))
        ttk.Label(format_frame, text="Backup Format:").pack(side=tk.LEFT, padx=(0, 5))
        self.backup_format_combo = ttk.Combobox(format_frame, textvariable=self.backup_format_var,
                                                 state='readonly', width=20)
        self.backup_format_combo.pack(side=tk.LEFT, padx=(0, 10))
        self.backup_format_combo.bind('<<ComboboxSelected>>', lambda e: self.update_backup_extension())
        self.update_backup_formats()  # Populate formats based on target DB
        
        # Backup path
        path_frame = ttk.Frame(self.backup_path_frame)
        path_frame.pack(fill=tk.X)
        ttk.Label(path_frame, text="Backup Path:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Entry(path_frame, textvariable=self.backup_path_var, width=50).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(path_frame, text="Browse...", command=self.browse_backup_path).pack(side=tk.LEFT)
        self.backup_path_frame.pack_forget()  # Hidden by default
        
        # === ADVANCED MIGRATION OPTIONS ===
        adv_frame = ttk.LabelFrame(scrollable_frame, text="⚙️ Advanced Migration", padding="10")
        adv_frame.pack(fill=tk.X, pady=5)
        
        # Enable advanced mode checkbox
        ttk.Checkbutton(adv_frame, text="Enable Advanced Migration (PKs, FKs, Indexes, Views)",
                        variable=self.advanced_mode_var,
                        command=self.toggle_advanced_options).pack(anchor=tk.W)
        
        # Advanced options frame (hidden by default)
        self.adv_options_frame = ttk.Frame(adv_frame)
        self.adv_options_frame.pack(fill=tk.X, pady=(10, 0))
        
        # Row 1: PK and FK
        row1 = ttk.Frame(self.adv_options_frame)
        row1.pack(fill=tk.X)
        ttk.Checkbutton(row1, text="Primary Keys", variable=self.migrate_pk_var).pack(side=tk.LEFT, padx=(0, 20))
        ttk.Checkbutton(row1, text="Foreign Keys", variable=self.migrate_fk_var).pack(side=tk.LEFT, padx=(0, 20))
        ttk.Checkbutton(row1, text="Indexes", variable=self.migrate_indexes_var).pack(side=tk.LEFT)
        
        # Row 2: Views and Procedures
        row2 = ttk.Frame(self.adv_options_frame)
        row2.pack(fill=tk.X, pady=(5, 0))
        ttk.Checkbutton(row2, text="Views", variable=self.migrate_views_var).pack(side=tk.LEFT, padx=(0, 20))
        ttk.Checkbutton(row2, text="Stored Procedures (as comments)", variable=self.migrate_procs_var).pack(side=tk.LEFT)
        
        self.adv_options_frame.pack_forget()  # Hidden by default
        
        # === MIGRATE TO WEB ===
        web_frame = ttk.LabelFrame(scrollable_frame, text="🌐 Migrate to Web", padding="10")
        web_frame.pack(fill=tk.X, pady=5)
        
        # Enable web migration checkbox
        ttk.Checkbutton(web_frame, text="Update website config files to use new database",
                        variable=self.web_migrate_var,
                        command=self.toggle_web_options).pack(anchor=tk.W)
        
        # Web options frame (hidden by default)
        self.web_options_frame = ttk.Frame(web_frame)
        self.web_options_frame.pack(fill=tk.X, pady=(10, 0))
        
        # ZIP file upload
        zip_row = ttk.Frame(self.web_options_frame)
        zip_row.pack(fill=tk.X, pady=(0, 5))
        ttk.Label(zip_row, text="Website ZIP:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Entry(zip_row, textvariable=self.web_zip_path_var, width=45).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(zip_row, text="Browse...", command=self.browse_web_zip).pack(side=tk.LEFT)
        
        # Output path
        out_row = ttk.Frame(self.web_options_frame)
        out_row.pack(fill=tk.X)
        ttk.Label(out_row, text="Output ZIP:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Entry(out_row, textvariable=self.web_output_path_var, width=45).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(out_row, text="Browse...", command=self.browse_web_output).pack(side=tk.LEFT)
        
        self.web_options_frame.pack_forget()  # Hidden by default
        
        # === RELIABILITY OPTIONS ===
        rel_frame = ttk.LabelFrame(scrollable_frame, text="🛡️ Reliability Options", padding="10")
        rel_frame.pack(fill=tk.X, pady=5)
        
        rel_row = ttk.Frame(rel_frame)
        rel_row.pack(fill=tk.X)
        ttk.Checkbutton(rel_row, text="Verify row counts after migration", 
                        variable=self.verify_migration_var).pack(side=tk.LEFT, padx=(0, 20))
        ttk.Checkbutton(rel_row, text="Save log to file", 
                        variable=self.save_log_var).pack(side=tk.LEFT, padx=(0, 20))
        ttk.Checkbutton(rel_row, text="⚡ Fast Migration (parallel + bulk)", 
                        variable=self.fast_mode_var).pack(side=tk.LEFT)
        
        # === AI ASSISTANT ===
        ai_frame = ttk.LabelFrame(scrollable_frame, text="🤖 AI Assistant (Optional)", padding="10")
        ai_frame.pack(fill=tk.X, pady=5)
        
        # Enable checkbox
        ai_row1 = ttk.Frame(ai_frame)
        ai_row1.pack(fill=tk.X)
        ttk.Checkbutton(ai_row1, text="Enable AI error assistance", 
                        variable=self.ai_enabled_var).pack(side=tk.LEFT)
        
        # Provider and API key
        ai_row2 = ttk.Frame(ai_frame)
        ai_row2.pack(fill=tk.X, pady=(5, 0))
        ttk.Label(ai_row2, text="Provider:").pack(side=tk.LEFT, padx=(0, 5))
        ai_provider_combo = ttk.Combobox(ai_row2, textvariable=self.ai_provider_var,
                                         values=['Gemini', 'Claude', 'OpenAI'],
                                         state='readonly', width=10)
        ai_provider_combo.pack(side=tk.LEFT, padx=(0, 15))
        
        ttk.Label(ai_row2, text="API Key:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Entry(ai_row2, textvariable=self.ai_api_key_var, width=35, show="•").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(ai_row2, text="Test", command=self.test_ai_connection).pack(side=tk.LEFT)
        
        # === CONTROLS ===
        ctrl_frame = ttk.Frame(scrollable_frame, padding="10")
        ctrl_frame.pack(fill=tk.X, pady=5)
        
        self.start_btn = ttk.Button(ctrl_frame, text="🚀 START MIGRATION", 
                                     command=self.start_migration)
        self.start_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        
        self.test_btn = ttk.Button(ctrl_frame, text="🔌 Test Connections",
                                    command=self.test_connections)
        self.test_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        ttk.Button(ctrl_frame, text="Close", command=self.root.destroy).pack(side=tk.RIGHT)
        
        # === PROGRESS ===
        progress_frame = ttk.Frame(scrollable_frame)
        progress_frame.pack(fill=tk.X, pady=5)
        self.progress_var = tk.DoubleVar(value=0)
        self.progress_bar = ttk.Progressbar(progress_frame, variable=self.progress_var, 
                                            maximum=100, mode='determinate')
        self.progress_bar.pack(fill=tk.X)
        self.progress_label = ttk.Label(progress_frame, text="Ready")
        self.progress_label.pack()
        
        # === LOGS ===
        log_frame = ttk.LabelFrame(scrollable_frame, text="📋 Migration Logs", padding="5")
        log_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        self.log_area = scrolledtext.ScrolledText(log_frame, state='disabled', 
                                                   height=12, font=('Consolas', 9))
        self.log_area.pack(fill=tk.BOTH, expand=True)
        
        # Configure log colors
        self.log_area.tag_config('error', foreground='red')
        self.log_area.tag_config('success', foreground='green')
        self.log_area.tag_config('info', foreground='blue')
    
    def create_connection_fields(self, parent, prefix, host_var, port_var, db_var, 
                                  user_var, pass_var, auth_var, file_var, db_type):
        """Create connection fields based on database type"""
        # Clear existing widgets
        for widget in parent.winfo_children():
            widget.destroy()
        
        grid_opts = {'padx': 5, 'pady': 3, 'sticky': tk.W}
        
        if db_type == 'SQLite':
            # SQLite only needs file path
            ttk.Label(parent, text="Database File:").grid(row=0, column=0, **grid_opts)
            ttk.Entry(parent, textvariable=file_var, width=40).grid(row=0, column=1, columnspan=2, **grid_opts)
            ttk.Button(parent, text="Browse...", 
                      command=lambda: self.browse_sqlite_file(file_var, prefix == 'src')).grid(row=0, column=3, **grid_opts)
        else:
            # Standard connection fields
            row = 0
            
            # Host and Port
            ttk.Label(parent, text="Host:").grid(row=row, column=0, **grid_opts)
            ttk.Entry(parent, textvariable=host_var, width=20).grid(row=row, column=1, **grid_opts)
            ttk.Label(parent, text="Port:").grid(row=row, column=2, **grid_opts)
            port_entry = ttk.Entry(parent, textvariable=port_var, width=8)
            port_entry.grid(row=row, column=3, **grid_opts)
            
            row += 1
            
            # Database name
            ttk.Label(parent, text="Database:").grid(row=row, column=0, **grid_opts)
            ttk.Entry(parent, textvariable=db_var, width=20).grid(row=row, column=1, **grid_opts)
            
            # For MSSQL, add auth type selector
            if db_type == 'MSSQL':
                ttk.Label(parent, text="Auth:").grid(row=row, column=2, **grid_opts)
                auth_combo = ttk.Combobox(parent, textvariable=auth_var, 
                                          values=['Windows', 'SQL Server'], state='readonly', width=12)
                auth_combo.grid(row=row, column=3, **grid_opts)
                auth_combo.bind('<<ComboboxSelected>>', 
                               lambda e, p=prefix: self.toggle_auth_fields(p))
            
            row += 1
            
            # User and Password (not shown for Windows auth)
            if db_type != 'MSSQL' or auth_var.get() != 'Windows':
                ttk.Label(parent, text="User:").grid(row=row, column=0, **grid_opts)
                ttk.Entry(parent, textvariable=user_var, width=20).grid(row=row, column=1, **grid_opts)
                ttk.Label(parent, text="Password:").grid(row=row, column=2, **grid_opts)
                ttk.Entry(parent, textvariable=pass_var, width=15, show="*").grid(row=row, column=3, **grid_opts)
        
        # Set default port based on database type
        default_ports = {
            'PostgreSQL': '5432',
            'MSSQL': '1433',
            'MySQL': '3306',
            'MariaDB': '3306',
            'Oracle': '1521',
            'MongoDB': '27017'
        }
        if db_type in default_ports:
            port_var.set(default_ports[db_type])
    
    def update_source_fields(self):
        self.create_connection_fields(
            self.src_fields_frame, 'src',
            self.src_host_var, self.src_port_var, self.src_db_var,
            self.src_user_var, self.src_pass_var, self.src_auth_var,
            self.src_file_var, self.source_type_var.get()
        )
    
    def update_target_fields(self):
        self.create_connection_fields(
            self.tgt_fields_frame, 'tgt',
            self.tgt_host_var, self.tgt_port_var, self.tgt_db_var,
            self.tgt_user_var, self.tgt_pass_var, self.tgt_auth_var,
            self.tgt_file_var, self.target_type_var.get()
        )
    
    def toggle_auth_fields(self, prefix):
        if prefix == 'src':
            self.update_source_fields()
        else:
            self.update_target_fields()
    
    def on_target_type_changed(self):
        """Called when target database type is changed"""
        self.update_target_fields()
        # Update backup formats if backup is enabled
        if self.create_backup_var.get():
            self.update_backup_formats()
    
    def update_backup_formats(self):
        """Update backup format dropdown based on target database type"""
        db_type = self.target_type_var.get()
        
        # Define available backup formats for each database type
        formats = {
            'PostgreSQL': ['Native (.backup)', 'SQL Script (.sql)', 'Plain Text (.sql)', 'Directory', 'Tar (.tar)'],
            'MSSQL': ['Native BAK (.bak)', 'BACPAC (.bacpac)', 'SQL Script (.sql)'],
            'MySQL': ['SQL Script (.sql)', 'Compressed (.sql.gz)'],
            'MariaDB': ['SQL Script (.sql)', 'Compressed (.sql.gz)'],
            'SQLite': ['Database Copy (.db)', 'Database Copy (.sqlite)', 'SQL Script (.sql)'],
            'Oracle': ['Data Pump (.dmp)', 'SQL Script (.sql)'],
            'MongoDB': ['BSON Dump (folder)', 'JSON Export (folder)']
        }
        
        available = formats.get(db_type, ['Native'])
        self.backup_format_combo['values'] = available
        self.backup_format_var.set(available[0])
        self.update_backup_extension()
    
    def update_backup_extension(self):
        """Update the backup path extension based on selected format"""
        format_val = self.backup_format_var.get()
        current_path = self.backup_path_var.get()
        
        # Extract extension from format string
        ext_map = {
            'Native (.backup)': '.backup',
            'SQL Script (.sql)': '.sql',
            'Plain Text (.sql)': '.sql',
            'Directory': '',
            'Tar (.tar)': '.tar',
            'Native BAK (.bak)': '.bak',
            'BACPAC (.bacpac)': '.bacpac',
            'Compressed (.sql.gz)': '.sql.gz',
            'Database Copy (.db)': '.db',
            'Database Copy (.sqlite)': '.sqlite',
            'Data Pump (.dmp)': '.dmp',
            'BSON Dump (folder)': '',
            'JSON Export (folder)': ''
        }
        
        new_ext = ext_map.get(format_val, '.backup')
        
        # Update path if it exists
        if current_path:
            base = os.path.splitext(current_path)[0]
            # Handle .sql.gz special case
            if current_path.endswith('.sql.gz'):
                base = current_path[:-7]
            self.backup_path_var.set(base + new_ext)
    
    def toggle_backup_path(self):
        if self.create_backup_var.get():
            self.backup_path_frame.pack(fill=tk.X, pady=(10, 0))
            self.update_backup_formats()
            # Set default backup path
            if not self.backup_path_var.get():
                db_name = self.tgt_db_var.get() or 'backup'
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                ext = self.get_backup_extension(self.target_type_var.get())
                self.backup_path_var.set(f"C:/Users/Dlwlrma/Desktop/DB/{db_name}_{timestamp}{ext}")
        else:
            self.backup_path_frame.pack_forget()
    
    def toggle_advanced_options(self):
        """Show/hide advanced migration options"""
        if self.advanced_mode_var.get():
            self.adv_options_frame.pack(fill=tk.X, pady=(10, 0))
        else:
            self.adv_options_frame.pack_forget()
    
    def toggle_web_options(self):
        """Show/hide web migration options"""
        if self.web_migrate_var.get():
            self.web_options_frame.pack(fill=tk.X, pady=(10, 0))
            # Set default output path based on input
            if self.web_zip_path_var.get() and not self.web_output_path_var.get():
                base = os.path.splitext(self.web_zip_path_var.get())[0]
                self.web_output_path_var.set(f"{base}_migrated.zip")
        else:
            self.web_options_frame.pack_forget()
    
    def browse_web_zip(self):
        """Browse for website ZIP file"""
        path = filedialog.askopenfilename(
            filetypes=[('ZIP files', '*.zip'), ('All files', '*.*')],
            title="Select Website ZIP"
        )
        if path:
            self.web_zip_path_var.set(path)
            # Auto-set output path
            base = os.path.splitext(path)[0]
            self.web_output_path_var.set(f"{base}_migrated.zip")
    
    def browse_web_output(self):
        """Browse for output ZIP location"""
        path = filedialog.asksaveasfilename(
            defaultextension='.zip',
            filetypes=[('ZIP files', '*.zip')],
            title="Save Migrated Website As"
        )
        if path:
            self.web_output_path_var.set(path)
    
    def test_ai_connection(self):
        """Test AI API connection"""
        provider = self.ai_provider_var.get()
        api_key = self.ai_api_key_var.get()
        
        if not api_key:
            messagebox.showwarning("Missing Key", "Please enter an API key first")
            return
        
        self.log(f"[AI] Testing {provider} connection...")
        
        helper = AIHelper(provider=provider, api_key=api_key, log_callback=self.log)
        success, message = helper.test_connection()
        
        if success:
            messagebox.showinfo("Success", f"✅ {message}")
            self.log(f"[AI] {message}", 'success')
        else:
            messagebox.showerror("Failed", f"❌ {message}")
            self.log(f"[AI] {message}", 'error')
    
    def get_backup_extension(self, db_type):
        extensions = {
            'PostgreSQL': '.backup',
            'MSSQL': '.bak',
            'MySQL': '.sql',
            'MariaDB': '.sql',
            'SQLite': '.db',
            'Oracle': '.dmp',
            'MongoDB': ''  # Directory
        }
        return extensions.get(db_type, '.backup')
    
    def browse_backup_path(self):
        format_val = self.backup_format_var.get()
        
        # Get extension based on selected format
        ext_map = {
            'Native (.backup)': '.backup',
            'SQL Script (.sql)': '.sql',
            'Plain Text (.sql)': '.sql',
            'Native BAK (.bak)': '.bak',
            'BACPAC (.bacpac)': '.bacpac',
            'Compressed (.sql.gz)': '.sql.gz',
            'Database Copy (.db)': '.db',
            'Database Copy (.sqlite)': '.sqlite',
            'Data Pump (.dmp)': '.dmp',
            'Tar (.tar)': '.tar'
        }
        
        ext = ext_map.get(format_val, '.backup')
        
        # For directory formats, use directory picker
        if format_val in ['Directory', 'BSON Dump (folder)', 'JSON Export (folder)']:
            path = filedialog.askdirectory(title="Select Backup Directory")
        else:
            filetypes = [
                ('Backup files', f'*{ext}'),
                ('All files', '*.*')
            ]
            path = filedialog.asksaveasfilename(
                defaultextension=ext,
                filetypes=filetypes,
                title="Select Backup Location"
            )
        
        if path:
            self.backup_path_var.set(path)
    
    def browse_sqlite_file(self, var, is_source):
        if is_source:
            path = filedialog.askopenfilename(
                filetypes=[('SQLite Database', '*.db *.sqlite *.sqlite3'), ('All files', '*.*')],
                title="Select SQLite Database"
            )
        else:
            path = filedialog.asksaveasfilename(
                defaultextension='.db',
                filetypes=[('SQLite Database', '*.db *.sqlite *.sqlite3'), ('All files', '*.*')],
                title="Save SQLite Database As"
            )
        if path:
            var.set(path)
    
    def get_config(self, prefix):
        """Build config dict from UI variables"""
        if prefix == 'src':
            db_type = self.source_type_var.get()
            if db_type == 'SQLite':
                return {'database': self.src_file_var.get()}
            
            config = {
                'host': self.src_host_var.get(),
                'port': int(self.src_port_var.get() or 0),
                'database': self.src_db_var.get(),
                'user': self.src_user_var.get(),
                'password': self.src_pass_var.get(),
            }
            if db_type == 'MSSQL':
                config['trusted_connection'] = self.src_auth_var.get() == 'Windows'
            return config
        else:
            db_type = self.target_type_var.get()
            if db_type == 'SQLite':
                return {'database': self.tgt_file_var.get()}
            
            config = {
                'host': self.tgt_host_var.get(),
                'port': int(self.tgt_port_var.get() or 0),
                'database': self.tgt_db_var.get(),
                'user': self.tgt_user_var.get(),
                'password': self.tgt_pass_var.get(),
            }
            if db_type == 'MSSQL':
                config['trusted_connection'] = self.tgt_auth_var.get() == 'Windows'
            return config
    
    def log(self, message, tag=None):
        self.log_queue.put((message, tag))
    
    def process_log_queue(self):
        while not self.log_queue.empty():
            msg, tag = self.log_queue.get()
            self.log_area.config(state='normal')
            if tag:
                self.log_area.insert(tk.END, msg + "\n", tag)
            else:
                self.log_area.insert(tk.END, msg + "\n")
            self.log_area.see(tk.END)
            self.log_area.config(state='disabled')
            
            # Also write to log file if enabled
            if self.log_file:
                try:
                    timestamp = datetime.now().strftime('%H:%M:%S')
                    self.log_file.write(f"[{timestamp}] {msg}\n")
                    self.log_file.flush()
                except:
                    pass
        self.root.after(100, self.process_log_queue)
    
    def open_log_file(self):
        """Open log file for writing"""
        if self.save_log_var.get():
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            self.log_file_path = f"C:/Users/Dlwlrma/Desktop/DB/migration_{timestamp}.log"
            try:
                self.log_file = open(self.log_file_path, 'w', encoding='utf-8')
                self.log(f"[LOG] Saving to: {self.log_file_path}")
            except Exception as e:
                self.log(f"[WARN] Could not create log file: {e}")
    
    def close_log_file(self):
        """Close log file"""
        if self.log_file:
            try:
                self.log_file.close()
                self.log(f"[LOG] Log saved: {self.log_file_path}", 'success')
            except:
                pass
            self.log_file = None
    
    def update_progress(self, value, text):
        self.progress_var.set(value)
        
        # Calculate time remaining
        time_info = ""
        if hasattr(self, 'migration_start_time') and self.migration_start_time and value > 0 and value < 100:
            import time
            elapsed = time.time() - self.migration_start_time
            if elapsed > 2:  # Only show after 2 seconds
                estimated_total = elapsed / (value / 100)
                remaining = estimated_total - elapsed
                if remaining > 60:
                    time_info = f" (~{int(remaining/60)}m {int(remaining%60)}s remaining)"
                elif remaining > 0:
                    time_info = f" (~{int(remaining)}s remaining)"
        
        # Show percentage and time
        if value > 0 and value < 100:
            self.progress_label.config(text=f"{int(value)}% - {text}{time_info}")
        else:
            self.progress_label.config(text=text)
    
    def test_connections(self):
        """Test both source and target connections"""
        self.log("=" * 50)
        self.log("Testing connections...", 'info')
        
        # Test source
        try:
            src_type = self.source_type_var.get().lower()
            if src_type == 'mariadb':
                src_type = 'mysql'  # MariaDB uses MySQL connector
            src_config = self.get_config('src')
            src_conn = get_connector(src_type, src_config)
            src_conn.connect()
            tables = src_conn.get_tables()
            self.log(f"[OK] Source ({self.source_type_var.get()}): Connected, {len(tables)} tables found", 'success')
            src_conn.close()
        except Exception as e:
            self.log(f"[FAIL] Source: {e}", 'error')
        
        # Test target
        try:
            tgt_type = self.target_type_var.get().lower()
            if tgt_type == 'mariadb':
                tgt_type = 'mysql'
            tgt_config = self.get_config('tgt')
            tgt_conn = get_connector(tgt_type, tgt_config)
            tgt_conn.connect()
            self.log(f"[OK] Target ({self.target_type_var.get()}): Connected", 'success')
            tgt_conn.close()
        except Exception as e:
            self.log(f"[FAIL] Target: {e}", 'error')
        
        self.log("=" * 50)
    
    def start_migration(self):
        """Start migration in background thread"""
        self.start_btn.config(state='disabled')
        self.test_btn.config(state='disabled')
        self.log_area.config(state='normal')
        self.log_area.delete(1.0, tk.END)
        self.log_area.config(state='disabled')
        self.update_progress(0, "Starting...")
        
        threading.Thread(target=self.run_migration, daemon=True).start()
    
    def run_migration(self):
        """Main migration logic"""
        source_conn = None
        target_conn = None
        
        # Start timing for ETA calculation
        import time
        self.migration_start_time = time.time()
        
        # Open log file if enabled
        self.open_log_file()
        
        try:
            src_type = self.source_type_var.get()
            tgt_type = self.target_type_var.get()
            src_type_lower = src_type.lower()
            tgt_type_lower = tgt_type.lower()
            if src_type_lower == 'mariadb':
                src_type_lower = 'mysql'
            if tgt_type_lower == 'mariadb':
                tgt_type_lower = 'mysql'
            
            self.log("=" * 50)
            self.log(f"MIGRATION: {src_type} → {tgt_type}")
            self.log("=" * 50)
            
            # Initialize AI helper if enabled
            if self.ai_enabled_var.get() and self.ai_api_key_var.get():
                self.ai_helper = AIHelper(
                    provider=self.ai_provider_var.get(),
                    api_key=self.ai_api_key_var.get(),
                    log_callback=self.log
                )
                self.log(f"[AI] {self.ai_provider_var.get()} assistant enabled")
            else:
                self.ai_helper = None
            
            # Connect to source
            self.log("\n[1/4] Connecting to source database...")
            self.update_progress(5, "Connecting to source...")
            src_config = self.get_config('src')
            source_conn = get_connector(src_type_lower, src_config)
            source_conn.connect()
            self.log(f"[OK] Connected to {src_type}", 'success')
            
            # Connect to target
            self.log("\n[2/4] Connecting to target database...")
            self.update_progress(10, "Connecting to target...")
            tgt_config = self.get_config('tgt')
            target_conn = get_connector(tgt_type_lower, tgt_config)
            target_conn.connect()
            self.log(f"[OK] Connected to {tgt_type}", 'success')
            
            # Get tables
            self.log("\n[3/4] Migrating tables...")
            tables = source_conn.get_tables()
            self.log(f"Found {len(tables)} tables to migrate")
            
            success_count = 0
            fail_count = 0
            total_rows = 0
            source_row_counts = {}  # Track source counts for verification
            results_lock = threading.Lock()  # Thread safety for counters
            
            def migrate_single_table(args):
                """Migrate a single table (used by both modes)"""
                idx, schema, table = args
                nonlocal success_count, fail_count, total_rows
                
                try:
                    # Get columns from source
                    src_columns = source_conn.get_columns(table, schema)
                    
                    # Convert column types
                    tgt_columns = []
                    for col in src_columns:
                        col_name = col[0]
                        col_type = col[1]
                        char_len = col[2] if len(col) > 2 else None
                        precision = col[3] if len(col) > 3 else None
                        scale = col[4] if len(col) > 4 else None
                        
                        new_type = convert_type(col_type, src_type_lower, tgt_type_lower,
                                               char_len, precision, scale)
                        tgt_columns.append({'name': col_name, 'type': new_type})
                    
                    # Create table in target
                    target_schema = 'public' if tgt_type == 'PostgreSQL' else schema
                    target_conn.create_table(table, tgt_columns, target_schema)
                    
                    # Get and insert data
                    rows = source_conn.get_data(table, schema)
                    if rows:
                        target_conn.insert_data(table, tgt_columns, rows, target_schema)
                    
                    row_count = len(rows) if rows else 0
                    
                    with results_lock:
                        source_row_counts[(schema, table)] = row_count
                        nonlocal total_rows, success_count
                        total_rows += row_count
                        success_count += 1
                    
                    return (True, table, row_count, None)
                    
                except Exception as e:
                    with results_lock:
                        nonlocal fail_count
                        fail_count += 1
                    error_msg = str(e)
                    if len(error_msg) > 200:
                        error_msg = error_msg[:200] + "..."
                    return (False, table, 0, error_msg)
            
            # Prepare table list with indices
            table_args = [(idx, schema, table) for idx, (schema, table) in enumerate(tables)]
            
            # Check if fast mode is safe (SQLite is not thread-safe)
            use_fast_mode = self.fast_mode_var.get()
            if use_fast_mode and (src_type_lower == 'sqlite' or tgt_type_lower == 'sqlite'):
                self.log("⚠️ SQLite detected - using sequential mode (SQLite is not thread-safe)")
                use_fast_mode = False
            
            if use_fast_mode:
                # FAST MODE: Parallel migration with ThreadPoolExecutor
                from concurrent.futures import ThreadPoolExecutor, as_completed
                
                self.log("⚡ Fast Mode: Using parallel migration (4 threads)")
                
                with ThreadPoolExecutor(max_workers=4) as executor:
                    futures = {executor.submit(migrate_single_table, args): args for args in table_args}
                    completed = 0
                    
                    for future in as_completed(futures):
                        completed += 1
                        progress = 10 + (completed / len(tables)) * 60
                        
                        success, table, row_count, error = future.result()
                        
                        if success:
                            self.log(f"  [OK] {table}: {row_count:,} rows", 'success')
                        else:
                            self.log(f"  [FAIL] {table}: {error}", 'error')
                            # AI diagnosis
                            if self.ai_helper:
                                self.log(f"  [AI] Analyzing error...")
                                diagnosis = self.ai_helper.diagnose_error({
                                    'source_db': src_type,
                                    'target_db': tgt_type,
                                    'table': table,
                                    'error': error
                                })
                                if diagnosis:
                                    for line in diagnosis.strip().split('\n')[:5]:
                                        self.log(f"  [AI] {line}")
                        
                        self.update_progress(progress, f"Migrating ({completed}/{len(tables)})...")
            else:
                # NORMAL MODE: Sequential migration
                for args in table_args:
                    idx, schema, table = args
                    progress = 10 + (idx / len(tables)) * 60
                    self.update_progress(progress, f"Migrating {table}...")
                    
                    success, table, row_count, error = migrate_single_table(args)
                    
                    if success:
                        self.log(f"  [OK] {table}: {row_count:,} rows", 'success')
                    else:
                        self.log(f"  [FAIL] {table}: {error}", 'error')
                        # AI diagnosis
                        if self.ai_helper:
                            self.log(f"  [AI] Analyzing error...")
                            diagnosis = self.ai_helper.diagnose_error({
                                'source_db': src_type,
                                'target_db': tgt_type,
                                'table': table,
                                'error': error
                            })
                            if diagnosis:
                                for line in diagnosis.strip().split('\n')[:5]:
                                    self.log(f"  [AI] {line}")
            
            self.log(f"\nMigration complete: {success_count} tables, {total_rows:,} rows")
            
            # Verification step
            if self.verify_migration_var.get() and success_count > 0:
                self.log("\n[Verification]")
                self.update_progress(65, "Verifying row counts...")
                verify_pass = 0
                verify_fail = 0
                
                for (schema, table), src_count in source_row_counts.items():
                    try:
                        target_schema = 'public' if tgt_type == 'PostgreSQL' else schema
                        tgt_rows = target_conn.get_data(table, target_schema)
                        tgt_count = len(tgt_rows) if tgt_rows else 0
                        
                        if src_count == tgt_count:
                            verify_pass += 1
                        else:
                            verify_fail += 1
                            self.log(f"  [MISMATCH] {table}: source={src_count}, target={tgt_count}", 'error')
                    except Exception as e:
                        verify_fail += 1
                        self.log(f"  [WARN] Could not verify {table}: {e}")
                
                if verify_fail == 0:
                    self.log(f"  [OK] All {verify_pass} tables verified successfully", 'success')
                else:
                    self.log(f"  Verification: {verify_pass} passed, {verify_fail} mismatched")
            
            # Advanced migration if enabled
            if self.advanced_mode_var.get():
                self.log("\n[Advanced Migration]")
                self.update_progress(70, "Migrating constraints...")
                
                # Collect all constraint information first
                pk_info = []
                fk_info = []
                idx_info = []
                
                for schema, table in tables:
                    try:
                        if self.migrate_pk_var.get():
                            pks = source_conn.get_primary_keys(table, schema)
                            if pks:
                                pk_info.append((schema, table, pks))
                        
                        if self.migrate_fk_var.get():
                            fks = source_conn.get_foreign_keys(table, schema)
                            for fk in fks:
                                fk_info.append((schema, table, fk))
                        
                        if self.migrate_indexes_var.get():
                            idxs = source_conn.get_indexes(table, schema)
                            for idx in idxs:
                                idx_info.append((schema, table, idx))
                    except Exception as e:
                        self.log(f"  [WARN] Could not get constraints for {table}: {e}")
                
                # Apply PKs first
                if self.migrate_pk_var.get() and pk_info:
                    self.log(f"  Creating {len(pk_info)} primary keys...")
                    for schema, table, columns in pk_info:
                        try:
                            target_conn.create_primary_key(table, columns, schema)
                        except Exception as e:
                            self.log(f"  [WARN] PK on {table}: {e}")
                
                # Apply indexes
                if self.migrate_indexes_var.get() and idx_info:
                    self.log(f"  Creating {len(idx_info)} indexes...")
                    for schema, table, idx in idx_info:
                        try:
                            target_conn.create_index(table, idx['columns'], idx['name'], idx['unique'], schema)
                        except Exception as e:
                            self.log(f"  [WARN] Index {idx['name']}: {e}")
                
                # Apply FKs last (references must exist)
                if self.migrate_fk_var.get() and fk_info:
                    self.log(f"  Creating {len(fk_info)} foreign keys...")
                    for schema, table, fk in fk_info:
                        try:
                            target_conn.create_foreign_key(
                                table, fk['column'], fk['ref_table'], 
                                fk['ref_column'], fk['constraint_name'], schema
                            )
                        except Exception as e:
                            self.log(f"  [WARN] FK {fk.get('constraint_name', 'unknown')}: {e}")
                
                # Migrate views
                if self.migrate_views_var.get():
                    self.update_progress(80, "Migrating views...")
                    try:
                        views = source_conn.get_views()
                        if views:
                            self.log(f"  Migrating {len(views)} views...")
                            for view in views:
                                try:
                                    target_conn.create_view(view['name'], view['definition'])
                                except Exception as e:
                                    self.log(f"  [WARN] View {view['name']}: {e}")
                    except:
                        pass
                
                # Export stored procedures as comments
                if self.migrate_procs_var.get():
                    try:
                        procs = source_conn.get_stored_procedures()
                        if procs:
                            self.log(f"  Found {len(procs)} stored procedures (exported as reference)")
                            procs_path = self.backup_path_var.get().rsplit('.', 1)[0] + '_procedures.sql'
                            with open(procs_path, 'w', encoding='utf-8') as f:
                                f.write("-- Stored Procedures from source database\n")
                                f.write("-- These need to be adapted to target database syntax\n\n")
                                for proc in procs:
                                    f.write(f"-- Procedure: {proc['name']}\n")
                                    f.write(f"/*\n{proc['definition']}\n*/\n\n")
                            self.log(f"  [OK] Procedures saved to: {procs_path}", 'success')
                    except Exception as e:
                        self.log(f"  [WARN] Could not export procedures: {e}")
                
                self.log("  [OK] Advanced migration complete", 'success')
            
            # Create backup if requested
            if self.create_backup_var.get():
                self.log("\n[4/4] Creating backup...")
                self.update_progress(85, "Creating backup...")
                backup_path = self.backup_path_var.get()
                
                if target_conn.create_backup(backup_path):
                    self.log(f"[OK] Backup created: {backup_path}", 'success')
                else:
                    self.log(f"[WARN] Backup failed or not supported", 'error')
            
            # Migrate to Web if enabled
            if self.web_migrate_var.get():
                self.log("\n[Web Migration]")
                self.update_progress(95, "Updating website config...")
                
                zip_path = self.web_zip_path_var.get()
                output_path = self.web_output_path_var.get()
                
                if zip_path and os.path.exists(zip_path):
                    # Prepare new DB config
                    new_db_config = {
                        'type': tgt_type_lower,
                        'host': self.tgt_host_var.get(),
                        'port': self.tgt_port_var.get(),
                        'database': self.tgt_db_var.get(),
                        'user': self.tgt_user_var.get(),
                        'password': self.tgt_pass_var.get()
                    }
                    
                    # Run web migration
                    web_migrator = WebMigrator(log_callback=self.log)
                    result = web_migrator.migrate(zip_path, new_db_config, output_path)
                    
                    if result['success']:
                        self.log(f"[OK] Website migrated: {result['output_path']}", 'success')
                        self.log(f"  Framework: {result['framework']}")
                        self.log(f"  Config files updated: {result['configs_updated']}")
                    else:
                        self.log(f"[WARN] Web migration failed: {result.get('error', 'Unknown error')}", 'error')
                else:
                    self.log("[WARN] No ZIP file specified for web migration", 'error')
            
            self.update_progress(100, "Complete!")
            
            # Calculate total time
            import time
            total_time = time.time() - self.migration_start_time
            if total_time > 60:
                time_str = f"{int(total_time/60)}m {int(total_time%60)}s"
            else:
                time_str = f"{total_time:.1f}s"
            
            self.log("\n" + "=" * 50)
            self.log(f"MIGRATION COMPLETE! (Total time: {time_str})", 'success')
            self.log("=" * 50)
            
            if fail_count == 0:
                messagebox.showinfo("Success", f"Migration completed successfully!\n\n"
                                   f"Tables: {success_count}\n"
                                   f"Rows: {total_rows:,}")
            else:
                messagebox.showwarning("Partial Success", 
                                       f"Migration completed with errors.\n\n"
                                       f"Success: {success_count}\n"
                                       f"Failed: {fail_count}")
        
        except Exception as e:
            self.log(f"\nCRITICAL ERROR: {e}", 'error')
            self.update_progress(0, "Failed")
            messagebox.showerror("Error", str(e))
        
        finally:
            self.start_btn.config(state='normal')
            self.test_btn.config(state='normal')
            if source_conn:
                try:
                    source_conn.close()
                except:
                    pass
            if target_conn:
                try:
                    target_conn.close()
                except:
                    pass
            # Close log file
            self.close_log_file()


if __name__ == "__main__":
    root = tk.Tk()
    app = UniversalMigratorApp(root)
    root.mainloop()
