"""AI-powered summarization using Claude API (optional dependency)."""

from pathlib import Path
from typing import Optional


def summarize(
    path: str,
    prompt: Optional[str] = None,
    max_lines: int = 5000,
    model: str = "claude-sonnet-4-20250514",
    encoding: str = "utf-8",
) -> str:
    """Summarize a file using Claude.

    Requires the 'anthropic' package: pip install logwise[ai]
    Set the ANTHROPIC_API_KEY environment variable.
    """
    try:
        import anthropic
    except ImportError:
        raise ImportError(
            "AI summarization requires the anthropic package.\n"
            "Install it with: pip install logwise[ai]\n"
            "Then set ANTHROPIC_API_KEY in your environment."
        )

    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    try:
        lines = file_path.read_text(encoding=encoding).splitlines()
    except UnicodeDecodeError:
        lines = file_path.read_text(encoding="latin-1").splitlines()

    # Truncate if too long, keeping start and end
    if len(lines) > max_lines:
        half = max_lines // 2
        truncated_msg = f"\n[... {len(lines) - max_lines} lines truncated ...]\n"
        content = "\n".join(lines[:half]) + truncated_msg + "\n".join(lines[-half:])
    else:
        content = "\n".join(lines)

    default_prompt = (
        "Analyze this log/text file and provide a clear, structured summary. Include:\n"
        "1. **Overview** — what this file contains and its purpose\n"
        "2. **Key Events** — the most significant entries or patterns\n"
        "3. **Errors & Issues** — any problems, failures, or warnings with their likely causes\n"
        "4. **Timeline** — the time span covered and any notable sequences\n"
        "5. **Recommendations** — suggested actions or things to investigate\n\n"
        "Be concise but thorough. Use Markdown formatting."
    )

    user_prompt = prompt or default_prompt

    client = anthropic.Anthropic()
    message = client.messages.create(
        model=model,
        max_tokens=4096,
        messages=[
            {
                "role": "user",
                "content": f"{user_prompt}\n\n---\n\nFile: `{file_path.name}` ({len(lines):,} lines)\n\n```\n{content}\n```",
            }
        ],
    )

    return message.content[0].text
