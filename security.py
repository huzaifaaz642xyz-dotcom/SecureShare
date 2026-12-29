
import os
import hashlib
import hmac

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag


# Password protection settings
PASSWORD_ITERATIONS = 600_000


# Generate RSA public and private keys
def generate_rsa_key_pair():

    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048
    )

    public_key = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )

    private_key_data = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    )

    return public_key, private_key_data


# Generate a separate encryption key from the user's password
def derive_key(password, salt):

    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PASSWORD_ITERATIONS,
        dklen=32
    )


# Protect the private key using AES-GCM
def protect_private_key(private_key_data, password):

    salt = os.urandom(16)
    nonce = os.urandom(12)

    encryption_key = derive_key(password, salt)

    encrypted_private_key = AESGCM(encryption_key).encrypt(
        nonce,
        private_key_data,
        None
    )

    return salt, nonce, encrypted_private_key


# Unlock the private key using the user's password
def unlock_private_key(salt, nonce, encrypted_private_key, password):

    encryption_key = derive_key(password, salt)

    try:

        private_key_data = AESGCM(encryption_key).decrypt(
            nonce,
            encrypted_private_key,
            None
        )

        return serialization.load_pem_private_key(
            private_key_data,
            password=None
        )

    except InvalidTag:
        return None


# Encrypt data using the receiver's public key
def encrypt_with_public_key(public_key_data, data):

    public_key = serialization.load_pem_public_key(public_key_data)

    return public_key.encrypt(
        data,
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None
        )
    )


# Decrypt data using the receiver's private key
def decrypt_with_private_key(private_key, encrypted_data):

    return private_key.decrypt(
        encrypted_data,
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None
        )
    )


# Calculate SHA-256 hash of file data
def calculate_sha256(file_data):

    return hashlib.sha256(file_data).hexdigest()


# Encrypt file data using AES-256-GCM
def encrypt_file_data(file_data):

    encryption_key = os.urandom(32)
    nonce = os.urandom(12)

    encrypted_data = AESGCM(encryption_key).encrypt(
        nonce,
        file_data,
        None
    )

    file_hash = calculate_sha256(file_data)

    return encryption_key, nonce, encrypted_data, file_hash


# Decrypt file data and verify its integrity
def decrypt_file_data(
    encrypted_data,
    encryption_key,
    nonce,
    expected_hash
):

    try:

        decrypted_data = AESGCM(encryption_key).decrypt(
            nonce,
            encrypted_data,
            None
        )

    except InvalidTag as error:

        raise ValueError(
            "Encrypted file authentication failed. "
            "The file may have been modified."
        ) from error

    actual_hash = calculate_sha256(decrypted_data)

    if not hmac.compare_digest(actual_hash, expected_hash):

        raise ValueError(
            "SHA-256 integrity verification failed."
        )

    return decrypted_data
