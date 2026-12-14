"""Secondary sidebar views for Audio, Playlist, Subtitles, Thumbnail, History, Settings, Help."""

from __future__ import annotations

import io
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any

import customtkinter as ctk
import httpx
from PIL import Image

from orion_downloader.constants import (
    SUPPORTED_AUDIO_BITRATES,
    SUPPORTED_AUDIO_FORMATS,
    SUPPORTED_QUALITIES,
    SUPPORTED_SUBTITLE_FORMATS,
    SUPPORTED_VIDEO_CONTAINERS,
)
from orion_downloader.core.manager import OrionManager
from orion_downloader.core.models import PlaylistInfo
from orion_downloader.gui import theme
from orion_downloader.gui.state import GuiProgressReporter, format_duration_clock, format_file_size
from orion_downloader.gui.widgets import CircularPercentLoader

TaskRunner = Callable[[Callable[[], Any], Callable[[Any], None], Callable[[Exception], None]], None]
StatusSetter = Callable[[str, str], None]


class BaseModuleView(ctk.CTkFrame):
    """Shared base class for secondary sidebar views."""

    def __init__(
        self,
        master: Any,
        manager: OrionManager,
        run_async: TaskRunner,
        set_status: StatusSetter,
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self.manager = manager
        self.run_async = run_async
        self.set_status = set_status
        self.grid_columnconfigure(0, weight=1)

    def on_show(self) -> None:
        """Hook called whenever this view becomes visible."""
        return None


class AudioView(BaseModuleView):
    """Dedicated audio extraction and FFmpeg conversion view."""

    def __init__(
        self,
        master: Any,
        manager: OrionManager,
        run_async: TaskRunner,
        set_status: StatusSetter,
    ) -> None:
        super().__init__(master, manager, run_async, set_status)

        ctk.CTkLabel(
            self,
            text="Audio Extractor (FFmpeg)",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=20, weight="bold"),
            text_color=theme.ACCENT_PURPLE_LIGHT,
        ).grid(row=0, column=0, sticky="w", pady=(0, 4))

        ctk.CTkLabel(
            self,
            text="Extract and convert permitted YouTube audio to MP3, M4A, or WAV.",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=12),
            text_color=theme.TEXT_MUTED,
        ).grid(row=1, column=0, sticky="w", pady=(0, 14))

        card = ctk.CTkFrame(
            self,
            fg_color=theme.BG_CARD,
            border_color=theme.BORDER_SUBTLE,
            border_width=1,
            corner_radius=12,
        )
        card.grid(row=2, column=0, sticky="ew")
        card.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(card, text="Video URL", text_color=theme.TEXT_MUTED).grid(
            row=0, column=0, padx=14, pady=(14, 8), sticky="w"
        )
        self.url_var = tk.StringVar()
        ctk.CTkEntry(
            card,
            textvariable=self.url_var,
            placeholder_text="https://www.youtube.com/watch?v=...",
            fg_color=theme.BG_INPUT,
            border_color=theme.BORDER_SUBTLE,
            height=34,
        ).grid(row=0, column=1, columnspan=2, padx=14, pady=(14, 8), sticky="ew")

        ctk.CTkLabel(card, text="Format", text_color=theme.TEXT_MUTED).grid(
            row=1, column=0, padx=14, pady=8, sticky="w"
        )
        self.fmt_var = tk.StringVar(value=manager.config.audio_format)
        ctk.CTkOptionMenu(
            card,
            values=list(SUPPORTED_AUDIO_FORMATS),
            variable=self.fmt_var,
            fg_color=theme.BG_INPUT,
            button_color=theme.ACCENT_PURPLE,
        ).grid(row=1, column=1, padx=14, pady=8, sticky="w")

        ctk.CTkLabel(card, text="Bitrate", text_color=theme.TEXT_MUTED).grid(
            row=2, column=0, padx=14, pady=8, sticky="w"
        )
        self.bitrate_var = tk.StringVar(value=manager.config.audio_bitrate)
        ctk.CTkOptionMenu(
            card,
            values=list(SUPPORTED_AUDIO_BITRATES),
            variable=self.bitrate_var,
            fg_color=theme.BG_INPUT,
            button_color=theme.ACCENT_PURPLE,
        ).grid(row=2, column=1, padx=14, pady=8, sticky="w")

        ctk.CTkLabel(card, text="Output Folder", text_color=theme.TEXT_MUTED).grid(
            row=3, column=0, padx=14, pady=8, sticky="w"
        )
        self.dir_var = tk.StringVar(value=str(manager.config.resolved_download_directory()))
        ctk.CTkEntry(
            card,
            textvariable=self.dir_var,
            fg_color=theme.BG_INPUT,
            border_color=theme.BORDER_SUBTLE,
        ).grid(row=3, column=1, padx=14, pady=8, sticky="ew")
        ctk.CTkButton(
            card,
            text="Browse",
            width=80,
            fg_color=theme.BG_CARD_ALT,
            command=self._browse,
        ).grid(row=3, column=2, padx=(0, 14), pady=8)

        self.loader = CircularPercentLoader(card)
        self.loader.grid(row=4, column=0, columnspan=3, padx=14, pady=(10, 8), sticky="ew")

        self.result_lbl = ctk.CTkLabel(card, text="Ready", text_color=theme.TEXT_MUTED)
        self.result_lbl.grid(row=5, column=0, columnspan=2, padx=14, pady=(0, 14), sticky="w")

        self.dl_btn = ctk.CTkButton(
            card,
            text="Extract Audio",
            height=36,
            fg_color=theme.ACCENT_PURPLE,
            hover_color=theme.ACCENT_PURPLE_HOVER,
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=13, weight="bold"),
            command=self._start,
        )
        self.dl_btn.grid(row=5, column=2, padx=(0, 14), pady=(0, 14), sticky="e")

    def _browse(self) -> None:
        chosen = filedialog.askdirectory(initialdir=self.dir_var.get() or None)
        if chosen:
            self.dir_var.set(chosen)

    def _start(self) -> None:
        url = self.url_var.get().strip()
        if not url:
            self.set_status("error", "Enter a YouTube video URL.")
            return
        self.dl_btn.configure(state="disabled")
        self.loader.start_indeterminate("Downloading audio...")
        self.result_lbl.configure(text="Downloading & converting audio...")
        self.set_status("working", "Extracting audio...")

        reporter = GuiProgressReporter(
            lambda snap: self.after(
                0,
                lambda s=snap: self.loader.set_progress(s, "Extracting audio...")
                if self.winfo_exists()
                else None,
            )
        )

        def work() -> Any:
            return self.manager.download_audio(
                url,
                audio_format=self.fmt_var.get(),
                bitrate=self.bitrate_var.get(),
                output_dir=Path(self.dir_var.get()),
                reporter=reporter,
            )

        def ok(res: Any) -> None:
            self.dl_btn.configure(state="normal")
            size_txt = format_file_size(res.file_size)
            self.loader.set_complete(f"{res.output_path.name} ({size_txt})")
            self.result_lbl.configure(text=f"Saved: {res.output_path.name} ({size_txt})")
            self.set_status("ready", f"Audio saved to {res.output_path}")

        def err(exc: Exception) -> None:
            self.dl_btn.configure(state="normal")
            self.loader.set_error(str(exc))
            self.result_lbl.configure(text=f"Error: {exc}")
            self.set_status("error", str(exc))

        self.run_async(work, ok, err)


class PlaylistView(BaseModuleView):
    """Playlist inspection and selective batch download view."""

    def __init__(
        self,
        master: Any,
        manager: OrionManager,
        run_async: TaskRunner,
        set_status: StatusSetter,
    ) -> None:
        super().__init__(master, manager, run_async, set_status)
        self.grid_rowconfigure(2, weight=1)
        self._playlist: PlaylistInfo | None = None
        self._item_vars: dict[int, tk.BooleanVar] = {}

        ctk.CTkLabel(
            self,
            text="Playlist Batch Manager",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=20, weight="bold"),
            text_color=theme.ACCENT_PURPLE_LIGHT,
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))

        top_row = ctk.CTkFrame(self, fg_color="transparent")
        top_row.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        top_row.grid_columnconfigure(0, weight=1)

        self.url_var = tk.StringVar()
        ctk.CTkEntry(
            top_row,
            textvariable=self.url_var,
            placeholder_text="https://www.youtube.com/playlist?list=...",
            fg_color=theme.BG_INPUT,
            border_color=theme.BORDER_SUBTLE,
            height=36,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.inspect_btn = ctk.CTkButton(
            top_row,
            text="Load Playlist",
            height=36,
            fg_color=theme.ACCENT_PURPLE,
            hover_color=theme.ACCENT_PURPLE_HOVER,
            command=self._load_playlist,
        )
        self.inspect_btn.grid(row=0, column=1)

        self.scroll = ctk.CTkScrollableFrame(
            self,
            fg_color=theme.BG_CARD,
            border_color=theme.BORDER_SUBTLE,
            border_width=1,
            corner_radius=12,
        )
        self.scroll.grid(row=2, column=0, sticky="nsew", pady=(0, 10))
        self.scroll.grid_columnconfigure(0, weight=1)

        bottom = ctk.CTkFrame(self, fg_color=theme.BG_CARD, corner_radius=10)
        bottom.grid(row=3, column=0, sticky="ew")
        bottom.grid_columnconfigure(2, weight=1)

        self.quality_var = tk.StringVar(value=manager.config.default_format)
        ctk.CTkOptionMenu(
            bottom,
            values=["best", "1080p", "720p", "480p", "360p"],
            variable=self.quality_var,
            width=110,
            fg_color=theme.BG_INPUT,
            button_color=theme.ACCENT_PURPLE,
        ).grid(row=0, column=0, padx=10, pady=10)

        self.skip_var = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            bottom,
            text="Skip already downloaded",
            variable=self.skip_var,
            fg_color=theme.ACCENT_PURPLE,
        ).grid(row=0, column=1, padx=8, pady=10)

        self.summary_lbl = ctk.CTkLabel(bottom, text="", text_color=theme.TEXT_MUTED, anchor="w")
        self.summary_lbl.grid(row=0, column=2, padx=8, sticky="ew")

        self.dl_btn = ctk.CTkButton(
            bottom,
            text="Download Selected",
            fg_color=theme.ACCENT_PURPLE,
            hover_color=theme.ACCENT_PURPLE_HOVER,
            command=self._download_selected,
        )
        self.dl_btn.grid(row=0, column=3, padx=10, pady=10)

        self.loader = CircularPercentLoader(self)
        self.loader.grid(row=4, column=0, sticky="ew", pady=(10, 0))

    def _load_playlist(self) -> None:
        url = self.url_var.get().strip()
        if not url:
            self.set_status("error", "Enter a playlist URL.")
            return
        self.inspect_btn.configure(state="disabled")
        self.loader.start_indeterminate("Loading playlist...")
        self.set_status("working", "Fetching playlist entries...")

        def ok(pl: PlaylistInfo) -> None:
            self.inspect_btn.configure(state="normal")
            self._playlist = pl
            self._render_entries(pl)
            self.summary_lbl.configure(text=f"{pl.title} ({len(pl.entries)} videos)")
            self.loader.reset(f"Ready ({len(pl.entries)} videos)")
            self.set_status("ready", f"Loaded {len(pl.entries)} playlist entries.")

        def err(exc: Exception) -> None:
            self.inspect_btn.configure(state="normal")
            self.loader.set_error(str(exc))
            self.set_status("error", str(exc))

        self.run_async(lambda: self.manager.inspect_playlist(url), ok, err)

    def _render_entries(self, pl: PlaylistInfo) -> None:
        for child in self.scroll.winfo_children():
            child.destroy()
        self._item_vars.clear()

        for row_idx, entry in enumerate(pl.entries):
            var = tk.BooleanVar(value=True)
            self._item_vars[entry.index] = var
            cb = ctk.CTkCheckBox(
                self.scroll,
                text=f"#{entry.index}  {entry.title}  ({format_duration_clock(entry.duration)})",
                variable=var,
                fg_color=theme.ACCENT_PURPLE,
            )
            cb.grid(row=row_idx, column=0, padx=10, pady=4, sticky="w")

    def _download_selected(self) -> None:
        if not self._playlist:
            self.set_status("error", "Load a playlist first.")
            return
        indices = [str(idx) for idx, var in self._item_vars.items() if var.get()]
        if not indices:
            self.set_status("error", "Select at least one video.")
            return
        spec = ",".join(indices)
        self.dl_btn.configure(state="disabled")
        self.loader.start_indeterminate(f"Downloading {len(indices)} item(s)...")
        self.set_status("working", f"Downloading {len(indices)} playlist item(s)...")

        reporter = GuiProgressReporter(
            lambda snap: self.after(
                0,
                lambda s=snap: self.loader.set_progress(s, "Batch downloading...")
                if self.winfo_exists()
                else None,
            )
        )

        def ok(rep: Any) -> None:
            self.dl_btn.configure(state="normal")
            msg = (
                f"Done: {rep.completed_count} completed, "
                f"{rep.skipped_count} skipped, {rep.failed_count} failed."
            )
            self.summary_lbl.configure(text=msg)
            if rep.failed_count == 0:
                self.loader.set_complete(msg)
            else:
                self.loader.set_error(msg)
            self.set_status("ready" if rep.failed_count == 0 else "error", msg)

        def err(exc: Exception) -> None:
            self.dl_btn.configure(state="normal")
            self.loader.set_error(str(exc))
            self.set_status("error", str(exc))

        self.run_async(
            lambda: self.manager.download_playlist(
                self._playlist.webpage_url if self._playlist else self.url_var.get().strip(),
                items_spec=spec,
                quality=self.quality_var.get(),
                skip_existing=self.skip_var.get(),
                reporter=reporter,
            ),
            ok,
            err,
        )


class SubtitlesView(BaseModuleView):
    """Subtitle language inspection and SRT/VTT download view."""

    def __init__(
        self,
        master: Any,
        manager: OrionManager,
        run_async: TaskRunner,
        set_status: StatusSetter,
    ) -> None:
        super().__init__(master, manager, run_async, set_status)
        ctk.CTkLabel(
            self,
            text="Subtitle Downloader",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=20, weight="bold"),
            text_color=theme.ACCENT_PURPLE_LIGHT,
        ).grid(row=0, column=0, sticky="w", pady=(0, 12))

        card = ctk.CTkFrame(self, fg_color=theme.BG_CARD, corner_radius=12)
        card.grid(row=1, column=0, sticky="ew")
        card.grid_columnconfigure(1, weight=1)

        self.url_var = tk.StringVar()
        ctk.CTkLabel(card, text="Video URL", text_color=theme.TEXT_MUTED).grid(
            row=0, column=0, padx=14, pady=12, sticky="w"
        )
        ctk.CTkEntry(
            card,
            textvariable=self.url_var,
            placeholder_text="https://www.youtube.com/watch?v=...",
            fg_color=theme.BG_INPUT,
        ).grid(row=0, column=1, padx=10, pady=12, sticky="ew")
        ctk.CTkButton(
            card, text="List Languages", command=self._list_subs, fg_color=theme.BG_CARD_ALT
        ).grid(row=0, column=2, padx=(0, 14), pady=12)

        ctk.CTkLabel(card, text="Language", text_color=theme.TEXT_MUTED).grid(
            row=1, column=0, padx=14, pady=8, sticky="w"
        )
        self.lang_var = tk.StringVar(value="en")
        self.lang_menu = ctk.CTkOptionMenu(
            card, values=["en"], variable=self.lang_var, fg_color=theme.BG_INPUT
        )
        self.lang_menu.grid(row=1, column=1, padx=10, pady=8, sticky="w")

        ctk.CTkLabel(card, text="Format", text_color=theme.TEXT_MUTED).grid(
            row=2, column=0, padx=14, pady=8, sticky="w"
        )
        self.fmt_var = tk.StringVar(value="srt")
        ctk.CTkOptionMenu(
            card,
            values=list(SUPPORTED_SUBTITLE_FORMATS),
            variable=self.fmt_var,
            fg_color=theme.BG_INPUT,
        ).grid(row=2, column=1, padx=10, pady=8, sticky="w")

        self.status_lbl = ctk.CTkLabel(card, text="", text_color=theme.TEXT_MUTED, anchor="w")
        self.status_lbl.grid(row=3, column=0, columnspan=2, padx=14, pady=12, sticky="ew")

        ctk.CTkButton(
            card,
            text="Download Subtitle",
            fg_color=theme.ACCENT_PURPLE,
            hover_color=theme.ACCENT_PURPLE_HOVER,
            command=self._download,
        ).grid(row=3, column=2, padx=(0, 14), pady=12)

    def _list_subs(self) -> None:
        url = self.url_var.get().strip()
        if not url:
            self.set_status("error", "Enter a video URL.")
            return
        self.set_status("working", "Listing subtitles...")

        def ok(res: Any) -> None:
            manual, auto = res
            langs = sorted({t.language for t in manual} | {t.language for t in auto})
            if langs:
                self.lang_menu.configure(values=langs)
                self.lang_var.set(langs[0])
                self.status_lbl.configure(text=f"Found {len(langs)} language(s).")
            else:
                self.status_lbl.configure(text="No subtitles found for this video.")
            self.set_status("ready", "Subtitle list updated.")

        self.run_async(
            lambda: self.manager.list_subtitles(url),
            ok,
            lambda e: self.set_status("error", str(e)),
        )

    def _download(self) -> None:
        url = self.url_var.get().strip()
        if not url:
            self.set_status("error", "Enter a video URL.")
            return
        self.set_status("working", "Downloading subtitle...")

        def ok(path: Path) -> None:
            self.status_lbl.configure(text=f"Saved: {path}")
            self.set_status("ready", f"Subtitle saved: {path.name}")

        self.run_async(
            lambda: self.manager.download_subtitle(
                url, language=self.lang_var.get(), fmt=self.fmt_var.get()
            ),
            ok,
            lambda e: self.set_status("error", str(e)),
        )


class ThumbnailView(BaseModuleView):
    """Thumbnail preview and saver view."""

    def __init__(
        self,
        master: Any,
        manager: OrionManager,
        run_async: TaskRunner,
        set_status: StatusSetter,
    ) -> None:
        super().__init__(master, manager, run_async, set_status)
        self._ctk_img: ctk.CTkImage | None = None

        ctk.CTkLabel(
            self,
            text="Thumbnail Downloader",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=20, weight="bold"),
            text_color=theme.ACCENT_PURPLE_LIGHT,
        ).grid(row=0, column=0, sticky="w", pady=(0, 12))

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        bar.grid_columnconfigure(0, weight=1)
        self.url_var = tk.StringVar()
        ctk.CTkEntry(
            bar,
            textvariable=self.url_var,
            placeholder_text="https://www.youtube.com/watch?v=...",
            fg_color=theme.BG_INPUT,
            height=36,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ctk.CTkButton(
            bar, text="Preview", height=36, fg_color=theme.BG_CARD_ALT, command=self._preview
        ).grid(row=0, column=1, padx=(0, 8))
        ctk.CTkButton(
            bar,
            text="Save Thumbnail",
            height=36,
            fg_color=theme.ACCENT_PURPLE,
            hover_color=theme.ACCENT_PURPLE_HOVER,
            command=self._save,
        ).grid(row=0, column=2)

        self.preview_lbl = ctk.CTkLabel(
            self,
            text="Thumbnail preview appears here",
            fg_color=theme.BG_CARD,
            corner_radius=12,
            height=280,
            text_color=theme.TEXT_MUTED,
        )
        self.preview_lbl.grid(row=2, column=0, sticky="ew")

    def _preview(self) -> None:
        url = self.url_var.get().strip()
        if not url:
            self.set_status("error", "Enter a video URL.")
            return
        self.set_status("working", "Fetching thumbnail...")

        def work() -> Image.Image | None:
            info = self.manager.get_video_info(url)
            if not info.thumbnail_url:
                return None
            resp = httpx.get(info.thumbnail_url, timeout=10.0, follow_redirects=True)
            resp.raise_for_status()
            return Image.open(io.BytesIO(resp.content)).convert("RGB")

        def ok(img: Image.Image | None) -> None:
            if img is None:
                self.set_status("error", "No thumbnail available.")
                return
            self._ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(480, 270))
            self.preview_lbl.configure(image=self._ctk_img, text="")
            self.set_status("ready", "Thumbnail loaded.")

        self.run_async(work, ok, lambda e: self.set_status("error", str(e)))

    def _save(self) -> None:
        url = self.url_var.get().strip()
        if not url:
            self.set_status("error", "Enter a video URL.")
            return
        self.set_status("working", "Saving thumbnail...")
        self.run_async(
            lambda: self.manager.download_thumbnail(url),
            lambda res: self.set_status("ready", f"Saved thumbnail: {res.output_path}"),
            lambda e: self.set_status("error", str(e)),
        )


class HistoryView(BaseModuleView):
    """Displays SQLite download history with Refresh and Clear buttons."""

    def __init__(
        self,
        master: Any,
        manager: OrionManager,
        run_async: TaskRunner,
        set_status: StatusSetter,
    ) -> None:
        super().__init__(master, manager, run_async, set_status)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text="Download History",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=20, weight="bold"),
            text_color=theme.ACCENT_PURPLE_LIGHT,
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            header, text="Refresh", width=90, fg_color=theme.BG_CARD_ALT, command=self.on_show
        ).grid(row=0, column=1, padx=6)
        ctk.CTkButton(
            header,
            text="Clear All",
            width=90,
            fg_color=theme.BRAND_RED,
            hover_color=theme.BRAND_RED_HOVER,
            command=self._clear,
        ).grid(row=0, column=2)

        self.scroll = ctk.CTkScrollableFrame(
            self,
            fg_color=theme.BG_CARD,
            border_color=theme.BORDER_SUBTLE,
            border_width=1,
            corner_radius=12,
        )
        self.scroll.grid(row=1, column=0, sticky="nsew")
        self.scroll.grid_columnconfigure(0, weight=1)

    def on_show(self) -> None:
        for child in self.scroll.winfo_children():
            child.destroy()
        records = self.manager.history.list_recent(limit=50)
        if not records:
            ctk.CTkLabel(
                self.scroll,
                text="No downloads recorded yet.",
                text_color=theme.TEXT_MUTED,
            ).grid(row=0, column=0, pady=24)
            return

        for idx, rec in enumerate(records):
            row = ctk.CTkFrame(self.scroll, fg_color=theme.BG_INPUT, corner_radius=8)
            row.grid(row=idx, column=0, sticky="ew", padx=4, pady=3)
            row.grid_columnconfigure(1, weight=1)

            status_color = theme.READY_GREEN if rec.status == "completed" else theme.ERROR_RED
            ctk.CTkLabel(
                row,
                text=rec.status.upper(),
                width=82,
                font=ctk.CTkFont(family=theme.FONT_MONO, size=11, weight="bold"),
                text_color=status_color,
            ).grid(row=0, column=0, padx=8, pady=6)

            ctk.CTkLabel(
                row,
                text=f"{rec.title}  ({rec.selected_format})",
                anchor="w",
                text_color=theme.TEXT_PRIMARY,
            ).grid(row=0, column=1, padx=6, pady=6, sticky="ew")

            date_str = rec.download_date.strftime("%Y-%m-%d %H:%M")
            ctk.CTkLabel(
                row,
                text=f"{format_file_size(rec.file_size)} • {date_str}",
                font=ctk.CTkFont(family=theme.FONT_MONO, size=11),
                text_color=theme.TEXT_MUTED,
            ).grid(row=0, column=2, padx=10, pady=6)

    def _clear(self) -> None:
        if messagebox.askyesno("Clear History", "Delete all recorded download history?"):
            removed = self.manager.history.clear()
            self.on_show()
            self.set_status("ready", f"Cleared {removed} history record(s).")


class SettingsView(BaseModuleView):
    """Persistent AppConfig editor view."""

    def __init__(
        self,
        master: Any,
        manager: OrionManager,
        run_async: TaskRunner,
        set_status: StatusSetter,
    ) -> None:
        super().__init__(master, manager, run_async, set_status)
        ctk.CTkLabel(
            self,
            text="Settings",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=20, weight="bold"),
            text_color=theme.ACCENT_PURPLE_LIGHT,
        ).grid(row=0, column=0, sticky="w", pady=(0, 12))

        card = ctk.CTkFrame(self, fg_color=theme.BG_CARD, corner_radius=12)
        card.grid(row=1, column=0, sticky="ew")
        card.grid_columnconfigure(1, weight=1)

        cfg = self.manager.config
        self.dir_var = tk.StringVar(value=cfg.download_directory)
        self.quality_var = tk.StringVar(value=cfg.default_format)
        self.container_var = tk.StringVar(value=cfg.default_container)
        self.audio_fmt_var = tk.StringVar(value=cfg.audio_format)
        self.audio_br_var = tk.StringVar(value=cfg.audio_bitrate)
        self.retries_var = tk.StringVar(value=str(cfg.max_retries))
        self.progress_var = tk.BooleanVar(value=cfg.show_progress)

        fields = [
            (
                "Download Directory",
                ctk.CTkEntry(card, textvariable=self.dir_var, fg_color=theme.BG_INPUT),
            ),
            (
                "Default Quality",
                ctk.CTkOptionMenu(
                    card,
                    values=list(SUPPORTED_QUALITIES),
                    variable=self.quality_var,
                    fg_color=theme.BG_INPUT,
                ),
            ),
            (
                "Default Container",
                ctk.CTkOptionMenu(
                    card,
                    values=list(SUPPORTED_VIDEO_CONTAINERS),
                    variable=self.container_var,
                    fg_color=theme.BG_INPUT,
                ),
            ),
            (
                "Default Audio Format",
                ctk.CTkOptionMenu(
                    card,
                    values=list(SUPPORTED_AUDIO_FORMATS),
                    variable=self.audio_fmt_var,
                    fg_color=theme.BG_INPUT,
                ),
            ),
            (
                "Default Audio Bitrate",
                ctk.CTkOptionMenu(
                    card,
                    values=list(SUPPORTED_AUDIO_BITRATES),
                    variable=self.audio_br_var,
                    fg_color=theme.BG_INPUT,
                ),
            ),
            (
                "Max Retries",
                ctk.CTkEntry(card, textvariable=self.retries_var, fg_color=theme.BG_INPUT),
            ),
        ]
        for row_idx, (label, widget) in enumerate(fields):
            ctk.CTkLabel(card, text=label, text_color=theme.TEXT_MUTED).grid(
                row=row_idx, column=0, padx=14, pady=8, sticky="w"
            )
            widget.grid(row=row_idx, column=1, padx=14, pady=8, sticky="ew")

        ctk.CTkCheckBox(
            card,
            text="Show download progress",
            variable=self.progress_var,
            fg_color=theme.ACCENT_PURPLE,
        ).grid(row=len(fields), column=1, padx=14, pady=8, sticky="w")

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.grid(row=len(fields) + 1, column=1, padx=14, pady=12, sticky="e")
        ctk.CTkButton(
            btn_row,
            text="Reset Defaults",
            fg_color=theme.BG_CARD_ALT,
            command=self._reset,
        ).pack(side="left", padx=6)
        ctk.CTkButton(
            btn_row,
            text="Save Settings",
            fg_color=theme.ACCENT_PURPLE,
            hover_color=theme.ACCENT_PURPLE_HOVER,
            command=self._save,
        ).pack(side="left")

    def _save(self) -> None:
        try:
            self.manager.config_manager.set_value("download_directory", self.dir_var.get())
            self.manager.config_manager.set_value("default_format", self.quality_var.get())
            self.manager.config_manager.set_value("default_container", self.container_var.get())
            self.manager.config_manager.set_value("audio_format", self.audio_fmt_var.get())
            self.manager.config_manager.set_value("audio_bitrate", self.audio_br_var.get())
            self.manager.config_manager.set_value("max_retries", self.retries_var.get())
            self.manager.config_manager.set_value(
                "show_progress", "true" if self.progress_var.get() else "false"
            )
            self.manager.reload_config()
            self.set_status("ready", "Configuration saved.")
        except Exception as exc:
            self.set_status("error", str(exc))

    def _reset(self) -> None:
        cfg = self.manager.config_manager.reset()
        self.manager.reload_config()
        self.dir_var.set(cfg.download_directory)
        self.quality_var.set(cfg.default_format)
        self.container_var.set(cfg.default_container)
        self.audio_fmt_var.set(cfg.audio_format)
        self.audio_br_var.set(cfg.audio_bitrate)
        self.retries_var.set(str(cfg.max_retries))
        self.progress_var.set(cfg.show_progress)
        self.set_status("ready", "Configuration reset to defaults.")


class HelpView(BaseModuleView):
    """Diagnostics (doctor), update checker, shortcuts, and compliance info."""

    def __init__(
        self,
        master: Any,
        manager: OrionManager,
        run_async: TaskRunner,
        set_status: StatusSetter,
    ) -> None:
        super().__init__(master, manager, run_async, set_status)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text="System Diagnostics & Help",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=20, weight="bold"),
            text_color=theme.ACCENT_PURPLE_LIGHT,
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            header,
            text="Run Doctor",
            fg_color=theme.ACCENT_PURPLE,
            hover_color=theme.ACCENT_PURPLE_HOVER,
            command=self.on_show,
        ).grid(row=0, column=1, padx=6)
        ctk.CTkButton(
            header, text="Check Updates", fg_color=theme.BG_CARD_ALT, command=self._check_updates
        ).grid(row=0, column=2)

        self.box = ctk.CTkTextbox(
            self,
            fg_color=theme.BG_CARD,
            border_color=theme.BORDER_SUBTLE,
            border_width=1,
            font=ctk.CTkFont(family=theme.FONT_MONO, size=12),
            text_color=theme.TEXT_PRIMARY,
        )
        self.box.grid(row=1, column=0, sticky="nsew")

    def on_show(self) -> None:
        checks = self.manager.doctor()
        lines = ["SYSTEM DIAGNOSTICS (orion-dl doctor)", "=" * 48]
        for chk in checks:
            mark = "OK" if chk.ok else ("FAIL" if chk.required else "WARN")
            lines.append(f"[{mark}] {chk.name}: {chk.detail}")
            if not chk.ok and chk.suggestion:
                lines.append(f"       Suggestion: {chk.suggestion}")

        lines.extend(
            [
                "",
                "KEYBOARD SHORTCUTS",
                "-" * 48,
                "Up / Down : Select format row",
                "Enter     : Download selected format (or Get Info)",
                "S / H / Q : Open Settings / Help / Quit",
                "",
                "COMPLIANCE NOTICE",
                "-" * 48,
                "Orion YouTube Downloader (OYD) is intended strictly for",
                "authorized, user-owned, public-domain, or Creative Commons media.",
                "Built by Orion Web Solution / Orion Contributors (MIT License).",
            ]
        )
        self.box.configure(state="normal")
        self.box.delete("1.0", "end")
        self.box.insert("1.0", "\n".join(lines))
        self.box.configure(state="disabled")

    def _check_updates(self) -> None:
        self.set_status("working", "Checking PyPI for updates...")

        def ok(results: Any) -> None:
            summary = " | ".join(
                f"{r.package_name}: {r.current_version} (latest {r.latest_version or '-'})"
                for r in results
            )
            self.set_status("ready", summary)

        self.run_async(
            self.manager.update_check,
            ok,
            lambda e: self.set_status("error", str(e)),
        )
