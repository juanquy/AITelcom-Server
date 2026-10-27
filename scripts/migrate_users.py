#!/usr/bin/env python3
"""
Database migration to add user management columns.
Adds username, password_hash, entra_oid, and is_active columns to users table.
"""

import os
import sys
import sqlite3

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from services.server.db import get_engine, create_user, get_user_by_username

def migrate_database():
    db_url = os.getenv("DATABASE_URL", "sqlite:///data/app.db")
    
    if not db_url.startswith("sqlite:///"):
        print("⚠️  This migration only supports SQLite databases")
        return False
    
    db_path = db_url[len("sqlite:///"):]
    
    print(f"Migrating database: {db_path}")
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # Check if username column exists
        cursor.execute("PRAGMA table_info(users)")
        columns = [row[1] for row in cursor.fetchall()]
        
        if 'username' not in columns:
            print("Adding 'username' column...")
            cursor.execute("ALTER TABLE users ADD COLUMN username TEXT")
            cursor.execute("CREATE INDEX IF NOT EXISTS ix_users_username ON users(username)")
        
        if 'password_hash' not in columns:
            print("Adding 'password_hash' column...")
            cursor.execute("ALTER TABLE users ADD COLUMN password_hash TEXT")
        
        if 'entra_oid' not in columns:
            print("Adding 'entra_oid' column...")
            cursor.execute("ALTER TABLE users ADD COLUMN entra_oid TEXT")
            cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_entra_oid ON users(entra_oid)")
        
        if 'is_active' not in columns:
            print("Adding 'is_active' column...")
            cursor.execute("ALTER TABLE users ADD COLUMN is_active INTEGER DEFAULT 1")
        
        conn.commit()
        print("✓ Database migration complete")
        return True
        
    except Exception as e:
        print(f"❌ Migration failed: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()


def seed_admin_user():
    print("\nSeeding admin user...")
    # Delegated so there is exactly one seeding rule and no hardcoded default
    # password. bootstrap_admin_password never overrides an existing password.
    from server.auth import bootstrap_admin_password
    result = bootstrap_admin_password()

    if result.get("status") == "skipped":
        print("  - nothing to seed: a local account already holds a password")
        return
    path = result.get("path")
    if path:
        print(f"  - initial password written to {path} (mode 0600)")
        print("  - sign in, change it, then delete that file")
    else:
        print("  - could not write the initial password; set ADMIN_PASSWORD and re-run")


def main():
    if migrate_database():
        seed_admin_user()
        print("\n✅ Setup complete!")
        print(f"  Login username: {os.getenv('ADMIN_USERNAME', 'admin')}")
        print("  Password: the one you set, or the generated file named above")
    else:
        print("\n❌ Setup failed")
        sys.exit(1)


if __name__ == "__main__":
    main()
