"""Reusable CustomTkinter widgets for Orion YouTube Downloader."""

from __future__ import annotations

import contextlib
import tkinter as tk
from collections.abc import Callable
from tkinter import filedialog
from typing import Any

import customtkinter as ctk
from PIL import Image

from orion_downloader import __version__
from orion_downloader.core.models import SubtitleTrack, VideoInfo
from orion_downloader.downloader.progress import ProgressSnapshot
from orion_downloader.gui import theme
from orion_downloader.gui.state import (
    FormatRow,
    build_audio_preset_rows,
    build_video_format_rows,
    format_duration_clock,
    format_file_size,
    format_subscribers,
    format_upload_date,
    format_views,
)
from orion_downloader.utils.files import sanitize_filename

NAV_ITEMS: tuple[tuple[str, str], ...] = (
    ("home", "Home"),
    ("download", "Download"),
    ("audio", "Audio (MP3)"),
    ("playlist", "Playlist"),
    ("subtitles", "Subtitles (CC)"),
    ("thumbnail", "Thumbnail"),
    ("history", "History"),
    ("settings", "Settings"),
    ("help", "Help"),
)


class TopHeaderBar(ctk.CTkFrame):
    """Top application header with brand badge, version tag, and company label."""

    def __init__(self, master: Any) -> None:
        super().__init__(master, fg_color=theme.BG_HEADER, corner_radius=0, height=64)
        self.grid_propagate(False)
        self.grid_columnconfigure(1, weight=1)

        play_badge = ctk.CTkFrame(
            self,
            fg_color=theme.BRAND_RED,
            corner_radius=10,
            width=40,
            height=30,
        )
        play_badge.grid(row=0, column=0, rowspan=2, padx=(16, 12), pady=12)
        play_badge.grid_propagate(False)
        play_lbl = ctk.CTkLabel(
            play_badge,
            text=">",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=15, weight="bold"),
            text_color="#ffffff",
        )
        play_lbl.place(relx=0.5, rely=0.5, anchor="center")

        title_row = ctk.CTkFrame(self, fg_color="transparent")
        title_row.grid(row=0, column=1, sticky="w", pady=(10, 0))

        ctk.CTkLabel(
            title_row,
            text="ORION",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=19, weight="bold"),
            text_color=theme.TEXT_PRIMARY,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkLabel(
            title_row,
            text="YouTube Downloader",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=16),
            text_color=theme.TEXT_PRIMARY,
        ).pack(side="left", padx=(0, 8))

        ver_badge = ctk.CTkLabel(
            title_row,
            text=f"v{__version__}",
            font=ctk.CTkFont(family=theme.FONT_MONO, size=11, weight="bold"),
            fg_color=theme.BRAND_RED,
            text_color="#ffffff",
            corner_radius=6,
            padx=7,
            pady=1,
        )
        ver_badge.pack(side="left")

        ctk.CTkLabel(
            self,
            text="A Fast, Powerful and Open Source YouTube Downloader",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=11),
            text_color=theme.TEXT_MUTED,
        ).grid(row=1, column=1, sticky="w", pady=(0, 10))

        right_box = ctk.CTkFrame(self, fg_color="transparent")
        right_box.grid(row=0, column=2, rowspan=2, padx=18, sticky="e")
        ctk.CTkLabel(
            right_box,
            text="Orion Web Solution",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=13, weight="bold"),
            text_color=theme.INFO_CYAN,
        ).pack(anchor="e")


class SidebarNav(ctk.CTkFrame):
    """Left vertical navigation menu."""

    def __init__(self, master: Any, on_select: Callable[[str], None]) -> None:
        super().__init__(
            master,
            fg_color=theme.BG_SIDEBAR,
            corner_radius=0,
            width=188,
            border_width=0,
        )
        self.grid_propagate(False)
        self._on_select = on_select
        self._buttons: dict[str, ctk.CTkButton] = {}
        self._active_key = "home"

        for idx, (key, label) in enumerate(NAV_ITEMS):
            btn = ctk.CTkButton(
                self,
                text=f"  {label}",
                anchor="w",
                height=36,
                corner_radius=8,
                font=ctk.CTkFont(family=theme.FONT_FAMILY, size=13, weight="bold"),
                fg_color="transparent",
                hover_color=theme.BG_HOVER,
                text_color=theme.TEXT_MUTED,
                command=lambda k=key: self._handle_click(k),
            )
            btn.grid(row=idx, column=0, padx=12, pady=(10 if idx == 0 else 4, 2), sticky="ew")
            self._buttons[key] = btn

        self.set_active("home")

    def _handle_click(self, key: str) -> None:
        self.set_active(key)
        self._on_select(key)

    def set_active(self, key: str) -> None:
        """Highlight the selected navigation item."""
        self._active_key = key
        for btn_key, btn in self._buttons.items():
            if btn_key == key:
                btn.configure(
                    fg_color=theme.ACCENT_PURPLE,
                    hover_color=theme.ACCENT_PURPLE_HOVER,
                    text_color="#ffffff",
                )
            else:
                btn.configure(
                    fg_color="transparent",
                    hover_color=theme.BG_HOVER,
                    text_color=theme.TEXT_MUTED,
                )


class VideoPreviewCard(ctk.CTkFrame):
    """Displays video thumbnail, title, channel, views, upload date, and duration."""

    def __init__(self, master: Any) -> None:
        super().__init__(
            master,
            fg_color=theme.BG_CARD,
            border_color=theme.BORDER_SUBTLE,
            border_width=1,
            corner_radius=12,
        )
        self.grid_columnconfigure(1, weight=1)
        self._ctk_image: ctk.CTkImage | None = None

        self._thumb_frame = ctk.CTkFrame(
            self,
            fg_color=theme.BG_INPUT,
            corner_radius=10,
            width=230,
            height=130,
        )
        self._thumb_frame.grid(row=0, column=0, padx=12, pady=12, sticky="nw")
        self._thumb_frame.grid_propagate(False)

        self._thumb_label = ctk.CTkLabel(
            self._thumb_frame,
            text="No Thumbnail",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=12),
            text_color=theme.TEXT_DIM,
        )
        self._thumb_label.place(relx=0.5, rely=0.5, anchor="center")

        self._duration_pill = ctk.CTkLabel(
            self._thumb_frame,
            text="--:--",
            font=ctk.CTkFont(family=theme.FONT_MONO, size=11, weight="bold"),
            fg_color="#000000",
            text_color="#ffffff",
            corner_radius=5,
            padx=6,
            pady=1,
        )
        self._duration_pill.place(relx=0.95, rely=0.92, anchor="se")

        meta_col = ctk.CTkFrame(self, fg_color="transparent")
        meta_col.grid(row=0, column=1, padx=(4, 14), pady=12, sticky="nsew")
        meta_col.grid_columnconfigure(0, weight=1)

        self._title_lbl = ctk.CTkLabel(
            meta_col,
            text="Paste a YouTube link above and click 'Get Info'",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=15, weight="bold"),
            text_color=theme.TEXT_PRIMARY,
            anchor="w",
            justify="left",
            wraplength=540,
        )
        self._title_lbl.grid(row=0, column=0, sticky="ew", pady=(2, 6))

        self._channel_lbl = ctk.CTkLabel(
            meta_col,
            text="Channel: -",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=12),
            text_color=theme.TEXT_MUTED,
            anchor="w",
        )
        self._channel_lbl.grid(row=1, column=0, sticky="ew", pady=(0, 8))

        self._stats_lbl = ctk.CTkLabel(
            meta_col,
            text="Views: -   |   Date: -   |   Duration: --:--",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=12),
            text_color=theme.TEXT_MUTED,
            anchor="w",
        )
        self._stats_lbl.grid(row=2, column=0, sticky="ew")

    def set_video(self, info: VideoInfo) -> None:
        """Populate card labels from VideoInfo."""
        self._title_lbl.configure(text=info.title)
        subs = format_subscribers(info.channel_follower_count)
        chan_text = f"{info.channel}   •   {subs}" if subs else info.channel
        self._channel_lbl.configure(text=chan_text)
        dur = format_duration_clock(info.duration)
        self._duration_pill.configure(text=dur)
        self._stats_lbl.configure(
            text=(
                f"{format_views(info.view_count)}   •   "
                f"{format_upload_date(info.upload_date)}   •   "
                f"Duration: {dur}"
            )
        )

    def set_thumbnail_image(self, image: Image.Image | None) -> None:
        """Update thumbnail widget from a PIL Image (must be called on UI thread)."""
        if image is None:
            self._ctk_image = None
            self._thumb_label.configure(image=None, text="Preview Ready")
            return
        self._ctk_image = ctk.CTkImage(light_image=image, dark_image=image, size=(228, 128))
        self._thumb_label.configure(image=self._ctk_image, text="")


class FormatTabsPanel(ctk.CTkFrame):
    """Tabbed format selector (Video Formats, Audio Only, Subtitles, Details)."""

    def __init__(
        self,
        master: Any,
        *,
        on_selection_change: Callable[[FormatRow], None],
        on_download_subtitle: Callable[[SubtitleTrack, str], None],
    ) -> None:
        super().__init__(
            master,
            fg_color=theme.BG_CARD,
            border_color=theme.BORDER_SUBTLE,
            border_width=1,
            corner_radius=12,
        )
        self._on_selection_change = on_selection_change
        self._on_download_subtitle = on_download_subtitle

        self._active_tab = "video"
        self._video_rows: list[FormatRow] = build_video_format_rows([])
        self._audio_rows: list[FormatRow] = build_audio_preset_rows()
        self._selected_video_idx = 0
        self._selected_audio_idx = 1  # MP3 192k default
        self._row_widgets: list[ctk.CTkFrame] = []
        self._subtitles: list[SubtitleTrack] = []

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        tab_bar = ctk.CTkFrame(self, fg_color=theme.BG_INPUT, corner_radius=8)
        tab_bar.grid(row=0, column=0, padx=10, pady=(10, 6), sticky="ew")

        self._tab_buttons: dict[str, ctk.CTkButton] = {}
        tab_defs = [
            ("video", "Video Formats (0)"),
            ("audio", f"Audio Only ({len(self._audio_rows)})"),
            ("subtitles", "Subtitles (0)"),
            ("details", "Details"),
        ]
        for col, (key, text) in enumerate(tab_defs):
            btn = ctk.CTkButton(
                tab_bar,
                text=text,
                height=30,
                corner_radius=7,
                font=ctk.CTkFont(family=theme.FONT_FAMILY, size=12, weight="bold"),
                fg_color="transparent",
                hover_color=theme.BG_HOVER,
                text_color=theme.TEXT_MUTED,
                command=lambda k=key: self.switch_tab(k),
            )
            btn.grid(row=0, column=col, padx=3, pady=3)
            self._tab_buttons[key] = btn

        self._content_container = ctk.CTkFrame(self, fg_color="transparent")
        self._content_container.grid(row=1, column=0, padx=10, pady=(0, 10), sticky="nsew")
        self._content_container.grid_rowconfigure(0, weight=1)
        self._content_container.grid_columnconfigure(0, weight=1)

        self._scroll = ctk.CTkScrollableFrame(
            self._content_container,
            fg_color="transparent",
            corner_radius=0,
        )
        self._scroll.grid(row=0, column=0, sticky="nsew")
        self._scroll.grid_columnconfigure(0, weight=1)

        self._details_box = ctk.CTkTextbox(
            self._content_container,
            fg_color=theme.BG_INPUT,
            text_color=theme.TEXT_PRIMARY,
            border_color=theme.BORDER_SUBTLE,
            border_width=1,
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=12),
            wrap="word",
        )

        self.switch_tab("video")

    def set_video_info(self, info: VideoInfo) -> None:
        """Populate video formats, subtitles, and details from VideoInfo."""
        self._video_rows = build_video_format_rows(info.formats)
        self._selected_video_idx = 0
        self._subtitles = [*info.subtitles, *info.automatic_captions]

        self._tab_buttons["video"].configure(text=f"Video Formats ({len(self._video_rows)})")
        self._tab_buttons["subtitles"].configure(text=f"Subtitles ({len(self._subtitles)})")

        self._details_box.configure(state="normal")
        self._details_box.delete("1.0", "end")
        details_text = (
            f"Title: {info.title}\n"
            f"Video ID: {info.video_id}\n"
            f"Channel: {info.channel}\n"
            f"URL: {info.webpage_url}\n"
            f"Duration: {format_duration_clock(info.duration)}\n\n"
            f"Description:\n{info.description or 'No description provided.'}"
        )
        self._details_box.insert("1.0", details_text)
        self._details_box.configure(state="disabled")

        if self._active_tab in {"video", "subtitles"}:
            self._render_active_tab()
        self._emit_current_selection()

    def current_selection(self) -> FormatRow:
        """Return currently selected FormatRow."""
        if self._active_tab == "audio":
            return self._audio_rows[self._selected_audio_idx]
        return self._video_rows[self._selected_video_idx]

    def move_selection(self, delta: int) -> None:
        """Move selected format row up (-1) or down (+1)."""
        if self._active_tab == "video" and self._video_rows:
            self._selected_video_idx = max(
                0, min(len(self._video_rows) - 1, self._selected_video_idx + delta)
            )
            self._render_active_tab()
            self._emit_current_selection()
        elif self._active_tab == "audio" and self._audio_rows:
            self._selected_audio_idx = max(
                0, min(len(self._audio_rows) - 1, self._selected_audio_idx + delta)
            )
            self._render_active_tab()
            self._emit_current_selection()

    def switch_tab(self, tab_key: str) -> None:
        """Switch visible tab."""
        self._active_tab = tab_key
        for key, btn in self._tab_buttons.items():
            if key == tab_key:
                btn.configure(fg_color=theme.ACCENT_PURPLE, text_color="#ffffff")
            else:
                btn.configure(fg_color="transparent", text_color=theme.TEXT_MUTED)

        if tab_key == "details":
            self._scroll.grid_forget()
            self._details_box.grid(row=0, column=0, sticky="nsew")
        else:
            self._details_box.grid_forget()
            self._scroll.grid(row=0, column=0, sticky="nsew")
            self._render_active_tab()

        if tab_key in {"video", "audio"}:
            self._emit_current_selection()

    def _emit_current_selection(self) -> None:
        self._on_selection_change(self.current_selection())

    def _clear_scroll(self) -> None:
        for child in self._scroll.winfo_children():
            child.destroy()
        self._row_widgets.clear()

    def _render_active_tab(self) -> None:
        self._clear_scroll()
        if self._active_tab == "video":
            self._render_format_rows(self._video_rows, self._selected_video_idx, is_video=True)
        elif self._active_tab == "audio":
            self._render_format_rows(self._audio_rows, self._selected_audio_idx, is_video=False)
        elif self._active_tab == "subtitles":
            self._render_subtitles()

    def _render_format_rows(
        self,
        rows: list[FormatRow],
        selected_idx: int,
        *,
        is_video: bool,
    ) -> None:
        header = ctk.CTkFrame(self._scroll, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=4, pady=(0, 4))
        cols = [
            ("#", 0, 52),
            ("Quality", 2, 160),
            ("Format", 1, 70),
            ("Codec", 1, 90),
            ("Size", 1, 80),
        ]
        for col, (title, weight, width) in enumerate(cols):
            header.grid_columnconfigure(col, weight=weight)
            ctk.CTkLabel(
                header,
                text=title,
                width=width,
                anchor="w",
                font=ctk.CTkFont(family=theme.FONT_FAMILY, size=11, weight="bold"),
                text_color=theme.TEXT_MUTED,
            ).grid(row=0, column=col, padx=6)

        for idx, row_item in enumerate(rows):
            is_sel = idx == selected_idx
            row_frame = ctk.CTkFrame(
                self._scroll,
                fg_color=theme.BG_SELECTED if is_sel else "transparent",
                border_color=theme.BORDER_ACCENT if is_sel else theme.BORDER_SUBTLE,
                border_width=1 if is_sel else 0,
                corner_radius=8,
                height=34,
            )
            row_frame.grid(row=idx + 1, column=0, sticky="ew", padx=2, pady=2)
            row_frame.grid_columnconfigure(1, weight=2)
            row_frame.grid_columnconfigure(2, weight=1)
            row_frame.grid_columnconfigure(3, weight=1)
            row_frame.grid_columnconfigure(4, weight=1)

            dot_char = "(*) " if is_sel else "( ) "
            values = [
                f"{dot_char}{row_item.index}",
                row_item.quality_label,
                row_item.container,
                row_item.codec,
                row_item.size_text,
            ]
            for col, text in enumerate(values):
                col_color = (
                    theme.ACCENT_PURPLE_LIGHT if (is_sel and col == 0) else theme.TEXT_PRIMARY
                )
                lbl = ctk.CTkLabel(
                    row_frame,
                    text=text,
                    anchor="w",
                    font=ctk.CTkFont(
                        family=theme.FONT_FAMILY,
                        size=12,
                        weight="bold" if col == 1 else "normal",
                    ),
                    text_color=col_color,
                )
                lbl.grid(row=0, column=col, padx=8, pady=5, sticky="w")
                lbl.bind("<Button-1>", lambda _e, i=idx, v=is_video: self._select_row(i, v))
            row_frame.bind("<Button-1>", lambda _e, i=idx, v=is_video: self._select_row(i, v))
            self._row_widgets.append(row_frame)

    def _select_row(self, idx: int, is_video: bool) -> None:
        if is_video:
            self._selected_video_idx = idx
        else:
            self._selected_audio_idx = idx
        self._render_active_tab()
        self._emit_current_selection()

    def _render_subtitles(self) -> None:
        if not self._subtitles:
            ctk.CTkLabel(
                self._scroll,
                text="No subtitle tracks loaded yet. Click 'Get Info' on a video URL.",
                text_color=theme.TEXT_MUTED,
            ).grid(row=0, column=0, pady=24)
            return

        for idx, track in enumerate(self._subtitles):
            row = ctk.CTkFrame(
                self._scroll,
                fg_color=theme.BG_INPUT,
                border_color=theme.BORDER_SUBTLE,
                border_width=1,
                corner_radius=8,
            )
            row.grid(row=idx, column=0, sticky="ew", padx=2, pady=3)
            row.grid_columnconfigure(1, weight=1)

            kind = "Auto" if track.is_automatic else "Manual"
            ctk.CTkLabel(
                row,
                text=f"{track.language.upper()}",
                width=65,
                font=ctk.CTkFont(family=theme.FONT_MONO, size=12, weight="bold"),
                text_color=theme.ACCENT_PURPLE_LIGHT,
            ).grid(row=0, column=0, padx=10, pady=6)

            ctk.CTkLabel(
                row,
                text=f"{track.name or track.language} ({kind}, {track.ext})",
                anchor="w",
                font=ctk.CTkFont(family=theme.FONT_FAMILY, size=12),
                text_color=theme.TEXT_PRIMARY,
            ).grid(row=0, column=1, padx=6, pady=6, sticky="ew")

            ctk.CTkButton(
                row,
                text="Download SRT",
                width=105,
                height=26,
                corner_radius=6,
                fg_color=theme.ACCENT_PURPLE,
                hover_color=theme.ACCENT_PURPLE_HOVER,
                font=ctk.CTkFont(family=theme.FONT_FAMILY, size=11, weight="bold"),
                command=lambda t=track: self._on_download_subtitle(t, "srt"),
            ).grid(row=0, column=2, padx=8, pady=5)


class CircularPercentLoader(ctk.CTkFrame):
    """Animated circular percentage ring + progress bar + speed/ETA loader."""

    def __init__(self, master: Any) -> None:
        super().__init__(
            master,
            fg_color=theme.BG_INPUT,
            border_color=theme.BORDER_SUBTLE,
            border_width=1,
            corner_radius=10,
        )
        self.grid_columnconfigure(1, weight=1)
        self._after_id: str | None = None
        self._spinning = False
        self._spin_angle = 90

        self._canvas = tk.Canvas(
            self,
            width=64,
            height=64,
            bg=theme.BG_INPUT,
            highlightthickness=0,
            bd=0,
        )
        self._canvas.grid(row=0, column=0, rowspan=3, padx=(10, 8), pady=8)

        # Background ring
        self._canvas.create_oval(
            7, 7, 57, 57, outline="#23304f", width=5
        )
        # Foreground arc
        self._arc_id = self._canvas.create_arc(
            7,
            7,
            57,
            57,
            start=90,
            extent=0,
            style="arc",
            outline=theme.ACCENT_PURPLE_LIGHT,
            width=5,
        )
        self._pct_text_id = self._canvas.create_text(
            32,
            32,
            text="0%",
            fill=theme.TEXT_PRIMARY,
            font=(theme.FONT_MONO, 11, "bold"),
        )

        self._stage_lbl = ctk.CTkLabel(
            self,
            text="Idle",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=12, weight="bold"),
            text_color=theme.TEXT_PRIMARY,
            anchor="w",
        )
        self._stage_lbl.grid(row=0, column=1, padx=(0, 10), pady=(8, 2), sticky="ew")

        self._bar = ctk.CTkProgressBar(
            self,
            fg_color="#1d2740",
            progress_color=theme.ACCENT_PURPLE_LIGHT,
            height=8,
        )
        self._bar.set(0.0)
        self._bar.grid(row=1, column=1, padx=(0, 10), pady=2, sticky="ew")

        self._meta_lbl = ctk.CTkLabel(
            self,
            text="Waiting for task",
            font=ctk.CTkFont(family=theme.FONT_MONO, size=10),
            text_color=theme.TEXT_MUTED,
            anchor="w",
        )
        self._meta_lbl.grid(row=2, column=1, padx=(0, 10), pady=(2, 8), sticky="ew")

    def stop_animation(self) -> None:
        """Stop indeterminate spinner safely."""
        self._spinning = False
        if self._after_id is not None:
            with contextlib.suppress(Exception):
                self.after_cancel(self._after_id)
            self._after_id = None

    def destroy(self) -> None:
        """Cancel pending animation callbacks before destroying widget."""
        self.stop_animation()
        super().destroy()

    def _animate_spin(self) -> None:
        if not self._spinning or not self.winfo_exists():
            return
        self._spin_angle = (self._spin_angle - 14) % 360
        self._canvas.itemconfigure(
            self._arc_id,
            start=self._spin_angle,
            extent=-105,
            outline=theme.INFO_CYAN,
        )
        self._after_id = self.after(40, self._animate_spin)

    def start_indeterminate(self, stage_text: str = "Preparing...") -> None:
        """Start rotating ring animation while waiting for size/stream info."""
        self.stop_animation()
        self._spinning = True
        self._stage_lbl.configure(text=stage_text, text_color=theme.INFO_CYAN)
        self._meta_lbl.configure(text="Connecting...")
        self._canvas.itemconfigure(self._pct_text_id, text="...", fill=theme.INFO_CYAN)
        self._bar.configure(mode="indeterminate", progress_color=theme.INFO_CYAN)
        self._bar.start()
        self._animate_spin()

    def _ensure_determinate_bar(self, color: str) -> None:
        self._bar.stop()
        self._bar.configure(mode="determinate", progress_color=color)

    def set_progress(
        self,
        snapshot: ProgressSnapshot,
        stage_text: str = "Downloading...",
    ) -> None:
        """Update circular ring percentage, horizontal bar, and speed/ETA."""
        self.stop_animation()
        if snapshot.status == "finished":
            self._ensure_determinate_bar(theme.READY_GREEN)
            self._bar.set(1.0)
            self._canvas.itemconfigure(
                self._arc_id,
                start=90,
                extent=-359.9,
                outline=theme.READY_GREEN,
            )
            self._canvas.itemconfigure(self._pct_text_id, text="100%", fill=theme.READY_GREEN)
            self._stage_lbl.configure(text="Finalizing / Merging...", text_color=theme.READY_GREEN)
            total = format_file_size(snapshot.total_bytes or snapshot.downloaded_bytes)
            self._meta_lbl.configure(text=f"100% • {total} • Processing")
            return

        pct = snapshot.percent
        if pct is None:
            if not self._spinning:
                self.start_indeterminate(stage_text)
            dl_txt = format_file_size(snapshot.downloaded_bytes)
            spd = (
                f"{format_file_size(int(snapshot.speed_bytes_per_sec))}/s"
                if snapshot.speed_bytes_per_sec
                else "-"
            )
            self._meta_lbl.configure(text=f"{dl_txt} • {spd}")
            return

        clamped = max(0.0, min(100.0, pct))
        self._ensure_determinate_bar(theme.ACCENT_PURPLE_LIGHT)
        self._bar.set(clamped / 100.0)
        extent = -3.599 * clamped if clamped > 0 else 0.0
        self._canvas.itemconfigure(
            self._arc_id,
            start=90,
            extent=extent,
            outline=theme.ACCENT_PURPLE_LIGHT,
        )
        self._canvas.itemconfigure(
            self._pct_text_id,
            text=f"{round(clamped)}%",
            fill=theme.TEXT_PRIMARY,
        )
        self._stage_lbl.configure(text=stage_text, text_color=theme.TEXT_PRIMARY)

        dl_txt = format_file_size(snapshot.downloaded_bytes)
        tot_txt = format_file_size(snapshot.total_bytes)
        spd_txt = (
            f"{format_file_size(int(snapshot.speed_bytes_per_sec))}/s"
            if snapshot.speed_bytes_per_sec
            else "-"
        )
        eta_txt = (
            f"ETA {format_duration_clock(int(snapshot.eta_seconds))}"
            if snapshot.eta_seconds is not None
            else ""
        )
        self._meta_lbl.configure(text=f"{dl_txt}/{tot_txt} • {spd_txt} {eta_txt}".strip())

    def set_complete(self, detail: str) -> None:
        """Display 100% completion state."""
        self.stop_animation()
        self._ensure_determinate_bar(theme.READY_GREEN)
        self._bar.set(1.0)
        self._canvas.itemconfigure(
            self._arc_id,
            start=90,
            extent=-359.9,
            outline=theme.READY_GREEN,
        )
        self._canvas.itemconfigure(self._pct_text_id, text="100%", fill=theme.READY_GREEN)
        self._stage_lbl.configure(text="Completed!", text_color=theme.READY_GREEN)
        self._meta_lbl.configure(text=detail)

    def set_error(self, detail: str) -> None:
        """Display error ring state."""
        self.stop_animation()
        self._ensure_determinate_bar(theme.ERROR_RED)
        self._bar.set(0.0)
        self._canvas.itemconfigure(
            self._arc_id,
            start=90,
            extent=-359.9,
            outline=theme.ERROR_RED,
        )
        self._canvas.itemconfigure(self._pct_text_id, text="!", fill=theme.ERROR_RED)
        self._stage_lbl.configure(text="Failed", text_color=theme.ERROR_RED)
        self._meta_lbl.configure(text=detail[:48])

    def reset(self, message: str = "Idle") -> None:
        """Reset loader to clean 0% resting state."""
        self.stop_animation()
        self._ensure_determinate_bar(theme.ACCENT_PURPLE_LIGHT)
        self._bar.set(0.0)
        self._canvas.itemconfigure(
            self._arc_id,
            start=90,
            extent=0,
            outline=theme.ACCENT_PURPLE_LIGHT,
        )
        self._canvas.itemconfigure(self._pct_text_id, text="0%", fill=theme.TEXT_PRIMARY)
        self._stage_lbl.configure(text=message, text_color=theme.TEXT_PRIMARY)
        self._meta_lbl.configure(text="Waiting for task")


class DownloadOptionsCard(ctk.CTkFrame):
    """Right-hand panel with Output Folder, File Name, options, Download CTA, and progress."""

    def __init__(
        self,
        master: Any,
        *,
        initial_dir: str,
        on_download: Callable[[], None],
    ) -> None:
        super().__init__(
            master,
            fg_color=theme.BG_CARD,
            border_color=theme.BORDER_SUBTLE,
            border_width=1,
            corner_radius=12,
            width=320,
        )
        self.grid_propagate(False)
        self.grid_columnconfigure(0, weight=1)
        self._on_download = on_download

        ctk.CTkLabel(
            self,
            text="Download Options",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=14, weight="bold"),
            text_color=theme.TEXT_PRIMARY,
            anchor="w",
        ).grid(row=0, column=0, padx=14, pady=(12, 10), sticky="ew")

        ctk.CTkLabel(
            self,
            text="Output Folder",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=12),
            text_color=theme.TEXT_MUTED,
            anchor="w",
        ).grid(row=1, column=0, padx=14, sticky="ew")

        folder_row = ctk.CTkFrame(self, fg_color="transparent")
        folder_row.grid(row=2, column=0, padx=14, pady=(3, 10), sticky="ew")
        folder_row.grid_columnconfigure(0, weight=1)

        self.output_dir_var = tk.StringVar(value=initial_dir)
        self._dir_entry = ctk.CTkEntry(
            folder_row,
            textvariable=self.output_dir_var,
            fg_color=theme.BG_INPUT,
            border_color=theme.BORDER_SUBTLE,
            text_color=theme.TEXT_PRIMARY,
            height=32,
        )
        self._dir_entry.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        ctk.CTkButton(
            folder_row,
            text="Browse",
            width=64,
            height=32,
            fg_color=theme.BG_CARD_ALT,
            hover_color=theme.BG_HOVER,
            border_color=theme.BORDER_SUBTLE,
            border_width=1,
            command=self._browse_folder,
        ).grid(row=0, column=1)

        ctk.CTkLabel(
            self,
            text="File Name",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=12),
            text_color=theme.TEXT_MUTED,
            anchor="w",
        ).grid(row=3, column=0, padx=14, sticky="ew")

        self.filename_var = tk.StringVar(value="")
        self._name_entry = ctk.CTkEntry(
            self,
            textvariable=self.filename_var,
            placeholder_text="Auto from video title",
            fg_color=theme.BG_INPUT,
            border_color=theme.BORDER_SUBTLE,
            text_color=theme.TEXT_PRIMARY,
            height=32,
        )
        self._name_entry.grid(row=4, column=0, padx=14, pady=(3, 10), sticky="ew")

        self.merge_var = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            self,
            text="Merge video + audio (recommended)",
            variable=self.merge_var,
            fg_color=theme.ACCENT_PURPLE,
            hover_color=theme.ACCENT_PURPLE_HOVER,
            border_color=theme.BORDER_SUBTLE,
            text_color=theme.TEXT_PRIMARY,
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=12),
        ).grid(row=5, column=0, padx=14, pady=(2, 6), sticky="w")

        self.thumb_var = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            self,
            text="Download thumbnail",
            variable=self.thumb_var,
            fg_color=theme.ACCENT_PURPLE,
            hover_color=theme.ACCENT_PURPLE_HOVER,
            border_color=theme.BORDER_SUBTLE,
            text_color=theme.TEXT_PRIMARY,
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=12),
        ).grid(row=6, column=0, padx=14, pady=(0, 12), sticky="w")

        self.download_btn = ctk.CTkButton(
            self,
            text="Download (Best)",
            height=40,
            corner_radius=9,
            fg_color=theme.ACCENT_PURPLE,
            hover_color=theme.ACCENT_PURPLE_HOVER,
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=13, weight="bold"),
            command=self._on_download,
        )
        self.download_btn.grid(row=7, column=0, padx=14, pady=(2, 10), sticky="ew")

        self.loader = CircularPercentLoader(self)
        self.loader.grid(row=8, column=0, padx=14, pady=(2, 12), sticky="ew")

    def _browse_folder(self) -> None:
        chosen = filedialog.askdirectory(initialdir=self.output_dir_var.get() or None)
        if chosen:
            self.output_dir_var.set(chosen)

    def set_suggested_filename(self, title: str, ext: str) -> None:
        """Suggest a safe filename based on video title and selected container."""
        stem = sanitize_filename(title, fallback="orion_video")
        self.filename_var.set(f"{stem}.{ext.lower()}")

    def update_cta_label(self, row: FormatRow) -> None:
        """Update primary button label to match active format row."""
        if row.is_video:
            short = row.quality_key if row.quality_key != "best" else "Best"
            self.download_btn.configure(text=f"Download ({short})")
        else:
            self.download_btn.configure(
                text=f"Download Audio ({row.audio_format.upper()} {row.audio_bitrate})"
            )

    def set_busy(self, busy: bool) -> None:
        """Enable or disable the primary download button."""
        self.download_btn.configure(state="disabled" if busy else "normal")

    def start_loading(self, stage_text: str) -> None:
        """Start the animated % loader in indeterminate mode."""
        self.loader.start_indeterminate(stage_text)

    def update_progress(self, snapshot: ProgressSnapshot) -> None:
        """Update circular % loader and speed/ETA label."""
        self.loader.set_progress(snapshot)

    def complete_progress(self, detail: str) -> None:
        """Mark loader complete at 100%."""
        self.loader.set_complete(detail)

    def fail_progress(self, detail: str) -> None:
        """Mark loader failed."""
        self.loader.set_error(detail)

    def reset_progress(self, message: str = "Idle") -> None:
        """Reset progress indicator to resting state."""
        self.loader.reset(message)


class StatusBar(ctk.CTkFrame):
    """Bottom status bar with OYD state pill and keyboard shortcut hints."""

    def __init__(self, master: Any) -> None:
        super().__init__(master, fg_color=theme.BG_STATUS_BAR, corner_radius=0, height=34)
        self.grid_propagate(False)
        self.grid_columnconfigure(2, weight=1)

        ctk.CTkLabel(
            self,
            text="> OYD",
            font=ctk.CTkFont(family=theme.FONT_MONO, size=12, weight="bold"),
            text_color=theme.TEXT_MUTED,
        ).grid(row=0, column=0, padx=(14, 8), pady=5)

        self._pill = ctk.CTkLabel(
            self,
            text="Ready",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=11, weight="bold"),
            fg_color=theme.READY_GREEN_BG,
            text_color=theme.READY_GREEN,
            corner_radius=6,
            padx=10,
            pady=2,
        )
        self._pill.grid(row=0, column=1, padx=(0, 10), pady=5)

        self._msg_lbl = ctk.CTkLabel(
            self,
            text="",
            font=ctk.CTkFont(family=theme.FONT_FAMILY, size=11),
            text_color=theme.TEXT_MUTED,
            anchor="w",
        )
        self._msg_lbl.grid(row=0, column=2, sticky="ew")

        hints_box = ctk.CTkFrame(self, fg_color="transparent")
        hints_box.grid(row=0, column=3, padx=14, sticky="e")
        for key_txt, desc_txt in [
            ("Up/Down", "Select format"),
            ("Enter", "Download"),
            ("S", "Settings"),
            ("H", "Help"),
            ("Q", "Quit"),
        ]:
            chip = ctk.CTkLabel(
                hints_box,
                text=key_txt,
                font=ctk.CTkFont(family=theme.FONT_MONO, size=10, weight="bold"),
                fg_color=theme.BG_CARD,
                text_color=theme.TEXT_PRIMARY,
                corner_radius=4,
                padx=6,
                pady=1,
            )
            chip.pack(side="left", padx=(6, 3))
            ctk.CTkLabel(
                hints_box,
                text=desc_txt,
                font=ctk.CTkFont(family=theme.FONT_FAMILY, size=11),
                text_color=theme.TEXT_MUTED,
            ).pack(side="left", padx=(0, 4))

    def set_status(self, state: str, message: str = "") -> None:
        """Update status pill ('ready', 'working', 'error') and optional detail message."""
        if state == "working":
            self._pill.configure(
                text="Working",
                fg_color=theme.INFO_CYAN_BG,
                text_color=theme.INFO_CYAN,
            )
        elif state == "error":
            self._pill.configure(
                text="Error",
                fg_color=theme.ERROR_RED_BG,
                text_color=theme.ERROR_RED,
            )
        else:
            self._pill.configure(
                text="Ready",
                fg_color=theme.READY_GREEN_BG,
                text_color=theme.READY_GREEN,
            )
        self._msg_lbl.configure(text=message)
