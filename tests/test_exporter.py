"""Tests for the logwise Markdown exporter."""

import tempfile
import os
import pytest
from logwise.analyzer import analyze
from logwise.exporter import to_markdown, export_markdown


SAMPLE_LOG = """\
2024-01-15 10:00:01 INFO  Server started
2024-01-15 10:00:05 ERROR Connection failed
2024-01-15 10:00:10 WARN  Retrying connection
2024-01-15 10:00:15 INFO  Connection established
"""


@pytest.fixture
def sample_log_file():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".log", delete=False) as f:
        f.write(SAMPLE_LOG)
        f.flush()
        yield f.name
    os.unlink(f.name)


def test_to_markdown(sample_log_file):
    result = analyze(sample_log_file)
    md = to_markdown(result)
    assert "# Logwise Report" in md
    assert "## Overview" in md
    assert "Total lines" in md


def test_to_markdown_includes_log_levels(sample_log_file):
    result = analyze(sample_log_file)
    md = to_markdown(result)
    assert "## Log Levels" in md
    assert "ERROR" in md
    assert "INFO" in md


def test_to_markdown_includes_errors(sample_log_file):
    result = analyze(sample_log_file)
    md = to_markdown(result)
    assert "Errors" in md


def test_export_markdown(sample_log_file):
    result = analyze(sample_log_file)
    with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
        output_path = f.name
    try:
        export_markdown(result, output_path)
        content = open(output_path).read()
        assert "# Logwise Report" in content
        assert "logwise" in content
    finally:
        os.unlink(output_path)


def test_to_markdown_selective_sections(sample_log_file):
    result = analyze(sample_log_file)
    md = to_markdown(result, include_sections=["overview"])
    assert "## Overview" in md
    assert "## Log Levels" not in md
