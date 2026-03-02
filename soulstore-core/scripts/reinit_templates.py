"""清理重复的内置模板，只保留每类一套。可重复执行。
用法: 在 soulstore-core 目录下执行
  uv run python scripts/reinit_templates.py
然后执行 seed: PYTHONIOENCODING=utf-8 uv run python -m seeds.seed
"""
import asyncio
import sys

from sqlalchemy import text

from app.db.database import async_session


async def main() -> None:
    async with async_session() as session:
        # 内置模板去重：同名(org_id IS NULL)只保留 id 最小的一条
        # 先把 souls 的 template_id 指向保留的那条
        await session.execute(
            text("""
            UPDATE souls SET template_id = sub.keep_id
            FROM (
                SELECT a.id AS dup_id,
                    (SELECT b.id FROM soul_templates b
                     WHERE b.org_id IS NULL AND b.name = a.name
                     ORDER BY b.id LIMIT 1) AS keep_id
                FROM soul_templates a
                WHERE a.org_id IS NULL
                  AND a.id <> (SELECT b.id FROM soul_templates b
                               WHERE b.org_id IS NULL AND b.name = a.name
                               ORDER BY b.id LIMIT 1)
            ) sub
            WHERE souls.template_id = sub.dup_id
            """)
        )
        # 删除重复的内置模板（保留每个 name 下 id 最小的）
        r = await session.execute(
            text("""
            DELETE FROM soul_templates a
            USING soul_templates b
            WHERE a.org_id IS NULL AND b.org_id IS NULL AND a.name = b.name AND a.id > b.id
            """)
        )
        deleted_builtin = r.rowcount
        # 组织内模板去重：同 (name, org_id) 只保留 id 最小的一条
        await session.execute(
            text("""
            UPDATE souls SET template_id = sub.keep_id
            FROM (
                SELECT a.id AS dup_id,
                    (SELECT b.id FROM soul_templates b
                     WHERE b.org_id IS NOT NULL AND b.name = a.name AND b.org_id = a.org_id
                     ORDER BY b.id LIMIT 1) AS keep_id
                FROM soul_templates a
                WHERE a.org_id IS NOT NULL
                  AND a.id <> (SELECT b.id FROM soul_templates b
                               WHERE b.org_id IS NOT NULL AND b.name = a.name AND b.org_id = a.org_id
                               ORDER BY b.id LIMIT 1)
            ) sub
            WHERE souls.template_id = sub.dup_id
            """)
        )
        r2 = await session.execute(
            text("""
            DELETE FROM soul_templates a
            USING soul_templates b
            WHERE a.org_id IS NOT NULL AND b.org_id IS NOT NULL
              AND a.name = b.name AND a.org_id = b.org_id AND a.id > b.id
            """)
        )
        deleted_org = r2.rowcount
        await session.commit()
    print(f"模板去重完成: 内置模板删除 {deleted_builtin} 条重复, 组织内删除 {deleted_org} 条重复.")
    print("请执行 seed 补齐缺失的模板: PYTHONIOENCODING=utf-8 uv run python -m seeds.seed")


if __name__ == "__main__":
    asyncio.run(main())
    sys.exit(0)
