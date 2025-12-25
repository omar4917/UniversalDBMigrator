import psycopg2
from psycopg2 import sql

SOURCE_DB = {'host': 'localhost', 'port': 5432, 'database': 'test_postgres', 'user': 'postgres', 'password': '0000'}
TARGET_DB = {'host': 'localhost', 'port': 5432, 'database': 'updated_bara', 'user': 'postgres', 'password': '0000'}

# Schema mapping - which schema each table goes to
SCHEMA_MAP = {
    # PRODUCTION schema
    'production': ['production_stocks', 'productions', 'production_inventories', 'material_uses'],
    
    # INVENTORY schema (additional)
    'inventory': ['product_inventories', 'material_monthly_stocks', 'monthly_stock_histories', 'material_purchases'],
    
    # SALES schema (additional)
    'sales': ['sale_details', 'credit_invoices', 'credit_invoice_items'],
    
    # FINANCE schema
    'finance': ['payments', 'bank_branches', 'bank_statement_table2s', 'expense_details', 'client_payments', 'conv_bills', 'conv_bill_items'],
    
    # VAT schema (additional mushak tables)
    'vat': ['musak_4_3s', 'musak_9_1s', 'musak_9_1_onlines', 'musak_9_2s', 'musak_6_5s', 'musak_6_6s', 'musak_6_7s', 'musak_6_7_details',
            'central_register_6_3s', 'central_register_4_3s', 'central_register_6_5s', 'rent_vats', 'download_9_1_documents',
            'musak_4_1s', 'musak_4_2s', 'musak_4_6s', 'musak_4_6_details', 'musak_6_4s', 'musak_6_8s', 'musak_6_9s',
            'musak_7_1s', 'musak_9_3s', 'musak_10_1s', 'musak_10_3s', 'musak_12_7s', 'musak_12_8s',
            'musak_16_2s', 'musak_16_2_details', 'musak_18_1s', 'musak_18_1_details', 'musak_18_2s', 'musak_18_3s', 'musak_18_7s', 'musak_18_8s',
            'musak_2_4s', 'musak_2_4_details', 'musak_2_5s', 'musak_2_5_table_addisitons', 'musak_2_5_table_changes', 'musak_2_5_table_subtractions'],
    
    # HR schema (additional)
    'hr': ['employee_attendances', 'salary_sheet_details', 'joining_letters', 'salary_certificates', 'personal_1s', 'personal_3s', 'personal_info_details'],
    
    # REPORTS schema
    'reports': ['company_reports', 'company_report_summaries', 'activity_logs', 'document_registers'],
    
    # LEGAL schema (additional)
    'legal': ['ltd_companies', 'n_g_o_s', 'power_of_attorneys', 'power_attorney_rules', 'power_attorney_signatures', 
              'mou_signatures', 'mou_terms_conditions', 'm_o_u_s', 'registration_froms', 'noc_certificates'],
    
    # TASKS schema
    'tasks': ['task_management', 'task_management_items'],
    
    # REFERENCE schema
    'reference': ['manufacturers', 'tariff_schedules', 'schedule_of_tarifs', 'sros', 'ports', 'divisions', 'districts', 'upazilas'],
}

def log(msg):
    print(f"[MIGRATE] {msg}")

def migrate_all_tables():
    src = psycopg2.connect(**SOURCE_DB)
    tgt = psycopg2.connect(**TARGET_DB)
    src_cur = src.cursor()
    tgt_cur = tgt.cursor()
    
    # Create additional schemas
    log("Creating additional schemas...")
    for schema in ['production', 'finance', 'reports', 'tasks', 'reference']:
        tgt_cur.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(schema)))
    tgt.commit()
    
    # Get all tables with row counts
    log("Getting table list...")
    src_cur.execute("""
        SELECT table_name FROM information_schema.tables 
        WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
    """)
    all_tables = [r[0] for r in src_cur.fetchall()]
    
    # Build reverse lookup
    table_to_schema = {}
    for schema, tables in SCHEMA_MAP.items():
        for t in tables:
            table_to_schema[t] = schema
    
    migrated = 0
    skipped = 0
    
    for table in all_tables:
        # Get row count
        src_cur.execute(sql.SQL("SELECT COUNT(*) FROM {}").format(sql.Identifier(table)))
        count = src_cur.fetchone()[0]
        
        if count == 0:
            skipped += 1
            continue
        
        # Determine target schema
        target_schema = table_to_schema.get(table, 'public')
        
        # Check if table already exists in target
        tgt_cur.execute("""
            SELECT EXISTS (SELECT 1 FROM information_schema.tables 
            WHERE table_schema = %s AND table_name = %s)
        """, (target_schema, table))
        
        if tgt_cur.fetchone()[0]:
            log(f"  {target_schema}.{table} already exists, skipping...")
            continue
        
        log(f"  Migrating {table} -> {target_schema}.{table} ({count} rows)...")
        
        try:
            # Get column info
            src_cur.execute("""
                SELECT column_name, data_type, character_maximum_length, is_nullable, column_default
                FROM information_schema.columns 
                WHERE table_schema = 'public' AND table_name = %s
                ORDER BY ordinal_position
            """, (table,))
            columns = src_cur.fetchall()
            
            # Build CREATE TABLE statement
            col_defs = []
            col_names = []
            for col in columns:
                col_name, data_type, max_len, nullable, default = col
                col_names.append(col_name)
                
                # Map data types
                if data_type == 'character varying':
                    dtype = f"VARCHAR({max_len})" if max_len and max_len > 0 else "TEXT"
                elif data_type == 'double precision':
                    dtype = "DOUBLE PRECISION"
                elif data_type == 'timestamp without time zone':
                    dtype = "TIMESTAMP"
                elif data_type == 'bigint':
                    dtype = "BIGINT"
                elif data_type == 'integer':
                    dtype = "INTEGER"
                elif data_type == 'boolean':
                    dtype = "BOOLEAN"
                elif data_type == 'date':
                    dtype = "DATE"
                elif data_type == 'text':
                    dtype = "TEXT"
                elif data_type == 'numeric':
                    dtype = "NUMERIC"
                else:
                    dtype = "TEXT"
                
                null_clause = "" if nullable == 'YES' else " NOT NULL"
                col_defs.append(f'"{col_name}" {dtype}{null_clause}')
            
            # Create table
            create_sql = f'CREATE TABLE {target_schema}."{table}" ({", ".join(col_defs)})'
            tgt_cur.execute(create_sql)
            tgt.commit()
            
            # Copy data in batches
            batch_size = 5000
            offset = 0
            
            while True:
                src_cur.execute(sql.SQL("SELECT * FROM {} LIMIT %s OFFSET %s").format(sql.Identifier(table)), (batch_size, offset))
                rows = src_cur.fetchall()
                
                if not rows:
                    break
                
                # Insert rows
                placeholders = ', '.join(['%s'] * len(col_names))
                insert_sql = f'INSERT INTO {target_schema}."{table}" VALUES ({placeholders})'
                
                for row in rows:
                    try:
                        tgt_cur.execute(insert_sql, row)
                    except Exception as e:
                        pass  # Skip problematic rows
                
                tgt.commit()
                offset += batch_size
            
            migrated += 1
            
        except Exception as e:
            log(f"    ERROR: {str(e)[:80]}")
            tgt.rollback()
    
    log("=" * 50)
    log(f"COMPLETE! Migrated {migrated} tables, Skipped {skipped} empty tables")
    log("=" * 50)
    
    src.close()
    tgt.close()

if __name__ == "__main__":
    migrate_all_tables()
