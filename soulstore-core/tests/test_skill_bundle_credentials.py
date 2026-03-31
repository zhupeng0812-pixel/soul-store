from app.services.skill_bundle_service import build_skill_manifest


def test_build_skill_manifest_keeps_credentials_and_runtime_env_projection():
    manifest = build_skill_manifest(
        slug="@demo/provider-tool",
        version="1.0.0",
        skill_content="""---
name: "@demo/provider-tool"
version: 1.0.0
description: provider tool
metadata:
  openclaw:
    credentials:
      - id: openai_api_key
        env: OPENAI_API_KEY
        label: OpenAI API Key
        secret: true
        required: true
        input: password
---
# Provider Tool
""",
        requires_env=["OPENAI_API_KEY"],
        requires_bins=[],
        requires_os=[],
        source_type="upload_bundle",
    )

    assert manifest["credentials"] == [
        {
            "id": "openai_api_key",
            "env": "OPENAI_API_KEY",
            "label": "OpenAI API Key",
            "description": "",
            "secret": True,
            "required": True,
            "input": "password",
            "help_url": None,
            "group": None,
        }
    ]
    assert manifest["requires"]["env"] == ["OPENAI_API_KEY"]
