
from security import (
    generate_rsa_key_pair,
    protect_private_key,
    unlock_private_key,
    encrypt_with_public_key,
    decrypt_with_private_key
)

# Generate RSA keys
public_key, private_key_data = generate_rsa_key_pair()
print("1. RSA key generation: PASSED")

# Protect the private key
salt, nonce, encrypted_key = protect_private_key(
    private_key_data, "TestPassword123"
)
print("2. Private key protection: PASSED")

# Unlock using the correct password
private_key = unlock_private_key(
    salt, nonce, encrypted_key, "TestPassword123"
)

assert private_key is not None
print("3. Correct password unlock: PASSED")

# Try unlocking with the wrong password
wrong_key = unlock_private_key(
    salt, nonce, encrypted_key, "WrongPassword"
)

assert wrong_key is None
print("4. Wrong password rejection: PASSED")

# Test RSA encryption and decryption
message = b"SecureShare test message"

encrypted_message = encrypt_with_public_key(
    public_key, message
)

decrypted_message = decrypt_with_private_key(
    private_key, encrypted_message
)

assert decrypted_message == message
print("5. RSA encryption and decryption: PASSED")

print("\nAll security tests passed successfully!")
