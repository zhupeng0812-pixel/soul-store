"""Add built-in summarize skill metadata.

Revision ID: 030a
Revises: 029_chat_session_model_binding
Create Date: 2026-03-24

"""

from typing import Sequence, Union

from alembic import op

revision: str = "030a"
down_revision: Union[str, None] = "029_chat_session_model_binding"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO skills (
            slug,
            display_name,
            description,
            version,
            category,
            tags,
            status,
            is_builtin,
            skill_content,
            requires_bins,
            requires_env,
            requires_os
        )
        VALUES (
            'summarize',
            'Summarize',
            'Summarize URLs or files with the summarize CLI (web, PDFs, images, audio, YouTube).',
            '1.0.0',
            'tool',
            ARRAY['summary', 'cli', 'clawhub'],
            'approved',
            true,
            '---\nname: summarize\ndescription: Summarize URLs or files with the summarize CLI (web, PDFs, images, audio, YouTube).\nhomepage: https://summarize.sh\nmetadata: {"clawdbot":{"emoji":"🧾","requires":{"bins":["summarize"]},"install":[{"id":"brew","kind":"brew","formula":"steipete/tap/summarize","bins":["summarize"],"label":"Install summarize (brew)"}]}}\n---\n\n# Summarize\n\nFast CLI to summarize URLs, local files, and YouTube links.\n\n## Quick start\n\n```bash\nsummarize "https://example.com" --model google/gemini-3-flash-preview\nsummarize "/path/to/file.pdf" --model google/gemini-3-flash-preview\nsummarize "https://youtu.be/dQw4w9WgXcQ" --youtube auto\n```\n\n## Model + keys\n\nSet the API key for your chosen provider:\n- OpenAI: `OPENAI_API_KEY`\n- Anthropic: `ANTHROPIC_API_KEY`\n- xAI: `XAI_API_KEY`\n- Google: `GEMINI_API_KEY` (aliases: `GOOGLE_GENERATIVE_AI_API_KEY`, `GOOGLE_API_KEY`)\n\nDefault model is `google/gemini-3-flash-preview` if none is set.\n\n## Useful flags\n\n- `--length short|medium|long|xl|xxl|<chars>`\n- `--max-output-tokens <count>`\n- `--extract-only` (URLs only)\n- `--json` (machine readable)\n- `--firecrawl auto|off|always` (fallback extraction)\n- `--youtube auto` (Apify fallback if `APIFY_API_TOKEN` set)\n\n## Config\n\nOptional config file: `~/.summarize/config.json`\n\n```json\n{ "model": "openai/gpt-5.2" }\n```\n\nOptional services:\n- `FIRECRAWL_API_KEY` for blocked sites\n- `APIFY_API_TOKEN` for YouTube fallback',
            ARRAY['summarize'],
            ARRAY[]::varchar[],
            ARRAY[]::varchar[]
        )
        ON CONFLICT (slug) DO NOTHING
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM skills WHERE slug = 'summarize' AND is_builtin IS true")
