
from security import (
    encrypt_file_data,
    decrypt_file_data,
    calculate_sha256
)


# Sample file content
original_data = b"This is a SecureShare file encryption test."

# Encrypt the file
encryption_key, nonce, encrypted_data, file_hash = (
    encrypt_file_data(original_data)
)

print("1. AES-256-GCM file encryption: PASSED")


# Decrypt the file
decrypted_data = decrypt_file_data(
    encrypted_data,
    encryption_key,
    nonce,
    file_hash
)

assert decrypted_data == original_data

print("2. AES file decryption: PASSED")


# Test SHA-256 hash
assert calculate_sha256(decrypted_data) == file_hash

print("3. SHA-256 verification: PASSED")


# Test encrypted file tampering
tampered_data = bytearray(encrypted_data)
tampered_data[0] ^= 1

try:

    decrypt_file_data(
        bytes(tampered_data),
        encryption_key,
        nonce,
        file_hash
    )

    raise AssertionError("Tampered file was accepted!")

except ValueError:

    print("4. File tampering detection: PASSED")


# Test incorrect SHA-256 hash
try:

    decrypt_file_data(
        encrypted_data,
        encryption_key,
        nonce,
        "0" * 64
    )

    raise AssertionError("Incorrect hash was accepted!")

except ValueError:

    print("5. Incorrect hash rejection: PASSED")


print("\nAll file security tests passed successfully!")
