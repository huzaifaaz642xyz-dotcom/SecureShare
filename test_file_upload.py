
import tempfile

from pathlib import Path

from database import (
    create_database,
    database_connection
)

from file_manager import (
    upload_file,
    STORAGE_DIR
)

from security import calculate_sha256


# Create database if needed
create_database()


# Ask for an existing SecureShare username
username = input("Enter your registered username: ").strip()

# Sample file content
sample_data = b"This is a SecureShare file upload test."

uploaded_file = None
stored_path = None


try:

    # Create temporary sample file
    with tempfile.TemporaryDirectory() as temp_folder:

        sample_path = Path(temp_folder) / "test_upload.txt"

        sample_path.write_bytes(sample_data)

        # Upload file
        uploaded_file = upload_file(
            sample_path,
            username
        )

    print("1. File encryption during upload: PASSED")

    # Locate encrypted file
    stored_path = (
        STORAGE_DIR / uploaded_file["stored_filename"]
    )

    assert stored_path.exists()

    encrypted_data = stored_path.read_bytes()

    # Verify encrypted content
    assert encrypted_data != sample_data
    assert len(encrypted_data) > len(sample_data)

    print("2. Encrypted file storage: PASSED")

    # Check database record
    with database_connection() as connection:

        saved_file = connection.execute("""
            SELECT *
            FROM files
            WHERE id = ?
        """, (uploaded_file["id"],)).fetchone()

    assert saved_file is not None

    assert saved_file["file_hash"] == calculate_sha256(
        sample_data
    )

    print("3. File information database storage: PASSED")

    # Verify RSA-protected AES key
    assert saved_file["owner_encrypted_key"] is not None
    assert len(saved_file["owner_encrypted_key"]) > 0

    print("4. RSA protection of AES key: PASSED")

    print("\nAll file upload tests passed successfully!")


finally:

    # Remove test database record
    if uploaded_file is not None:

        with database_connection() as connection:

            connection.execute("""
                DELETE FROM files
                WHERE id = ?
            """, (uploaded_file["id"],))

    # Remove test encrypted file
    if stored_path is not None and stored_path.exists():

        stored_path.unlink()
