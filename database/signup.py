import bcrypt
import asyncio


async def get_user(conn, identifier: str) -> bool:
    column: str = "email" if "@" in identifier else "username"
    cur = await conn.execute("""
        SELECT EXISTS(
            SELECT 1 FROM users WHERE %s = %s
        )
    """, (column, identifier))

    return (await cur.fetchone())[0]

def generate_pass_hash(password_string: str) -> str :
    return bcrypt.hashpw(password_string.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")

async def generate_user(conn, user_info) -> bool:
    password_hash: str = await asyncio.to_thread(generate_pass_hash(user_info.password))
    await conn.execute("""
        INSERT INTO users (username, email, password_hash)
        VALUES (%s, %s, %s)
    """, (user_info.username, user_info.email, password_hash))

    return True
