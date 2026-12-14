"""Typer + Rich CLI application for Orion YouTube Downloader."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from orion_downloader import __app_name__, __version__
from orion_downloader.core.exceptions import OrionError
from orion_downloader.core.manager import OrionManager
from orion_downloader.downloader.progress import (
    NullProgressReporter,
    ProgressReporter,
    RichProgressReporter,
)
from orion_downloader.extractors.youtube.formats import summarize_resolutions
from orion_downloader.interactive import run_interactive_menu
from orion_downloader.utils.logger import setup_logging

app = typer.Typer(
    name="orion-dl",
    help=f"{__app_name__} - Modular CLI for inspecting and downloading permitted YouTube media.",
    no_args_is_help=False,
    rich_markup_mode="rich",
)
playlist_app = typer.Typer(help="Inspect and download YouTube playlists.")
history_app = typer.Typer(
    help="View and manage SQLite download history.",
    invoke_without_command=True,
)
config_app = typer.Typer(help="Inspect and update Orion configuration.")

app.add_typer(playlist_app, name="playlist")
app.add_typer(history_app, name="history")
app.add_typer(config_app, name="config")

ManagerFactory = Callable[[], OrionManager]
_manager_factory: ManagerFactory = OrionManager


def set_manager_factory(factory: ManagerFactory) -> None:
    """Override the OrionManager factory (used for testing)."""
    global _manager_factory
    _manager_factory = factory


def reset_manager_factory() -> None:
    """Restore the default OrionManager factory."""
    global _manager_factory
    _manager_factory = OrionManager


@dataclass
class CliState:
    """Global CLI execution state shared across commands."""

    quiet: bool = False
    verbose: bool = False
    console: Console = field(default_factory=Console)


def _get_state(ctx: typer.Context) -> CliState:
    if isinstance(ctx.obj, CliState):
        return ctx.obj
    return CliState()


def _get_manager() -> OrionManager:
    return _manager_factory()


def _make_reporter(state: CliState, manager: OrionManager) -> ProgressReporter:
    if state.quiet or not manager.config.show_progress:
        return NullProgressReporter()
    return RichProgressReporter(state.console, enabled=True)


def _format_duration(seconds: int | None) -> str:
    if seconds is None:
        return "unknown"
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def _format_bytes(num_bytes: int | None) -> str:
    if num_bytes is None or num_bytes <= 0:
        return "-"
    units = ["B", "KB", "MB", "GB"]
    size = float(num_bytes)
    for unit in units:
        if size < 1024.0 or unit == units[-1]:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{num_bytes} B"


def _handle_error(state: CliState, exc: Exception) -> typer.Exit:
    if isinstance(exc, OrionError):
        state.console.print(f"[bold red]Error:[/bold red] {exc.message}")
        if exc.suggestion:
            state.console.print(f"[yellow]Suggestion:[/yellow] {exc.suggestion}")
    else:
        state.console.print(f"[bold red]Unexpected error:[/bold red] {exc}")
    return typer.Exit(code=1)


def _print_banner(state: CliState) -> None:
    if not state.quiet:
        state.console.print(f"[bold cyan]{__app_name__}[/bold cyan] [dim]v{__version__}[/dim]")


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"{__app_name__} v{__version__}")
        raise typer.Exit()


@app.callback(invoke_without_command=True)
def root_callback(
    ctx: typer.Context,
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            "-V",
            callback=_version_callback,
            is_eager=True,
            help="Show application version and exit.",
        ),
    ] = False,
    quiet: Annotated[
        bool,
        typer.Option("--quiet", "-q", help="Suppress non-essential terminal output."),
    ] = False,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", "-v", help="Enable verbose debug logging."),
    ] = False,
) -> None:
    """ORION YOUTUBE DOWNLOADER root command."""
    del version
    setup_logging(verbose=verbose, quiet=quiet)
    state = CliState(quiet=quiet, verbose=verbose, console=Console(quiet=quiet))
    ctx.obj = state

    if ctx.invoked_subcommand is None:
        try:
            manager = _get_manager()
            run_interactive_menu(manager, Console(), quiet=quiet)
        except Exception as exc:
            raise _handle_error(state, exc) from exc


@app.command("info")
def info_command(
    ctx: typer.Context,
    url: Annotated[str, typer.Argument(help="YouTube video URL.")],
) -> None:
    """Display video metadata, resolutions, codecs, and verified formats."""
    state = _get_state(ctx)
    _print_banner(state)
    try:
        manager = _get_manager()
        info = manager.get_video_info(url)
    except Exception as exc:
        raise _handle_error(state, exc) from exc

    resolutions = ", ".join(summarize_resolutions(info.formats)) or "none"
    desc_preview = (
        info.description[:280] + "..." if len(info.description) > 280 else info.description
    ) or "N/A"

    summary = (
        f"[bold]Title:[/bold] {info.title}\n"
        f"[bold]Video ID:[/bold] {info.video_id}\n"
        f"[bold]Channel:[/bold] {info.channel}\n"
        f"[bold]Duration:[/bold] {_format_duration(info.duration)}\n"
        f"[bold]Thumbnail:[/bold] {info.thumbnail_url or 'N/A'}\n"
        f"[bold]Resolutions:[/bold] {resolutions}\n"
        f"[bold]Description:[/bold] {desc_preview}"
    )
    state.console.print(Panel(summary, title="Video Information", border_style="cyan"))

    if info.formats:
        table = Table(title="Available Formats", show_lines=False)
        table.add_column("ID", style="cyan")
        table.add_column("Ext")
        table.add_column("Resolution")
        table.add_column("Video Codec")
        table.add_column("Audio Codec")
        table.add_column("Size", justify="right")

        for fmt in info.formats:
            table.add_row(
                fmt.format_id,
                fmt.ext,
                fmt.resolution,
                fmt.vcodec,
                fmt.acodec,
                _format_bytes(fmt.filesize),
            )
        state.console.print(table)
    else:
        state.console.print("[yellow]No downloadable stream formats reported.[/yellow]")


@app.command("download")
def download_command(
    ctx: typer.Context,
    url: Annotated[str, typer.Argument(help="YouTube video URL.")],
    quality: Annotated[
        str | None,
        typer.Option("--quality", "-Q", help="Target quality (e.g. best, 1080p, 720p, worst)."),
    ] = None,
    fmt: Annotated[
        str | None,
        typer.Option("--format", "-f", help="Container format (mp4 or webm)."),
    ] = None,
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Output directory."),
    ] = None,
    filename: Annotated[
        str | None,
        typer.Option("--filename", "-n", help="Custom output filename without extension."),
    ] = None,
    resume: Annotated[
        bool,
        typer.Option("--resume/--no-resume", help="Resume partial downloads when possible."),
    ] = True,
) -> None:
    """Download a permitted YouTube video."""
    state = _get_state(ctx)
    _print_banner(state)
    try:
        manager = _get_manager()
        reporter = _make_reporter(state, manager)
        result = manager.download_video(
            url,
            quality=quality,
            container=fmt,
            output_dir=output,
            filename=filename,
            resume=resume,
            reporter=reporter,
        )
    except Exception as exc:
        raise _handle_error(state, exc) from exc

    if not state.quiet:
        state.console.print(
            f"[bold green]Download complete:[/bold green] {result.output_path} "
            f"({_format_bytes(result.file_size)})"
        )


@app.command("audio")
def audio_command(
    ctx: typer.Context,
    url: Annotated[str, typer.Argument(help="YouTube video URL.")],
    fmt: Annotated[
        str | None,
        typer.Option("--format", "-f", help="Audio format (mp3, m4a, wav)."),
    ] = None,
    bitrate: Annotated[
        str | None,
        typer.Option("--bitrate", "-b", help="Audio bitrate (e.g. 128k, 192k, 320k)."),
    ] = None,
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Output directory."),
    ] = None,
    filename: Annotated[
        str | None,
        typer.Option("--filename", "-n", help="Custom output filename without extension."),
    ] = None,
    resume: Annotated[
        bool,
        typer.Option("--resume/--no-resume", help="Resume partial downloads when possible."),
    ] = True,
) -> None:
    """Download and convert audio using FFmpeg."""
    state = _get_state(ctx)
    _print_banner(state)
    try:
        manager = _get_manager()
        reporter = _make_reporter(state, manager)
        result = manager.download_audio(
            url,
            audio_format=fmt,
            bitrate=bitrate,
            output_dir=output,
            filename=filename,
            resume=resume,
            reporter=reporter,
        )
    except Exception as exc:
        raise _handle_error(state, exc) from exc

    if not state.quiet:
        state.console.print(
            f"[bold green]Audio saved:[/bold green] {result.output_path} "
            f"({_format_bytes(result.file_size)})"
        )


@playlist_app.command("info")
def playlist_info_command(
    ctx: typer.Context,
    url: Annotated[str, typer.Argument(help="YouTube playlist URL.")],
) -> None:
    """Display playlist metadata and entry list."""
    state = _get_state(ctx)
    _print_banner(state)
    try:
        manager = _get_manager()
        playlist = manager.inspect_playlist(url)
    except Exception as exc:
        raise _handle_error(state, exc) from exc

    table = Table(title=f"Playlist: {playlist.title} ({len(playlist.entries)} videos)")
    table.add_column("#", style="cyan", justify="right")
    table.add_column("Video ID")
    table.add_column("Title")
    table.add_column("Duration", justify="right")

    for entry in playlist.entries:
        table.add_row(
            str(entry.index),
            entry.video_id,
            entry.title,
            _format_duration(entry.duration),
        )
    state.console.print(table)


@playlist_app.command("download")
def playlist_download_command(
    ctx: typer.Context,
    url: Annotated[str, typer.Argument(help="YouTube playlist URL.")],
    items: Annotated[
        str | None,
        typer.Option("--items", "-i", help="Comma-separated indices/ranges (e.g. 1,3,5-7)."),
    ] = None,
    quality: Annotated[
        str | None,
        typer.Option("--quality", "-Q", help="Target quality."),
    ] = None,
    fmt: Annotated[
        str | None,
        typer.Option("--format", "-f", help="Container format (mp4 or webm)."),
    ] = None,
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Output directory."),
    ] = None,
    skip_existing: Annotated[
        bool,
        typer.Option("--skip-existing/--no-skip-existing", help="Skip videos already in history."),
    ] = True,
) -> None:
    """Batch download videos from a YouTube playlist."""
    state = _get_state(ctx)
    _print_banner(state)
    try:
        manager = _get_manager()
        reporter = _make_reporter(state, manager)
        report = manager.download_playlist(
            url,
            items_spec=items,
            quality=quality,
            container=fmt,
            output_dir=output,
            skip_existing=skip_existing,
            reporter=reporter,
        )
    except Exception as exc:
        raise _handle_error(state, exc) from exc

    state.console.print(
        f"[bold]Playlist Summary ({report.playlist_title}):[/bold] "
        f"[green]{report.completed_count} completed[/green], "
        f"[yellow]{report.skipped_count} skipped[/yellow], "
        f"[red]{report.failed_count} failed[/red]"
    )
    if report.failed_count > 0:
        for outcome in report.outcomes:
            if outcome.status == "failed":
                state.console.print(
                    f"  [red]- #{outcome.index} {outcome.title}:[/red] {outcome.error}"
                )
        raise typer.Exit(code=1)


@app.command("subtitles")
def subtitles_command(
    ctx: typer.Context,
    url: Annotated[str, typer.Argument(help="YouTube video URL.")],
    list_only: Annotated[
        bool,
        typer.Option("--list", "-l", help="List available subtitle languages only."),
    ] = False,
    language: Annotated[
        str,
        typer.Option("--language", "-L", help="Language code (e.g. en, bn)."),
    ] = "en",
    fmt: Annotated[
        str,
        typer.Option("--format", "-f", help="Output subtitle format (srt or vtt)."),
    ] = "srt",
    include_auto: Annotated[
        bool,
        typer.Option("--auto/--no-auto", help="Fall back to automatic captions if needed."),
    ] = True,
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Output directory."),
    ] = None,
) -> None:
    """List or download accessible video subtitles."""
    state = _get_state(ctx)
    _print_banner(state)
    try:
        manager = _get_manager()
        if list_only:
            manual, auto = manager.list_subtitles(url)
            table = Table(title="Available Subtitles")
            table.add_column("Language", style="cyan")
            table.add_column("Name")
            table.add_column("Type")
            table.add_column("Source Ext")
            for track in manual:
                table.add_row(track.language, track.name, "Manual", track.ext)
            for track in auto:
                table.add_row(track.language, track.name, "Automatic", track.ext)
            if not manual and not auto:
                state.console.print("[yellow]No subtitle tracks available.[/yellow]")
            else:
                state.console.print(table)
            return

        reporter = _make_reporter(state, manager)
        saved_path = manager.download_subtitle(
            url,
            language=language,
            fmt=fmt,
            include_auto=include_auto,
            output_dir=output,
            reporter=reporter,
        )
    except Exception as exc:
        raise _handle_error(state, exc) from exc

    if not state.quiet:
        state.console.print(f"[bold green]Subtitle saved:[/bold green] {saved_path}")


@app.command("thumbnail")
def thumbnail_command(
    ctx: typer.Context,
    url: Annotated[str, typer.Argument(help="YouTube video URL.")],
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Output directory."),
    ] = None,
    filename: Annotated[
        str | None,
        typer.Option("--filename", "-n", help="Custom output filename without extension."),
    ] = None,
) -> None:
    """Save the thumbnail image of a YouTube video."""
    state = _get_state(ctx)
    _print_banner(state)
    try:
        manager = _get_manager()
        reporter = _make_reporter(state, manager)
        result = manager.download_thumbnail(
            url,
            output_dir=output,
            filename=filename,
            reporter=reporter,
        )
    except Exception as exc:
        raise _handle_error(state, exc) from exc

    if not state.quiet:
        state.console.print(
            f"[bold green]Thumbnail saved:[/bold green] {result.output_path} "
            f"({_format_bytes(result.file_size)})"
        )


@history_app.callback(invoke_without_command=True)
def history_default(
    ctx: typer.Context,
    limit: Annotated[
        int,
        typer.Option("--limit", "-n", help="Number of recent records to display."),
    ] = 20,
) -> None:
    """Show recent download history."""
    if ctx.invoked_subcommand is not None:
        return
    state = _get_state(ctx)
    _print_banner(state)
    try:
        manager = _get_manager()
        records = manager.history.list_recent(limit=limit)
    except Exception as exc:
        raise _handle_error(state, exc) from exc

    if not records:
        state.console.print("[yellow]No download history recorded yet.[/yellow]")
        return

    table = Table(title="Download History")
    table.add_column("Date", style="dim")
    table.add_column("Video ID", style="cyan")
    table.add_column("Title")
    table.add_column("Format")
    table.add_column("Size", justify="right")
    table.add_column("Status")

    for rec in records:
        status_style = "green" if rec.status == "completed" else "red"
        table.add_row(
            rec.download_date.strftime("%Y-%m-%d %H:%M"),
            rec.video_id,
            rec.title,
            rec.selected_format,
            _format_bytes(rec.file_size),
            f"[{status_style}]{rec.status}[/{status_style}]",
        )
    state.console.print(table)


@history_app.command("clear")
def history_clear_command(
    ctx: typer.Context,
    yes: Annotated[
        bool,
        typer.Option(
            "--yes",
            "-y",
            help="Confirm clearing all download history without prompting.",
        ),
    ] = False,
) -> None:
    """Clear all records from SQLite download history."""
    state = _get_state(ctx)
    if not yes and not typer.confirm("Clear all download history?"):
        state.console.print("[yellow]Cancelled.[/yellow]")
        return
    try:
        manager = _get_manager()
        removed = manager.history.clear()
    except Exception as exc:
        raise _handle_error(state, exc) from exc
    state.console.print(f"[green]Cleared {removed} history record(s).[/green]")


@config_app.command("show")
def config_show_command(ctx: typer.Context) -> None:
    """Display active configuration settings."""
    state = _get_state(ctx)
    _print_banner(state)
    try:
        manager = _get_manager()
        cfg = manager.config_manager.load()
    except Exception as exc:
        raise _handle_error(state, exc) from exc

    table = Table(title=f"Configuration ({manager.config_manager.config_path})")
    table.add_column("Key", style="cyan")
    table.add_column("Value")
    for key, val in cfg.model_dump().items():
        table.add_row(key, str(val))
    state.console.print(table)


@config_app.command("set")
def config_set_command(
    ctx: typer.Context,
    key: Annotated[str, typer.Argument(help="Configuration key.")],
    value: Annotated[str, typer.Argument(help="New configuration value.")],
) -> None:
    """Update and persist a configuration key."""
    state = _get_state(ctx)
    try:
        manager = _get_manager()
        updated = manager.config_manager.set_value(key, value)
    except Exception as exc:
        raise _handle_error(state, exc) from exc
    state.console.print(f"[green]Updated {key} = {getattr(updated, key)}[/green]")


@config_app.command("reset")
def config_reset_command(ctx: typer.Context) -> None:
    """Reset configuration to default values."""
    state = _get_state(ctx)
    try:
        manager = _get_manager()
        manager.config_manager.reset()
    except Exception as exc:
        raise _handle_error(state, exc) from exc
    state.console.print("[green]Configuration reset to defaults.[/green]")


@app.command("doctor")
def doctor_command(ctx: typer.Context) -> None:
    """Run system and dependency diagnostics."""
    state = _get_state(ctx)
    _print_banner(state)
    try:
        manager = _get_manager()
        checks = manager.doctor()
    except Exception as exc:
        raise _handle_error(state, exc) from exc

    table = Table(title="System Diagnostics")
    table.add_column("Component", style="cyan")
    table.add_column("Status")
    table.add_column("Details")
    table.add_column("Required")

    required_failed = False
    for chk in checks:
        if chk.ok:
            status_text = "[green]OK[/green]"
        elif chk.required:
            status_text = "[red]FAIL[/red]"
            required_failed = True
        else:
            status_text = "[yellow]WARN[/yellow]"
        table.add_row(
            chk.name,
            status_text,
            chk.detail,
            "Yes" if chk.required else "Optional",
        )
    state.console.print(table)
    for chk in checks:
        if not chk.ok and chk.suggestion:
            state.console.print(f"[yellow]Suggestion ({chk.name}):[/yellow] {chk.suggestion}")

    if required_failed:
        raise typer.Exit(code=1)


@app.command("update-check")
def update_check_command(ctx: typer.Context) -> None:
    """Check PyPI for newer releases of Orion YouTube Downloader and yt-dlp."""
    state = _get_state(ctx)
    _print_banner(state)
    try:
        manager = _get_manager()
        results = manager.update_check()
    except Exception as exc:
        raise _handle_error(state, exc) from exc

    table = Table(title="Update Check")
    table.add_column("Package", style="cyan")
    table.add_column("Installed")
    table.add_column("Latest on PyPI")
    table.add_column("Status")

    for res in results:
        if res.error:
            status = f"[yellow]{res.error}[/yellow]"
        elif res.update_available:
            status = "[green]Update available[/green]"
        else:
            status = "[green]Up to date[/green]"
        table.add_row(
            res.package_name,
            res.current_version,
            res.latest_version or "-",
            status,
        )
    state.console.print(table)


def main() -> None:
    """Console script entry point."""
    app()


if __name__ == "__main__":
    main()
