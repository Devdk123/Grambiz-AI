"""Live Row-Level Security (RLS) and pool isolation tests using grambiz_runtime."""

import asyncio
import os
import unittest
from uuid import uuid4

import psycopg

from app.core.config import get_settings
from app.core.database import build_pool


class MarketReportRlsLiveTests(unittest.TestCase):
    """Verify RLS enforcement, pool isolation, and privilege boundaries as grambiz_runtime."""

    def test_rls_context_isolation_and_privilege_boundaries(self) -> None:
        if not os.getenv("DATABASE_URL") or not os.getenv("DATABASE_SSL_ROOT_CERT"):
            self.skipTest("DATABASE_URL or DATABASE_SSL_ROOT_CERT not configured.")

        settings = get_settings()

        async def _run() -> None:
            # Force max_size=1 on a pool to prove pooled connection reuse never leaks GUC state.
            single_conn_settings = settings.model_copy(
                update={"db_pool_min_size": 1, "db_pool_max_size": 1}
            )
            pool = build_pool(single_conn_settings)
            await pool.open(wait=True, timeout=15.0)
            try:
                user_a = uuid4()
                user_b = uuid4()

                # 1. Missing GUC context denies reads (0 rows) and denies inserts (InsufficientPrivilege)
                async with pool.connection() as conn:
                    async with conn.transaction():
                        async with conn.cursor() as cur:
                            await cur.execute("SELECT current_user;")
                            self.assertEqual((await cur.fetchone())[0], "grambiz_runtime")

                            await cur.execute("SELECT count(*) FROM grambiz.market_reports;")
                            self.assertEqual((await cur.fetchone())[0], 0)

                            await cur.execute(
                                "SELECT count(*) FROM grambiz.market_report_places;"
                            )
                            self.assertEqual((await cur.fetchone())[0], 0)

                            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                                await cur.execute(
                                    "INSERT INTO grambiz.market_reports "
                                    "(user_id, latitude, longitude, business_type, radius_meters, metrics, coverage_warnings, source_timestamp) "
                                    "VALUES (%s, 26.9, 81.1, 'pharmacy', 1000, '{}'::jsonb, '[]'::jsonb, now());",
                                    (user_a,),
                                )

                # 2. Invalid UUID context fails closed
                async with pool.connection() as conn:
                    async with conn.transaction():
                        async with conn.cursor() as cur:
                            await cur.execute(
                                "SELECT set_config('grambiz.user_id', 'not-a-uuid', true);"
                            )
                            with self.assertRaises(psycopg.errors.InvalidTextRepresentation):
                                await cur.execute(
                                    "SELECT count(*) FROM grambiz.market_reports;"
                                )

                # 3. Cross-user INSERT claim is blocked by RLS WITH CHECK
                async with pool.connection() as conn:
                    async with conn.transaction():
                        async with conn.cursor() as cur:
                            await cur.execute(
                                "SELECT set_config('grambiz.user_id', %s, true);",
                                (str(user_b),),
                            )
                            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                                await cur.execute(
                                    "INSERT INTO grambiz.market_reports "
                                    "(user_id, latitude, longitude, business_type, radius_meters, metrics, coverage_warnings, source_timestamp) "
                                    "VALUES (%s, 26.9, 81.1, 'pharmacy', 1000, '{}'::jsonb, '[]'::jsonb, now());",
                                    (user_a,),
                                )

                # 4. Junction INSERT for unowned report_id is blocked by RLS WITH CHECK
                async with pool.connection() as conn:
                    async with conn.transaction():
                        async with conn.cursor() as cur:
                            await cur.execute(
                                "SELECT set_config('grambiz.user_id', %s, true);",
                                (str(user_b),),
                            )
                            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                                await cur.execute(
                                    "INSERT INTO grambiz.market_report_places "
                                    "(report_id, place_id, relationship_type) "
                                    "VALUES (%s, %s, 'competitor');",
                                    (uuid4(), uuid4()),
                                )

                # 5. Pool reuse after COMMIT clears transaction-local grambiz.user_id
                async with pool.connection() as conn:
                    async with conn.transaction():
                        async with conn.cursor() as cur:
                            await cur.execute(
                                "SELECT set_config('grambiz.user_id', %s, true);",
                                (str(user_a),),
                            )
                            await cur.execute(
                                "SELECT current_setting('grambiz.user_id', true);"
                            )
                            self.assertEqual((await cur.fetchone())[0], str(user_a))

                async with pool.connection() as conn:
                    async with conn.transaction():
                        async with conn.cursor() as cur:
                            await cur.execute(
                                "SELECT NULLIF(current_setting('grambiz.user_id', true), '');"
                            )
                            self.assertIsNone((await cur.fetchone())[0])

                # 6. Pool reuse after ROLLBACK clears transaction-local grambiz.user_id
                try:
                    async with pool.connection() as conn:
                        async with conn.transaction():
                            async with conn.cursor() as cur:
                                await cur.execute(
                                    "SELECT set_config('grambiz.user_id', %s, true);",
                                    (str(user_b),),
                                )
                                raise RuntimeError("force rollback")
                except RuntimeError:
                    pass

                async with pool.connection() as conn:
                    async with conn.transaction():
                        async with conn.cursor() as cur:
                            await cur.execute(
                                "SELECT NULLIF(current_setting('grambiz.user_id', true), '');"
                            )
                            self.assertIsNone((await cur.fetchone())[0])

                # 7. Runtime role cannot disable RLS or alter policies
                forbidden_rls_ops = [
                    "ALTER TABLE grambiz.market_reports DISABLE ROW LEVEL SECURITY;",
                    "ALTER TABLE grambiz.market_report_places DISABLE ROW LEVEL SECURITY;",
                    "DROP POLICY market_reports_select_own ON grambiz.market_reports;",
                    "CREATE POLICY bypass ON grambiz.market_reports FOR ALL TO grambiz_runtime USING (true);",
                ]
                for stmt in forbidden_rls_ops:
                    async with pool.connection() as conn:
                        async with conn.cursor() as cur:
                            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                                await cur.execute(stmt)
            finally:
                await pool.close()

        asyncio.run(_run(), loop_factory=asyncio.SelectorEventLoop)

    def test_concurrent_transactions_do_not_leak_user_context(self) -> None:
        if not os.getenv("DATABASE_URL") or not os.getenv("DATABASE_SSL_ROOT_CERT"):
            self.skipTest("DATABASE_URL or DATABASE_SSL_ROOT_CERT not configured.")

        settings = get_settings()

        async def _run() -> None:
            pool = build_pool(settings)
            await pool.open(wait=True, timeout=15.0)
            try:
                user_a = str(uuid4())
                user_b = str(uuid4())

                async def _tx(uid: str) -> str | None:
                    async with pool.connection() as conn:
                        async with conn.transaction():
                            async with conn.cursor() as cur:
                                await cur.execute(
                                    "SELECT set_config('grambiz.user_id', %s, true);",
                                    (uid,),
                                )
                                await asyncio.sleep(0.05)
                                await cur.execute(
                                    "SELECT current_setting('grambiz.user_id', true);"
                                )
                                row = await cur.fetchone()
                                return row[0] if row else None

                res_a, res_b = await asyncio.gather(_tx(user_a), _tx(user_b))
                self.assertEqual(res_a, user_a)
                self.assertEqual(res_b, user_b)
            finally:
                await pool.close()

        asyncio.run(_run(), loop_factory=asyncio.SelectorEventLoop)


if __name__ == "__main__":
    unittest.main()
