"""
Database Connectors Module
Provides abstract base class and implementations for various database connections.
Supports: PostgreSQL, MSSQL, MySQL, MariaDB, SQLite3, Oracle (optional), MongoDB (optional)
"""

import os
import subprocess
import shutil
from abc import ABC, abstractmethod
from datetime import datetime


class DatabaseConnector(ABC):
    """Abstract base class for database connectors"""
    
    def __init__(self, config: dict):
        self.config = config
        self.connection = None
    
    @abstractmethod
    def connect(self):
        """Establish connection to database"""
        pass
    
    @abstractmethod
    def close(self):
        """Close database connection"""
        pass
    
    @abstractmethod
    def get_tables(self) -> list:
        """Get list of tables in database"""
        pass
    
    @abstractmethod
    def get_columns(self, table: str) -> list:
        """Get column definitions for a table"""
        pass
    
    @abstractmethod
    def get_data(self, table: str) -> list:
        """Get all data from a table"""
        pass
    
    @abstractmethod
    def create_table(self, table: str, columns: list):
        """Create a table with given columns"""
        pass
    
    @abstractmethod
    def insert_data(self, table: str, columns: list, rows: list):
        """Insert data into a table"""
        pass
    
    @abstractmethod
    def create_backup(self, backup_path: str) -> bool:
        """Create a backup of the database"""
        pass
    
    @abstractmethod
    def get_db_type(self) -> str:
        """Return database type identifier"""
        pass
    
    # Advanced migration methods (with default implementations)
    def get_primary_keys(self, table: str, schema: str = None) -> list:
        """Get primary key columns for a table. Returns list of column names."""
        return []
    
    def get_foreign_keys(self, table: str, schema: str = None) -> list:
        """Get foreign keys for a table. Returns list of dicts with:
        {column, ref_table, ref_column, constraint_name}"""
        return []
    
    def get_indexes(self, table: str, schema: str = None) -> list:
        """Get indexes for a table. Returns list of dicts with:
        {name, columns, unique}"""
        return []
    
    def get_unique_constraints(self, table: str, schema: str = None) -> list:
        """Get unique constraints. Returns list of dicts with:
        {name, columns}"""
        return []
    
    def get_views(self) -> list:
        """Get all views. Returns list of dicts with:
        {name, definition}"""
        return []
    
    def get_stored_procedures(self) -> list:
        """Get stored procedures. Returns list of dicts with:
        {name, definition}"""
        return []
    
    def create_primary_key(self, table: str, columns: list, schema: str = None):
        """Create primary key on table"""
        pass
    
    def create_foreign_key(self, table: str, column: str, ref_table: str, 
                          ref_column: str, constraint_name: str = None, schema: str = None):
        """Create foreign key constraint"""
        pass
    
    def create_index(self, table: str, columns: list, name: str = None, 
                    unique: bool = False, schema: str = None):
        """Create index on table"""
        pass
    
    def create_view(self, name: str, definition: str, schema: str = None):
        """Create a view"""
        pass


class PostgreSQLConnector(DatabaseConnector):
    """PostgreSQL database connector"""
    
    def get_db_type(self) -> str:
        return 'postgresql'
    
    def connect(self):
        import psycopg2
        from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
        
        # First check if database exists, create if needed
        root_conn = psycopg2.connect(
            host=self.config['host'],
            port=self.config.get('port', 5432),
            user=self.config['user'],
            password=self.config['password'],
            database='postgres'
        )
        root_conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cur = root_conn.cursor()
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (self.config['database'],))
        if not cur.fetchone():
            from psycopg2 import sql
            cur.execute(sql.SQL("CREATE DATABASE {}").format(
                sql.Identifier(self.config['database'])
            ))
        cur.close()
        root_conn.close()
        
        # Now connect to target database
        self.connection = psycopg2.connect(
            host=self.config['host'],
            port=self.config.get('port', 5432),
            user=self.config['user'],
            password=self.config['password'],
            database=self.config['database']
        )
        return self.connection
    
    def close(self):
        if self.connection:
            self.connection.close()
    
    def get_tables(self) -> list:
        cur = self.connection.cursor()
        cur.execute("""
            SELECT table_schema, table_name 
            FROM information_schema.tables 
            WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
            AND table_type = 'BASE TABLE'
            ORDER BY table_schema, table_name
        """)
        return cur.fetchall()
    
    def get_columns(self, table: str, schema: str = 'public') -> list:
        cur = self.connection.cursor()
        cur.execute("""
            SELECT column_name, data_type, character_maximum_length,
                   numeric_precision, numeric_scale, is_nullable
            FROM information_schema.columns
            WHERE table_schema = %s AND table_name = %s
            ORDER BY ordinal_position
        """, (schema, table))
        return cur.fetchall()
    
    def get_data(self, table: str, schema: str = 'public') -> list:
        cur = self.connection.cursor()
        cur.execute(f'SELECT * FROM "{schema}"."{table}"')
        return cur.fetchall()
    
    def create_table(self, table: str, columns: list, schema: str = 'public'):
        cur = self.connection.cursor()
        
        # Create schema if needed
        if schema != 'public':
            cur.execute(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')
        
        # Drop existing table
        full_name = f'"{schema}"."{table}"'
        cur.execute(f"DROP TABLE IF EXISTS {full_name} CASCADE")
        
        # Create table
        col_defs = [f'"{c["name"]}" {c["type"]}' for c in columns]
        cur.execute(f"CREATE TABLE {full_name} ({', '.join(col_defs)})")
        self.connection.commit()
    
    def insert_data(self, table: str, columns: list, rows: list, schema: str = 'public'):
        if not rows:
            return
        cur = self.connection.cursor()
        full_name = f'"{schema}"."{table}"'
        col_names = ', '.join([f'"{c["name"]}"' for c in columns])
        placeholders = ', '.join(['%s'] * len(columns))
        
        batch_size = 1000
        for i in range(0, len(rows), batch_size):
            batch = [tuple(row) for row in rows[i:i+batch_size]]
            cur.executemany(
                f"INSERT INTO {full_name} ({col_names}) VALUES ({placeholders})",
                batch
            )
        self.connection.commit()
    
    def create_backup(self, backup_path: str) -> bool:
        try:
            env = os.environ.copy()
            env['PGPASSWORD'] = self.config['password']
            
            cmd = [
                'pg_dump',
                '-h', self.config['host'],
                '-p', str(self.config.get('port', 5432)),
                '-U', self.config['user'],
                '-Fc',  # Custom format
                '-f', backup_path,
                self.config['database']
            ]
            subprocess.run(cmd, env=env, check=True, capture_output=True)
            return True
        except Exception as e:
            print(f"Backup failed: {e}")
            return False
    
    # Advanced migration methods for PostgreSQL
    def get_primary_keys(self, table: str, schema: str = 'public') -> list:
        cur = self.connection.cursor()
        cur.execute("""
            SELECT a.attname
            FROM pg_index i
            JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey)
            JOIN pg_class c ON c.oid = i.indrelid
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE i.indisprimary AND c.relname = %s AND n.nspname = %s
        """, (table, schema))
        return [row[0] for row in cur.fetchall()]
    
    def get_foreign_keys(self, table: str, schema: str = 'public') -> list:
        cur = self.connection.cursor()
        cur.execute("""
            SELECT
                kcu.column_name,
                ccu.table_name AS ref_table,
                ccu.column_name AS ref_column,
                tc.constraint_name
            FROM information_schema.table_constraints AS tc
            JOIN information_schema.key_column_usage AS kcu
                ON tc.constraint_name = kcu.constraint_name
            JOIN information_schema.constraint_column_usage AS ccu
                ON ccu.constraint_name = tc.constraint_name
            WHERE tc.constraint_type = 'FOREIGN KEY'
                AND tc.table_name = %s AND tc.table_schema = %s
        """, (table, schema))
        return [{'column': r[0], 'ref_table': r[1], 'ref_column': r[2], 
                 'constraint_name': r[3]} for r in cur.fetchall()]
    
    def get_indexes(self, table: str, schema: str = 'public') -> list:
        cur = self.connection.cursor()
        cur.execute("""
            SELECT indexname, indexdef
            FROM pg_indexes
            WHERE tablename = %s AND schemaname = %s
                AND indexname NOT LIKE '%%_pkey'
        """, (table, schema))
        indexes = []
        for name, definition in cur.fetchall():
            unique = 'UNIQUE' in definition.upper()
            # Extract columns from definition
            cols_match = definition.split('(')[-1].rstrip(')')
            columns = [c.strip().strip('"') for c in cols_match.split(',')]
            indexes.append({'name': name, 'columns': columns, 'unique': unique})
        return indexes
    
    def get_views(self) -> list:
        cur = self.connection.cursor()
        cur.execute("""
            SELECT table_name, view_definition
            FROM information_schema.views
            WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
        """)
        return [{'name': r[0], 'definition': r[1]} for r in cur.fetchall()]
    
    def get_stored_procedures(self) -> list:
        cur = self.connection.cursor()
        cur.execute("""
            SELECT proname, pg_get_functiondef(oid)
            FROM pg_proc
            WHERE pronamespace = (SELECT oid FROM pg_namespace WHERE nspname = 'public')
        """)
        return [{'name': r[0], 'definition': r[1]} for r in cur.fetchall()]
    
    def create_primary_key(self, table: str, columns: list, schema: str = 'public'):
        cur = self.connection.cursor()
        cols = ', '.join([f'"{c}"' for c in columns])
        cur.execute(f'ALTER TABLE "{schema}"."{table}" ADD PRIMARY KEY ({cols})')
        self.connection.commit()
    
    def create_foreign_key(self, table: str, column: str, ref_table: str, 
                          ref_column: str, constraint_name: str = None, schema: str = 'public'):
        cur = self.connection.cursor()
        name = constraint_name or f'fk_{table}_{column}'
        cur.execute(f'''
            ALTER TABLE "{schema}"."{table}" 
            ADD CONSTRAINT "{name}" 
            FOREIGN KEY ("{column}") REFERENCES "{schema}"."{ref_table}"("{ref_column}")
        ''')
        self.connection.commit()
    
    def create_index(self, table: str, columns: list, name: str = None, 
                    unique: bool = False, schema: str = 'public'):
        cur = self.connection.cursor()
        idx_name = name or f'idx_{table}_{"_".join(columns)}'
        cols = ', '.join([f'"{c}"' for c in columns])
        unique_str = 'UNIQUE' if unique else ''
        cur.execute(f'CREATE {unique_str} INDEX "{idx_name}" ON "{schema}"."{table}" ({cols})')
        self.connection.commit()
    
    def create_view(self, name: str, definition: str, schema: str = 'public'):
        cur = self.connection.cursor()
        cur.execute(f'CREATE OR REPLACE VIEW "{schema}"."{name}" AS {definition}')
        self.connection.commit()


class MSSQLConnector(DatabaseConnector):
    """Microsoft SQL Server connector"""
    
    def get_db_type(self) -> str:
        return 'mssql'
    
    def connect(self):
        import pyodbc
        
        conn_str = (
            f"DRIVER={{ODBC Driver 17 for SQL Server}};"
            f"SERVER={self.config['host']};"
            f"DATABASE={self.config['database']};"
        )
        if self.config.get('trusted_connection', False):
            conn_str += "Trusted_Connection=yes;"
        else:
            conn_str += f"UID={self.config['user']};PWD={self.config['password']};"
        
        self.connection = pyodbc.connect(conn_str)
        return self.connection
    
    def close(self):
        if self.connection:
            self.connection.close()
    
    def get_tables(self) -> list:
        cur = self.connection.cursor()
        cur.execute("""
            SELECT TABLE_SCHEMA, TABLE_NAME 
            FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_TYPE = 'BASE TABLE' AND TABLE_SCHEMA != 'sys'
            ORDER BY TABLE_SCHEMA, TABLE_NAME
        """)
        return cur.fetchall()
    
    def get_columns(self, table: str, schema: str = 'dbo') -> list:
        cur = self.connection.cursor()
        cur.execute("""
            SELECT COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH,
                   NUMERIC_PRECISION, NUMERIC_SCALE, IS_NULLABLE
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?
            ORDER BY ORDINAL_POSITION
        """, (schema, table))
        return cur.fetchall()
    
    def get_data(self, table: str, schema: str = 'dbo') -> list:
        cur = self.connection.cursor()
        cur.execute(f"SELECT * FROM [{schema}].[{table}]")
        return cur.fetchall()
    
    def create_table(self, table: str, columns: list, schema: str = 'dbo'):
        cur = self.connection.cursor()
        
        # Create schema if needed
        if schema != 'dbo':
            try:
                cur.execute(f"CREATE SCHEMA [{schema}]")
                self.connection.commit()
            except:
                pass
        
        # Drop existing table
        full_name = f"[{schema}].[{table}]"
        try:
            cur.execute(f"DROP TABLE {full_name}")
            self.connection.commit()
        except:
            pass
        
        # Create table
        col_defs = [f'[{c["name"]}] {c["type"]}' for c in columns]
        cur.execute(f"CREATE TABLE {full_name} ({', '.join(col_defs)})")
        self.connection.commit()
    
    def insert_data(self, table: str, columns: list, rows: list, schema: str = 'dbo'):
        if not rows:
            return
        cur = self.connection.cursor()
        full_name = f"[{schema}].[{table}]"
        col_names = ', '.join([f'[{c["name"]}]' for c in columns])
        placeholders = ', '.join(['?'] * len(columns))
        
        batch_size = 1000
        for i in range(0, len(rows), batch_size):
            batch = [tuple(row) for row in rows[i:i+batch_size]]
            cur.executemany(
                f"INSERT INTO {full_name} ({col_names}) VALUES ({placeholders})",
                batch
            )
        self.connection.commit()
    
    def create_backup(self, backup_path: str) -> bool:
        try:
            cur = self.connection.cursor()
            cur.execute(f"BACKUP DATABASE [{self.config['database']}] TO DISK = ?", (backup_path,))
            self.connection.commit()
            return True
        except Exception as e:
            print(f"Backup failed: {e}")
            return False
    
    # Advanced migration methods for MSSQL
    def get_primary_keys(self, table: str, schema: str = 'dbo') -> list:
        cur = self.connection.cursor()
        cur.execute("""
            SELECT c.COLUMN_NAME
            FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS tc
            JOIN INFORMATION_SCHEMA.CONSTRAINT_COLUMN_USAGE c
                ON tc.CONSTRAINT_NAME = c.CONSTRAINT_NAME
            WHERE tc.CONSTRAINT_TYPE = 'PRIMARY KEY'
                AND tc.TABLE_NAME = ? AND tc.TABLE_SCHEMA = ?
        """, (table, schema))
        return [row[0] for row in cur.fetchall()]
    
    def get_foreign_keys(self, table: str, schema: str = 'dbo') -> list:
        cur = self.connection.cursor()
        cur.execute("""
            SELECT 
                COL_NAME(fkc.parent_object_id, fkc.parent_column_id) AS column_name,
                OBJECT_NAME(fkc.referenced_object_id) AS ref_table,
                COL_NAME(fkc.referenced_object_id, fkc.referenced_column_id) AS ref_column,
                fk.name AS constraint_name
            FROM sys.foreign_keys fk
            JOIN sys.foreign_key_columns fkc ON fk.object_id = fkc.constraint_object_id
            WHERE OBJECT_NAME(fk.parent_object_id) = ?
                AND SCHEMA_NAME(fk.schema_id) = ?
        """, (table, schema))
        return [{'column': r[0], 'ref_table': r[1], 'ref_column': r[2], 
                 'constraint_name': r[3]} for r in cur.fetchall()]
    
    def get_indexes(self, table: str, schema: str = 'dbo') -> list:
        cur = self.connection.cursor()
        cur.execute("""
            SELECT i.name, i.is_unique, STRING_AGG(c.name, ',') WITHIN GROUP (ORDER BY ic.key_ordinal)
            FROM sys.indexes i
            JOIN sys.index_columns ic ON i.object_id = ic.object_id AND i.index_id = ic.index_id
            JOIN sys.columns c ON ic.object_id = c.object_id AND ic.column_id = c.column_id
            WHERE OBJECT_NAME(i.object_id) = ?
                AND SCHEMA_NAME((SELECT schema_id FROM sys.objects WHERE object_id = i.object_id)) = ?
                AND i.is_primary_key = 0 AND i.type > 0
            GROUP BY i.name, i.is_unique
        """, (table, schema))
        return [{'name': r[0], 'columns': r[2].split(','), 'unique': r[1]} for r in cur.fetchall()]
    
    def get_views(self) -> list:
        cur = self.connection.cursor()
        cur.execute("""
            SELECT TABLE_NAME, VIEW_DEFINITION
            FROM INFORMATION_SCHEMA.VIEWS
            WHERE TABLE_SCHEMA NOT IN ('sys', 'INFORMATION_SCHEMA')
        """)
        return [{'name': r[0], 'definition': r[1]} for r in cur.fetchall()]
    
    def get_stored_procedures(self) -> list:
        cur = self.connection.cursor()
        cur.execute("""
            SELECT ROUTINE_NAME, ROUTINE_DEFINITION
            FROM INFORMATION_SCHEMA.ROUTINES
            WHERE ROUTINE_TYPE = 'PROCEDURE' AND ROUTINE_SCHEMA NOT IN ('sys')
        """)
        return [{'name': r[0], 'definition': r[1]} for r in cur.fetchall()]
    
    def create_primary_key(self, table: str, columns: list, schema: str = 'dbo'):
        cur = self.connection.cursor()
        cols = ', '.join([f'[{c}]' for c in columns])
        cur.execute(f'ALTER TABLE [{schema}].[{table}] ADD PRIMARY KEY ({cols})')
        self.connection.commit()
    
    def create_foreign_key(self, table: str, column: str, ref_table: str, 
                          ref_column: str, constraint_name: str = None, schema: str = 'dbo'):
        cur = self.connection.cursor()
        name = constraint_name or f'FK_{table}_{column}'
        cur.execute(f'''
            ALTER TABLE [{schema}].[{table}] 
            ADD CONSTRAINT [{name}] 
            FOREIGN KEY ([{column}]) REFERENCES [{schema}].[{ref_table}]([{ref_column}])
        ''')
        self.connection.commit()
    
    def create_index(self, table: str, columns: list, name: str = None, 
                    unique: bool = False, schema: str = 'dbo'):
        cur = self.connection.cursor()
        idx_name = name or f'IX_{table}_{"_".join(columns)}'
        cols = ', '.join([f'[{c}]' for c in columns])
        unique_str = 'UNIQUE' if unique else ''
        cur.execute(f'CREATE {unique_str} INDEX [{idx_name}] ON [{schema}].[{table}] ({cols})')
        self.connection.commit()
    
    def create_view(self, name: str, definition: str, schema: str = 'dbo'):
        cur = self.connection.cursor()
        # Drop if exists first
        try:
            cur.execute(f'DROP VIEW IF EXISTS [{schema}].[{name}]')
        except:
            pass
        cur.execute(f'CREATE VIEW [{schema}].[{name}] AS {definition}')
        self.connection.commit()


class MySQLConnector(DatabaseConnector):
    """MySQL database connector (also works for MariaDB)"""
    
    def get_db_type(self) -> str:
        return 'mysql'
    
    def connect(self):
        import pymysql
        
        # First create database if needed
        temp_conn = pymysql.connect(
            host=self.config['host'],
            port=self.config.get('port', 3306),
            user=self.config['user'],
            password=self.config['password']
        )
        cur = temp_conn.cursor()
        cur.execute(f"CREATE DATABASE IF NOT EXISTS `{self.config['database']}`")
        temp_conn.close()
        
        # Connect to target database
        self.connection = pymysql.connect(
            host=self.config['host'],
            port=self.config.get('port', 3306),
            user=self.config['user'],
            password=self.config['password'],
            database=self.config['database']
        )
        return self.connection
    
    def close(self):
        if self.connection:
            self.connection.close()
    
    def get_tables(self) -> list:
        cur = self.connection.cursor()
        cur.execute("""
            SELECT TABLE_SCHEMA, TABLE_NAME 
            FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_SCHEMA = %s AND TABLE_TYPE = 'BASE TABLE'
        """, (self.config['database'],))
        return cur.fetchall()
    
    def get_columns(self, table: str, schema: str = None) -> list:
        cur = self.connection.cursor()
        cur.execute("""
            SELECT COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH,
                   NUMERIC_PRECISION, NUMERIC_SCALE, IS_NULLABLE
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
            ORDER BY ORDINAL_POSITION
        """, (self.config['database'], table))
        return cur.fetchall()
    
    def get_data(self, table: str, schema: str = None) -> list:
        cur = self.connection.cursor()
        cur.execute(f"SELECT * FROM `{table}`")
        return cur.fetchall()
    
    def create_table(self, table: str, columns: list, schema: str = None):
        cur = self.connection.cursor()
        
        # Drop existing table
        cur.execute(f"DROP TABLE IF EXISTS `{table}`")
        
        # Create table
        col_defs = [f'`{c["name"]}` {c["type"]}' for c in columns]
        cur.execute(f"CREATE TABLE `{table}` ({', '.join(col_defs)})")
        self.connection.commit()
    
    def insert_data(self, table: str, columns: list, rows: list, schema: str = None):
        if not rows:
            return
        cur = self.connection.cursor()
        col_names = ', '.join([f'`{c["name"]}`' for c in columns])
        placeholders = ', '.join(['%s'] * len(columns))
        
        batch_size = 1000
        for i in range(0, len(rows), batch_size):
            batch = [tuple(row) for row in rows[i:i+batch_size]]
            cur.executemany(
                f"INSERT INTO `{table}` ({col_names}) VALUES ({placeholders})",
                batch
            )
        self.connection.commit()
    
    def create_backup(self, backup_path: str) -> bool:
        try:
            cmd = [
                'mysqldump',
                '-h', self.config['host'],
                '-P', str(self.config.get('port', 3306)),
                '-u', self.config['user'],
                f"-p{self.config['password']}",
                self.config['database']
            ]
            with open(backup_path, 'w') as f:
                subprocess.run(cmd, stdout=f, check=True, capture_output=False)
            return True
        except Exception as e:
            print(f"Backup failed: {e}")
            return False
    
    # Advanced migration methods for MySQL
    def get_primary_keys(self, table: str, schema: str = None) -> list:
        cur = self.connection.cursor()
        cur.execute(f"SHOW KEYS FROM `{table}` WHERE Key_name = 'PRIMARY'")
        return [row[4] for row in cur.fetchall()]  # Column_name is index 4
    
    def get_foreign_keys(self, table: str, schema: str = None) -> list:
        cur = self.connection.cursor()
        cur.execute("""
            SELECT COLUMN_NAME, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME, CONSTRAINT_NAME
            FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND REFERENCED_TABLE_NAME IS NOT NULL
        """, (self.config['database'], table))
        return [{'column': r[0], 'ref_table': r[1], 'ref_column': r[2], 
                 'constraint_name': r[3]} for r in cur.fetchall()]
    
    def get_indexes(self, table: str, schema: str = None) -> list:
        cur = self.connection.cursor()
        cur.execute(f"SHOW INDEX FROM `{table}` WHERE Key_name != 'PRIMARY'")
        # Group by index name
        index_map = {}
        for row in cur.fetchall():
            name = row[2]  # Key_name
            col = row[4]   # Column_name
            unique = not row[1]  # Non_unique (0 = unique)
            if name not in index_map:
                index_map[name] = {'name': name, 'columns': [], 'unique': unique}
            index_map[name]['columns'].append(col)
        return list(index_map.values())
    
    def get_views(self) -> list:
        cur = self.connection.cursor()
        cur.execute("""
            SELECT TABLE_NAME, VIEW_DEFINITION
            FROM INFORMATION_SCHEMA.VIEWS
            WHERE TABLE_SCHEMA = %s
        """, (self.config['database'],))
        return [{'name': r[0], 'definition': r[1]} for r in cur.fetchall()]
    
    def get_stored_procedures(self) -> list:
        cur = self.connection.cursor()
        cur.execute("""
            SELECT ROUTINE_NAME, ROUTINE_DEFINITION
            FROM INFORMATION_SCHEMA.ROUTINES
            WHERE ROUTINE_SCHEMA = %s AND ROUTINE_TYPE = 'PROCEDURE'
        """, (self.config['database'],))
        return [{'name': r[0], 'definition': r[1]} for r in cur.fetchall()]
    
    def create_primary_key(self, table: str, columns: list, schema: str = None):
        cur = self.connection.cursor()
        cols = ', '.join([f'`{c}`' for c in columns])
        cur.execute(f'ALTER TABLE `{table}` ADD PRIMARY KEY ({cols})')
        self.connection.commit()
    
    def create_foreign_key(self, table: str, column: str, ref_table: str, 
                          ref_column: str, constraint_name: str = None, schema: str = None):
        cur = self.connection.cursor()
        name = constraint_name or f'fk_{table}_{column}'
        cur.execute(f'''
            ALTER TABLE `{table}` 
            ADD CONSTRAINT `{name}` 
            FOREIGN KEY (`{column}`) REFERENCES `{ref_table}`(`{ref_column}`)
        ''')
        self.connection.commit()
    
    def create_index(self, table: str, columns: list, name: str = None, 
                    unique: bool = False, schema: str = None):
        cur = self.connection.cursor()
        idx_name = name or f'idx_{table}_{"_".join(columns)}'
        cols = ', '.join([f'`{c}`' for c in columns])
        unique_str = 'UNIQUE' if unique else ''
        cur.execute(f'CREATE {unique_str} INDEX `{idx_name}` ON `{table}` ({cols})')
        self.connection.commit()
    
    def create_view(self, name: str, definition: str, schema: str = None):
        cur = self.connection.cursor()
        cur.execute(f'CREATE OR REPLACE VIEW `{name}` AS {definition}')
        self.connection.commit()


class MariaDBConnector(MySQLConnector):
    """MariaDB connector (inherits from MySQL)"""
    
    def get_db_type(self) -> str:
        return 'mariadb'


class SQLiteConnector(DatabaseConnector):
    """SQLite database connector"""
    
    def get_db_type(self) -> str:
        return 'sqlite'
    
    def connect(self):
        import sqlite3
        self.connection = sqlite3.connect(self.config['database'])
        return self.connection
    
    def close(self):
        if self.connection:
            self.connection.close()
    
    def get_tables(self) -> list:
        cur = self.connection.cursor()
        cur.execute("""
            SELECT 'main', name FROM sqlite_master 
            WHERE type='table' AND name NOT LIKE 'sqlite_%'
        """)
        return cur.fetchall()
    
    def get_columns(self, table: str, schema: str = 'main') -> list:
        cur = self.connection.cursor()
        cur.execute(f"PRAGMA table_info('{table}')")
        # Returns: cid, name, type, notnull, dflt_value, pk
        rows = cur.fetchall()
        return [(r[1], r[2], None, None, None, 'NO' if r[3] else 'YES') for r in rows]
    
    def get_data(self, table: str, schema: str = 'main') -> list:
        cur = self.connection.cursor()
        cur.execute(f'SELECT * FROM "{table}"')
        return cur.fetchall()
    
    def create_table(self, table: str, columns: list, schema: str = 'main'):
        cur = self.connection.cursor()
        
        # Drop existing table
        cur.execute(f'DROP TABLE IF EXISTS "{table}"')
        
        # Create table
        col_defs = [f'"{c["name"]}" {c["type"]}' for c in columns]
        cur.execute(f'CREATE TABLE "{table}" ({", ".join(col_defs)})')
        self.connection.commit()
    
    def insert_data(self, table: str, columns: list, rows: list, schema: str = 'main'):
        if not rows:
            return
        cur = self.connection.cursor()
        placeholders = ', '.join(['?'] * len(columns))
        
        # Convert unsupported types
        def convert_value(val):
            if val is None:
                return None
            # Handle Decimal
            from decimal import Decimal
            if isinstance(val, Decimal):
                return float(val)
            # Handle datetime objects
            from datetime import datetime, date, time
            if isinstance(val, (datetime, date, time)):
                return str(val)
            # Handle bytes/memoryview
            if isinstance(val, (bytes, memoryview)):
                return bytes(val)
            # Handle UUID
            try:
                import uuid
                if isinstance(val, uuid.UUID):
                    return str(val)
            except:
                pass
            return val
        
        batch_size = 1000
        for i in range(0, len(rows), batch_size):
            # Convert each row's values
            batch = [tuple(convert_value(v) for v in row) for row in rows[i:i+batch_size]]
            cur.executemany(
                f'INSERT INTO "{table}" VALUES ({placeholders})',
                batch
            )
        self.connection.commit()
    
    def create_backup(self, backup_path: str) -> bool:
        try:
            shutil.copy2(self.config['database'], backup_path)
            return True
        except Exception as e:
            print(f"Backup failed: {e}")
            return False


# Oracle connector using oracledb (the new python-oracledb package)
import oracledb

class OracleConnector(DatabaseConnector):
    """Oracle database connector using python-oracledb"""
    
    def get_db_type(self) -> str:
        return 'oracle'
    
    def connect(self):
        # Use thin mode by default (no Oracle Client needed)
        oracledb.init_oracle_client()  # Comment this out for thin mode
        
        dsn = f"{self.config['host']}:{self.config.get('port', 1521)}/{self.config['database']}"
        self.connection = oracledb.connect(
            user=self.config['user'],
            password=self.config['password'],
            dsn=dsn
        )
        return self.connection
    
    def close(self):
        if self.connection:
            self.connection.close()
    
    def get_tables(self) -> list:
        cur = self.connection.cursor()
        cur.execute("SELECT owner, table_name FROM all_tables WHERE owner = :1",
                   (self.config['user'].upper(),))
        return cur.fetchall()
    
    def get_columns(self, table: str, schema: str = None) -> list:
        cur = self.connection.cursor()
        cur.execute("""
            SELECT column_name, data_type, data_length,
                   data_precision, data_scale, nullable
            FROM all_tab_columns
            WHERE owner = :1 AND table_name = :2
            ORDER BY column_id
        """, (schema or self.config['user'].upper(), table.upper()))
        return cur.fetchall()
    
    def get_data(self, table: str, schema: str = None) -> list:
        cur = self.connection.cursor()
        owner = schema or self.config['user'].upper()
        cur.execute(f'SELECT * FROM "{owner}"."{table}"')
        return cur.fetchall()
    
    def create_table(self, table: str, columns: list, schema: str = None):
        cur = self.connection.cursor()
        try:
            cur.execute(f'DROP TABLE "{table}" CASCADE CONSTRAINTS')
        except:
            pass
        
        col_defs = [f'"{c["name"]}" {c["type"]}' for c in columns]
        cur.execute(f'CREATE TABLE "{table}" ({", ".join(col_defs)})')
        self.connection.commit()
    
    def insert_data(self, table: str, columns: list, rows: list, schema: str = None):
        if not rows:
            return
        cur = self.connection.cursor()
        placeholders = ', '.join([f':{i+1}' for i in range(len(columns))])
        
        cur.executemany(
            f'INSERT INTO "{table}" VALUES ({placeholders})',
            [tuple(row) for row in rows]
        )
        self.connection.commit()
    
    def create_backup(self, backup_path: str) -> bool:
        # Oracle exports typically done via expdp (Data Pump)
        # This requires DBA setup and directory objects
        print("Oracle backup requires Data Pump (expdp) setup")
        return False

ORACLE_AVAILABLE = True


# Optional connectors - MongoDB
try:
    from pymongo import MongoClient
    
    class MongoDBConnector(DatabaseConnector):
        """MongoDB connector (NoSQL - limited support)"""
        
        def get_db_type(self) -> str:
            return 'mongodb'
        
        def connect(self):
            self.client = MongoClient(
                host=self.config['host'],
                port=self.config.get('port', 27017),
                username=self.config.get('user'),
                password=self.config.get('password')
            )
            self.connection = self.client[self.config['database']]
            return self.connection
        
        def close(self):
            if hasattr(self, 'client'):
                self.client.close()
        
        def get_tables(self) -> list:
            # Return collection names as "tables"
            return [('main', name) for name in self.connection.list_collection_names()]
        
        def get_columns(self, table: str, schema: str = 'main') -> list:
            # MongoDB is schemaless, infer from first document
            collection = self.connection[table]
            doc = collection.find_one()
            if not doc:
                return []
            
            columns = []
            for key, value in doc.items():
                if key == '_id':
                    continue
                dtype = 'TEXT'
                if isinstance(value, int):
                    dtype = 'INTEGER'
                elif isinstance(value, float):
                    dtype = 'DOUBLE PRECISION'
                elif isinstance(value, bool):
                    dtype = 'BOOLEAN'
                columns.append((key, dtype, None, None, None, 'YES'))
            return columns
        
        def get_data(self, table: str, schema: str = 'main') -> list:
            collection = self.connection[table]
            columns = self.get_columns(table)
            col_names = [c[0] for c in columns]
            
            rows = []
            for doc in collection.find():
                row = [doc.get(name) for name in col_names]
                rows.append(row)
            return rows
        
        def create_table(self, table: str, columns: list, schema: str = 'main'):
            # MongoDB creates collections on first insert
            if table in self.connection.list_collection_names():
                self.connection.drop_collection(table)
        
        def insert_data(self, table: str, columns: list, rows: list, schema: str = 'main'):
            if not rows:
                return
            collection = self.connection[table]
            col_names = [c['name'] for c in columns]
            
            docs = []
            for row in rows:
                doc = {col_names[i]: row[i] for i in range(len(col_names))}
                docs.append(doc)
            
            collection.insert_many(docs)
        
        def create_backup(self, backup_path: str) -> bool:
            try:
                cmd = [
                    'mongodump',
                    '--host', self.config['host'],
                    '--port', str(self.config.get('port', 27017)),
                    '--db', self.config['database'],
                    '--out', backup_path
                ]
                if self.config.get('user'):
                    cmd.extend(['-u', self.config['user']])
                if self.config.get('password'):
                    cmd.extend(['-p', self.config['password']])
                
                subprocess.run(cmd, check=True, capture_output=True)
                return True
            except Exception as e:
                print(f"Backup failed: {e}")
                return False

    MONGODB_AVAILABLE = True
except ImportError:
    MONGODB_AVAILABLE = False


def get_connector(db_type: str, config: dict) -> DatabaseConnector:
    """Factory function to get appropriate connector"""
    connectors = {
        'postgresql': PostgreSQLConnector,
        'mssql': MSSQLConnector,
        'mysql': MySQLConnector,
        'mariadb': MariaDBConnector,
        'sqlite': SQLiteConnector,
        'oracle': OracleConnector,  # Always available with oracledb
    }
    
    if MONGODB_AVAILABLE:
        connectors['mongodb'] = MongoDBConnector
    
    if db_type not in connectors:
        raise ValueError(f"Unsupported database type: {db_type}")
    
    return connectors[db_type](config)


def get_available_databases() -> list:
    """Return list of available database types"""
    available = ['PostgreSQL', 'MSSQL', 'MySQL', 'MariaDB', 'SQLite', 'Oracle']
    if MONGODB_AVAILABLE:
        available.append('MongoDB')
    return available
