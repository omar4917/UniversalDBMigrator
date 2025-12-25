"""
MSSQL to PostgreSQL Database Migration Script
Migrates tables and data from SQL Server to PostgreSQL.

Usage:
    python migrate_mssql_to_postgres.py

Before running:
1. Import your BACPAC into SQL Server using SSMS
2. Install PostgreSQL and create a target database
3. Update the connection settings below
"""

import pyodbc
import psycopg2
from psycopg2 import sql
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import sys

# ============================================
# CONFIGURATION - UPDATE THESE VALUES
# ============================================

# MSSQL Connection (Source)
MSSQL_CONFIG = {
    'server': 'localhost',           # or 'localhost\\SQLEXPRESS' for SQL Express
    'database': 'barabd_db',     # Name of the restored BAK database
    'trusted_connection': True,       # Windows Authentication
    # If using SQL Server authentication, set trusted_connection=False and add:
    # 'username': 'sa',
    # 'password': 'your_password',
}

# PostgreSQL Connection (Target)
POSTGRES_CONFIG = {
    'host': 'localhost',
    'port': 5432,
    'database': 'updated_bara',     # Create this database first!
    'user': 'postgres',
    'password': '0000',     # Set during PostgreSQL installation
}

# ============================================
# DATA TYPE MAPPING: MSSQL -> PostgreSQL
# ============================================

TYPE_MAPPING = {
    # Numeric types
    'int': 'INTEGER',
    'bigint': 'BIGINT',
    'smallint': 'SMALLINT',
    'tinyint': 'SMALLINT',
    'bit': 'BOOLEAN',
    'decimal': 'DECIMAL',
    'numeric': 'NUMERIC',
    'money': 'DECIMAL(19,4)',
    'smallmoney': 'DECIMAL(10,4)',
    'float': 'DOUBLE PRECISION',
    'real': 'REAL',
    
    # String types
    'char': 'CHAR',
    'varchar': 'VARCHAR',
    'text': 'TEXT',
    'nchar': 'CHAR',
    'nvarchar': 'VARCHAR',
    'ntext': 'TEXT',
    
    # Date/Time types
    'date': 'DATE',
    'time': 'TIME',
    'datetime': 'TIMESTAMP',
    'datetime2': 'TIMESTAMP',
    'smalldatetime': 'TIMESTAMP',
    'datetimeoffset': 'TIMESTAMPTZ',
    
    # Binary types
    'binary': 'BYTEA',
    'varbinary': 'BYTEA',
    'image': 'BYTEA',
    
    # Other types
    'uniqueidentifier': 'UUID',
    'xml': 'XML',
}


def create_postgres_db_if_missing():
    """Create the target PostgreSQL database if it doesn't exist."""
    db_name = POSTGRES_CONFIG['database']
    try:
        # Connect to default 'postgres' database to check/create target DB
        conn = psycopg2.connect(
            host=POSTGRES_CONFIG['host'],
            port=POSTGRES_CONFIG['port'],
            user=POSTGRES_CONFIG['user'],
            password=POSTGRES_CONFIG['password'],
            database='postgres'
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cur = conn.cursor()
        
        # Check if database exists
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,))
        if not cur.fetchone():
            print(f"  [INFO] Database '{db_name}' not found. Creating it...")
            cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db_name)))
            print(f"  [OK] Successfully created database: {db_name}")
        
        cur.close()
        conn.close()
    except Exception as e:
        print(f"  [WARN] Could not check/create database: {e}")


def get_mssql_connection():
    """Connect to MSSQL Server."""
    if MSSQL_CONFIG.get('trusted_connection', True):
        conn_str = (
            f"DRIVER={{ODBC Driver 17 for SQL Server}};"
            f"SERVER={MSSQL_CONFIG['server']};"
            f"DATABASE={MSSQL_CONFIG['database']};"
            f"Trusted_Connection=yes;"
        )
    else:
        conn_str = (
            f"DRIVER={{ODBC Driver 17 for SQL Server}};"
            f"SERVER={MSSQL_CONFIG['server']};"
            f"DATABASE={MSSQL_CONFIG['database']};"
            f"UID={MSSQL_CONFIG['username']};"
            f"PWD={MSSQL_CONFIG['password']};"
        )
    return pyodbc.connect(conn_str)


def get_postgres_connection():
    """Connect to PostgreSQL."""
    return psycopg2.connect(
        host=POSTGRES_CONFIG['host'],
        port=POSTGRES_CONFIG['port'],
        database=POSTGRES_CONFIG['database'],
        user=POSTGRES_CONFIG['user'],
        password=POSTGRES_CONFIG['password']
    )


def get_mssql_tables(mssql_conn):
    """Get list of user tables from MSSQL."""
    cursor = mssql_conn.cursor()
    cursor.execute("""
        SELECT TABLE_SCHEMA, TABLE_NAME 
        FROM INFORMATION_SCHEMA.TABLES 
        WHERE TABLE_TYPE = 'BASE TABLE' 
        AND TABLE_SCHEMA != 'sys'
        ORDER BY TABLE_SCHEMA, TABLE_NAME
    """)
    return cursor.fetchall()


def get_table_columns(mssql_conn, schema, table):
    """Get column definitions for a table."""
    cursor = mssql_conn.cursor()
    cursor.execute("""
        SELECT 
            COLUMN_NAME,
            DATA_TYPE,
            CHARACTER_MAXIMUM_LENGTH,
            NUMERIC_PRECISION,
            NUMERIC_SCALE,
            IS_NULLABLE,
            COLUMN_DEFAULT
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?
        ORDER BY ORDINAL_POSITION
    """, (schema, table))
    return cursor.fetchall()


def convert_datatype(data_type, char_length, num_precision, num_scale):
    """Convert MSSQL data type to PostgreSQL equivalent."""
    base_type = data_type.lower()
    pg_type = TYPE_MAPPING.get(base_type, 'TEXT')
    
    # Handle types with length/precision
    if base_type in ('varchar', 'nvarchar', 'char', 'nchar'):
        if char_length and char_length > 0:
            return f"{pg_type}({char_length})"
        elif char_length == -1:  # MAX
            return 'TEXT'
        return pg_type
    elif base_type in ('decimal', 'numeric'):
        if num_precision and num_scale is not None:
            return f"{pg_type}({num_precision},{num_scale})"
        return pg_type
    
    return pg_type


def create_postgres_table(pg_conn, schema, table, columns):
    """Create table in PostgreSQL."""
    cursor = pg_conn.cursor()
    
    # Build column definitions
    col_defs = []
    for col in columns:
        col_name, data_type, char_len, num_prec, num_scale, nullable, default = col
        pg_type = convert_datatype(data_type, char_len, num_prec, num_scale)
        
        # Quote column name to handle reserved words
        col_def = f'"{col_name}" {pg_type}'
        if nullable == 'NO':
            col_def += ' NOT NULL'
        col_defs.append(col_def)
    
    # Create schema if not exists
    if schema.lower() != 'dbo':
        cursor.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(
            sql.Identifier(schema.lower())
        ))
    
    # Drop table if exists
    full_table = f'"{schema.lower()}"."{table}"' if schema.lower() != 'dbo' else f'public."{table}"'
    cursor.execute(f"DROP TABLE IF EXISTS {full_table} CASCADE")
    
    # Create table
    create_sql = f"CREATE TABLE {full_table} ({', '.join(col_defs)})"
    cursor.execute(create_sql)
    pg_conn.commit()
    
    return full_table


def migrate_data(mssql_conn, pg_conn, mssql_schema, table, pg_table, columns):
    """Migrate data from MSSQL to PostgreSQL."""
    mssql_cursor = mssql_conn.cursor()
    pg_cursor = pg_conn.cursor()
    
    # Get all data from MSSQL
    col_names = [f'[{col[0]}]' for col in columns]
    select_sql = f"SELECT {', '.join(col_names)} FROM [{mssql_schema}].[{table}]"
    mssql_cursor.execute(select_sql)
    
    rows = mssql_cursor.fetchall()
    if not rows:
        return 0
    
    # Prepare INSERT statement for PostgreSQL
    pg_col_names = [f'"{col[0]}"' for col in columns]
    placeholders = ', '.join(['%s'] * len(columns))
    insert_sql = f"INSERT INTO {pg_table} ({', '.join(pg_col_names)}) VALUES ({placeholders})"
    
    # Insert in batches
    batch_size = 1000
    total_rows = 0
    
    for i in range(0, len(rows), batch_size):
        batch = rows[i:i + batch_size]
        # Convert rows to list of tuples, handling special values
        data = []
        for row in batch:
            converted_row = []
            for val in row:
                if isinstance(val, bytes):
                    converted_row.append(val)
                else:
                    converted_row.append(val)
            data.append(tuple(converted_row))
        
        pg_cursor.executemany(insert_sql, data)
        total_rows += len(batch)
    
    pg_conn.commit()
    return total_rows


def verify_migration(mssql_conn, pg_conn, mssql_schema, table, pg_table):
    """Verify row counts match between source and target."""
    mssql_cursor = mssql_conn.cursor()
    pg_cursor = pg_conn.cursor()
    
    mssql_cursor.execute(f"SELECT COUNT(*) FROM [{mssql_schema}].[{table}]")
    mssql_count = mssql_cursor.fetchone()[0]
    
    pg_cursor.execute(f"SELECT COUNT(*) FROM {pg_table}")
    pg_count = pg_cursor.fetchone()[0]
    
    return mssql_count, pg_count, mssql_count == pg_count


def main():
    print("=" * 60)
    print("MSSQL to PostgreSQL Migration")
    print("=" * 60)
    
    # Ensure target DB exists
    create_postgres_db_if_missing()

    # Connect to databases
    print("\n[1/4] Connecting to databases...")
    try:
        mssql_conn = get_mssql_connection()
        print(f"  [OK] Connected to MSSQL: {MSSQL_CONFIG['database']}")
    except Exception as e:
        print(f"  [FAIL] Failed to connect to MSSQL: {e}")
        print("\n  Make sure you have imported the BACPAC into SQL Server first!")
        sys.exit(1)
    
    try:
        pg_conn = get_postgres_connection()
        print(f"  [OK] Connected to PostgreSQL: {POSTGRES_CONFIG['database']}")
    except Exception as e:
        print(f"  [FAIL] Failed to connect to PostgreSQL: {e}")
        print("\n  Make sure PostgreSQL is running and the database exists!")
        print(f"  Create database: CREATE DATABASE {POSTGRES_CONFIG['database']};")
        sys.exit(1)
    
    # Get tables
    print("\n[2/4] Getting table list from MSSQL...")
    tables = get_mssql_tables(mssql_conn)
    print(f"  Found {len(tables)} tables to migrate")
    
    # Migrate each table
    print("\n[3/4] Migrating tables...")
    results = []
    
    for schema, table in tables:
        try:
            # Get columns
            columns = get_table_columns(mssql_conn, schema, table)
            
            # Create table in PostgreSQL
            pg_table = create_postgres_table(pg_conn, schema, table, columns)
            
            # Migrate data
            row_count = migrate_data(mssql_conn, pg_conn, schema, table, pg_table, columns)
            
            results.append((schema, table, pg_table, row_count, True, None))
            print(f"  [OK] {schema}.{table} -> {pg_table} ({row_count} rows)")
            
        except Exception as e:
            pg_conn.rollback()  # Clear failed transaction state
            results.append((schema, table, None, 0, False, str(e)))
            print(f"  [FAIL] {schema}.{table} FAILED: {e}")
    
    # Verify migration
    print("\n[4/4] Verifying migration...")
    all_verified = True
    for schema, table, pg_table, _, success, _ in results:
        if success and pg_table:
            src, tgt, match = verify_migration(mssql_conn, pg_conn, schema, table, pg_table)
            status = "[OK]" if match else "[FAIL] MISMATCH"
            print(f"  {status} {table}: MSSQL={src}, PostgreSQL={tgt}")
            if not match:
                all_verified = False
    
    # Summary
    print("\n" + "=" * 60)
    print("MIGRATION SUMMARY")
    print("=" * 60)
    successful = sum(1 for r in results if r[4])
    failed = len(results) - successful
    total_rows = sum(r[3] for r in results if r[4])
    
    print(f"  Tables migrated: {successful}/{len(results)}")
    print(f"  Total rows: {total_rows:,}")
    print(f"  Failed: {failed}")
    print(f"  Verification: {'PASSED' if all_verified else 'FAILED'}")
    
    # Cleanup
    mssql_conn.close()
    pg_conn.close()
    
    print("\nMigration complete!")
    return 0 if failed == 0 and all_verified else 1


if __name__ == "__main__":
    sys.exit(main())
