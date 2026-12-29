
import sqlite3
import hashlib
import secrets
import hmac

from pathlib import Path
from contextlib import contextmanager

from cryptography.hazmat.primitives import serialization

from security import (
    generate_rsa_key_pair,
    protect_private_key,
    unlock_private_key
)


# Database location
DB_FILE = Path(__file__).resolve().parent / "secureshare.db"

# Password hashing iterations
PASSWORD_ITERATIONS = 600_000

# SecureShare ID settings
SECURE_SHARE_ID_LENGTH = 8
SECURE_SHARE_ID_LIMIT = 100_000_000


# Database connection manager
@contextmanager
def database_connection():

    connection = sqlite3.connect(DB_FILE)

    try:

        connection.row_factory = sqlite3.Row

        # Enable foreign key checking
        connection.execute("PRAGMA foreign_keys = ON")

        with connection:
            yield connection

    finally:

        connection.close()


# Generate a unique SecureShare ID
def generate_unique_secure_share_id(connection):

    for attempt in range(1000):

        # Generate a random 8-digit ID
        secure_share_id = (
            f"{secrets.randbelow(SECURE_SHARE_ID_LIMIT):08d}"
        )

        # Check whether the ID already exists
        existing_id = connection.execute("""
            SELECT id
            FROM users
            WHERE secure_share_id = ?
        """, (secure_share_id,)).fetchone()

        if existing_id is None:

            return secure_share_id

    raise RuntimeError(
        "Unable to generate a unique SecureShare ID."
    )


# Create database tables
def create_database():

    with database_connection() as connection:

        # Users table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (

                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_salt BLOB NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,

                public_key BLOB,
                private_key_salt BLOB,
                private_key_nonce BLOB,
                encrypted_private_key BLOB,

                secure_share_id TEXT

            )
        """)

        # Check existing users table columns
        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(users)"
            ).fetchall()
        }

        # Add RSA columns if they do not already exist
        rsa_columns = {
            "public_key": "BLOB",
            "private_key_salt": "BLOB",
            "private_key_nonce": "BLOB",
            "encrypted_private_key": "BLOB"
        }

        for column, data_type in rsa_columns.items():

            if column not in columns:

                connection.execute(
                    f"ALTER TABLE users ADD COLUMN {column} {data_type}"
                )

        # Add SecureShare ID column to older databases
        if "secure_share_id" not in columns:

            connection.execute("""
                ALTER TABLE users
                ADD COLUMN secure_share_id TEXT
            """)

        # Assign IDs to existing accounts that do not have one
        users_without_ids = connection.execute("""
            SELECT id
            FROM users
            WHERE secure_share_id IS NULL
               OR secure_share_id = ''
        """).fetchall()

        for user in users_without_ids:

            secure_share_id = generate_unique_secure_share_id(
                connection
            )

            connection.execute("""
                UPDATE users

                SET secure_share_id = ?

                WHERE id = ?
            """, (
                secure_share_id,
                user["id"]
            ))

        # Make sure every SecureShare ID is unique
        connection.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_users_secure_share_id

            ON users(secure_share_id)
        """)

        # Files table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS files (

                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner_id INTEGER NOT NULL,
                original_filename TEXT NOT NULL,
                stored_filename TEXT NOT NULL UNIQUE,
                nonce BLOB NOT NULL,
                owner_encrypted_key BLOB NOT NULL,
                file_hash TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                uploaded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (owner_id) REFERENCES users(id)

            )
        """)

        # File sharing table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS file_shares (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                file_id INTEGER NOT NULL,
                sender_id INTEGER NOT NULL,
                receiver_id INTEGER NOT NULL,

                receiver_encrypted_key BLOB NOT NULL,

                permission TEXT NOT NULL DEFAULT 'download'
                    CHECK (permission IN ('download', 'view_only')),

                shared_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                status TEXT NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active', 'revoked')),

                FOREIGN KEY (file_id)
                    REFERENCES files(id) ON DELETE CASCADE,

                FOREIGN KEY (sender_id)
                    REFERENCES users(id) ON DELETE CASCADE,

                FOREIGN KEY (receiver_id)
                    REFERENCES users(id) ON DELETE CASCADE

            )
        """)

        # Prevent duplicate active shares of the same file
        # to the same recipient
        connection.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_unique_active_file_share

            ON file_shares(file_id, receiver_id)

            WHERE status = 'active'
        """)

        # Index for finding received files
        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_file_shares_receiver

            ON file_shares(receiver_id, status, shared_at DESC)
        """)

        # Index for finding files shared by the sender
        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_file_shares_sender

            ON file_shares(sender_id, status, shared_at DESC)
        """)

        # Activity history table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS activity_logs (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                user_id INTEGER NOT NULL,

                action TEXT NOT NULL,

                file_name TEXT,

                details TEXT,

                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (user_id)
                    REFERENCES users(id) ON DELETE CASCADE

            )
        """)

        # Index for finding a user's activity history
        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_activity_logs_user

            ON activity_logs(user_id, created_at DESC)
        """)


# Register a new user
def register_user(username, password):

    username = username.strip()

    if not username or not password:

        return False, "Username and password are required."

    # Generate password salt
    password_salt = secrets.token_bytes(16)

    # Hash password using PBKDF2-HMAC-SHA256
    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        password_salt,
        PASSWORD_ITERATIONS
    ).hex()

    # Generate RSA key pair
    public_key, private_key_data = generate_rsa_key_pair()

    # Protect private key with password-derived encryption
    (
        private_key_salt,
        private_key_nonce,
        encrypted_private_key
    ) = protect_private_key(private_key_data, password)

    # Generate and save a unique SecureShare ID
    for attempt in range(100):

        try:

            with database_connection() as connection:

                secure_share_id = generate_unique_secure_share_id(
                    connection
                )

                connection.execute("""
                    INSERT INTO users (
                        username,
                        password_salt,
                        password_hash,
                        public_key,
                        private_key_salt,
                        private_key_nonce,
                        encrypted_private_key,
                        secure_share_id
                    )

                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    username,
                    password_salt,
                    password_hash,
                    public_key,
                    private_key_salt,
                    private_key_nonce,
                    encrypted_private_key,
                    secure_share_id
                ))

            return True, "Account created successfully."

        except sqlite3.IntegrityError:

            # Check whether the username already exists
            with database_connection() as connection:

                existing_user = connection.execute("""
                    SELECT id
                    FROM users
                    WHERE username = ?
                """, (username,)).fetchone()

            if existing_user is not None:

                return False, "Username already exists."

            # Otherwise, try generating another SecureShare ID
            continue

    return False, (
        "Unable to generate a unique SecureShare ID. "
        "Please try again."
    )


# Verify user login
def verify_user(username, password):

    username = username.strip()

    with database_connection() as connection:

        user = connection.execute("""
            SELECT password_salt, password_hash
            FROM users
            WHERE username = ?
        """, (username,)).fetchone()

    if user is None:

        return False

    # Get password salt
    password_salt = user["password_salt"]

    # Convert old hexadecimal salt into bytes
    if isinstance(password_salt, str):

        password_salt = bytes.fromhex(password_salt)

    # Calculate password hash
    entered_password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        password_salt,
        PASSWORD_ITERATIONS
    ).hex()

    # Compare password hashes safely
    return hmac.compare_digest(
        entered_password_hash,
        user["password_hash"]
    )


# Get account information
def get_account_information(username):

    username = username.strip()

    with database_connection() as connection:

        user = connection.execute("""
            SELECT
                username,
                secure_share_id,
                created_at

            FROM users

            WHERE username = ?
        """, (username,)).fetchone()

    if user is None:

        return None

    return dict(user)


# Find a user using their SecureShare ID
def get_user_by_secure_share_id(secure_share_id):

    secure_share_id = str(secure_share_id).strip()

    # Validate the ID format
    if (
        len(secure_share_id) != SECURE_SHARE_ID_LENGTH
        or not secure_share_id.isdigit()
    ):

        return None

    with database_connection() as connection:

        user = connection.execute("""
            SELECT
                username,
                secure_share_id

            FROM users

            WHERE secure_share_id = ?
        """, (secure_share_id,)).fetchone()

    if user is None:

        return None

    return dict(user)


# Get and unlock user's private RSA key
def get_user_private_key(username, password):

    username = username.strip()

    # Verify password before accessing private key
    if not verify_user(username, password):

        return None

    with database_connection() as connection:

        user = connection.execute("""
            SELECT
                public_key,
                private_key_salt,
                private_key_nonce,
                encrypted_private_key

            FROM users
            WHERE username = ?
        """, (username,)).fetchone()

        if user is None:

            return None

        # Generate RSA keys for older accounts
        # that do not have RSA key information
        missing_key_data = any(
            user[column] is None
            for column in (
                "public_key",
                "private_key_salt",
                "private_key_nonce",
                "encrypted_private_key"
            )
        )

        if missing_key_data:

            public_key, private_key_data = generate_rsa_key_pair()

            (
                private_key_salt,
                private_key_nonce,
                encrypted_private_key
            ) = protect_private_key(private_key_data, password)

            connection.execute("""
                UPDATE users

                SET
                    public_key = ?,
                    private_key_salt = ?,
                    private_key_nonce = ?,
                    encrypted_private_key = ?

                WHERE username = ?
            """, (
                public_key,
                private_key_salt,
                private_key_nonce,
                encrypted_private_key,
                username
            ))

        else:

            public_key = user["public_key"]
            private_key_salt = user["private_key_salt"]
            private_key_nonce = user["private_key_nonce"]
            encrypted_private_key = user["encrypted_private_key"]

    # Unlock private key
    return unlock_private_key(
        private_key_salt,
        private_key_nonce,
        encrypted_private_key,
        password
    )


# Change user's password
def change_user_password(username, current_password, new_password):

    username = username.strip()

    if not username or not current_password or not new_password:

        return False, "All password fields are required."

    if current_password == new_password:

        return False, "New password must be different from the current password."

    # Verify current password
    if not verify_user(username, current_password):

        return False, "Current password is incorrect."

    # Unlock the existing private key
    private_key = get_user_private_key(
        username,
        current_password
    )

    if private_key is None:

        return False, "Unable to unlock your private key."

    # Convert the existing private key back into PEM data
    private_key_data = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    )

    # Generate a new password salt
    new_password_salt = secrets.token_bytes(16)

    # Hash the new password using PBKDF2-HMAC-SHA256
    new_password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        new_password.encode("utf-8"),
        new_password_salt,
        PASSWORD_ITERATIONS
    ).hex()

    # Protect the same private key using the new password
    (
        new_private_key_salt,
        new_private_key_nonce,
        new_encrypted_private_key
    ) = protect_private_key(
        private_key_data,
        new_password
    )

    # Update the account without changing its RSA public key
    with database_connection() as connection:

        result = connection.execute("""
            UPDATE users

            SET
                password_salt = ?,
                password_hash = ?,
                private_key_salt = ?,
                private_key_nonce = ?,
                encrypted_private_key = ?

            WHERE username = ?
        """, (
            new_password_salt,
            new_password_hash,
            new_private_key_salt,
            new_private_key_nonce,
            new_encrypted_private_key,
            username
        ))

        if result.rowcount != 1:

            return False, "Unable to update the account password."

    return True, "Password changed successfully."


# Get user's public RSA key
def get_user_public_key(username):

    username = username.strip()

    with database_connection() as connection:

        user = connection.execute("""
            SELECT public_key
            FROM users
            WHERE username = ?
        """, (username,)).fetchone()

    if user is None:

        return None

    return user["public_key"]


# Save an activity for a user
def log_activity(username, action, file_name=None, details=None):

    username = username.strip()

    if not username or not action:

        return False

    with database_connection() as connection:

        # Find the user's ID
        user = connection.execute("""
            SELECT id
            FROM users
            WHERE username = ?
        """, (username,)).fetchone()

        if user is None:

            return False

        # Insert activity record
        connection.execute("""
            INSERT INTO activity_logs (
                user_id,
                action,
                file_name,
                details
            )

            VALUES (?, ?, ?, ?)
        """, (
            user["id"],
            action,
            file_name,
            details
        ))

    return True


# Get activity history for a user
def get_activity_history(username):

    username = username.strip()

    with database_connection() as connection:

        activities = connection.execute("""
            SELECT
                activity_logs.id,
                activity_logs.action,
                activity_logs.file_name,
                activity_logs.details,
                activity_logs.created_at

            FROM activity_logs

            INNER JOIN users
                ON activity_logs.user_id = users.id

            WHERE users.username = ?

            ORDER BY
                activity_logs.created_at DESC,
                activity_logs.id DESC

        """, (username,)).fetchall()

    return [
        dict(activity)
        for activity in activities
    ]

# Delete a user account and its related database records
def delete_user_account(username):

    username = (username or "").strip()

    if not username:
        raise ValueError("Username is required.")

    with database_connection() as connection:

        # Find the user account
        user = connection.execute("""
            SELECT id
            FROM users
            WHERE username = ?
        """, (username,)).fetchone()

        if user is None:
            raise ValueError("User account not found.")

        user_id = user["id"]

        # Get the encrypted filenames owned by this user
        stored_files = connection.execute("""
            SELECT stored_filename
            FROM files
            WHERE owner_id = ?
        """, (user_id,)).fetchall()

        # Delete files owned by this user
        connection.execute("""
            DELETE FROM files
            WHERE owner_id = ?
        """, (user_id,))

        # Delete the user account
        connection.execute("""
            DELETE FROM users
            WHERE id = ?
        """, (user_id,))

    # Return filenames for removal from encrypted storage
    return [
        file["stored_filename"]
        for file in stored_files
    ]
