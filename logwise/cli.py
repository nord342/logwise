"""Logwise CLI — analyze, search, and summarize text files and logs."""

import argparse
import sys
from pathlib import Path

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich import box

from . import __version__
from .analyzer import analyze, search
from .exporter import export_markdown, export_search_results, to_markdown

console = Console()
error_console = Console(stderr=True)


def main():
    parser = argparse.ArgumentParser(
        prog="logwise",
        description="Analyze, search, and summarize large text files and logs.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  logwise analyze server.log\n"
            "  logwise analyze app.log --top-words 30 --export report.md\n"
            "  logwise errors production.log --context 3\n"
            "  logwise search app.log 'timeout|connection refused'\n"
            "  logwise search data.txt 'pattern' --context 2 --export matches.md\n"
            "  logwise timeline server.log\n"
            "  logwise summarize server.log  (requires pip install logwise[ai])\n"
        ),
    )
    parser.add_argument("-v", "--version", action="version", version=f"logwise {__version__}")

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # --- analyze ---
    p_analyze = subparsers.add_parser("analyze", help="Full analysis of a text/log file")
    p_analyze.add_argument("file", help="Path to the file to analyze")
    p_analyze.add_argument("--top-words", type=int, default=20, help="Number of top words to show (default: 20)")
    p_analyze.add_argument("--regex", "-r", help="Highlight lines matching this regex pattern")
    p_analyze.add_argument("--export", "-e", help="Export report to Markdown file")
    p_analyze.add_argument("--encoding", default="utf-8", help="File encoding (default: utf-8)")

    # --- errors ---
    p_errors = subparsers.add_parser("errors", help="Find and display errors/issues")
    p_errors.add_argument("file", help="Path to the file to scan")
    p_errors.add_argument("--context", "-c", type=int, default=0, help="Lines of context around each error")
    p_errors.add_argument("--export", "-e", help="Export errors to Markdown file")
    p_errors.add_argument("--encoding", default="utf-8", help="File encoding (default: utf-8)")

    # --- search ---
    p_search = subparsers.add_parser("search", help="Search file with regex patterns")
    p_search.add_argument("file", help="Path to the file to search")
    p_search.add_argument("pattern", help="Regex pattern to search for")
    p_search.add_argument("--context", "-c", type=int, default=0, help="Lines of context around matches")
    p_search.add_argument("--case-sensitive", "-s", action="store_true", help="Case-sensitive search")
    p_search.add_argument("--export", "-e", help="Export results to Markdown file")
    p_search.add_argument("--encoding", default="utf-8", help="File encoding (default: utf-8)")

    # --- timeline ---
    p_timeline = subparsers.add_parser("timeline", help="Extract and display timeline from log timestamps")
    p_timeline.add_argument("file", help="Path to the file to analyze")
    p_timeline.add_argument("--limit", "-l", type=int, default=50, help="Max entries to display (default: 50)")
    p_timeline.add_argument("--encoding", default="utf-8", help="File encoding (default: utf-8)")

    # --- summarize ---
    p_summarize = subparsers.add_parser("summarize", help="AI-powered summary (requires logwise[ai])")
    p_summarize.add_argument("file", help="Path to the file to summarize")
    p_summarize.add_argument("--prompt", "-p", help="Custom prompt for the AI")
    p_summarize.add_argument("--max-lines", type=int, default=5000, help="Max lines to send to AI (default: 5000)")
    p_summarize.add_argument("--model", default="claude-sonnet-4-20250514", help="Claude model to use")
    p_summarize.add_argument("--export", "-e", help="Export summary to Markdown file")
    p_summarize.add_argument("--encoding", default="utf-8", help="File encoding (default: utf-8)")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    try:
        if args.command == "analyze":
            cmd_analyze(args)
        elif args.command == "errors":
            cmd_errors(args)
        elif args.command == "search":
            cmd_search(args)
        elif args.command == "timeline":
            cmd_timeline(args)
        elif args.command == "summarize":
            cmd_summarize(args)
    except FileNotFoundError as e:
        error_console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        error_console.print("\n[dim]Interrupted.[/dim]")
        sys.exit(130)


def cmd_analyze(args):
    """Run full analysis and display results."""
    with console.status(f"Analyzing {args.file}..."):
        result = analyze(
            args.file,
            top_words=args.top_words,
            regex_pattern=args.regex,
            encoding=args.encoding,
        )

    # Overview
    console.print(Panel(
        f"[bold]{result.file_path}[/bold]\n"
        f"{result.total_lines:,} lines | {result.total_words:,} words | "
        f"{result.total_chars:,} chars | {result.blank_lines:,} blank",
        title="[bold cyan]Logwise Analysis[/bold cyan]",
        box=box.ROUNDED,
    ))

    # Log levels
    if result.log_levels:
        table = Table(title="Log Levels", box=box.SIMPLE_HEAVY)
        table.add_column("Level", style="bold")
        table.add_column("Count", justify="right")
        level_colors = {
            "ERROR": "red", "CRITICAL": "red bold", "FATAL": "red bold",
            "WARN": "yellow", "WARNING": "yellow",
            "INFO": "green", "DEBUG": "dim", "TRACE": "dim",
        }
        for level, count in sorted(result.log_levels.items(), key=lambda x: x[1], reverse=True):
            color = level_colors.get(level, "white")
            table.add_row(f"[{color}]{level}[/{color}]", f"{count:,}")
        console.print(table)

    # Errors
    if result.error_lines:
        console.print(f"\n[bold red]Errors & Issues:[/bold red] {len(result.error_lines)} found")
        shown = min(len(result.error_lines), 20)
        for line_num, content in result.error_lines[:shown]:
            console.print(f"  [red]Line {line_num}:[/red] {content[:200]}")
        if len(result.error_lines) > shown:
            console.print(f"  [dim]... and {len(result.error_lines) - shown} more[/dim]")

    # Word frequency
    if result.word_frequencies:
        table = Table(title="Top Words", box=box.SIMPLE_HEAVY)
        table.add_column("Word", style="cyan")
        table.add_column("Count", justify="right")
        for word, count in result.word_frequencies:
            table.add_row(word, f"{count:,}")
        console.print(table)

    # Timeline summary
    if result.timeline:
        console.print(f"\n[bold]Timeline:[/bold] {len(result.timeline):,} timestamped entries")
        console.print(f"  First: [green]{result.timeline[0].timestamp}[/green] (line {result.timeline[0].line_number})")
        console.print(f"  Last:  [green]{result.timeline[-1].timestamp}[/green] (line {result.timeline[-1].line_number})")

    # Regex matches
    if result.regex_matches:
        console.print(f"\n[bold magenta]Regex Matches:[/bold magenta] {len(result.regex_matches)} found")
        shown = min(len(result.regex_matches), 20)
        for line_num, content, _ in result.regex_matches[:shown]:
            console.print(f"  [magenta]Line {line_num}:[/magenta] {content[:200]}")
        if len(result.regex_matches) > shown:
            console.print(f"  [dim]... and {len(result.regex_matches) - shown} more[/dim]")

    # Export
    if args.export:
        export_markdown(result, args.export)
        console.print(f"\n[green]Report exported to {args.export}[/green]")


def cmd_errors(args):
    """Find and display errors."""
    with console.status(f"Scanning {args.file} for errors..."):
        result = analyze(args.file, error_context=args.context, encoding=args.encoding)

    if not result.error_lines:
        console.print("[green]No errors or issues found.[/green]")
        return

    console.print(f"[bold red]Found {len(result.error_lines)} errors/issues in {args.file}[/bold red]\n")

    for line_num, content in result.error_lines:
        console.print(Panel(
            content,
            title=f"[red]Line {line_num}[/red]",
            box=box.ROUNDED,
            border_style="red",
        ))

    if args.export:
        export_markdown(result, args.export, include_sections=["overview", "errors"])
        console.print(f"\n[green]Errors exported to {args.export}[/green]")


def cmd_search(args):
    """Search file with regex."""
    with console.status(f"Searching {args.file}..."):
        matches = search(
            args.file,
            args.pattern,
            context=args.context,
            case_sensitive=args.case_sensitive,
            encoding=args.encoding,
        )

    if not matches:
        console.print(f"[yellow]No matches found for pattern: {args.pattern}[/yellow]")
        return

    console.print(f"[bold cyan]Found {len(matches)} matches for[/bold cyan] [magenta]'{args.pattern}'[/magenta]\n")

    shown = min(len(matches), 50)
    for line_num, content in matches[:shown]:
        console.print(f"[cyan]Line {line_num}:[/cyan]")
        console.print(content)
        console.print()

    if len(matches) > shown:
        console.print(f"[dim]... and {len(matches) - shown} more matches[/dim]")

    if args.export:
        export_search_results(matches, args.pattern, args.file, args.export)
        console.print(f"\n[green]Results exported to {args.export}[/green]")


def cmd_timeline(args):
    """Extract timeline from log."""
    with console.status(f"Extracting timeline from {args.file}..."):
        result = analyze(args.file, encoding=args.encoding)

    if not result.timeline:
        console.print("[yellow]No timestamps found in file.[/yellow]")
        return

    console.print(f"[bold]Timeline:[/bold] {len(result.timeline):,} entries found\n")

    table = Table(box=box.SIMPLE_HEAVY)
    table.add_column("Timestamp", style="green")
    table.add_column("Line", justify="right", style="dim")
    table.add_column("Content")

    shown = min(len(result.timeline), args.limit)
    for entry in result.timeline[:shown]:
        table.add_row(entry.timestamp, str(entry.line_number), entry.line[:120])

    console.print(table)

    if len(result.timeline) > shown:
        console.print(f"\n[dim]Showing {shown} of {len(result.timeline):,} entries. Use --limit to see more.[/dim]")


def cmd_summarize(args):
    """AI-powered summary."""
    try:
        from .summarizer import summarize as ai_summarize
    except ImportError:
        error_console.print(
            "[red]AI summarization requires the anthropic package.[/red]\n"
            "Install with: [bold]pip install logwise\\[ai][/bold]\n"
            "Then set ANTHROPIC_API_KEY in your environment."
        )
        sys.exit(1)

    console.print(f"[dim]Summarizing {args.file} with {args.model}...[/dim]")

    try:
        summary = ai_summarize(
            args.file,
            prompt=args.prompt,
            max_lines=args.max_lines,
            model=args.model,
            encoding=args.encoding,
        )
    except ImportError as e:
        error_console.print(f"[red]{e}[/red]")
        sys.exit(1)
    except Exception as e:
        error_console.print(f"[red]AI summarization failed:[/red] {e}")
        sys.exit(1)

    from rich.markdown import Markdown
    console.print(Panel(
        Markdown(summary),
        title="[bold cyan]AI Summary[/bold cyan]",
        box=box.ROUNDED,
    ))

    if args.export:
        header = f"# Logwise AI Summary: `{Path(args.file).name}`\n\n"
        footer = "\n\n---\n*Generated by [logwise](https://github.com/nord342/logwise)*\n"
        Path(args.export).write_text(header + summary + footer, encoding="utf-8")
        console.print(f"\n[green]Summary exported to {args.export}[/green]")


if __name__ == "__main__":
    main()
