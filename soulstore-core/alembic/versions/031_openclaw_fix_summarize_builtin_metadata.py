"""Fix built-in summarize skill metadata to match official ClawHub bundle.

Revision ID: 031a
Revises: 030a
Create Date: 2026-03-24

"""

from typing import Sequence, Union

from alembic import op

revision: str = "031a"
down_revision: Union[str, None] = "030a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE skills
        SET
            display_name = 'Summarize',
            description = 'Summarize URLs or files with the summarize CLI (web, PDFs, images, audio, YouTube).',
            tags = ARRAY['summary', 'cli', 'clawhub'],
            skill_content = '---\nname: summarize\ndescription: Summarize URLs or files with the summarize CLI (web, PDFs, images, audio, YouTube).\nhomepage: https://summarize.sh\nmetadata: {"clawdbot":{"emoji":"🧾","requires":{"bins":["summarize"]},"install":[{"id":"brew","kind":"brew","formula":"steipete/tap/summarize","bins":["summarize"],"label":"Install summarize (brew)"}]}}\n---\n\n# Summarize\n\nFast CLI to summarize URLs, local files, and YouTube links.\n\n## Quick start\n\n```bash\nsummarize "https://example.com" --model google/gemini-3-flash-preview\nsummarize "/path/to/file.pdf" --model google/gemini-3-flash-preview\nsummarize "https://youtu.be/dQw4w9WgXcQ" --youtube auto\n```\n\n## Model + keys\n\nSet the API key for your chosen provider:\n- OpenAI: `OPENAI_API_KEY`\n- Anthropic: `ANTHROPIC_API_KEY`\n- xAI: `XAI_API_KEY`\n- Google: `GEMINI_API_KEY` (aliases: `GOOGLE_GENERATIVE_AI_API_KEY`, `GOOGLE_API_KEY`)\n\nDefault model is `google/gemini-3-flash-preview` if none is set.\n\n## Useful flags\n\n- `--length short|medium|long|xl|xxl|<chars>`\n- `--max-output-tokens <count>`\n- `--extract-only` (URLs only)\n- `--json` (machine readable)\n- `--firecrawl auto|off|always` (fallback extraction)\n- `--youtube auto` (Apify fallback if `APIFY_API_TOKEN` set)\n\n## Config\n\nOptional config file: `~/.summarize/config.json`\n\n```json\n{ "model": "openai/gpt-5.2" }\n```\n\nOptional services:\n- `FIRECRAWL_API_KEY` for blocked sites\n- `APIFY_API_TOKEN` for YouTube fallback',
            requires_bins = ARRAY['summarize'],
            requires_env = ARRAY[]::varchar[],
            requires_os = ARRAY[]::varchar[]
        WHERE slug = 'summarize' AND is_builtin IS true
        """
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE skills
        SET
            display_name = '内容总结',
            description = '对搜索结果、网页正文或长文本进行总结压缩',
            tags = ARRAY['summary', 'text'],
            skill_content = '---\nname: summarize\nversion: 1.0.0\ndescription: 对搜索结果、网页正文或长文本进行总结压缩\n---\n# 内容总结技能\n\n对长文本、网页提取结果或搜索结果列表进行总结压缩，输出可继续消费的摘要。',
            requires_bins = ARRAY[]::varchar[],
            requires_env = ARRAY[]::varchar[],
            requires_os = ARRAY[]::varchar[]
        WHERE slug = 'summarize' AND is_builtin IS true
        """
    )
