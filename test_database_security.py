
import tempfile
from pathlib import Path

import database

from security import (
    encrypt_with_public_key,
    decrypt_with_private_key
)


# Use a temporary database for testing
with tempfile.TemporaryDirectory() as folder:

    database.DB_FILE = Path(folder) / "test.db"

    database.create_database()

    print("1. Database creation: PASSED")

    # Register a test user
    success, message = database.register_user(
        "TestUser",
        "TestPassword123"
    )

    assert success
    print("2. User registration with RSA keys: PASSED")

    # Verify login
    assert database.verify_user(
        "TestUser",
        "TestPassword123"
    )

    print("3. Password verification: PASSED")

    # Unlock private key
    private_key = database.get_user_private_key(
        "TestUser",
        "TestPassword123"
    )

    assert private_key is not None
    print("4. Private key unlocking: PASSED")

    # Get public key
    public_key = database.get_user_public_key("TestUser")

    assert public_key is not None
    print("5. Public key retrieval: PASSED")

    # Test encryption and decryption
    message = b"SecureShare database test"

    encrypted = encrypt_with_public_key(
        public_key,
        message
    )

    decrypted = decrypt_with_private_key(
        private_key,
        encrypted
    )

    assert decrypted == message

    print("6. RSA encryption and decryption: PASSED")

    # Test incorrect password
    assert not database.verify_user(
        "TestUser",
        "WrongPassword"
    )

    assert database.get_user_private_key(
        "TestUser",
        "WrongPassword"
    ) is None

    print("7. Incorrect password rejection: PASSED")


print("\nAll database security tests passed!")
