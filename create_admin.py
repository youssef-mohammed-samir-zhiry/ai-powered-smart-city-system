# create_admin.py
"""
Creates or resets the admin user with a properly-hashed password.
Run this once after the SQL migration.
"""

import pyodbc
import bcrypt

CONNECTION_STRING = (
    "DRIVER={ODBC Driver 17 for SQL Server};"
    "SERVER=DESKTOP-GEE41LG\\SQLEXPRESS;"
    "DATABASE=SmartCityDB;"
    "Trusted_Connection=yes;"
)

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin123"
ADMIN_EMAIL = "admin@smartcity.local"
ADMIN_FULL_NAME = "System Administrator"


def main():
    # Generate proper bcrypt hash
    password_hash = bcrypt.hashpw(
        ADMIN_PASSWORD.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")

    print(f"🔐 Generated password hash: {password_hash[:30]}...")

    conn = pyodbc.connect(CONNECTION_STRING)
    cursor = conn.cursor()

    try:
        # Check if admin exists
        cursor.execute("SELECT id FROM users WHERE username = ?", (ADMIN_USERNAME,))
        existing = cursor.fetchone()

        if existing:
            # Update existing admin's password
            cursor.execute(
                "UPDATE users SET password_hash = ?, role = 'admin' WHERE username = ?",
                (password_hash, ADMIN_USERNAME),
            )
            conn.commit()
            print(f"✅ Updated existing admin user (id={existing[0]})")
        else:
            # Insert new admin
            cursor.execute(
                """
                INSERT INTO users (username, email, password_hash, full_name, role)
                OUTPUT INSERTED.id
                VALUES (?, ?, ?, ?, 'admin')
                """,
                (ADMIN_USERNAME, ADMIN_EMAIL, password_hash, ADMIN_FULL_NAME),
            )
            new_id = cursor.fetchone()[0]
            conn.commit()
            print(f"✅ Created new admin user (id={new_id})")

        print("\n🔐 Admin Login Credentials:")
        print(f"   Username: {ADMIN_USERNAME}")
        print(f"   Password: {ADMIN_PASSWORD}")
        print("\n✅ Done! You can now login.")

    except pyodbc.Error as e:
        print(f"❌ Database error: {e}")
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    main()
