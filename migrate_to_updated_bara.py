import psycopg2
from psycopg2 import sql
import sys

# Connection strings
SOURCE_DB = {
    'host': 'localhost',
    'port': 5432,
    'database': 'test_postgres',
    'user': 'postgres',
    'password': '0000'
}

TARGET_DB = {
    'host': 'localhost',
    'port': 5432,
    'database': 'updated_bara',
    'user': 'postgres',
    'password': '0000'
}

def log(msg):
    print(f"[ETL] {msg}")

def migrate_data():
    src_conn = psycopg2.connect(**SOURCE_DB)
    tgt_conn = psycopg2.connect(**TARGET_DB)
    src_cur = src_conn.cursor()
    tgt_cur = tgt_conn.cursor()
    
    try:
        # =============================================
        # 1. CORE SCHEMA
        # =============================================
        log("Migrating CORE schema...")
        
        # Companies
        log("  -> companies")
        src_cur.execute("SELECT DISTINCT id, name, bin, address, phone, email, created_at, updated_at FROM companies")
        rows = src_cur.fetchall()
        for r in rows:
            tgt_cur.execute("""
                INSERT INTO core.companies (id, name, bin, address, phone, email, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO NOTHING
            """, r)
        tgt_conn.commit()
        log(f"    Migrated {len(rows)} companies")
        
        # Branches
        log("  -> branches")
        src_cur.execute("SELECT id, company_id, name, address, phone, created_at, updated_at FROM company_branches")
        rows = src_cur.fetchall()
        for r in rows:
            tgt_cur.execute("""
                INSERT INTO core.branches (id, company_id, name, address, phone, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO NOTHING
            """, r)
        tgt_conn.commit()
        log(f"    Migrated {len(rows)} branches")
        
        # Users
        log("  -> users")
        src_cur.execute("SELECT id, company_id, company_branch_id, name, email, contact, password, created_at, updated_at FROM users")
        rows = src_cur.fetchall()
        for r in rows:
            tgt_cur.execute("""
                INSERT INTO core.users (id, company_id, branch_id, name, email, phone, password, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO NOTHING
            """, r)
        tgt_conn.commit()
        log(f"    Migrated {len(rows)} users")

        # =============================================
        # 2. INVENTORY SCHEMA
        # =============================================
        log("Migrating INVENTORY schema...")
        
        # Units
        log("  -> units")
        src_cur.execute("SELECT id, name, created_at FROM unit_of_supplies")
        rows = src_cur.fetchall()
        for r in rows:
            tgt_cur.execute("""
                INSERT INTO inventory.units (id, name, created_at)
                VALUES (%s, %s, %s)
                ON CONFLICT (id) DO NOTHING
            """, r)
        tgt_conn.commit()
        log(f"    Migrated {len(rows)} units")
        
        # Products
        log("  -> products")
        src_cur.execute("""
            SELECT id, company_id, company_branch_id, hs_code, name, brand, 
                   vat, is_service, created_at, updated_at
            FROM products
        """)
        rows = src_cur.fetchall()
        for r in rows:
            tgt_cur.execute("""
                INSERT INTO inventory.products (id, company_id, branch_id, hs_code, name, brand, 
                    vat_percent, is_service, created_at, updated_at, legacy_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO NOTHING
            """, (*r, r[0]))
        tgt_conn.commit()
        log(f"    Migrated {len(rows)} products")
        
        # Materials
        log("  -> materials")
        src_cur.execute("""
            SELECT id, company_id, company_branch_id, hs_code, name, 
                   created_at, updated_at
            FROM materials
        """)
        rows = src_cur.fetchall()
        for r in rows:
            tgt_cur.execute("""
                INSERT INTO inventory.materials (id, company_id, branch_id, hs_code, name, 
                    created_at, updated_at, legacy_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO NOTHING
            """, (*r, r[0]))
        tgt_conn.commit()
        log(f"    Migrated {len(rows)} materials")

        # =============================================
        # 3. SALES SCHEMA
        # =============================================
        log("Migrating SALES schema...")
        
        # Customers
        log("  -> customers")
        src_cur.execute("""
            SELECT id, company_id, name, bin_tin, nid, phone, address, created_at, updated_at
            FROM customers
        """)
        rows = src_cur.fetchall()
        for r in rows:
            tgt_cur.execute("""
                INSERT INTO sales.customers (id, company_id, name, bin_tin, nid, phone, address, 
                    created_at, updated_at, legacy_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO NOTHING
            """, (*r, r[0]))
        tgt_conn.commit()
        log(f"    Migrated {len(rows)} customers")
        
        # Sales Invoices
        log("  -> sales invoices")
        src_cur.execute("""
            SELECT id, company_id, company_branch_id, NULL as customer_id, slug as invoice_no, date, 
                   total_sale_amount, vat_amount, sd_amount, discount, total_sale_amount, payment_type, created_by, created_at, updated_at
            FROM sales
        """)
        rows = src_cur.fetchall()
        batch_size = 1000
        for i in range(0, len(rows), batch_size):
            batch = rows[i:i+batch_size]
            for r in batch:
                tgt_cur.execute("""
                    INSERT INTO sales.invoices (id, company_id, branch_id, customer_id, invoice_no, invoice_date,
                        subtotal, vat_amount, sd_amount, discount, total, payment_status, created_by, created_at, updated_at, legacy_id)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO NOTHING
                """, (*r, r[0]))
            tgt_conn.commit()
        log(f"    Migrated {len(rows)} sales invoices")

        # =============================================
        # 4. PURCHASES SCHEMA
        # =============================================
        log("Migrating PURCHASES schema...")
        
        # Suppliers
        log("  -> suppliers")
        src_cur.execute("""
            SELECT id, company_id, name, bin_tin, nid, phone, address, created_at, updated_at
            FROM suppliers
        """)
        rows = src_cur.fetchall()
        for r in rows:
            tgt_cur.execute("""
                INSERT INTO purchases.suppliers (id, company_id, name, bin_tin, nid, phone, address, 
                    created_at, updated_at, legacy_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO NOTHING
            """, (*r, r[0]))
        tgt_conn.commit()
        log(f"    Migrated {len(rows)} suppliers")
        
        # Purchase Invoices
        log("  -> purchase invoices")
        src_cur.execute("""
            SELECT id, company_id, company_branch_id, supplier_id, bill_of_entry, date, 
                   0 as subtotal, 0 as vat, created_by, created_at, updated_at
            FROM purchases
        """)
        rows = src_cur.fetchall()
        batch_size = 1000
        for i in range(0, len(rows), batch_size):
            batch = rows[i:i+batch_size]
            for r in batch:
                tgt_cur.execute("""
                    INSERT INTO purchases.invoices (id, company_id, branch_id, supplier_id, challan_no, invoice_date,
                        subtotal, vat_amount, created_by, created_at, updated_at, legacy_id)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO NOTHING
                """, (*r, r[0]))
            tgt_conn.commit()
        log(f"    Migrated {len(rows)} purchase invoices")

        # =============================================
        # 5. VAT SCHEMA (Mushak Tables)
        # =============================================
        log("Migrating VAT schema...")
        
        # Periods
        log("  -> periods (generating from dates)")
        src_cur.execute("""
            SELECT DISTINCT DATE_TRUNC('month', date)::DATE as start_date
            FROM musak_6_1s WHERE date IS NOT NULL
            UNION
            SELECT DISTINCT DATE_TRUNC('month', sale_date)::DATE
            FROM musak_6_2s WHERE sale_date IS NOT NULL
            ORDER BY start_date
        """)
        periods = src_cur.fetchall()
        for p in periods:
            start = p[0]
            tgt_cur.execute("""
                INSERT INTO vat.periods (name, start_date, end_date)
                VALUES (%s, %s, %s)
                ON CONFLICT (start_date, end_date) DO NOTHING
            """, (start.strftime('%B %Y'), start, (start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)))
        tgt_conn.commit()
        log(f"    Generated {len(periods)} periods")
        
        # Mushak 6.1 (Purchase Register)
        log("  -> purchase register (mushak 6.1)")
        src_cur.execute("""
            SELECT id, company_id, company_branch_id, purchase_id, date, bill_of_entry, 
                   description, base_price, vat, sd
            FROM musak_6_1s
        """)
        rows = src_cur.fetchall()
        batch_size = 1000
        for i in range(0, len(rows), batch_size):
            batch = rows[i:i+batch_size]
            for r in batch:
                tgt_cur.execute("""
                    INSERT INTO vat.purchase_register (legacy_id, company_id, branch_id, purchase_id, purchase_date,
                        challan_no, product_name, unit_price, vat_amount, sd_amount)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, r)
            tgt_conn.commit()
        log(f"    Migrated {len(rows)} purchase register entries")
        
        # Mushak 6.2 (Sales Register)
        log("  -> sales register (mushak 6.2)")
        src_cur.execute("""
            SELECT id, company_id, company_branch_id, sale_id, sale_date, 
                   closing_stock
            FROM musak_6_2s
        """)
        rows = src_cur.fetchall()
        batch_size = 1000
        for i in range(0, len(rows), batch_size):
            batch = rows[i:i+batch_size]
            for r in batch:
                tgt_cur.execute("""
                    INSERT INTO vat.sales_register (legacy_id, company_id, branch_id, sale_id, sale_date,
                        taxable_value)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, r)
            tgt_conn.commit()
        log(f"    Migrated {len(rows)} sales register entries")
        
        # Mushak 6.3 (Tax Invoices)
        log("  -> tax invoices (mushak 6.3)")
        src_cur.execute("""
            SELECT id, company_id, company_branch_id, sale_id, vi_no, date
            FROM musak_6_3s
        """)
        rows = src_cur.fetchall()
        for r in rows:
            tgt_cur.execute("""
                INSERT INTO vat.tax_invoices (legacy_id, company_id, branch_id, sale_id, challan_no, invoice_date)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, r)
        tgt_conn.commit()
        log(f"    Migrated {len(rows)} tax invoices")

        # =============================================
        # 6. HR SCHEMA
        # =============================================
        log("Migrating HR schema...")
        
        # Salary Sheets
        log("  -> salary sheets")
        src_cur.execute("SELECT id, company_id, created_at FROM salary_sheets")
        rows = src_cur.fetchall()
        for r in rows:
            tgt_cur.execute("""
                INSERT INTO hr.salary_sheets (id, company_id, month, created_at, legacy_id)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (id) DO NOTHING
            """, (r[0], r[1], r[2], r[2], r[0]))
        tgt_conn.commit()
        log(f"    Migrated {len(rows)} salary sheets")

        log("=" * 50)
        log("MIGRATION COMPLETE!")
        log("=" * 50)

    except Exception as e:
        log(f"ERROR: {e}")
        tgt_conn.rollback()
        raise
    finally:
        src_conn.close()
        tgt_conn.close()

from datetime import timedelta

if __name__ == "__main__":
    migrate_data()
