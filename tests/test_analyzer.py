"""Tests for the logwise analyzer."""

import tempfile
import os
import pytest
from logwise.analyzer import analyze, search, read_file


SAMPLE_LOG = """\
2024-01-15 10:00:01 INFO  Application starting up
2024-01-15 10:00:02 INFO  Loading configuration from /etc/app.conf
2024-01-15 10:00:03 DEBUG Database connection pool initialized
2024-01-15 10:00:05 WARN  Cache directory not found, creating /tmp/cache
2024-01-15 10:00:10 INFO  Server listening on port 8080
2024-01-15 10:01:00 INFO  Request received: GET /api/users
2024-01-15 10:01:01 ERROR Database connection timeout after 30s
2024-01-15 10:01:01 ERROR Failed to fetch users: connection refused
2024-01-15 10:01:02 WARN  Retrying database connection (attempt 2/3)
2024-01-15 10:01:05 INFO  Database reconnected successfully
2024-01-15 10:02:00 INFO  Request received: POST /api/login
2024-01-15 10:02:01 WARNING Invalid credentials for user admin
2024-01-15 10:02:30 CRITICAL Out of memory: heap allocation failed
"""


@pytest.fixture
def sample_log_file():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".log", delete=False) as f:
        f.write(SAMPLE_LOG)
        f.flush()
        yield f.name
    os.unlink(f.name)


def test_read_file(sample_log_file):
    lines = read_file(sample_log_file)
    assert len(lines) == 13


def test_read_file_not_found():
    with pytest.raises(FileNotFoundError):
        read_file("/nonexistent/file.log")


def test_analyze_overview(sample_log_file):
    result = analyze(sample_log_file)
    assert result.total_lines == 13
    assert result.total_words > 0
    assert result.total_chars > 0
    assert result.blank_lines == 0


def test_analyze_log_levels(sample_log_file):
    result = analyze(sample_log_file)
    assert result.log_levels["INFO"] == 6
    assert result.log_levels["ERROR"] == 2
    assert result.log_levels["WARN"] == 2
    assert result.log_levels["WARNING"] == 1
    assert result.log_levels["DEBUG"] == 1
    assert result.log_levels["CRITICAL"] == 1


def test_analyze_errors(sample_log_file):
    result = analyze(sample_log_file)
    assert len(result.error_lines) > 0
    error_line_nums = [num for num, _ in result.error_lines]
    assert 7 in error_line_nums  # Database connection timeout
    assert 8 in error_line_nums  # Failed to fetch users


def test_analyze_timeline(sample_log_file):
    result = analyze(sample_log_file)
    assert len(result.timeline) > 0
    assert result.timeline[0].timestamp == "2024-01-15 10:00:01"
    assert result.timeline[-1].timestamp == "2024-01-15 10:02:30"


def test_analyze_word_frequency(sample_log_file):
    result = analyze(sample_log_file, top_words=5)
    assert len(result.word_frequencies) == 5
    words = [w for w, _ in result.word_frequencies]
    assert "info" in words or "connection" in words


def test_analyze_regex(sample_log_file):
    result = analyze(sample_log_file, regex_pattern=r"port \d+")
    assert len(result.regex_matches) == 1
    assert result.regex_matches[0][0] == 5  # Line 5


def test_search_basic(sample_log_file):
    results = search(sample_log_file, "ERROR")
    assert len(results) == 2


def test_search_regex(sample_log_file):
    results = search(sample_log_file, r"attempt \d+/\d+")
    assert len(results) == 1
    assert results[0][0] == 9


def test_search_case_insensitive(sample_log_file):
    results = search(sample_log_file, "error", case_sensitive=False)
    assert len(results) >= 2


def test_search_case_sensitive(sample_log_file):
    results = search(sample_log_file, "error", case_sensitive=True)
    # "error" lowercase doesn't appear — the log has "ERROR"
    assert len(results) == 0


def test_search_no_matches(sample_log_file):
    results = search(sample_log_file, "zzzznonexistent")
    assert len(results) == 0


def test_search_with_context(sample_log_file):
    results = search(sample_log_file, "timeout", context=1)
    assert len(results) == 1
    # Context should include surrounding lines
    assert "\n" in results[0][1]
