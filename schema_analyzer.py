"""
Schema Analyzer Module for UniversalDBMigrator v13
Detects table prefixes and suggests schema organization.
"""

import re
from collections import defaultdict


class SchemaAnalyzer:
    """Analyzes table names to detect prefixes and suggest schema organization."""
    
    # Common prefix mappings
    DEFAULT_MAPPINGS = {
        'bank': 'accounting',
        'balance': 'accounting',
        'balance_sheet': 'accounting',
        'invoice': 'accounting',
        'payment': 'accounting',
        'transaction': 'accounting',
        'ledger': 'accounting',
        'account': 'accounting',
        
        'employee': 'hr',
        'salary': 'hr',
        'attendance': 'hr',
        'leave': 'hr',
        'department': 'hr',
        'designation': 'hr',
        'shift': 'hr',
        'holiday': 'hr',
        'payroll': 'hr',
        
        'user': 'auth',
        'role': 'auth',
        'permission': 'auth',
        'auth': 'auth',
        'login': 'auth',
        'session': 'auth',
        'token': 'auth',
        'oauth': 'auth',
        
        'product': 'inventory',
        'stock': 'inventory',
        'warehouse': 'inventory',
        'inventory': 'inventory',
        'item': 'inventory',
        'category': 'inventory',
        
        'order': 'sales',
        'sale': 'sales',
        'customer': 'sales',
        'cart': 'sales',
        'pos': 'sales',
        'discount': 'sales',
        
        'vendor': 'purchasing',
        'supplier': 'purchasing',
        'purchase': 'purchasing',
        
        'report': 'reports',
        'log': 'logs',
        'audit': 'logs',
        
        'setting': 'config',
        'config': 'config',
        'option': 'config',
        'preference': 'config',
        
        'migration': 'system',
        'job': 'system',
        'queue': 'system',
        'cache': 'system',
        'failed_job': 'system',
    }
    
    def __init__(self, custom_mappings=None):
        """
        Initialize the schema analyzer.
        
        Args:
            custom_mappings: Optional dict of prefix -> schema name mappings
        """
        self.mappings = self.DEFAULT_MAPPINGS.copy()
        if custom_mappings:
            self.mappings.update(custom_mappings)
    
    def analyze_tables(self, tables):
        """
        Analyze a list of tables and suggest schema organization.
        Uses SMART PREFIX DETECTION - finds ANY common prefix patterns!
        
        Args:
            tables: List of (schema, table_name) tuples
            
        Returns:
            dict: Schema suggestions
        """
        suggestions = defaultdict(lambda: {'tables': [], 'prefix': None})
        
        # STEP 1: Auto-detect ALL prefixes from table names
        prefix_groups = defaultdict(list)
        
        for schema, table in tables:
            table_lower = table.lower()
            
            # Strategy 1: Underscore-separated prefix (most common)
            if '_' in table:
                parts = table.split('_')
                prefix = parts[0].lower()
                if len(prefix) >= 2:  # At least 2 chars
                    prefix_groups[prefix].append((schema, table))
                    continue
            
            # Strategy 2: CamelCase prefix detection
            import re
            camel_match = re.match(r'^([A-Z][a-z]+)', table)
            if camel_match:
                prefix = camel_match.group(1).lower()
                if len(prefix) >= 3:
                    prefix_groups[prefix].append((schema, table))
                    continue
            
            # No prefix detected - goes to public
            prefix_groups['_no_prefix_'].append((schema, table))
        
        # STEP 2: Assign schemas based on prefix groups
        for prefix, table_list in prefix_groups.items():
            if prefix == '_no_prefix_':
                # Unmatched tables go to 'public'
                for schema, table in table_list:
                    suggestions['public']['tables'].append((schema, table))
                suggestions['public']['prefix'] = None
            elif len(table_list) >= 2:
                # Groups with 2+ tables get their own schema
                # First check if we have a known mapping
                schema_name = self.suggest_schema_name(prefix)
                for schema, table in table_list:
                    suggestions[schema_name]['tables'].append((schema, table))
                if not suggestions[schema_name]['prefix']:
                    suggestions[schema_name]['prefix'] = prefix
            else:
                # Single table with prefix - check known mappings
                schema, table = table_list[0]
                table_lower = table.lower()
                matched = False
                
                # Check all known mappings
                for known_prefix, target_schema in self.mappings.items():
                    if table_lower.startswith(known_prefix):
                        suggestions[target_schema]['tables'].append((schema, table))
                        if not suggestions[target_schema]['prefix']:
                            suggestions[target_schema]['prefix'] = known_prefix
                        matched = True
                        break
                
                if not matched:
                    # Single unmatched table goes to public
                    suggestions['public']['tables'].append((schema, table))
                    suggestions['public']['prefix'] = None
        
        # STEP 3: Merge small groups (less than 2 tables) into appropriate schemas
        small_groups = []
        for schema_name, info in list(suggestions.items()):
            if len(info['tables']) == 1 and schema_name != 'public':
                small_groups.extend(info['tables'])
                del suggestions[schema_name]
        
        if small_groups:
            suggestions['public']['tables'].extend(small_groups)
        
        return dict(suggestions)
    
    def detect_prefixes(self, tables, min_count=2):
        """
        Auto-detect common prefixes from table names.
        
        Args:
            tables: List of (schema, table_name) tuples
            min_count: Minimum number of tables with same prefix to consider
            
        Returns:
            dict: Detected prefixes with counts
                {
                    'prefix': ['table1', 'table2', ...]
                }
        """
        prefix_tables = defaultdict(list)
        
        for schema, table in tables:
            # Try different prefix detection strategies
            
            # Strategy 1: Split by underscore, take first part
            if '_' in table:
                parts = table.split('_')
                prefix = parts[0].lower()
                if len(prefix) >= 3:  # Minimum 3 chars for prefix
                    prefix_tables[prefix].append(table)
            
            # Strategy 2: Detect plural forms (e.g., "employees" -> "employee")
            if table.endswith('s') and not table.endswith('ss'):
                prefix_tables[table[:-1].lower()].append(table)
        
        # Filter by minimum count
        return {k: v for k, v in prefix_tables.items() if len(v) >= min_count}
    
    def suggest_schema_name(self, prefix):
        """
        Suggest a schema name for a given prefix.
        
        Args:
            prefix: The detected prefix
            
        Returns:
            str: Suggested schema name
        """
        # First check known mappings
        if prefix.lower() in self.mappings:
            return self.mappings[prefix.lower()]
        
        # Check partial matches
        for known_prefix, schema in self.mappings.items():
            if prefix.lower().startswith(known_prefix) or known_prefix.startswith(prefix.lower()):
                return schema
        
        # Default: use the prefix itself as schema name
        return prefix.lower()
    
    def get_migration_plan(self, tables):
        """
        Generate a complete migration plan with schema assignments.
        
        Args:
            tables: List of (schema, table_name) tuples
            
        Returns:
            list: List of (original_schema, table_name, target_schema) tuples
        """
        suggestions = self.analyze_tables(tables)
        plan = []
        
        for target_schema, info in suggestions.items():
            for original_schema, table in info['tables']:
                plan.append((original_schema, table, target_schema))
        
        return plan
    
    def generate_sql(self, plan, db_type='postgresql'):
        """
        Generate SQL statements to create schemas and move tables.
        
        Args:
            plan: Migration plan from get_migration_plan()
            db_type: Target database type
            
        Returns:
            list: SQL statements
        """
        sql_statements = []
        schemas_created = set()
        
        for original_schema, table, target_schema in plan:
            # Create schema if not exists
            if target_schema not in schemas_created and target_schema != 'public':
                if db_type == 'postgresql':
                    sql_statements.append(f"CREATE SCHEMA IF NOT EXISTS {target_schema};")
                elif db_type == 'mssql':
                    sql_statements.append(f"IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = '{target_schema}') EXEC('CREATE SCHEMA {target_schema}');")
                schemas_created.add(target_schema)
            
            # Move table to new schema (for existing databases)
            if original_schema != target_schema:
                if db_type == 'postgresql':
                    sql_statements.append(f"ALTER TABLE {original_schema}.{table} SET SCHEMA {target_schema};")
                elif db_type == 'mssql':
                    sql_statements.append(f"ALTER SCHEMA {target_schema} TRANSFER {original_schema}.{table};")
        
        return sql_statements


# Test the analyzer
if __name__ == "__main__":
    analyzer = SchemaAnalyzer()
    
    # Sample tables
    test_tables = [
        ('dbo', 'bank_accounts'),
        ('dbo', 'bank_transactions'),
        ('dbo', 'balance_sheet_items'),
        ('dbo', 'employee_records'),
        ('dbo', 'employee_attendance'),
        ('dbo', 'salary_slips'),
        ('dbo', 'user_profiles'),
        ('dbo', 'user_roles'),
        ('dbo', 'role_permissions'),
        ('dbo', 'products'),
        ('dbo', 'orders'),
        ('dbo', 'migrations'),
        ('dbo', 'settings'),
    ]
    
    print("=== Schema Analysis ===")
    suggestions = analyzer.analyze_tables(test_tables)
    for schema, info in suggestions.items():
        print(f"\n{schema}:")
        for orig, table in info['tables']:
            print(f"  - {table}")
    
    print("\n=== Migration Plan ===")
    plan = analyzer.get_migration_plan(test_tables)
    for orig, table, target in plan:
        print(f"  {orig}.{table} -> {target}.{table}")
    
    print("\n=== Generated SQL ===")
    sql = analyzer.generate_sql(plan, 'postgresql')
    for stmt in sql:
        print(f"  {stmt}")
