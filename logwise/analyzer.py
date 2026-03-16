"""Core analysis engine for text and log files."""

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple


# Common log timestamp patterns
TIMESTAMP_PATTERNS = [
    # ISO 8601: 2024-01-15T10:30:45Z or 2024-01-15T10:30:45.123+00:00
    re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?"),
    # Common log: 2024-01-15 10:30:45
    re.compile(r"\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}(?:\.\d+)?"),
    # Syslog: Jan 15 10:30:45
    re.compile(r"[A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}"),
    # Apache/Nginx: 15/Jan/2024:10:30:45 +0000
    re.compile(r"\d{2}/[A-Z][a-z]{2}/\d{4}:\d{2}:\d{2}:\d{2}\s+[+-]\d{4}"),
    # Timestamp with brackets: [2024-01-15 10:30:45]
    re.compile(r"\[\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}(?:\.\d+)?\]"),
]

# Common log level patterns
LOG_LEVEL_PATTERN = re.compile(
    r"\b(DEBUG|INFO|NOTICE|WARN(?:ING)?|ERROR|CRITICAL|FATAL|SEVERE|ALERT|EMERG(?:ENCY)?|TRACE)\b",
    re.IGNORECASE,
)

# Common error indicators
ERROR_INDICATORS = re.compile(
    r"\b(error|exception|traceback|fail(?:ed|ure)?|crash|panic|abort|segfault|"
    r"oom|out\s+of\s+memory|killed|timeout|refused|denied|unauthorized|"
    r"cannot|could\s+not|unable\s+to|not\s+found|missing|broken|corrupt)\b",
    re.IGNORECASE,
)


@dataclass
class TimelineEntry:
    """A timestamped log entry."""
    timestamp: str
    line_number: int
    line: str


@dataclass
class AnalysisResult:
    """Complete analysis of a text/log file."""
    file_path: str
    total_lines: int
    total_chars: int
    total_words: int
    blank_lines: int
    word_frequencies: Counter = field(default_factory=Counter)
    log_levels: Counter = field(default_factory=Counter)
    error_lines: List[Tuple[int, str]] = field(default_factory=list)
    timeline: List[TimelineEntry] = field(default_factory=list)
    regex_matches: List[Tuple[int, str, List[str]]] = field(default_factory=list)
    top_longest_lines: List[Tuple[int, int, str]] = field(default_factory=list)


def read_file(path: str, encoding: str = "utf-8") -> List[str]:
    """Read a file and return lines, handling encoding errors gracefully."""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    if not file_path.is_file():
        raise ValueError(f"Not a file: {path}")

    try:
        return file_path.read_text(encoding=encoding).splitlines()
    except UnicodeDecodeError:
        return file_path.read_text(encoding="latin-1").splitlines()


def analyze(
    path: str,
    top_words: int = 20,
    regex_pattern: Optional[str] = None,
    error_context: int = 0,
    encoding: str = "utf-8",
) -> AnalysisResult:
    """Run full analysis on a file."""
    lines = read_file(path, encoding)

    result = AnalysisResult(
        file_path=path,
        total_lines=len(lines),
        total_chars=sum(len(line) for line in lines),
        total_words=0,
        blank_lines=0,
    )

    all_words: List[str] = []
    longest_lines: List[Tuple[int, int, str]] = []

    compiled_regex = None
    if regex_pattern:
        compiled_regex = re.compile(regex_pattern, re.IGNORECASE)

    for i, line in enumerate(lines, start=1):
        stripped = line.strip()

        # Blank lines
        if not stripped:
            result.blank_lines += 1
            continue

        # Words
        words = re.findall(r"[a-zA-Z_]\w*", stripped)
        all_words.extend(w.lower() for w in words)

        # Track longest lines
        longest_lines.append((i, len(line), line))

        # Log levels
        level_match = LOG_LEVEL_PATTERN.search(stripped)
        if level_match:
            result.log_levels[level_match.group(1).upper()] += 1

        # Error detection
        if ERROR_INDICATORS.search(stripped):
            context_lines = _get_context(lines, i - 1, error_context)
            result.error_lines.append((i, context_lines))

        # Timeline extraction
        for pat in TIMESTAMP_PATTERNS:
            ts_match = pat.search(stripped)
            if ts_match:
                result.timeline.append(TimelineEntry(
                    timestamp=ts_match.group(),
                    line_number=i,
                    line=stripped,
                ))
                break

        # Regex matches
        if compiled_regex:
            matches = compiled_regex.findall(stripped)
            if matches:
                result.regex_matches.append((i, stripped, matches))

    result.total_words = len(all_words)
    result.word_frequencies = Counter(all_words).most_common(top_words)

    # Top 10 longest lines
    longest_lines.sort(key=lambda x: x[1], reverse=True)
    result.top_longest_lines = longest_lines[:10]

    return result


def search(
    path: str,
    pattern: str,
    context: int = 0,
    case_sensitive: bool = False,
    encoding: str = "utf-8",
) -> List[Tuple[int, str]]:
    """Search a file for a regex pattern, returning matching lines with context."""
    lines = read_file(path, encoding)
    flags = 0 if case_sensitive else re.IGNORECASE
    compiled = re.compile(pattern, flags)
    results = []

    for i, line in enumerate(lines):
        if compiled.search(line):
            context_block = _get_context(lines, i, context)
            results.append((i + 1, context_block))

    return results


def _get_context(lines: List[str], index: int, context: int) -> str:
    """Get a line with surrounding context lines."""
    if context <= 0:
        return lines[index]

    start = max(0, index - context)
    end = min(len(lines), index + context + 1)
    context_lines = []
    for j in range(start, end):
        marker = ">>>" if j == index else "   "
        context_lines.append(f"{marker} {j + 1:>6} | {lines[j]}")
    return "\n".join(context_lines)
