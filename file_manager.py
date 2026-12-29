
from pathlib import Path
import secrets
import sqlite3

from database import (
    database_connection,
    log_activity,
    delete_user_account as delete_user_account_from_database
)

from security import (
    encrypt_file_data,
    encrypt_with_public_key,
    decrypt_with_private_key,
    decrypt_file_data
)


# Folder for storing encrypted files
STORAGE_DIR = (
    Path(__file__).resolve().parent
    / "storage"
    / "encrypted_files"
)


# Upload and encrypt a file
def upload_file(file_path, username):

    username = username.strip()
    source_path = Path(file_path)

    # Check selected file
    if not source_path.is_file():

        raise FileNotFoundError("Selected file was not found.")

    if not username:

        raise ValueError("Username is required.")

    # Get owner's database ID and public key
    with database_connection() as connection:

        user = connection.execute("""
            SELECT id, public_key
            FROM users
            WHERE username = ?
        """, (username,)).fetchone()

    if user is None:

        raise ValueError("User account not found.")

    if user["public_key"] is None:

        raise ValueError("User RSA public key is not available.")

    owner_id = user["id"]
    public_key = user["public_key"]

    # Read original file
    original_data = source_path.read_bytes()

    # Encrypt file using AES-256-GCM
    (
        encryption_key,
        nonce,
        encrypted_data,
        file_hash
    ) = encrypt_file_data(original_data)

    # Protect AES key using owner's RSA public key
    encrypted_key = encrypt_with_public_key(
        public_key,
        encryption_key
    )

    # Create encrypted storage folder
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)

    # Generate a random storage filename
    stored_filename = secrets.token_hex(16) + ".enc"

    stored_path = STORAGE_DIR / stored_filename
    storage_file_created = False

    try:

        # Save encrypted file
        with stored_path.open("xb") as encrypted_file:

            storage_file_created = True
            encrypted_file.write(encrypted_data)

        # Save file information in database
        with database_connection() as connection:

            cursor = connection.execute("""
                INSERT INTO files (
                    owner_id,
                    original_filename,
                    stored_filename,
                    nonce,
                    owner_encrypted_key,
                    file_hash,
                    file_size
                )

                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                owner_id,
                source_path.name,
                stored_filename,
                nonce,
                encrypted_key,
                file_hash,
                len(original_data)
            ))

            file_id = cursor.lastrowid

    except Exception:

        # Remove encrypted file if database saving fails
        if storage_file_created and stored_path.exists():

            stored_path.unlink()

        raise

    # Record upload activity
    log_activity(
        username,
        "File Uploaded",
        source_path.name,
        "File uploaded and encrypted successfully."
    )

    # Return uploaded file information
    return {
        "id": file_id,
        "original_filename": source_path.name,
        "stored_filename": stored_filename,
        "file_size": len(original_data)
    }


# Get files uploaded by a particular user
def get_uploaded_files(username):

    username = username.strip()

    with database_connection() as connection:

        user = connection.execute("""
            SELECT id
            FROM users
            WHERE username = ?
        """, (username,)).fetchone()

        if user is None:

            return []

        files = connection.execute("""
            SELECT
                id,
                original_filename,
                file_size,
                uploaded_at

            FROM files

            WHERE owner_id = ?

            ORDER BY uploaded_at DESC
        """, (user["id"],)).fetchall()

    return [dict(file) for file in files]


# Get registered users except the logged-in user
def get_registered_users(username):

    username = username.strip()

    with database_connection() as connection:

        users = connection.execute("""
            SELECT username
            FROM users
            WHERE username != ?
            ORDER BY username
        """, (username,)).fetchall()

    return [user["username"] for user in users]


# Share an uploaded file with another registered user
def share_file(
    file_id,
    sender_username,
    receiver_username,
    sender_private_key,
    permission="download"
):

    sender_username = sender_username.strip()
    receiver_username = receiver_username.strip()

    # Check required information
    if not sender_username or not receiver_username:

        raise ValueError("Sender and receiver usernames are required.")

    if sender_private_key is None:

        raise ValueError("Sender's private key is not available.")

    # Check sharing permission
    if permission not in ("download", "view_only"):

        raise ValueError("Invalid sharing permission.")

    # Check file ID
    try:

        file_id = int(file_id)

    except (TypeError, ValueError):

        raise ValueError("Invalid file selection.")

    # Get sender, receiver and uploaded file information
    with database_connection() as connection:

        sender = connection.execute("""
            SELECT id
            FROM users
            WHERE username = ?
        """, (sender_username,)).fetchone()

        receiver = connection.execute("""
            SELECT id, public_key
            FROM users
            WHERE username = ?
        """, (receiver_username,)).fetchone()

        if sender is None:

            raise ValueError("Sender account not found.")

        if receiver is None:

            raise ValueError("Recipient account not found.")

        # Prevent sharing with the same account
        if sender["id"] == receiver["id"]:

            raise ValueError("You cannot share a file with yourself.")

        # Check whether the file belongs to the sender
        file = connection.execute("""
            SELECT
                id,
                original_filename,
                stored_filename,
                owner_encrypted_key

            FROM files

            WHERE id = ? AND owner_id = ?
        """, (file_id, sender["id"])).fetchone()

    if file is None:

        raise ValueError("Selected file does not belong to you.")

    if receiver["public_key"] is None:

        raise ValueError(
            "Recipient RSA key is not available. "
            "Ask the recipient to log in once."
        )

    # Check whether encrypted file exists
    stored_path = STORAGE_DIR / file["stored_filename"]

    if not stored_path.is_file():

        raise FileNotFoundError("Encrypted file is missing from storage.")

    # Unlock the file's AES key using sender's private RSA key
    try:

        encryption_key = decrypt_with_private_key(
            sender_private_key,
            file["owner_encrypted_key"]
        )

    except Exception as error:

        raise ValueError(
            "Could not unlock the file encryption key."
        ) from error

    # Protect AES key using recipient's public RSA key
    receiver_encrypted_key = encrypt_with_public_key(
        receiver["public_key"],
        encryption_key
    )

    # Save sharing information
    try:

        with database_connection() as connection:

            cursor = connection.execute("""
                INSERT INTO file_shares (
                    file_id,
                    sender_id,
                    receiver_id,
                    receiver_encrypted_key,
                    permission
                )

                VALUES (?, ?, ?, ?, ?)
            """, (
                file_id,
                sender["id"],
                receiver["id"],
                receiver_encrypted_key,
                permission
            ))

            share_id = cursor.lastrowid

    except sqlite3.IntegrityError as error:

        raise ValueError(
            "This file is already actively shared with this user."
        ) from error

    # Record activity for sender
    log_activity(
        sender_username,
        "File Shared",
        file["original_filename"],
        f"Shared with {receiver_username} ({permission} permission)."
    )

    # Record activity for receiver
    log_activity(
        receiver_username,
        "File Received",
        file["original_filename"],
        f"Received from {sender_username} ({permission} permission)."
    )

    # Return sharing information
    return {
        "share_id": share_id,
        "file_id": file_id,
        "receiver_username": receiver_username,
        "permission": permission
    }


# Get files shared with the logged-in user
def get_received_files(username):

    username = username.strip()

    with database_connection() as connection:

        user = connection.execute("""
            SELECT id
            FROM users
            WHERE username = ?
        """, (username,)).fetchone()

        if user is None:

            return []

        files = connection.execute("""
            SELECT
                fs.id AS share_id,
                f.id AS file_id,
                f.original_filename,
                f.file_size,
                fs.permission,
                fs.shared_at,
                sender.username AS sender_username

            FROM file_shares fs

            JOIN files f
                ON fs.file_id = f.id

            JOIN users sender
                ON fs.sender_id = sender.id

            WHERE fs.receiver_id = ?
            AND fs.status = 'active'

            ORDER BY fs.shared_at DESC
        """, (user["id"],)).fetchall()

    return [dict(file) for file in files]


# Decrypt a received file and verify its integrity
def _decrypt_received_file(
    share_id,
    receiver_username,
    receiver_private_key,
    required_permission
):

    receiver_username = receiver_username.strip()

    if not receiver_username:

        raise ValueError("Username is required.")

    if receiver_private_key is None:

        raise ValueError("Receiver's private key is not available.")

    # Check share ID
    try:

        share_id = int(share_id)

    except (TypeError, ValueError):

        raise ValueError("Invalid shared file selection.")

    # Get receiver's account ID
    with database_connection() as connection:

        receiver = connection.execute("""
            SELECT id
            FROM users
            WHERE username = ?
        """, (receiver_username,)).fetchone()

        if receiver is None:

            raise ValueError("Receiver account not found.")

        # Get the shared file information
        shared_file = connection.execute("""
            SELECT
                fs.id AS share_id,
                fs.receiver_encrypted_key,
                fs.permission,
                f.original_filename,
                f.stored_filename,
                f.nonce,
                f.file_hash,
                sender.username AS sender_username

            FROM file_shares fs

            JOIN files f
                ON fs.file_id = f.id

            JOIN users sender
                ON fs.sender_id = sender.id

            WHERE fs.id = ?
            AND fs.receiver_id = ?
            AND fs.status = 'active'
        """, (share_id, receiver["id"])).fetchone()

    if shared_file is None:

        raise ValueError(
            "This shared file is no longer available."
        )

    # Check the recipient's permission
    if shared_file["permission"] != required_permission:

        if required_permission == "download":

            raise ValueError(
                "This file is view-only. Download is not allowed."
            )

        raise ValueError("You do not have permission to view this file.")

    # Find encrypted file in storage
    stored_path = STORAGE_DIR / shared_file["stored_filename"]

    if not stored_path.is_file():

        raise FileNotFoundError(
            "Encrypted file is missing from storage."
        )

    # Read encrypted file
    encrypted_data = stored_path.read_bytes()

    try:

        # Unlock AES key using receiver's private RSA key
        encryption_key = decrypt_with_private_key(
            receiver_private_key,
            shared_file["receiver_encrypted_key"]
        )

        # Decrypt file and verify SHA-256 integrity
        original_data = decrypt_file_data(
            encrypted_data,
            encryption_key,
            shared_file["nonce"],
            shared_file["file_hash"]
        )

    except Exception as error:

        raise ValueError(
            "File decryption or integrity verification failed."
        ) from error

    return shared_file, original_data


# Download a received file
def download_shared_file(
    share_id,
    receiver_username,
    receiver_private_key,
    destination_path
):

    if destination_path is None or not str(destination_path).strip():

        raise ValueError("Please select a download location.")

    # Decrypt only if download permission is available
    shared_file, original_data = _decrypt_received_file(
        share_id,
        receiver_username,
        receiver_private_key,
        "download"
    )

    # Get selected destination
    destination = Path(destination_path).expanduser()

    if not destination.parent.is_dir():

        raise FileNotFoundError(
            "Selected download folder does not exist."
        )

    if destination.is_dir():

        raise ValueError("Please select a file name, not a folder.")

    # Prevent overwriting the encrypted storage file
    encrypted_path = STORAGE_DIR / shared_file["stored_filename"]

    if destination.resolve() == encrypted_path.resolve():

        raise ValueError("Invalid download location.")

    # Save decrypted file
    destination.write_bytes(original_data)

    # Record download activity
    log_activity(
        receiver_username,
        "File Downloaded",
        shared_file["original_filename"],
        f"Downloaded from {shared_file['sender_username']}."
    )

    return {
        "original_filename": shared_file["original_filename"],
        "saved_path": str(destination),
        "file_size": len(original_data)
    }


# View a received file with view-only permission
def view_shared_file(
    share_id,
    receiver_username,
    receiver_private_key
):

    # Decrypt only if view-only permission is available
    shared_file, original_data = _decrypt_received_file(
        share_id,
        receiver_username,
        receiver_private_key,
        "view_only"
    )

    # Record view activity
    log_activity(
        receiver_username,
        "File Viewed",
        shared_file["original_filename"],
        f"Viewed from {shared_file['sender_username']}."
    )

    return {
        "original_filename": shared_file["original_filename"],
        "file_data": original_data,
        "file_size": len(original_data)
    }


# Get all files shared by the logged-in user
def get_my_shared_files(username):

    username = username.strip()

    if not username:

        return []

    with database_connection() as connection:

        sender = connection.execute("""
            SELECT id
            FROM users
            WHERE username = ?
        """, (username,)).fetchone()

        if sender is None:

            return []

        # Get active and revoked sharing records
        shared_files = connection.execute("""
            SELECT
                fs.id AS share_id,
                f.id AS file_id,
                f.original_filename,
                f.file_size,
                recipient.username AS receiver_username,
                fs.permission,
                fs.shared_at,
                fs.status

            FROM file_shares fs

            JOIN files f
                ON fs.file_id = f.id

            JOIN users recipient
                ON fs.receiver_id = recipient.id

            WHERE fs.sender_id = ?

            ORDER BY fs.shared_at DESC
        """, (sender["id"],)).fetchall()

    return [dict(file) for file in shared_files]


# Revoke a recipient's access to a shared file
def revoke_file_access(share_id, sender_username):

    sender_username = sender_username.strip()

    if not sender_username:

        raise ValueError("Sender username is required.")

    # Check share ID
    try:

        share_id = int(share_id)

    except (TypeError, ValueError):

        raise ValueError("Invalid shared file selection.")

    # Get sender's account ID
    with database_connection() as connection:

        sender = connection.execute("""
            SELECT id
            FROM users
            WHERE username = ?
        """, (sender_username,)).fetchone()

        if sender is None:

            raise ValueError("Sender account not found.")

        # Check whether this share belongs to the sender
        shared_file = connection.execute("""
            SELECT
                fs.id,
                fs.status,
                f.original_filename,
                recipient.username AS receiver_username

            FROM file_shares fs

            JOIN files f
                ON fs.file_id = f.id

            JOIN users recipient
                ON fs.receiver_id = recipient.id

            WHERE fs.id = ?
            AND fs.sender_id = ?
        """, (share_id, sender["id"])).fetchone()

        if shared_file is None:

            raise ValueError(
                "This shared file does not belong to your account."
            )

        # Check whether access has already been revoked
        if shared_file["status"] == "revoked":

            raise ValueError(
                "Access to this file has already been revoked."
            )

        # Update sharing status
        cursor = connection.execute("""
            UPDATE file_shares

            SET status = 'revoked'

            WHERE id = ?
            AND sender_id = ?
            AND status = 'active'
        """, (share_id, sender["id"]))

        if cursor.rowcount != 1:

            raise ValueError(
                "Could not revoke access. Please refresh and try again."
            )

    # Record activity for sender
    log_activity(
        sender_username,
        "Access Revoked",
        shared_file["original_filename"],
        f"Revoked access for {shared_file['receiver_username']}."
    )

    # Record activity for receiver
    log_activity(
        shared_file["receiver_username"],
        "Access Revoked",
        shared_file["original_filename"],
        f"Access was revoked by {sender_username}."
    )

    # Return revocation information
    return {
        "share_id": share_id,
        "original_filename": shared_file["original_filename"],
        "receiver_username": shared_file["receiver_username"],
        "status": "revoked"
    }

# Permanently delete a user's account and owned encrypted files
def delete_user_account(username):

    username = username.strip()

    if not username:

        raise ValueError("Username is required.")

    # Delete account information and database records
    # The database function returns the user's stored filenames
    stored_filenames = delete_user_account_from_database(username)

    deleted_files = 0
    failed_files = []

    # Remove the user's encrypted files from storage
    for stored_filename in stored_filenames:

        # Make sure the filename is valid
        if not isinstance(stored_filename, str) or not stored_filename:

            continue

        # Prevent deleting files outside the encrypted storage folder
        if (
            Path(stored_filename).name != stored_filename
            or "/" in stored_filename
            or "\\" in stored_filename
            or not stored_filename.lower().endswith(".enc")
        ):

            failed_files.append(stored_filename)
            continue

        stored_path = STORAGE_DIR / stored_filename

        try:

            # Delete the encrypted file if it exists
            if stored_path.is_file():

                stored_path.unlink()
                deleted_files += 1

        except OSError:

            # Keep track of files that could not be removed
            failed_files.append(stored_filename)

    # Return deletion information
    return {
        "deleted_files": deleted_files,
        "failed_files": failed_files
    }
