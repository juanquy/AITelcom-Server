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
    admin_username = os.getenv("ADMIN_USERNAME", "admin")
    admin_password = os.getenv("ADMIN_PASSWORD", "admin123")
    
    existing_admin = get_user_by_username(admin_username)
    if existing_admin:
        print(f"✓ Admin user '{admin_username}' already exists")
        return
    
    create_user(
        username=admin_username,
        password=admin_password,
        email=f"{admin_username}@localhost",
        role="admin",
        auth_provider="local"
    )
    print(f"✓ Admin user created (username: {admin_username}, password: {admin_password})")


def main():
    if migrate_database():
        seed_admin_user()
        print("\n✅ Setup complete!")
        print(f"\nYou can now login with:")
        print(f"  Username: {os.getenv('ADMIN_USERNAME', 'admin')}")
        print(f"  Password: {os.getenv('ADMIN_PASSWORD', 'admin123')}")
    else:
        print("\n❌ Setup failed")
        sys.exit(1)


if __name__ == "__main__":
    main()
