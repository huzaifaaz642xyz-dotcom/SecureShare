
from database import create_database, database_connection


# Create or update database tables
create_database()


# Check the files table
with database_connection() as connection:

    columns = connection.execute(
        "PRAGMA table_info(files)"
    ).fetchall()

    column_names = [column["name"] for column in columns]


# Required columns
required_columns = [
    "id",
    "owner_id",
    "original_filename",
    "stored_filename",
    "nonce",
    "owner_encrypted_key",
    "file_hash",
    "file_size",
    "uploaded_at"
]


# Verify all required columns
for column in required_columns:

    assert column in column_names, f"Missing column: {column}"


print("1. Files table creation: PASSED")
print("2. Required columns verification: PASSED")

print("\nAll file database tests passed successfully!")
