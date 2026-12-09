from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path
from typing import Callable

from yt_dlp import YoutubeDL


class DownloadError(Exception):
    pass


class Downloader:
    def __init__(self, upload_limit_bytes: int) -> None:
        self.upload_limit_bytes = upload_limit_bytes

    async def download(
        self, url: str, quality: str, progress: Callable[[float], None] | None = None,
    ) -> Path:
        temp_dir = tempfile.mkdtemp(prefix="ytbot_")
        output_template = str(Path(temp_dir) / "%(title).100B-%(id)s.%(ext)s")
        last_reported = -1

        def hook(data: dict) -> None:
            nonlocal last_reported
            if data.get("status") == "downloading" and progress:
                total = data.get("total_bytes") or data.get("total_bytes_estimate")
                if total:
                    percent = min(100, int(data.get("downloaded_bytes", 0) * 100 / total))
                    if percent != last_reported:
                        last_reported = percent
                        progress(percent)

        if quality == "mp3":
            fmt = "bestaudio/best"
            postprocessors = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}]
        else:
            height = int(quality)
            fmt = f"bestvideo[height<={height}]+bestaudio/best[height<={height}]/best[height<={height}]"
            postprocessors = []

        options = {
            "format": fmt,
            "outtmpl": output_template,
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "max_filesize": self.upload_limit_bytes,
            "progress_hooks": [hook],
            "postprocessors": postprocessors,
            "merge_output_format": "mp4" if quality != "mp3" else None,
            "restrictfilenames": True,
        }
        try:
            await asyncio.to_thread(self._download_sync, url, options)
            files = [p for p in Path(temp_dir).glob("*") if p.is_file()]
            if not files:
                raise DownloadError("yt-dlp produced no output file")
            output = max(files, key=lambda p: p.stat().st_mtime)
            if output.stat().st_size > self.upload_limit_bytes:
                raise DownloadError("download exceeds configured Telegram upload limit")
            return output
        except Exception as exc:
            for path in Path(temp_dir).glob("*"):
                path.unlink(missing_ok=True)
            Path(temp_dir).rmdir()
            if isinstance(exc, DownloadError):
                raise
            raise DownloadError(str(exc)) from exc

    @staticmethod
    def _download_sync(url: str, options: dict) -> None:
        with YoutubeDL(options) as ydl:
            ydl.download([url])

    @staticmethod
    def cleanup(path: Path) -> None:
        parent = path.parent
        for item in parent.glob("*"):
            if item.is_file():
                item.unlink(missing_ok=True)
        try:
            parent.rmdir()
        except OSError:
            pass
