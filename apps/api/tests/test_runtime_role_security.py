"""Live security verification tests for the least-privilege grambiz_runtime role."""

import asyncio
import os
import unittest

import psycopg

from app.core.config import get_settings
from app.core.database import build_pool


class RuntimeRoleSecurityTests(unittest.TestCase):
    """Verify grambiz_runtime attributes, TLS, and privilege boundaries."""

    def test_runtime_role_attributes_and_denied_privileges(self) -> None:
        if not os.getenv("DATABASE_URL") or not os.getenv("DATABASE_SSL_ROOT_CERT"):
            self.skipTest("DATABASE_URL or DATABASE_SSL_ROOT_CERT not configured.")

        settings = get_settings()

        async def _run() -> None:
            pool = build_pool(settings)
            await pool.open(wait=True, timeout=15.0)
            try:
                async with pool.connection() as conn:
                    async with conn.cursor() as cur:
                        await cur.execute("SELECT current_user;")
                        row = await cur.fetchone()
                        self.assertIsNotNone(row)
                        self.assertEqual(row[0], "grambiz_runtime")

                        await cur.execute(
                            "SELECT rolsuper, rolinherit, rolcreaterole, rolcreatedb, "
                            "rolcanlogin, rolreplication, rolbypassrls "
                            "FROM pg_roles WHERE rolname = current_user;"
                        )
                        attrs = await cur.fetchone()
                        self.assertEqual(
                            attrs,
                            (False, True, False, False, True, False, False),
                        )

                forbidden_statements = [
                    "CREATE SCHEMA grambiz_forbidden_test;",
                    "CREATE TABLE grambiz.forbidden_test (id INT);",
                    "CREATE ROLE grambiz_forbidden_role;",
                    "SELECT count(*) FROM auth.users;",
                    "SELECT count(*) FROM storage.buckets;",
                    "SELECT version FROM grambiz.schema_migrations;",
                    "DELETE FROM grambiz.places WHERE false;",
                    "DELETE FROM grambiz.market_reports WHERE false;",
                    "UPDATE grambiz.market_reports SET searched_location = 'x' WHERE false;",
                ]

                for stmt in forbidden_statements:
                    async with pool.connection() as conn:
                        async with conn.cursor() as cur:
                            with self.assertRaises(
                                psycopg.errors.InsufficientPrivilege,
                                msg=f"Expected InsufficientPrivilege for: {stmt}",
                            ):
                                await cur.execute(stmt)
            finally:
                await pool.close()

        asyncio.run(_run(), loop_factory=asyncio.SelectorEventLoop)


if __name__ == "__main__":
    unittest.main()
