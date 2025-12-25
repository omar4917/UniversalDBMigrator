"""
Database Editor Module for UniversalDBMigrator v14
Interactive database explorer and editor with schema/table/column management.
"""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from datetime import datetime


class DatabaseEditor:
    """
    Interactive database editor with treeview explorer.
    Allows creating, renaming, and deleting schemas, tables, and columns.
    """
    
    def __init__(self, parent, db_connector=None, log_callback=None):
        """
        Initialize the database editor.
        
        Args:
            parent: Parent tkinter widget
            db_connector: Database connector instance
            log_callback: Function to log messages
        """
        self.parent = parent
        self.db_connector = db_connector
        self.log = log_callback or print
        
        # Data storage
        self.schemas = {}  # {schema_name: {table_name: [columns]}}
        self.selected_item = None
        
        # Create UI
        self.setup_ui()
    
    def setup_ui(self):
        """Create the editor UI."""
        # Main container
        self.frame = ttk.Frame(self.parent)
        self.frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Toolbar
        toolbar = ttk.Frame(self.frame)
        toolbar.pack(fill=tk.X, pady=(0, 5))
        
        ttk.Button(toolbar, text="🔄 Refresh", command=self.refresh_tree).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="➕ New Schema", command=self.create_schema).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="📋 New Table", command=self.create_table).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="📝 New Column", command=self.create_column).pack(side=tk.LEFT, padx=2)
        
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=5)
        
        ttk.Button(toolbar, text="✏️ Rename", command=self.rename_item).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="🗑️ Delete", command=self.delete_item).pack(side=tk.LEFT, padx=2)
        
        # Create paned window for tree and details
        paned = ttk.PanedWindow(self.frame, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True)
        
        # Left panel: Tree
        tree_frame = ttk.LabelFrame(paned, text="📂 Database Structure", padding=5)
        paned.add(tree_frame, weight=1)
        
        # Treeview with scrollbar
        tree_scroll = ttk.Scrollbar(tree_frame)
        tree_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.tree = ttk.Treeview(tree_frame, yscrollcommand=tree_scroll.set, selectmode='browse')
        self.tree.pack(fill=tk.BOTH, expand=True)
        tree_scroll.config(command=self.tree.yview)
        
        # Configure tree columns
        self.tree['columns'] = ('type', 'info')
        self.tree.column('#0', width=200, minwidth=150)
        self.tree.column('type', width=80, minwidth=60)
        self.tree.column('info', width=150, minwidth=100)
        
        self.tree.heading('#0', text='Name')
        self.tree.heading('type', text='Type')
        self.tree.heading('info', text='Info')
        
        # Bind events
        self.tree.bind('<<TreeviewSelect>>', self.on_tree_select)
        self.tree.bind('<Double-1>', self.on_double_click)
        self.tree.bind('<Button-3>', self.show_context_menu)  # Right-click
        
        # Right panel: Details/Editor
        details_frame = ttk.LabelFrame(paned, text="📝 Properties", padding=5)
        paned.add(details_frame, weight=1)
        
        # Details content
        self.details_frame = ttk.Frame(details_frame)
        self.details_frame.pack(fill=tk.BOTH, expand=True)
        
        # Create context menu
        self.create_context_menu()
        
        # Status bar
        self.status_var = tk.StringVar(value="Ready. Connect to a database to explore.")
        ttk.Label(self.frame, textvariable=self.status_var, foreground='gray').pack(fill=tk.X, pady=(5, 0))
    
    def create_context_menu(self):
        """Create right-click context menu."""
        self.context_menu = tk.Menu(self.parent, tearoff=0)
        self.context_menu.add_command(label="➕ Create Child...", command=self.create_child)
        self.context_menu.add_command(label="✏️ Rename...", command=self.rename_item)
        self.context_menu.add_command(label="🔀 Move to Schema...", command=self.move_to_schema)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="🗑️ Delete", command=self.delete_item)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="📋 Copy Name", command=self.copy_name)
        self.context_menu.add_command(label="📋 Copy SQL", command=self.copy_sql)
    
    def show_context_menu(self, event):
        """Show context menu on right-click."""
        # Select the item under cursor
        item = self.tree.identify_row(event.y)
        if item:
            self.tree.selection_set(item)
            self.context_menu.post(event.x_root, event.y_root)
    
    def set_connector(self, connector):
        """Set the database connector and refresh the tree."""
        self.db_connector = connector
        self.refresh_tree()
    
    def refresh_tree(self):
        """Refresh the tree from database."""
        # Clear existing items
        for item in self.tree.get_children():
            self.tree.delete(item)
        
        if not self.db_connector:
            self.status_var.set("No database connection")
            return
        
        try:
            # Get tables grouped by schema
            tables = self.db_connector.get_tables()
            self.schemas = {}
            
            for schema, table in tables:
                if schema not in self.schemas:
                    self.schemas[schema] = {}
                self.schemas[schema][table] = []
            
            # Build tree
            for schema_name in sorted(self.schemas.keys()):
                schema_id = self.tree.insert('', 'end', text=f"📁 {schema_name}",
                                             values=('Schema', f"{len(self.schemas[schema_name])} tables"),
                                             tags=('schema',))
                
                for table_name in sorted(self.schemas[schema_name].keys()):
                    # Get columns
                    try:
                        columns = self.db_connector.get_columns(table_name, schema_name)
                        self.schemas[schema_name][table_name] = columns
                        col_count = len(columns)
                    except:
                        columns = []
                        col_count = '?'
                    
                    table_id = self.tree.insert(schema_id, 'end', text=f"📋 {table_name}",
                                                values=('Table', f"{col_count} columns"),
                                                tags=('table',))
                    
                    # Add columns
                    for col in columns:
                        col_name = col[0]
                        col_type = col[1]
                        self.tree.insert(table_id, 'end', text=f"  📝 {col_name}",
                                        values=('Column', col_type),
                                        tags=('column',))
            
            total_tables = sum(len(t) for t in self.schemas.values())
            self.status_var.set(f"Loaded {len(self.schemas)} schemas, {total_tables} tables")
            self.log(f"[Editor] Loaded {len(self.schemas)} schemas, {total_tables} tables")
            
        except Exception as e:
            self.status_var.set(f"Error: {e}")
            self.log(f"[Editor] Error loading database: {e}")
    
    def on_tree_select(self, event):
        """Handle tree selection change."""
        selection = self.tree.selection()
        if not selection:
            return
        
        item = selection[0]
        self.selected_item = item
        
        # Get item details
        item_text = self.tree.item(item, 'text')
        item_values = self.tree.item(item, 'values')
        item_type = item_values[0] if item_values else 'Unknown'
        
        # Clear details frame
        for widget in self.details_frame.winfo_children():
            widget.destroy()
        
        # Show appropriate details
        if item_type == 'Schema':
            self.show_schema_details(item)
        elif item_type == 'Table':
            self.show_table_details(item)
        elif item_type == 'Column':
            self.show_column_details(item)
    
    def show_schema_details(self, item):
        """Show schema details in right panel."""
        schema_name = self.tree.item(item, 'text').replace('📁 ', '')
        
        ttk.Label(self.details_frame, text="Schema", font=('Segoe UI', 10, 'bold')).pack(anchor='w')
        
        # Name
        name_frame = ttk.Frame(self.details_frame)
        name_frame.pack(fill='x', pady=5)
        ttk.Label(name_frame, text="Name:").pack(side='left')
        ttk.Label(name_frame, text=schema_name, font=('Consolas', 10)).pack(side='left', padx=5)
        
        # Table count
        if schema_name in self.schemas:
            count = len(self.schemas[schema_name])
            ttk.Label(self.details_frame, text=f"Tables: {count}").pack(anchor='w')
        
        ttk.Separator(self.details_frame, orient='horizontal').pack(fill='x', pady=10)
        
        # Actions
        ttk.Label(self.details_frame, text="Actions", font=('Segoe UI', 10, 'bold')).pack(anchor='w')
        ttk.Button(self.details_frame, text="➕ Create Table", 
                   command=self.create_table).pack(anchor='w', pady=2)
        ttk.Button(self.details_frame, text="✏️ Rename Schema", 
                   command=self.rename_item).pack(anchor='w', pady=2)
        ttk.Button(self.details_frame, text="🗑️ Drop Schema", 
                   command=self.delete_item).pack(anchor='w', pady=2)
    
    def show_table_details(self, item):
        """Show table details in right panel."""
        table_name = self.tree.item(item, 'text').replace('📋 ', '')
        parent = self.tree.parent(item)
        schema_name = self.tree.item(parent, 'text').replace('📁 ', '')
        
        ttk.Label(self.details_frame, text="Table", font=('Segoe UI', 10, 'bold')).pack(anchor='w')
        
        # Schema
        info_frame = ttk.Frame(self.details_frame)
        info_frame.pack(fill='x', pady=2)
        ttk.Label(info_frame, text="Schema:").pack(side='left')
        ttk.Label(info_frame, text=schema_name, font=('Consolas', 10)).pack(side='left', padx=5)
        
        # Name
        name_frame = ttk.Frame(self.details_frame)
        name_frame.pack(fill='x', pady=2)
        ttk.Label(name_frame, text="Name:").pack(side='left')
        ttk.Label(name_frame, text=table_name, font=('Consolas', 10)).pack(side='left', padx=5)
        
        # Full path
        path_frame = ttk.Frame(self.details_frame)
        path_frame.pack(fill='x', pady=2)
        ttk.Label(path_frame, text="Full:").pack(side='left')
        ttk.Label(path_frame, text=f"{schema_name}.{table_name}", font=('Consolas', 10)).pack(side='left', padx=5)
        
        ttk.Separator(self.details_frame, orient='horizontal').pack(fill='x', pady=10)
        
        # Columns preview
        ttk.Label(self.details_frame, text="Columns", font=('Segoe UI', 10, 'bold')).pack(anchor='w')
        
        if schema_name in self.schemas and table_name in self.schemas[schema_name]:
            columns = self.schemas[schema_name][table_name]
            
            # Create scrollable column list
            col_frame = ttk.Frame(self.details_frame)
            col_frame.pack(fill='both', expand=True, pady=5)
            
            for col in columns[:10]:  # Show first 10
                col_text = f"• {col[0]}: {col[1]}"
                ttk.Label(col_frame, text=col_text, font=('Consolas', 9)).pack(anchor='w')
            
            if len(columns) > 10:
                ttk.Label(col_frame, text=f"... and {len(columns) - 10} more", 
                         foreground='gray').pack(anchor='w')
        
        ttk.Separator(self.details_frame, orient='horizontal').pack(fill='x', pady=10)
        
        # Actions
        ttk.Label(self.details_frame, text="Actions", font=('Segoe UI', 10, 'bold')).pack(anchor='w')
        ttk.Button(self.details_frame, text="➕ Add Column", 
                   command=self.create_column).pack(anchor='w', pady=2)
        ttk.Button(self.details_frame, text="✏️ Rename Table", 
                   command=self.rename_item).pack(anchor='w', pady=2)
        ttk.Button(self.details_frame, text="🔀 Move to Schema", 
                   command=self.move_to_schema).pack(anchor='w', pady=2)
        ttk.Button(self.details_frame, text="🗑️ Drop Table", 
                   command=self.delete_item).pack(anchor='w', pady=2)
    
    def show_column_details(self, item):
        """Show column details in right panel."""
        col_name = self.tree.item(item, 'text').replace('  📝 ', '')
        col_type = self.tree.item(item, 'values')[1] if self.tree.item(item, 'values') else ''
        
        # Get parent table and schema
        table_item = self.tree.parent(item)
        table_name = self.tree.item(table_item, 'text').replace('📋 ', '')
        schema_item = self.tree.parent(table_item)
        schema_name = self.tree.item(schema_item, 'text').replace('📁 ', '')
        
        ttk.Label(self.details_frame, text="Column", font=('Segoe UI', 10, 'bold')).pack(anchor='w')
        
        # Location
        loc_frame = ttk.Frame(self.details_frame)
        loc_frame.pack(fill='x', pady=2)
        ttk.Label(loc_frame, text="Table:").pack(side='left')
        ttk.Label(loc_frame, text=f"{schema_name}.{table_name}", font=('Consolas', 10)).pack(side='left', padx=5)
        
        # Name
        name_frame = ttk.Frame(self.details_frame)
        name_frame.pack(fill='x', pady=5)
        ttk.Label(name_frame, text="Name:").pack(side='left')
        self.col_name_var = tk.StringVar(value=col_name)
        ttk.Entry(name_frame, textvariable=self.col_name_var, width=30).pack(side='left', padx=5)
        
        # Type
        type_frame = ttk.Frame(self.details_frame)
        type_frame.pack(fill='x', pady=5)
        ttk.Label(type_frame, text="Type:").pack(side='left')
        self.col_type_var = tk.StringVar(value=col_type)
        type_combo = ttk.Combobox(type_frame, textvariable=self.col_type_var, width=25,
                                   values=['INTEGER', 'BIGINT', 'SMALLINT', 'SERIAL', 'BIGSERIAL',
                                          'VARCHAR(255)', 'VARCHAR(100)', 'VARCHAR(50)', 'TEXT', 'CHAR(10)',
                                          'BOOLEAN', 'DATE', 'TIME', 'TIMESTAMP', 'TIMESTAMPTZ',
                                          'NUMERIC(10,2)', 'DECIMAL(18,4)', 'REAL', 'DOUBLE PRECISION',
                                          'JSON', 'JSONB', 'UUID', 'BYTEA'])
        type_combo.pack(side='left', padx=5)
        
        # Nullable
        nullable_frame = ttk.Frame(self.details_frame)
        nullable_frame.pack(fill='x', pady=5)
        self.nullable_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(nullable_frame, text="Nullable", variable=self.nullable_var).pack(side='left')
        
        # Default value
        default_frame = ttk.Frame(self.details_frame)
        default_frame.pack(fill='x', pady=5)
        ttk.Label(default_frame, text="Default:").pack(side='left')
        self.default_var = tk.StringVar()
        ttk.Entry(default_frame, textvariable=self.default_var, width=25).pack(side='left', padx=5)
        
        ttk.Separator(self.details_frame, orient='horizontal').pack(fill='x', pady=10)
        
        # Actions
        btn_frame = ttk.Frame(self.details_frame)
        btn_frame.pack(fill='x', pady=5)
        ttk.Button(btn_frame, text="💾 Save Changes", 
                   command=lambda: self.save_column_changes(schema_name, table_name, col_name)).pack(side='left', padx=2)
        ttk.Button(btn_frame, text="🗑️ Drop Column", 
                   command=self.delete_item).pack(side='left', padx=2)
    
    def on_double_click(self, event):
        """Handle double-click to expand/collapse or edit."""
        item = self.tree.identify_row(event.y)
        if item:
            # Toggle expand/collapse
            if self.tree.item(item, 'open'):
                self.tree.item(item, open=False)
            else:
                self.tree.item(item, open=True)
    
    def create_schema(self):
        """Create a new schema."""
        name = simpledialog.askstring("New Schema", "Enter schema name:")
        if not name:
            return
        
        if not self.db_connector:
            messagebox.showerror("Error", "No database connection")
            return
        
        try:
            cursor = self.db_connector.connection.cursor()
            db_type = self.db_connector.get_db_type()
            
            if db_type == 'postgresql':
                cursor.execute(f"CREATE SCHEMA IF NOT EXISTS {name}")
            elif db_type == 'mssql':
                cursor.execute(f"IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = '{name}') EXEC('CREATE SCHEMA {name}')")
            
            self.db_connector.connection.commit()
            self.log(f"[Editor] Created schema: {name}")
            self.refresh_tree()
            messagebox.showinfo("Success", f"Schema '{name}' created successfully!")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to create schema: {e}")
            self.log(f"[Editor] Error creating schema: {e}")
    
    def create_table(self):
        """Create a new table."""
        # Get selected schema
        selection = self.tree.selection()
        schema_name = 'public'
        
        if selection:
            item = selection[0]
            item_type = self.tree.item(item, 'values')[0] if self.tree.item(item, 'values') else ''
            
            if item_type == 'Schema':
                schema_name = self.tree.item(item, 'text').replace('📁 ', '')
            elif item_type == 'Table':
                parent = self.tree.parent(item)
                schema_name = self.tree.item(parent, 'text').replace('📁 ', '')
        
        name = simpledialog.askstring("New Table", f"Enter table name (in {schema_name}):")
        if not name:
            return
        
        if not self.db_connector:
            messagebox.showerror("Error", "No database connection")
            return
        
        try:
            cursor = self.db_connector.connection.cursor()
            db_type = self.db_connector.get_db_type()
            
            # Create table with default id column
            if db_type == 'postgresql':
                cursor.execute(f'CREATE TABLE "{schema_name}"."{name}" (id SERIAL PRIMARY KEY)')
            elif db_type == 'mssql':
                cursor.execute(f"CREATE TABLE [{schema_name}].[{name}] (id INT IDENTITY(1,1) PRIMARY KEY)")
            elif db_type == 'mysql':
                cursor.execute(f"CREATE TABLE `{name}` (id INT AUTO_INCREMENT PRIMARY KEY)")
            
            self.db_connector.connection.commit()
            self.log(f"[Editor] Created table: {schema_name}.{name}")
            self.refresh_tree()
            messagebox.showinfo("Success", f"Table '{schema_name}.{name}' created successfully!")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to create table: {e}")
            self.log(f"[Editor] Error creating table: {e}")
    
    def create_column(self):
        """Create a new column in selected table."""
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select a table first")
            return
        
        item = selection[0]
        item_type = self.tree.item(item, 'values')[0] if self.tree.item(item, 'values') else ''
        
        # Find the table
        if item_type == 'Table':
            table_item = item
        elif item_type == 'Column':
            table_item = self.tree.parent(item)
        else:
            messagebox.showwarning("Warning", "Please select a table or column")
            return
        
        table_name = self.tree.item(table_item, 'text').replace('📋 ', '')
        schema_item = self.tree.parent(table_item)
        schema_name = self.tree.item(schema_item, 'text').replace('📁 ', '')
        
        # Show dialog for column details
        dialog = ColumnDialog(self.parent, "Add Column")
        if not dialog.result:
            return
        
        col_name, col_type, nullable, default = dialog.result
        
        if not self.db_connector:
            messagebox.showerror("Error", "No database connection")
            return
        
        try:
            cursor = self.db_connector.connection.cursor()
            db_type = self.db_connector.get_db_type()
            
            null_str = "" if nullable else " NOT NULL"
            default_str = f" DEFAULT {default}" if default else ""
            
            if db_type == 'postgresql':
                cursor.execute(f'ALTER TABLE "{schema_name}"."{table_name}" ADD COLUMN "{col_name}" {col_type}{null_str}{default_str}')
            elif db_type == 'mssql':
                cursor.execute(f"ALTER TABLE [{schema_name}].[{table_name}] ADD [{col_name}] {col_type}{null_str}{default_str}")
            elif db_type == 'mysql':
                cursor.execute(f"ALTER TABLE `{table_name}` ADD COLUMN `{col_name}` {col_type}{null_str}{default_str}")
            
            self.db_connector.connection.commit()
            self.log(f"[Editor] Added column: {col_name} to {schema_name}.{table_name}")
            self.refresh_tree()
            messagebox.showinfo("Success", f"Column '{col_name}' added successfully!")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to add column: {e}")
            self.log(f"[Editor] Error adding column: {e}")
    
    def create_child(self):
        """Create child element based on current selection."""
        selection = self.tree.selection()
        if not selection:
            return
        
        item = selection[0]
        item_type = self.tree.item(item, 'values')[0] if self.tree.item(item, 'values') else ''
        
        if item_type == 'Schema':
            self.create_table()
        elif item_type == 'Table':
            self.create_column()
    
    def rename_item(self):
        """Rename selected item."""
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select an item first")
            return
        
        item = selection[0]
        item_text = self.tree.item(item, 'text')
        item_type = self.tree.item(item, 'values')[0] if self.tree.item(item, 'values') else ''
        
        # Extract clean name
        old_name = item_text.replace('📁 ', '').replace('📋 ', '').replace('  📝 ', '')
        
        new_name = simpledialog.askstring("Rename", f"Enter new name for {item_type.lower()}:",
                                          initialvalue=old_name)
        if not new_name or new_name == old_name:
            return
        
        if not self.db_connector:
            messagebox.showerror("Error", "No database connection")
            return
        
        try:
            cursor = self.db_connector.connection.cursor()
            db_type = self.db_connector.get_db_type()
            
            if item_type == 'Schema':
                if db_type == 'postgresql':
                    cursor.execute(f'ALTER SCHEMA "{old_name}" RENAME TO "{new_name}"')
                elif db_type == 'mssql':
                    messagebox.showwarning("Warning", "MSSQL does not support renaming schemas directly")
                    return
            
            elif item_type == 'Table':
                parent = self.tree.parent(item)
                schema_name = self.tree.item(parent, 'text').replace('📁 ', '')
                
                if db_type == 'postgresql':
                    cursor.execute(f'ALTER TABLE "{schema_name}"."{old_name}" RENAME TO "{new_name}"')
                elif db_type == 'mssql':
                    cursor.execute(f"EXEC sp_rename '{schema_name}.{old_name}', '{new_name}'")
                elif db_type == 'mysql':
                    cursor.execute(f"RENAME TABLE `{old_name}` TO `{new_name}`")
            
            elif item_type == 'Column':
                table_item = self.tree.parent(item)
                table_name = self.tree.item(table_item, 'text').replace('📋 ', '')
                schema_item = self.tree.parent(table_item)
                schema_name = self.tree.item(schema_item, 'text').replace('📁 ', '')
                
                if db_type == 'postgresql':
                    cursor.execute(f'ALTER TABLE "{schema_name}"."{table_name}" RENAME COLUMN "{old_name}" TO "{new_name}"')
                elif db_type == 'mssql':
                    cursor.execute(f"EXEC sp_rename '{schema_name}.{table_name}.{old_name}', '{new_name}', 'COLUMN'")
                elif db_type == 'mysql':
                    # MySQL requires column type for rename
                    messagebox.showwarning("Warning", "MySQL column rename requires type info - use ALTER TABLE")
                    return
            
            self.db_connector.connection.commit()
            self.log(f"[Editor] Renamed {item_type.lower()}: {old_name} -> {new_name}")
            self.refresh_tree()
            messagebox.showinfo("Success", f"Renamed successfully!")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to rename: {e}")
            self.log(f"[Editor] Error renaming: {e}")
    
    def delete_item(self):
        """Delete selected item."""
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select an item first")
            return
        
        item = selection[0]
        item_text = self.tree.item(item, 'text')
        item_type = self.tree.item(item, 'values')[0] if self.tree.item(item, 'values') else ''
        name = item_text.replace('📁 ', '').replace('📋 ', '').replace('  📝 ', '')
        
        # Confirm deletion
        if not messagebox.askyesno("Confirm Delete", 
                                   f"Are you sure you want to delete {item_type.lower()} '{name}'?\n\n"
                                   "This action cannot be undone!"):
            return
        
        if not self.db_connector:
            messagebox.showerror("Error", "No database connection")
            return
        
        try:
            cursor = self.db_connector.connection.cursor()
            db_type = self.db_connector.get_db_type()
            
            if item_type == 'Schema':
                if db_type == 'postgresql':
                    cursor.execute(f'DROP SCHEMA "{name}" CASCADE')
                elif db_type == 'mssql':
                    cursor.execute(f"DROP SCHEMA [{name}]")
            
            elif item_type == 'Table':
                parent = self.tree.parent(item)
                schema_name = self.tree.item(parent, 'text').replace('📁 ', '')
                
                if db_type == 'postgresql':
                    cursor.execute(f'DROP TABLE "{schema_name}"."{name}" CASCADE')
                elif db_type == 'mssql':
                    cursor.execute(f"DROP TABLE [{schema_name}].[{name}]")
                elif db_type == 'mysql':
                    cursor.execute(f"DROP TABLE `{name}`")
            
            elif item_type == 'Column':
                table_item = self.tree.parent(item)
                table_name = self.tree.item(table_item, 'text').replace('📋 ', '')
                schema_item = self.tree.parent(table_item)
                schema_name = self.tree.item(schema_item, 'text').replace('📁 ', '')
                
                if db_type == 'postgresql':
                    cursor.execute(f'ALTER TABLE "{schema_name}"."{table_name}" DROP COLUMN "{name}"')
                elif db_type == 'mssql':
                    cursor.execute(f"ALTER TABLE [{schema_name}].[{table_name}] DROP COLUMN [{name}]")
                elif db_type == 'mysql':
                    cursor.execute(f"ALTER TABLE `{table_name}` DROP COLUMN `{name}`")
            
            self.db_connector.connection.commit()
            self.log(f"[Editor] Deleted {item_type.lower()}: {name}")
            self.refresh_tree()
            messagebox.showinfo("Success", f"Deleted successfully!")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to delete: {e}")
            self.log(f"[Editor] Error deleting: {e}")
    
    def move_to_schema(self):
        """Move table to different schema."""
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select a table first")
            return
        
        item = selection[0]
        item_type = self.tree.item(item, 'values')[0] if self.tree.item(item, 'values') else ''
        
        if item_type != 'Table':
            messagebox.showwarning("Warning", "Only tables can be moved between schemas")
            return
        
        table_name = self.tree.item(item, 'text').replace('📋 ', '')
        parent = self.tree.parent(item)
        old_schema = self.tree.item(parent, 'text').replace('📁 ', '')
        
        # Get available schemas
        available_schemas = list(self.schemas.keys())
        
        new_schema = simpledialog.askstring("Move to Schema", 
                                            f"Enter target schema name for '{table_name}':\n\n"
                                            f"Available: {', '.join(available_schemas)}")
        if not new_schema or new_schema == old_schema:
            return
        
        if not self.db_connector:
            messagebox.showerror("Error", "No database connection")
            return
        
        try:
            cursor = self.db_connector.connection.cursor()
            db_type = self.db_connector.get_db_type()
            
            if db_type == 'postgresql':
                cursor.execute(f'ALTER TABLE "{old_schema}"."{table_name}" SET SCHEMA "{new_schema}"')
            elif db_type == 'mssql':
                cursor.execute(f"ALTER SCHEMA [{new_schema}] TRANSFER [{old_schema}].[{table_name}]")
            
            self.db_connector.connection.commit()
            self.log(f"[Editor] Moved table {table_name}: {old_schema} -> {new_schema}")
            self.refresh_tree()
            messagebox.showinfo("Success", f"Table moved successfully!")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to move table: {e}")
            self.log(f"[Editor] Error moving table: {e}")
    
    def save_column_changes(self, schema_name, table_name, old_col_name):
        """Save changes made to column properties."""
        new_name = self.col_name_var.get()
        new_type = self.col_type_var.get()
        
        if not self.db_connector:
            messagebox.showerror("Error", "No database connection")
            return
        
        try:
            cursor = self.db_connector.connection.cursor()
            db_type = self.db_connector.get_db_type()
            
            # Rename if name changed
            if new_name != old_col_name:
                if db_type == 'postgresql':
                    cursor.execute(f'ALTER TABLE "{schema_name}"."{table_name}" RENAME COLUMN "{old_col_name}" TO "{new_name}"')
                elif db_type == 'mssql':
                    cursor.execute(f"EXEC sp_rename '{schema_name}.{table_name}.{old_col_name}', '{new_name}', 'COLUMN'")
            
            # Change type if needed (ALTER COLUMN)
            if db_type == 'postgresql':
                cursor.execute(f'ALTER TABLE "{schema_name}"."{table_name}" ALTER COLUMN "{new_name}" TYPE {new_type}')
            elif db_type == 'mssql':
                cursor.execute(f"ALTER TABLE [{schema_name}].[{table_name}] ALTER COLUMN [{new_name}] {new_type}")
            
            self.db_connector.connection.commit()
            self.log(f"[Editor] Updated column: {old_col_name} -> {new_name} ({new_type})")
            self.refresh_tree()
            messagebox.showinfo("Success", "Column updated successfully!")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to update column: {e}")
            self.log(f"[Editor] Error updating column: {e}")
    
    def copy_name(self):
        """Copy selected item name to clipboard."""
        selection = self.tree.selection()
        if not selection:
            return
        
        item = selection[0]
        name = self.tree.item(item, 'text').replace('📁 ', '').replace('📋 ', '').replace('  📝 ', '')
        self.parent.clipboard_clear()
        self.parent.clipboard_append(name)
    
    def copy_sql(self):
        """Copy SQL for selected item to clipboard."""
        selection = self.tree.selection()
        if not selection:
            return
        
        item = selection[0]
        item_type = self.tree.item(item, 'values')[0] if self.tree.item(item, 'values') else ''
        name = self.tree.item(item, 'text').replace('📁 ', '').replace('📋 ', '').replace('  📝 ', '')
        
        sql = ""
        if item_type == 'Table':
            parent = self.tree.parent(item)
            schema_name = self.tree.item(parent, 'text').replace('📁 ', '')
            sql = f'SELECT * FROM "{schema_name}"."{name}"'
        elif item_type == 'Schema':
            sql = f'SELECT * FROM information_schema.tables WHERE table_schema = \'{name}\''
        
        if sql:
            self.parent.clipboard_clear()
            self.parent.clipboard_append(sql)
            self.status_var.set(f"Copied: {sql[:50]}...")


class ColumnDialog(simpledialog.Dialog):
    """Dialog for adding a new column."""
    
    def body(self, master):
        ttk.Label(master, text="Column Name:").grid(row=0, sticky='w', pady=2)
        self.name_entry = ttk.Entry(master, width=30)
        self.name_entry.grid(row=0, column=1, pady=2)
        
        ttk.Label(master, text="Data Type:").grid(row=1, sticky='w', pady=2)
        self.type_combo = ttk.Combobox(master, width=27, values=[
            'INTEGER', 'BIGINT', 'SMALLINT', 'SERIAL', 'BIGSERIAL',
            'VARCHAR(255)', 'VARCHAR(100)', 'VARCHAR(50)', 'TEXT',
            'BOOLEAN', 'DATE', 'TIME', 'TIMESTAMP', 'TIMESTAMPTZ',
            'NUMERIC(10,2)', 'DECIMAL(18,4)', 'REAL', 'DOUBLE PRECISION',
            'JSON', 'JSONB', 'UUID', 'BYTEA'
        ])
        self.type_combo.grid(row=1, column=1, pady=2)
        self.type_combo.set('VARCHAR(255)')
        
        self.nullable_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(master, text="Nullable", variable=self.nullable_var).grid(row=2, column=1, sticky='w', pady=2)
        
        ttk.Label(master, text="Default:").grid(row=3, sticky='w', pady=2)
        self.default_entry = ttk.Entry(master, width=30)
        self.default_entry.grid(row=3, column=1, pady=2)
        
        return self.name_entry
    
    def apply(self):
        self.result = (
            self.name_entry.get(),
            self.type_combo.get(),
            self.nullable_var.get(),
            self.default_entry.get() or None
        )


# Test the editor
if __name__ == "__main__":
    root = tk.Tk()
    root.title("Database Editor Test")
    root.geometry("900x600")
    
    editor = DatabaseEditor(root)
    
    root.mainloop()
