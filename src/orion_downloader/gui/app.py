"""Main CustomTkinter application window and entrypoint for Orion YouTube Downloader."""

from __future__ import annotations

import argparse
import io
import threading
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from typing import Any

import customtkinter as ctk
import httpx
from PIL import Image

from orion_downloader.core.manager import OrionManager
from orion_downloader.core.models import SubtitleTrack, VideoInfo
from orion_downloader.gui import theme
from orion_downloader.gui.state import FormatRow, GuiProgressReporter, format_file_size
from orion_downloader.gui.views import (
    AudioView,
    BaseModuleView,
    HelpView,
    HistoryView,
    PlaylistView,
    SettingsView,
    SubtitlesView,
    ThumbnailView,
)
from orion_downloader.gui.widgets import (
    DownloadOptionsCard,
    FormatTabsPanel,
    SidebarNav,
    StatusBar,
    TopHeaderBar,
    VideoPreviewCard,
)


class OrionGuiApp(ctk.CTk):
    """Desktop GUI for Orion YouTube Downloader (OYD)."""

    def __init__(self, manager: OrionManager | None = None) -> None:
        super().__init__(fg_color=theme.BG_WINDOW)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")

        self.manager = manager or OrionManager()
        self._current_video: VideoInfo | None = None
        self._active_view_key = "home"
        self._is_busy = False

        self.title("Orion YouTube Downloader (OYD)")
        self.geometry("1180x740")
        self.minsize(980, 650)

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self._header = TopHeaderBar(self)
        self._header.grid(row=0, column=0, columnspan=2, sticky="ew")

        self._sidebar = SidebarNav(self, on_select=self._on_nav_select)
        self._sidebar.grid(row=1, column=0, sticky="ns")

        self._stage = ctk.CTkFrame(self, fg_color=theme.BG_WINDOW, corner_radius=0)
        self._stage.grid(row=1, column=1, padx=18, pady=14, sticky="nsew")
        self._stage.grid_rowconfigure(0, weight=1)
        self._stage.grid_columnconfigure(0, weight=1)

        self._status_bar = StatusBar(self)
        self._status_bar.grid(row=2, column=0, columnspan=2, sticky="ew")

        self._home_view = self._build_home_view(self._stage)
        self._secondary_views: dict[str, BaseModuleView] = {
            "audio": AudioView(self._stage, self.manager, self._run_async, self.set_status),
            "playlist": PlaylistView(self._stage, self.manager, self._run_async, self.set_status),
            "subtitles": SubtitlesView(self._stage, self.manager, self._run_async, self.set_status),
            "thumbnail": ThumbnailView(self._stage, self.manager, self._run_async, self.set_status),
            "history": HistoryView(self._stage, self.manager, self._run_async, self.set_status),
            "settings": SettingsView(self._stage, self.manager, self._run_async, self.set_status),
            "help": HelpView(self._stage, self.manager, self._run_async, self.set_status),
        }

        self._bind_shortcuts()
        self.show_view("home")

    def _build_home_view(self, parent: Any) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid_rowconfigure(3, weight=1)
        frame.grid_columnconfigure(0, weight=1)

        # Welcome Header
        welcome_box = ctk.CTkFrame(frame, fg_color="transparent")
        welcome_box.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        title_row = ctk.CTkFrame(welcome_box, fg_color="transparent")
        title_row.pack(anchor="w")
        ctk.CTkLabel(
            title_row,
            text="Welcome to ",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=22, weight="bold"),
            text_color=theme.TEXT_PRIMARY,
        ).pack(side="left")
        ctk.CTkLabel(
            title_row,
            text="Orion YouTube Downloader (OYD)",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=22, weight="bold"),
            text_color=theme.ACCENT_PURPLE_LIGHT,
        ).pack(side="left")

        ctk.CTkLabel(
            welcome_box,
            text=(
                "Download permitted videos, audio, playlists, and subtitles "
                "locally with FFmpeg & SQLite history."
            ),
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=12),
            text_color=theme.TEXT_MUTED,
        ).pack(anchor="w", pady=(2, 0))

        # URL Input Row
        url_bar = ctk.CTkFrame(frame, fg_color="transparent")
        url_bar.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        url_bar.grid_columnconfigure(0, weight=1)

        self.url_var = tk.StringVar()
        self._url_entry = ctk.CTkEntry(
            url_bar,
            textvariable=self.url_var,
            placeholder_text="https://www.youtube.com/watch?v=...",
            fg_color=theme.BG_INPUT,
            border_color=theme.BORDER_SUBTLE,
            text_color=theme.TEXT_PRIMARY,
            height=40,
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=13),
        )
        self._url_entry.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self._url_entry.bind("<Return>", lambda _e: self._on_get_info())

        ctk.CTkButton(
            url_bar,
            text="x",
            width=36,
            height=40,
            fg_color=theme.BG_CARD,
            hover_color=theme.BG_HOVER,
            border_color=theme.BORDER_SUBTLE,
            border_width=1,
            command=lambda: self.url_var.set(""),
        ).grid(row=0, column=1, padx=(0, 8))

        self._get_info_btn = ctk.CTkButton(
            url_bar,
            text="Get Info",
            width=120,
            height=40,
            corner_radius=9,
            fg_color=theme.ACCENT_PURPLE,
            hover_color=theme.ACCENT_PURPLE_HOVER,
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=13, weight="bold"),
            command=self._on_get_info,
        )
        self._get_info_btn.grid(row=0, column=2)

        # Video Preview Card
        self._preview_card = VideoPreviewCard(frame)
        self._preview_card.grid(row=2, column=0, sticky="ew", pady=(0, 12))

        # Split Bottom: Format Tabs (Left) + Download Options (Right)
        bottom_split = ctk.CTkFrame(frame, fg_color="transparent")
        bottom_split.grid(row=3, column=0, sticky="nsew")
        bottom_split.grid_rowconfigure(0, weight=1)
        bottom_split.grid_columnconfigure(0, weight=1)

        self._options_card = DownloadOptionsCard(
            bottom_split,
            initial_dir=str(self.manager.config.resolved_download_directory()),
            on_download=self._on_download_clicked,
        )
        self._options_card.grid(row=0, column=1, sticky="ns")

        self._format_tabs = FormatTabsPanel(
            bottom_split,
            on_selection_change=self._on_format_selected,
            on_download_subtitle=self._on_quick_subtitle_download,
        )
        self._format_tabs.grid(row=0, column=0, padx=(0, 12), sticky="nsew")
        return frame

    def _bind_shortcuts(self) -> None:
        self.bind("<Up>", self._on_key_up)
        self.bind("<Down>", self._on_key_down)
        self.bind("<Return>", self._on_key_enter)
        self.bind("s", lambda e: self._shortcut_view(e, "settings"))
        self.bind("S", lambda e: self._shortcut_view(e, "settings"))
        self.bind("h", lambda e: self._shortcut_view(e, "help"))
        self.bind("H", lambda e: self._shortcut_view(e, "help"))
        self.bind("q", self._shortcut_quit)
        self.bind("Q", self._shortcut_quit)

    def _focus_in_text_input(self) -> bool:
        focused = self.focus_get()
        if focused is None:
            return False
        widget_cls = focused.winfo_class().lower()
        return any(name in widget_cls for name in ("entry", "text"))

    def _on_key_up(self, _event: tk.Event[Any]) -> None:
        if self._active_view_key in {"home", "download"} and not self._focus_in_text_input():
            self._format_tabs.move_selection(-1)

    def _on_key_down(self, _event: tk.Event[Any]) -> None:
        if self._active_view_key in {"home", "download"} and not self._focus_in_text_input():
            self._format_tabs.move_selection(1)

    def _on_key_enter(self, _event: tk.Event[Any]) -> None:
        if self._active_view_key in {"home", "download"} and not self._focus_in_text_input():
            self._on_download_clicked()

    def _shortcut_view(self, _event: tk.Event[Any], view_key: str) -> None:
        if not self._focus_in_text_input():
            self._sidebar.set_active(view_key)
            self.show_view(view_key)

    def _shortcut_quit(self, _event: tk.Event[Any]) -> None:
        if not self._focus_in_text_input():
            self.destroy()

    def _on_nav_select(self, key: str) -> None:
        self.show_view(key)

    def show_view(self, key: str) -> None:
        """Display the requested workspace view."""
        self._active_view_key = key
        self._home_view.grid_forget()
        for view in self._secondary_views.values():
            view.grid_forget()

        if key in {"home", "download"}:
            self._home_view.grid(row=0, column=0, sticky="nsew")
        elif key in self._secondary_views:
            target = self._secondary_views[key]
            target.grid(row=0, column=0, sticky="nsew")
            target.on_show()

    def set_status(self, state: str, message: str = "") -> None:
        """Update bottom status bar."""
        self._status_bar.set_status(state, message)

    def _run_async(
        self,
        worker: Callable[[], Any],
        on_success: Callable[[Any], None],
        on_error: Callable[[Exception], None],
    ) -> None:
        def _target() -> None:
            try:
                result = worker()
            except Exception as exc:
                if self.winfo_exists():
                    self.after(0, lambda e=exc: on_error(e))
                return
            if self.winfo_exists():
                self.after(0, lambda r=result: on_success(r))

        threading.Thread(target=_target, daemon=True).start()

    def _on_format_selected(self, row: FormatRow) -> None:
        if hasattr(self, "_options_card"):
            self._options_card.update_cta_label(row)
            if self._current_video is not None:
                ext = row.container.lower() if row.is_video else row.audio_format.lower()
                self._options_card.set_suggested_filename(self._current_video.title, ext)

    def _on_get_info(self) -> None:
        url = self.url_var.get().strip()
        if not url:
            self.set_status("error", "Please paste a YouTube URL first.")
            return
        if self._is_busy:
            return

        self._is_busy = True
        self._get_info_btn.configure(state="disabled")
        self._options_card.start_loading("Fetching video info...")
        self.set_status("working", "Fetching video metadata...")

        def work() -> tuple[VideoInfo, Image.Image | None]:
            info = self.manager.get_video_info(url)
            thumb_img: Image.Image | None = None
            if info.thumbnail_url:
                try:
                    resp = httpx.get(info.thumbnail_url, timeout=8.0, follow_redirects=True)
                    resp.raise_for_status()
                    thumb_img = Image.open(io.BytesIO(resp.content)).convert("RGB")
                except Exception:
                    thumb_img = None
            return info, thumb_img

        def ok(payload: tuple[VideoInfo, Image.Image | None]) -> None:
            self._is_busy = False
            self._get_info_btn.configure(state="normal")
            info, thumb_img = payload
            self._current_video = info
            self._preview_card.set_video(info)
            self._preview_card.set_thumbnail_image(thumb_img)
            self._format_tabs.set_video_info(info)
            self._options_card.reset_progress("Ready to download")
            self.set_status("ready", f"Loaded '{info.title}'")

        def err(exc: Exception) -> None:
            self._is_busy = False
            self._get_info_btn.configure(state="normal")
            self._options_card.fail_progress("Metadata fetch failed")
            self.set_status("error", str(exc))

        self._run_async(work, ok, err)

    def _on_download_clicked(self) -> None:
        url = self.url_var.get().strip()
        if not url:
            self.set_status("error", "Please paste a YouTube URL first.")
            return
        if self._is_busy:
            return

        sel = self._format_tabs.current_selection()
        out_dir = Path(self._options_card.output_dir_var.get().strip() or ".").expanduser()
        raw_name = self._options_card.filename_var.get().strip()
        custom_stem = Path(raw_name).stem if raw_name else None
        also_thumb = self._options_card.thumb_var.get()

        self._is_busy = True
        self._options_card.set_busy(True)
        self._options_card.start_loading("Starting download...")
        self.set_status("working", f"Downloading {sel.quality_label}...")

        def _on_progress(snap: Any) -> None:
            if not self.winfo_exists():
                return
            self._options_card.update_progress(snap)
            if snap.status == "finished":
                self.set_status("working", "100% • Finalizing & merging streams...")
            elif snap.percent is not None:
                self.set_status("working", f"Downloading {snap.percent:.1f}%")

        reporter = GuiProgressReporter(
            lambda snap: self.after(0, lambda s=snap: _on_progress(s))
        )

        def work() -> Any:
            if sel.is_video:
                container = sel.container.lower()
                if container not in {"mp4", "webm"}:
                    container = "mp4"
                result = self.manager.download_video(
                    url,
                    quality=sel.quality_key,
                    container=container,
                    output_dir=out_dir,
                    filename=custom_stem,
                    reporter=reporter,
                )
            else:
                result = self.manager.download_audio(
                    url,
                    audio_format=sel.audio_format,
                    bitrate=sel.audio_bitrate,
                    output_dir=out_dir,
                    filename=custom_stem,
                    reporter=reporter,
                )
            if also_thumb:
                self.manager.download_thumbnail(url, output_dir=out_dir, filename=custom_stem)
            return result

        def ok(res: Any) -> None:
            self._is_busy = False
            self._options_card.set_busy(False)
            self._options_card.complete_progress(
                f"{res.output_path.name} ({format_file_size(res.file_size)})"
            )
            self.set_status("ready", f"Saved to {res.output_path}")

        def err(exc: Exception) -> None:
            self._is_busy = False
            self._options_card.set_busy(False)
            self._options_card.fail_progress(str(exc))
            self.set_status("error", str(exc))

        self._run_async(work, ok, err)

    def _on_quick_subtitle_download(self, track: SubtitleTrack, fmt: str) -> None:
        url = self.url_var.get().strip()
        if not url:
            self.set_status("error", "Enter a video URL first.")
            return
        out_dir = Path(self._options_card.output_dir_var.get().strip() or ".").expanduser()
        self.set_status("working", f"Downloading {track.language} subtitle...")

        self._run_async(
            lambda: self.manager.download_subtitle(
                url,
                language=track.language,
                fmt=fmt,
                include_auto=True,
                output_dir=out_dir,
            ),
            lambda p: self.set_status("ready", f"Subtitle saved: {p.name}"),
            lambda e: self.set_status("error", str(e)),
        )


def main(argv: list[str] | None = None) -> None:
    """Launch the Orion YouTube Downloader desktop GUI."""
    parser = argparse.ArgumentParser(description="Orion YouTube Downloader Desktop GUI")
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Instantiate the GUI headlessly, verify views, and exit cleanly.",
    )
    args = parser.parse_args(argv)

    app = OrionGuiApp()
    if args.smoke_test:
        app.withdraw()
        app.update_idletasks()
        views = (
            "home",
            "audio",
            "playlist",
            "subtitles",
            "thumbnail",
            "history",
            "settings",
            "help",
        )
        for key in views:
            app.show_view(key)
            app.update_idletasks()
        app.destroy()
        return

    app.mainloop()


if __name__ == "__main__":
    main()
