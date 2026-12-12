from dotenv import load_dotenv
import os
import asyncio
import bcrypt
import jwt
from jwt.exceptions import InvalidTokenError
from datetime import datetime, timedelta, timezone
import hashlib
import uuid
import secrets


load_dotenv()
ACCESS_KEY: str = os.getenv("ACCESS_TOKEN_SECRET")
ACCESS_AGE: int = 15
ALGORITHM: str = "HS256"
REFRESH_AGE = timedelta(days=7)


async def authenticate(conn, identifier: str, password: str) -> dict | None:
    column: str = "email" if "@" in identifier else "username"
    cur = await conn.execute(f"SELECT id, username, email, password_hash FROM users WHERE {column} = %s", (identifier,))
    row = await cur.fetchone()
    if row is None:
        return None

    id, username, email, password_hash  = row
    passwordMatch: bool = await asyncio.to_thread(
        bcrypt.checkpw, password.encode("utf-8"), password_hash.encode("utf-8")
    )

    return {"id": id, "name": username, "email": email} if passwordMatch else None

async def get_user_id(conn, id: int) -> dict:
    cur = await conn.execute("SELECT username, email FROM users WHERE id = %s", (id,))
    row = await cur.fetchone()
    if row is None:
        return None

    return {"id": id, "name": row[0], "email": row[1]}


def generate_jwt(user: dict) -> str:
    now = datetime.now(timezone.utc)
    # return jwt.encode({**user,"iat": now, "exp": now + timedelta(minutes=ACCESS_AGE)}, ACCESS_KEY, algorithm=ALGORITHM)
    print("ACCESS TOKEN GENERATED")
    return jwt.encode({**user,"iat": now, "exp": now + timedelta(seconds=10)}, ACCESS_KEY, algorithm=ALGORITHM)

def verify_jwt(token: str) -> dict | None:
    try:
        return jwt.decode(token, ACCESS_KEY, algorithms=[ALGORITHM])
    except InvalidTokenError as error:
        return None


def hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()

async def generate_refresh_token(conn, user_id: int, family_id: uuid.UUID | None = None) -> str:
    raw_token: str = secrets.token_urlsafe(32)
    await conn.execute("""
        INSERT INTO refresh_tokens (token_hash, user_id, family_id, expires_at)
        VALUES (%s, %s, %s, now() + %s)
    """, (hash_token(raw_token), user_id, family_id or uuid.uuid4(), timedelta(seconds=15)))
    print("REFRESH TOKEN GENERATED")
    return raw_token

async def rotate_refresh_token(conn, raw_token: str) -> tuple[int, str] | None:
    refresh_hash: bytes = hash_token(raw_token)

    async with conn.transaction():
        cur = await conn.execute("""
            UPDATE refresh_tokens
                SET used_at = now()
            WHERE token_hash = %s
                AND used_at IS NULL
                AND revoked_at IS NULL
                AND expires_at > now()
            RETURNING user_id, family_id
            """, (refresh_hash,))
        row = await cur.fetchone()

        if row:
            user_id, family_id = row
            new_raw: str = await generate_refresh_token(conn, user_id, family_id)
            return user_id, new_raw

        cur = await conn.execute("""
            SELECT family_id
            FROM refresh_tokens 
            WHERE token_hash = %s 
                AND used_at IS NOT NULL
            """, (refresh_hash,))
        reused = await cur.fetchone()

        if reused:
            await conn.execute("""
                UPDATE refresh_tokens SET revoked_at = now()
                WHERE family_id = %s
                    AND revoked_at IS NULL
                """,
                (reused[0],)
            )
        return None

async def revoke_family(conn, raw_token: str) -> None:
    await conn.execute("""
        UPDATE refresh_tokens 
        SET revoked_at = now()
        WHERE revoked_at IS NULL
            AND family_id = (SELECT family_id FROM refresh_tokens WHERE token_hash = %s)
        """, (hash_token(raw_token),)
    )