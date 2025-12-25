"""
Relationship Explorer Module for Universal Database Migrator v16
Features: FK/PK visualization, tree/diagram views, dependency mapping, data preview
"""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from collections import defaultdict


class RelationshipExplorer:
    """
    A widget that displays and allows editing of database relationships.
    Supports tree view and graphical diagram view.
    """
    
    def __init__(self, parent, db_connector=None, log_callback=None):
        self.parent = parent
        self.db_connector = db_connector
        self.log = log_callback or print
        
        # Data structures
        self.tables = {}  # {(schema, table): [columns]}
        self.foreign_keys = []  # [{table, column, ref_table, ref_column, constraint_name}]
        self.primary_keys = {}  # {(schema, table): [pk_columns]}
        
        # Current view mode
        self.view_mode = tk.StringVar(value='tree')  # 'tree' or 'diagram'
        self.selected_table = None
        self.filter_schema = tk.StringVar(value='All')
        self.filter_text = tk.StringVar()
        
        self.setup_ui()
    
    def setup_ui(self):
        """Build the UI with view toggle, filters, and content area."""
        # Main container
        self.main_frame = ttk.Frame(self.parent)
        self.main_frame.pack(fill=tk.BOTH, expand=True)
        
        # === TOP BAR: Controls ===
        top_bar = ttk.Frame(self.main_frame)
        top_bar.pack(fill=tk.X, padx=5, pady=5)
        
        # View mode toggle
        ttk.Label(top_bar, text="View:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Radiobutton(top_bar, text="📋 Tree", variable=self.view_mode, 
                        value='tree', command=self.switch_view).pack(side=tk.LEFT)
        ttk.Radiobutton(top_bar, text="📊 Diagram", variable=self.view_mode, 
                        value='diagram', command=self.switch_view).pack(side=tk.LEFT)
        
        ttk.Separator(top_bar, orient='vertical').pack(side=tk.LEFT, padx=10, fill='y')
        
        # Schema filter
        ttk.Label(top_bar, text="Schema:").pack(side=tk.LEFT, padx=(0, 5))
        self.schema_combo = ttk.Combobox(top_bar, textvariable=self.filter_schema, 
                                          values=['All'], state='readonly', width=12)
        self.schema_combo.pack(side=tk.LEFT, padx=(0, 10))
        self.schema_combo.bind('<<ComboboxSelected>>', lambda e: self.apply_filter())
        
        # Table search
        ttk.Label(top_bar, text="Search:").pack(side=tk.LEFT, padx=(0, 5))
        search_entry = ttk.Entry(top_bar, textvariable=self.filter_text, width=20)
        search_entry.pack(side=tk.LEFT, padx=(0, 10))
        search_entry.bind('<KeyRelease>', lambda e: self.apply_filter())
        
        # Refresh button
        ttk.Button(top_bar, text="🔄 Refresh", command=self.refresh_data).pack(side=tk.RIGHT, padx=5)
        
        # === CONTENT AREA ===
        self.content_frame = ttk.Frame(self.main_frame)
        self.content_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Create both views (only one visible at a time)
        self.setup_tree_view()
        self.setup_diagram_view()
        
        # === BOTTOM BAR: Actions ===
        bottom_bar = ttk.Frame(self.main_frame)
        bottom_bar.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Button(bottom_bar, text="➕ Add FK", command=self.add_foreign_key).pack(side=tk.LEFT, padx=2)
        ttk.Button(bottom_bar, text="✏️ Edit FK", command=self.edit_foreign_key).pack(side=tk.LEFT, padx=2)
        ttk.Button(bottom_bar, text="❌ Delete FK", command=self.delete_foreign_key).pack(side=tk.LEFT, padx=2)
        ttk.Button(bottom_bar, text="👁️ Preview Data", command=self.preview_data).pack(side=tk.LEFT, padx=2)
        
        # Status label
        self.status_label = ttk.Label(bottom_bar, text="Connect to database to view relationships")
        self.status_label.pack(side=tk.RIGHT)
        
        # Show tree view by default
        self.switch_view()
    
    def setup_tree_view(self):
        """Create the tree/list view of relationships."""
        self.tree_frame = ttk.Frame(self.content_frame)
        
        # Paned window: left = tables, right = relationships
        paned = ttk.PanedWindow(self.tree_frame, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True)
        
        # Left: Tables tree
        left_frame = ttk.LabelFrame(paned, text="📋 Tables", padding=5)
        paned.add(left_frame, weight=1)
        
        self.tables_tree = ttk.Treeview(left_frame, columns=('type',), show='tree headings')
        self.tables_tree.heading('#0', text='Schema / Table / Column')
        self.tables_tree.heading('type', text='Type')
        self.tables_tree.column('#0', width=200)
        self.tables_tree.column('type', width=80)
        
        tree_scroll = ttk.Scrollbar(left_frame, orient='vertical', command=self.tables_tree.yview)
        self.tables_tree.configure(yscrollcommand=tree_scroll.set)
        tree_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.tables_tree.pack(fill=tk.BOTH, expand=True)
        
        self.tables_tree.bind('<<TreeviewSelect>>', self.on_table_select)
        
        # Right: Relationships
        right_frame = ttk.LabelFrame(paned, text="🔗 Relationships", padding=5)
        paned.add(right_frame, weight=1)
        
        # Incoming FKs
        ttk.Label(right_frame, text="⬅️ Incoming (tables that reference this):").pack(anchor='w')
        self.incoming_list = tk.Listbox(right_frame, height=6)
        self.incoming_list.pack(fill=tk.X, pady=(0, 10))
        
        # Outgoing FKs
        ttk.Label(right_frame, text="➡️ Outgoing (this table references):").pack(anchor='w')
        self.outgoing_list = tk.Listbox(right_frame, height=6)
        self.outgoing_list.pack(fill=tk.X, pady=(0, 10))
        
        # All FKs list
        ttk.Label(right_frame, text="📊 All Foreign Keys:").pack(anchor='w')
        self.fk_list = tk.Listbox(right_frame, height=8)
        self.fk_list.pack(fill=tk.BOTH, expand=True)
        self.fk_list.bind('<Double-1>', lambda e: self.preview_data())
    
    def setup_diagram_view(self):
        """Create the graphical diagram view with boxes and arrows."""
        self.diagram_frame = ttk.Frame(self.content_frame)
        
        # Canvas for drawing
        self.canvas = tk.Canvas(self.diagram_frame, bg='white', width=800, height=500)
        
        # Scrollbars
        h_scroll = ttk.Scrollbar(self.diagram_frame, orient='horizontal', command=self.canvas.xview)
        v_scroll = ttk.Scrollbar(self.diagram_frame, orient='vertical', command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=h_scroll.set, yscrollcommand=v_scroll.set)
        
        v_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        h_scroll.pack(side=tk.BOTTOM, fill=tk.X)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        
        # Bind events
        self.canvas.bind('<ButtonPress-1>', self.on_canvas_click)
        self.canvas.bind('<B1-Motion>', self.on_canvas_drag)
        
        # Table positions for diagram
        self.table_positions = {}  # {table_name: (x, y)}
        self.table_rects = {}  # {table_name: canvas_id}
    
    def switch_view(self):
        """Switch between tree and diagram views."""
        # Hide both
        self.tree_frame.pack_forget()
        self.diagram_frame.pack_forget()
        
        if self.view_mode.get() == 'tree':
            self.tree_frame.pack(fill=tk.BOTH, expand=True)
        else:
            self.diagram_frame.pack(fill=tk.BOTH, expand=True)
            self.draw_diagram()
    
    def set_connector(self, connector):
        """Set the database connector and refresh data."""
        self.db_connector = connector
        self.refresh_data()
    
    def refresh_data(self):
        """Load tables, foreign keys, and primary keys from database."""
        if not self.db_connector:
            self.status_label.config(text="No database connection")
            return
        
        try:
            self.log("[Relationships] Loading database structure...")
            
            # Get tables
            tables = self.db_connector.get_tables()
            self.tables = {}
            
            schemas = set(['All'])
            for schema, table in tables:
                schemas.add(schema or 'public')
                columns = self.db_connector.get_columns(table, schema)
                self.tables[(schema or 'public', table)] = columns
            
            # Update schema filter
            self.schema_combo['values'] = sorted(list(schemas))
            
            # Get foreign keys
            self.foreign_keys = self.get_all_foreign_keys()
            
            # Get primary keys
            self.primary_keys = self.get_all_primary_keys()
            
            # Populate views
            self.populate_tree()
            self.populate_fk_list()
            
            if self.view_mode.get() == 'diagram':
                self.draw_diagram()
            
            self.status_label.config(text=f"Loaded {len(self.tables)} tables, {len(self.foreign_keys)} FK relationships")
            self.log(f"[Relationships] Loaded {len(self.tables)} tables, {len(self.foreign_keys)} FKs", 'success')
            
        except Exception as e:
            self.status_label.config(text=f"Error: {str(e)[:50]}")
            self.log(f"[Relationships] Error: {e}", 'error')
    
    def get_all_foreign_keys(self):
        """Get all foreign key relationships from the database."""
        fks = []
        
        if not self.db_connector:
            return fks
        
        try:
            db_type = type(self.db_connector).__name__.lower()
            cursor = self.db_connector.connection.cursor()
            
            if 'postgres' in db_type:
                cursor.execute("""
                    SELECT 
                        tc.table_schema, tc.table_name, kcu.column_name,
                        ccu.table_schema AS ref_schema, ccu.table_name AS ref_table, 
                        ccu.column_name AS ref_column, tc.constraint_name
                    FROM information_schema.table_constraints AS tc 
                    JOIN information_schema.key_column_usage AS kcu
                        ON tc.constraint_name = kcu.constraint_name
                    JOIN information_schema.constraint_column_usage AS ccu
                        ON ccu.constraint_name = tc.constraint_name
                    WHERE tc.constraint_type = 'FOREIGN KEY'
                """)
                
                for row in cursor.fetchall():
                    fks.append({
                        'schema': row[0], 'table': row[1], 'column': row[2],
                        'ref_schema': row[3], 'ref_table': row[4], 'ref_column': row[5],
                        'constraint_name': row[6]
                    })
            
            elif 'mssql' in db_type or 'sql server' in db_type:
                cursor.execute("""
                    SELECT 
                        SCHEMA_NAME(t.schema_id), t.name, c.name,
                        SCHEMA_NAME(rt.schema_id), rt.name, rc.name, fk.name
                    FROM sys.foreign_keys fk
                    JOIN sys.tables t ON fk.parent_object_id = t.object_id
                    JOIN sys.foreign_key_columns fkc ON fk.object_id = fkc.constraint_object_id
                    JOIN sys.columns c ON fkc.parent_object_id = c.object_id AND fkc.parent_column_id = c.column_id
                    JOIN sys.tables rt ON fk.referenced_object_id = rt.object_id
                    JOIN sys.columns rc ON fkc.referenced_object_id = rc.object_id AND fkc.referenced_column_id = rc.column_id
                """)
                
                for row in cursor.fetchall():
                    fks.append({
                        'schema': row[0], 'table': row[1], 'column': row[2],
                        'ref_schema': row[3], 'ref_table': row[4], 'ref_column': row[5],
                        'constraint_name': row[6]
                    })
            
            elif 'mysql' in db_type:
                db_name = self.db_connector.connection.database if hasattr(self.db_connector.connection, 'database') else ''
                cursor.execute(f"""
                    SELECT 
                        TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME,
                        REFERENCED_TABLE_SCHEMA, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME,
                        CONSTRAINT_NAME
                    FROM information_schema.KEY_COLUMN_USAGE
                    WHERE REFERENCED_TABLE_NAME IS NOT NULL
                    AND TABLE_SCHEMA = '{db_name}'
                """)
                
                for row in cursor.fetchall():
                    fks.append({
                        'schema': row[0], 'table': row[1], 'column': row[2],
                        'ref_schema': row[3], 'ref_table': row[4], 'ref_column': row[5],
                        'constraint_name': row[6]
                    })
        
        except Exception as e:
            self.log(f"[Relationships] Error getting FKs: {e}", 'error')
        
        return fks
    
    def get_all_primary_keys(self):
        """Get primary keys for all tables."""
        pks = {}
        
        if not self.db_connector:
            return pks
        
        try:
            db_type = type(self.db_connector).__name__.lower()
            cursor = self.db_connector.connection.cursor()
            
            if 'postgres' in db_type:
                cursor.execute("""
                    SELECT tc.table_schema, tc.table_name, kcu.column_name
                    FROM information_schema.table_constraints tc
                    JOIN information_schema.key_column_usage kcu 
                        ON tc.constraint_name = kcu.constraint_name
                    WHERE tc.constraint_type = 'PRIMARY KEY'
                """)
                
                for row in cursor.fetchall():
                    key = (row[0], row[1])
                    if key not in pks:
                        pks[key] = []
                    pks[key].append(row[2])
            
            elif 'mssql' in db_type:
                cursor.execute("""
                    SELECT SCHEMA_NAME(t.schema_id), t.name, c.name
                    FROM sys.indexes i
                    JOIN sys.index_columns ic ON i.object_id = ic.object_id AND i.index_id = ic.index_id
                    JOIN sys.columns c ON ic.object_id = c.object_id AND ic.column_id = c.column_id
                    JOIN sys.tables t ON i.object_id = t.object_id
                    WHERE i.is_primary_key = 1
                """)
                
                for row in cursor.fetchall():
                    key = (row[0], row[1])
                    if key not in pks:
                        pks[key] = []
                    pks[key].append(row[2])
        
        except Exception as e:
            self.log(f"[Relationships] Error getting PKs: {e}", 'error')
        
        return pks
    
    def populate_tree(self):
        """Populate the tables tree view."""
        # Clear existing
        for item in self.tables_tree.get_children():
            self.tables_tree.delete(item)
        
        # Group by schema
        schemas = defaultdict(list)
        for (schema, table), columns in self.tables.items():
            schemas[schema].append((table, columns))
        
        filter_schema = self.filter_schema.get()
        filter_text = self.filter_text.get().lower()
        
        for schema in sorted(schemas.keys()):
            if filter_schema != 'All' and schema != filter_schema:
                continue
            
            schema_id = self.tables_tree.insert('', 'end', text=f'📁 {schema}', values=('SCHEMA',))
            
            for table, columns in sorted(schemas[schema]):
                if filter_text and filter_text not in table.lower():
                    continue
                
                # Check if table has PKs or FKs
                pk_cols = self.primary_keys.get((schema, table), [])
                has_fk = any(fk['table'] == table for fk in self.foreign_keys)
                is_referenced = any(fk['ref_table'] == table for fk in self.foreign_keys)
                
                icon = '📋 '
                if pk_cols:
                    icon = '🔑 '
                if has_fk or is_referenced:
                    icon = '🔗 '
                
                table_id = self.tables_tree.insert(schema_id, 'end', 
                                                    text=f'{icon}{table}', 
                                                    values=('TABLE',),
                                                    tags=(f'{schema}.{table}',))
                
                # Add columns
                for col in columns:
                    col_name = col[0]
                    col_type = col[1]
                    
                    col_icon = '  '
                    if col_name in pk_cols:
                        col_icon = '🔑 '
                    elif any(fk['column'] == col_name and fk['table'] == table for fk in self.foreign_keys):
                        col_icon = '🔗 '
                    
                    self.tables_tree.insert(table_id, 'end', 
                                            text=f'{col_icon}{col_name}',
                                            values=(col_type,))
    
    def populate_fk_list(self):
        """Populate the foreign keys list."""
        self.fk_list.delete(0, tk.END)
        
        for fk in self.foreign_keys:
            text = f"{fk['schema']}.{fk['table']}.{fk['column']} → {fk['ref_schema']}.{fk['ref_table']}.{fk['ref_column']}"
            self.fk_list.insert(tk.END, text)
    
    def on_table_select(self, event):
        """Handle table selection in tree view."""
        selection = self.tables_tree.selection()
        if not selection:
            return
        
        item = selection[0]
        item_type = self.tables_tree.item(item, 'values')[0] if self.tables_tree.item(item, 'values') else ''
        
        if item_type != 'TABLE':
            return
        
        tags = self.tables_tree.item(item, 'tags')
        if tags:
            self.selected_table = tags[0]  # schema.table
            self.update_relationship_lists()
    
    def update_relationship_lists(self):
        """Update incoming and outgoing relationship lists for selected table."""
        self.incoming_list.delete(0, tk.END)
        self.outgoing_list.delete(0, tk.END)
        
        if not self.selected_table:
            return
        
        parts = self.selected_table.split('.')
        if len(parts) != 2:
            return
        
        schema, table = parts
        
        # Outgoing: this table.column -> other table
        for fk in self.foreign_keys:
            if fk['table'] == table and fk['schema'] == schema:
                text = f"{fk['column']} → {fk['ref_table']}.{fk['ref_column']}"
                self.outgoing_list.insert(tk.END, text)
        
        # Incoming: other table.column -> this table
        for fk in self.foreign_keys:
            if fk['ref_table'] == table and fk['ref_schema'] == schema:
                text = f"{fk['table']}.{fk['column']} → {fk['ref_column']}"
                self.incoming_list.insert(tk.END, text)
    
    def apply_filter(self):
        """Apply schema and text filters."""
        self.populate_tree()
        if self.view_mode.get() == 'diagram':
            self.draw_diagram()
    
    def draw_diagram(self):
        """Draw the ER-style diagram with boxes and arrows."""
        self.canvas.delete('all')
        
        if not self.tables:
            self.canvas.create_text(400, 250, text="No tables loaded. Connect to database.", 
                                    font=('Segoe UI', 12), fill='gray')
            return
        
        # Filter tables
        filter_schema = self.filter_schema.get()
        filter_text = self.filter_text.get().lower()
        
        filtered_tables = []
        for (schema, table) in self.tables.keys():
            if filter_schema != 'All' and schema != filter_schema:
                continue
            if filter_text and filter_text not in table.lower():
                continue
            filtered_tables.append((schema, table))
        
        if not filtered_tables:
            self.canvas.create_text(400, 250, text="No tables match filter", 
                                    font=('Segoe UI', 12), fill='gray')
            return
        
        # Calculate positions in a grid
        cols = max(3, int(len(filtered_tables) ** 0.5))
        box_width = 150
        box_height = 80
        padding = 50
        
        self.table_positions = {}
        self.table_rects = {}
        
        for i, (schema, table) in enumerate(filtered_tables):
            col = i % cols
            row = i // cols
            x = padding + col * (box_width + padding)
            y = padding + row * (box_height + padding)
            
            self.table_positions[f"{schema}.{table}"] = (x + box_width//2, y + box_height//2)
            
            # Determine color based on relationships
            has_pk = (schema, table) in self.primary_keys
            has_fk = any(fk['table'] == table and fk['schema'] == schema for fk in self.foreign_keys)
            is_referenced = any(fk['ref_table'] == table and fk['ref_schema'] == schema for fk in self.foreign_keys)
            
            fill_color = '#e8f4fd'  # Default light blue
            if is_referenced and has_fk:
                fill_color = '#fef3cd'  # Yellow - both
            elif is_referenced:
                fill_color = '#d4edda'  # Green - referenced
            elif has_fk:
                fill_color = '#f8d7da'  # Red - has FK
            
            # Draw box
            rect = self.canvas.create_rectangle(x, y, x + box_width, y + box_height,
                                                 fill=fill_color, outline='#333', width=2)
            self.table_rects[f"{schema}.{table}"] = rect
            
            # Draw table name
            display_name = table if len(table) < 18 else table[:15] + '...'
            self.canvas.create_text(x + box_width//2, y + 20, text=display_name,
                                    font=('Segoe UI', 10, 'bold'))
            
            # Draw schema name
            self.canvas.create_text(x + box_width//2, y + 40, text=f"[{schema}]",
                                    font=('Segoe UI', 8), fill='gray')
            
            # Draw PK/FK indicators
            indicators = []
            if has_pk:
                indicators.append('🔑')
            if has_fk:
                indicators.append('→')
            if is_referenced:
                indicators.append('←')
            
            if indicators:
                self.canvas.create_text(x + box_width//2, y + 60, text=' '.join(indicators),
                                        font=('Segoe UI', 10))
        
        # Draw arrows for FKs
        for fk in self.foreign_keys:
            from_key = f"{fk['schema']}.{fk['table']}"
            to_key = f"{fk['ref_schema']}.{fk['ref_table']}"
            
            if from_key in self.table_positions and to_key in self.table_positions:
                x1, y1 = self.table_positions[from_key]
                x2, y2 = self.table_positions[to_key]
                
                self.canvas.create_line(x1, y1, x2, y2, 
                                         arrow=tk.LAST, width=2, fill='#007bff',
                                         smooth=True)
        
        # Update scroll region
        self.canvas.config(scrollregion=self.canvas.bbox('all'))
    
    def on_canvas_click(self, event):
        """Handle click on diagram canvas."""
        # Find clicked table
        x = self.canvas.canvasx(event.x)
        y = self.canvas.canvasy(event.y)
        
        for table_name, rect_id in self.table_rects.items():
            coords = self.canvas.coords(rect_id)
            if coords[0] <= x <= coords[2] and coords[1] <= y <= coords[3]:
                self.selected_table = table_name
                self.update_relationship_lists()
                self.highlight_table(table_name)
                break
    
    def on_canvas_drag(self, event):
        """Allow dragging tables in diagram view."""
        # TODO: Implement drag-and-drop for tables
        pass
    
    def highlight_table(self, table_name):
        """Highlight a table and its relationships in the diagram."""
        # Reset all colors first
        for name, rect_id in self.table_rects.items():
            self.canvas.itemconfig(rect_id, outline='#333', width=2)
        
        # Highlight selected
        if table_name in self.table_rects:
            self.canvas.itemconfig(self.table_rects[table_name], outline='#007bff', width=4)
    
    def add_foreign_key(self):
        """Add a new foreign key relationship."""
        if not self.db_connector:
            messagebox.showwarning("No Connection", "Connect to database first")
            return
        
        # Simple dialog for FK creation
        dialog = ForeignKeyDialog(self.parent, self.tables, title="Add Foreign Key")
        if dialog.result:
            try:
                fk = dialog.result
                cursor = self.db_connector.connection.cursor()
                
                db_type = type(self.db_connector).__name__.lower()
                
                if 'postgres' in db_type:
                    sql = f'''ALTER TABLE "{fk['schema']}"."{fk['table']}" 
                              ADD CONSTRAINT "fk_{fk['table']}_{fk['column']}" 
                              FOREIGN KEY ("{fk['column']}") 
                              REFERENCES "{fk['ref_schema']}"."{fk['ref_table']}"("{fk['ref_column']}")'''
                elif 'mssql' in db_type:
                    sql = f'''ALTER TABLE [{fk['schema']}].[{fk['table']}] 
                              ADD CONSTRAINT [fk_{fk['table']}_{fk['column']}] 
                              FOREIGN KEY ([{fk['column']}]) 
                              REFERENCES [{fk['ref_schema']}].[{fk['ref_table']}]([{fk['ref_column']}])'''
                else:
                    sql = f'''ALTER TABLE `{fk['table']}` 
                              ADD CONSTRAINT `fk_{fk['table']}_{fk['column']}` 
                              FOREIGN KEY (`{fk['column']}`) 
                              REFERENCES `{fk['ref_table']}`(`{fk['ref_column']}`)'''
                
                cursor.execute(sql)
                self.db_connector.connection.commit()
                
                self.log(f"[Relationships] Created FK: {fk['table']}.{fk['column']} → {fk['ref_table']}.{fk['ref_column']}", 'success')
                self.refresh_data()
                
            except Exception as e:
                messagebox.showerror("Error", f"Failed to create FK: {e}")
                self.log(f"[Relationships] Error creating FK: {e}", 'error')
    
    def edit_foreign_key(self):
        """Edit an existing foreign key."""
        selection = self.fk_list.curselection()
        if not selection:
            messagebox.showinfo("Select FK", "Please select a foreign key to edit")
            return
        
        idx = selection[0]
        fk = self.foreign_keys[idx]
        
        # For editing, we drop and recreate
        if messagebox.askyesno("Edit FK", f"To edit, the FK will be dropped and recreated.\n\nProceed?"):
            self.delete_foreign_key(confirm=False)
            self.add_foreign_key()
    
    def delete_foreign_key(self, confirm=True):
        """Delete a foreign key relationship."""
        selection = self.fk_list.curselection()
        if not selection:
            messagebox.showinfo("Select FK", "Please select a foreign key to delete")
            return
        
        idx = selection[0]
        fk = self.foreign_keys[idx]
        
        if confirm and not messagebox.askyesno("Confirm Delete", 
                f"Delete FK: {fk['constraint_name']}?\n\n{fk['table']}.{fk['column']} → {fk['ref_table']}.{fk['ref_column']}"):
            return
        
        try:
            cursor = self.db_connector.connection.cursor()
            
            db_type = type(self.db_connector).__name__.lower()
            
            if 'postgres' in db_type:
                sql = f'ALTER TABLE "{fk["schema"]}"."{fk["table"]}" DROP CONSTRAINT "{fk["constraint_name"]}"'
            elif 'mssql' in db_type:
                sql = f'ALTER TABLE [{fk["schema"]}].[{fk["table"]}] DROP CONSTRAINT [{fk["constraint_name"]}]'
            else:
                sql = f'ALTER TABLE `{fk["table"]}` DROP FOREIGN KEY `{fk["constraint_name"]}`'
            
            cursor.execute(sql)
            self.db_connector.connection.commit()
            
            self.log(f"[Relationships] Deleted FK: {fk['constraint_name']}", 'success')
            self.refresh_data()
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to delete FK: {e}")
            self.log(f"[Relationships] Error deleting FK: {e}", 'error')
    
    def preview_data(self):
        """Show sample data from selected FK relationship."""
        selection = self.fk_list.curselection()
        if not selection:
            messagebox.showinfo("Select FK", "Please select a foreign key to preview data")
            return
        
        idx = selection[0]
        fk = self.foreign_keys[idx]
        
        try:
            cursor = self.db_connector.connection.cursor()
            
            # Get sample data from source table
            db_type = type(self.db_connector).__name__.lower()
            
            if 'postgres' in db_type:
                sql1 = f'SELECT "{fk["column"]}" FROM "{fk["schema"]}"."{fk["table"]}" LIMIT 5'
                sql2 = f'SELECT "{fk["ref_column"]}" FROM "{fk["ref_schema"]}"."{fk["ref_table"]}" LIMIT 5'
            elif 'mssql' in db_type:
                sql1 = f'SELECT TOP 5 [{fk["column"]}] FROM [{fk["schema"]}].[{fk["table"]}]'
                sql2 = f'SELECT TOP 5 [{fk["ref_column"]}] FROM [{fk["ref_schema"]}].[{fk["ref_table"]}]'
            else:
                sql1 = f'SELECT `{fk["column"]}` FROM `{fk["table"]}` LIMIT 5'
                sql2 = f'SELECT `{fk["ref_column"]}` FROM `{fk["ref_table"]}` LIMIT 5'
            
            cursor.execute(sql1)
            source_data = [str(row[0]) for row in cursor.fetchall()]
            
            cursor.execute(sql2)
            ref_data = [str(row[0]) for row in cursor.fetchall()]
            
            # Show preview dialog
            preview_text = f"📋 {fk['table']}.{fk['column']}:\n  " + ', '.join(source_data) + "\n\n"
            preview_text += f"🔗 {fk['ref_table']}.{fk['ref_column']}:\n  " + ', '.join(ref_data)
            
            messagebox.showinfo("Data Preview", preview_text)
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to preview data: {e}")


class ForeignKeyDialog(simpledialog.Dialog):
    """Dialog for creating a new foreign key."""
    
    def __init__(self, parent, tables, title="Add Foreign Key"):
        self.tables = tables
        self.result = None
        super().__init__(parent, title=title)
    
    def body(self, master):
        """Create dialog body."""
        # Source table
        ttk.Label(master, text="Source Table:").grid(row=0, column=0, sticky='w', pady=2)
        self.source_var = tk.StringVar()
        table_list = [f"{s}.{t}" for (s, t) in self.tables.keys()]
        self.source_combo = ttk.Combobox(master, textvariable=self.source_var, 
                                          values=table_list, width=30)
        self.source_combo.grid(row=0, column=1, pady=2)
        self.source_combo.bind('<<ComboboxSelected>>', self.on_source_select)
        
        # Source column
        ttk.Label(master, text="Source Column:").grid(row=1, column=0, sticky='w', pady=2)
        self.source_col_var = tk.StringVar()
        self.source_col_combo = ttk.Combobox(master, textvariable=self.source_col_var, width=30)
        self.source_col_combo.grid(row=1, column=1, pady=2)
        
        # Reference table
        ttk.Label(master, text="Reference Table:").grid(row=2, column=0, sticky='w', pady=2)
        self.ref_var = tk.StringVar()
        self.ref_combo = ttk.Combobox(master, textvariable=self.ref_var, 
                                       values=table_list, width=30)
        self.ref_combo.grid(row=2, column=1, pady=2)
        self.ref_combo.bind('<<ComboboxSelected>>', self.on_ref_select)
        
        # Reference column
        ttk.Label(master, text="Reference Column:").grid(row=3, column=0, sticky='w', pady=2)
        self.ref_col_var = tk.StringVar()
        self.ref_col_combo = ttk.Combobox(master, textvariable=self.ref_col_var, width=30)
        self.ref_col_combo.grid(row=3, column=1, pady=2)
        
        return self.source_combo
    
    def on_source_select(self, event):
        """Update source column list when source table is selected."""
        table_full = self.source_var.get()
        if '.' in table_full:
            schema, table = table_full.split('.', 1)
            columns = self.tables.get((schema, table), [])
            self.source_col_combo['values'] = [c[0] for c in columns]
    
    def on_ref_select(self, event):
        """Update reference column list when reference table is selected."""
        table_full = self.ref_var.get()
        if '.' in table_full:
            schema, table = table_full.split('.', 1)
            columns = self.tables.get((schema, table), [])
            self.ref_col_combo['values'] = [c[0] for c in columns]
    
    def apply(self):
        """Return the FK definition."""
        source_full = self.source_var.get()
        ref_full = self.ref_var.get()
        
        if '.' in source_full and '.' in ref_full:
            src_schema, src_table = source_full.split('.', 1)
            ref_schema, ref_table = ref_full.split('.', 1)
            
            self.result = {
                'schema': src_schema,
                'table': src_table,
                'column': self.source_col_var.get(),
                'ref_schema': ref_schema,
                'ref_table': ref_table,
                'ref_column': self.ref_col_var.get()
            }
