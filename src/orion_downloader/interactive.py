"""Guided interactive menu for non-technical users."""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt

from orion_downloader import __app_name__, __version__
from orion_downloader.core.exceptions import OrionError
from orion_downloader.core.manager import OrionManager
from orion_downloader.downloader.progress import NullProgressReporter, RichProgressReporter


def _format_size(num_bytes: int) -> str:
    if num_bytes <= 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB"]
    size = float(num_bytes)
    for unit in units:
        if size < 1024.0 or unit == units[-1]:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{num_bytes} B"


def run_interactive_menu(
    manager: OrionManager,
    console: Console,
    *,
    quiet: bool = False,
) -> None:
    """Run the interactive beginner-friendly menu until the user exits."""
    if not quiet:
        console.print(
            Panel.fit(
                f"[bold cyan]{__app_name__}[/bold cyan] [dim]v{__version__}[/dim]\n"
                "[white]Interactive Mode - Choose an option below "
                "(or run 'orion-dl --help' for CLI commands)[/white]",
                border_style="cyan",
            )
        )

    while True:
        console.print(
            "\n[bold]Main Menu:[/bold]\n"
            "  [cyan]1[/cyan]. Download Video (MP4/WebM)\n"
            "  [cyan]2[/cyan]. Download Audio Only (MP3/M4A/WAV)\n"
            "  [cyan]3[/cyan]. Inspect Video Information\n"
            "  [cyan]4[/cyan]. Download Playlist\n"
            "  [cyan]5[/cyan]. Download Subtitles (SRT/VTT)\n"
            "  [cyan]6[/cyan]. Download Thumbnail\n"
            "  [cyan]7[/cyan]. View Download History\n"
            "  [cyan]8[/cyan]. System Check (Doctor)\n"
            "  [cyan]0[/cyan]. Exit"
        )
        choice = Prompt.ask(
            "Select an option",
            choices=["0", "1", "2", "3", "4", "5", "6", "7", "8"],
            default="1",
            console=console,
        )

        if choice == "0":
            console.print("[green]Goodbye![/green]")
            break

        reporter = (
            RichProgressReporter(console, enabled=manager.config.show_progress and not quiet)
            if not quiet
            else NullProgressReporter()
        )

        try:
            if choice == "1":
                url = Prompt.ask("Paste YouTube video URL", console=console)
                quality = Prompt.ask(
                    "Quality",
                    default=manager.config.default_format,
                    console=console,
                )
                container = Prompt.ask(
                    "Format",
                    choices=["mp4", "webm"],
                    default=manager.config.default_container,
                    console=console,
                )
                result = manager.download_video(
                    url,
                    quality=quality,
                    container=container,
                    reporter=reporter,
                )
                console.print(
                    f"[green]Downloaded:[/green] {result.output_path} "
                    f"({_format_size(result.file_size)})"
                )
            elif choice == "2":
                url = Prompt.ask("Paste YouTube video URL", console=console)
                audio_fmt = Prompt.ask(
                    "Audio format",
                    choices=["mp3", "m4a", "wav"],
                    default=manager.config.audio_format,
                    console=console,
                )
                bitrate = Prompt.ask(
                    "Bitrate",
                    default=manager.config.audio_bitrate,
                    console=console,
                )
                result = manager.download_audio(
                    url,
                    audio_format=audio_fmt,
                    bitrate=bitrate,
                    reporter=reporter,
                )
                console.print(
                    f"[green]Saved audio:[/green] {result.output_path} "
                    f"({_format_size(result.file_size)})"
                )
            elif choice == "3":
                url = Prompt.ask("Paste YouTube video URL", console=console)
                info = manager.get_video_info(url)
                console.print(f"[bold cyan]{info.title}[/bold cyan] ({info.video_id})")
                console.print(f"Channel: {info.channel} | Formats: {len(info.formats)}")
            elif choice == "4":
                url = Prompt.ask("Paste YouTube playlist URL", console=console)
                items = Prompt.ask(
                    "Specific items (e.g. 1,3,5-7 or leave blank for all)",
                    default="",
                    console=console,
                )
                report = manager.download_playlist(
                    url,
                    items_spec=items.strip() or None,
                    reporter=reporter,
                )
                console.print(
                    f"[green]Playlist complete:[/green] {report.completed_count} downloaded, "
                    f"{report.skipped_count} skipped, {report.failed_count} failed."
                )
            elif choice == "5":
                url = Prompt.ask("Paste YouTube video URL", console=console)
                lang = Prompt.ask("Language code", default="en", console=console)
                fmt = Prompt.ask("Format", choices=["srt", "vtt"], default="srt", console=console)
                saved = manager.download_subtitle(url, language=lang, fmt=fmt, reporter=reporter)
                console.print(f"[green]Saved subtitle:[/green] {saved}")
            elif choice == "6":
                url = Prompt.ask("Paste YouTube video URL", console=console)
                result = manager.download_thumbnail(url, reporter=reporter)
                console.print(f"[green]Saved thumbnail:[/green] {result.output_path}")
            elif choice == "7":
                records = manager.history.list_recent(limit=15)
                if not records:
                    console.print("[yellow]Download history is empty.[/yellow]")
                else:
                    for rec in records:
                        console.print(
                            f"- [{rec.status}] {rec.title} "
                            f"({rec.selected_format}) -> {rec.output_filename}"
                        )
            elif choice == "8":
                checks = manager.doctor()
                for chk in checks:
                    mark = "[green]OK[/green]" if chk.ok else "[red]FAIL[/red]"
                    console.print(f"{mark} {chk.name}: {chk.detail}")
        except OrionError as exc:
            console.print(f"[red]Error:[/red] {exc.message}")
            if exc.suggestion:
                console.print(f"[yellow]Tip:[/yellow] {exc.suggestion}")
        except Exception as exc:
            console.print(f"[red]Unexpected error:[/red] {exc}")

        if not Confirm.ask("Return to main menu?", default=True, console=console):
            console.print("[green]Goodbye![/green]")
            break
