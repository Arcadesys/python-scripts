import argparse
import os
import shutil
import sys
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn, TimeElapsedColumn
from rich.table import Table
from rich import box

from yt_dlp import YoutubeDL
from moviepy import VideoFileClip

# Rich console for pretty output
console = Console()

# Configuration: (Name, URL, Start Time in Seconds)
clips_info = [
    ("1_survival_blind", "https://www.youtube.com/watch?v=gkuM3UCtXp4", 828),  # 13:48
    ("2_speedrun_rec",   "https://www.youtube.com/watch?v=4yJtmIcdqsM", 6390), # 1:46:30
    ("3_tas_min_press",  "https://www.youtube.com/watch?v=VbP5iUPXRGc", 60),   # 01:00
    ("4_glitch_warp",    "https://www.youtube.com/watch?v=a4e6vLdvqlI", 480),  # 08:00
    ("5_rewrite_agdq",   "https://www.youtube.com/watch?v=7CgXvIuZR40", 2569)  # 42:49
]

DEFAULT_DURATION = 10  # Seconds per GIF
DEFAULT_WIDTH = 480
DEFAULT_FPS = 15


def _format_time(seconds: int) -> str:
    """Format seconds as HH:MM:SS or MM:SS."""
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def _require_ffmpeg() -> None:
    if shutil.which("ffmpeg") is None:
        console.print("[bold red]✗ Error:[/] ffmpeg not found on PATH")
        console.print("  Install it (macOS): [cyan]brew install ffmpeg[/]")
        raise RuntimeError("ffmpeg not found on PATH")


def _format_download_section(start_seconds: int, duration_seconds: int) -> str:
    end_seconds = start_seconds + duration_seconds
    return f"*{start_seconds}-{end_seconds}"


class DownloadLogger:
    """Custom logger for yt-dlp to capture progress."""
    def __init__(self, progress: Progress, task_id):
        self.progress = progress
        self.task_id = task_id
        
    def debug(self, msg):
        pass
    
    def warning(self, msg):
        pass
    
    def error(self, msg):
        console.print(f"[red]  ✗ {msg}[/]")


def _download_progress_hook(d, progress: Progress, task_id):
    """Hook to update progress bar during download."""
    if d['status'] == 'downloading':
        total = d.get('total_bytes') or d.get('total_bytes_estimate', 0)
        downloaded = d.get('downloaded_bytes', 0)
        if total > 0:
            progress.update(task_id, completed=downloaded, total=total)
    elif d['status'] == 'finished':
        progress.update(task_id, completed=100, total=100)


def create_gif(
    name: str,
    url: str,
    start_time: int,
    duration: int = DEFAULT_DURATION,
    width: int = DEFAULT_WIDTH,
    fps: int = DEFAULT_FPS,
    output_dir: Path | None = None,
    keep_mp4: bool = False,
    clip_index: int = 0,
    total_clips: int = 1,
) -> Path:
    _require_ffmpeg()

    output_dir = output_dir or Path.cwd()
    output_dir.mkdir(parents=True, exist_ok=True)
    mp4_path = output_dir / f"{name}.mp4"
    gif_path = output_dir / f"{name}.gif"
    
    # Display clip info
    clip_header = f"[{clip_index}/{total_clips}]" if total_clips > 1 else "🎬"
    console.print(f"\n{clip_header} [bold cyan]{name}[/]")
    console.print(f"   📍 Start: [yellow]{_format_time(start_time)}[/] → Duration: [yellow]{duration}s[/]")
    console.print(f"   🔗 {url}")
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(bar_width=30),
        TaskProgressColumn(),
        TimeElapsedColumn(),
        console=console,
        transient=True,
    ) as progress:
        # 1. Download phase
        download_task = progress.add_task("[cyan]⬇ Downloading...", total=100)
        
        ydl_opts = {
            "format": "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/best",
            "merge_output_format": "mp4",
            "outtmpl": str(mp4_path),
            "download_sections": [_format_download_section(start_time, duration)],
            "quiet": True,
            "noprogress": True,
            "logger": DownloadLogger(progress, download_task),
            "progress_hooks": [lambda d: _download_progress_hook(d, progress, download_task)],
        }
        
        with YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
        
        progress.update(download_task, completed=100, description="[green]✓ Downloaded")
        
        # 2. Convert phase
        convert_task = progress.add_task("[cyan]🔄 Converting to GIF...", total=100)
        
        clip = None
        clip_resized = None
        try:
            clip = VideoFileClip(str(mp4_path))
            progress.update(convert_task, completed=30, description="[cyan]🔄 Resizing...")
            
            clip_resized = clip.resize(width=width)
            progress.update(convert_task, completed=50, description="[cyan]🔄 Encoding GIF...")
            
            clip_resized.write_gif(str(gif_path), fps=fps, program="ffmpeg", logger=None)
            progress.update(convert_task, completed=100, description="[green]✓ Converted")

            if not keep_mp4:
                os.remove(mp4_path)

        except Exception as e:
            progress.update(convert_task, description="[red]✗ Failed")
            raise RuntimeError(f"Error converting {name}: {e}") from e
        finally:
            if clip_resized is not None:
                clip_resized.close()
            if clip is not None:
                clip.close()
    
    # Show success with file size
    file_size = gif_path.stat().st_size / (1024 * 1024)  # MB
    console.print(f"   [green]✓ Created:[/] [bold]{gif_path.name}[/] [dim]({file_size:.1f} MB)[/]")
    
    return gif_path

def main() -> int:
    parser = argparse.ArgumentParser(description="Download short YouTube segments and convert to GIFs.")
    parser.add_argument("--duration", type=int, default=DEFAULT_DURATION, help="Seconds per GIF")
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH, help="Output GIF width in pixels")
    parser.add_argument("--fps", type=int, default=DEFAULT_FPS, help="Output GIF frames per second")
    parser.add_argument("--output-dir", type=Path, default=Path.cwd(), help="Output directory")
    parser.add_argument("--keep-mp4", action="store_true", help="Keep the temporary MP4")

    parser.add_argument("--name", type=str, help="Single clip name")
    parser.add_argument("--url", type=str, help="Single clip YouTube URL")
    parser.add_argument("--start", type=int, help="Single clip start time in seconds")

    args = parser.parse_args()

    # Display banner
    console.print(Panel.fit(
        "[bold magenta]🎬 YouTube GIF Maker[/]\n"
        "[dim]Download YouTube clips and convert to GIFs[/]",
        border_style="magenta",
    ))
    
    # Show settings
    settings_table = Table(show_header=False, box=box.SIMPLE, padding=(0, 2))
    settings_table.add_column("Setting", style="dim")
    settings_table.add_column("Value", style="cyan")
    settings_table.add_row("Duration", f"{args.duration}s")
    settings_table.add_row("Width", f"{args.width}px")
    settings_table.add_row("FPS", str(args.fps))
    settings_table.add_row("Output", str(args.output_dir))
    console.print(settings_table)

    created_gifs: list[Path] = []
    failed_clips: list[str] = []

    try:
        if args.name or args.url or args.start is not None:
            if not (args.name and args.url and args.start is not None):
                parser.error("For single-clip mode, provide --name, --url, and --start")
            try:
                gif_path = create_gif(
                    args.name,
                    args.url,
                    args.start,
                    duration=args.duration,
                    width=args.width,
                    fps=args.fps,
                    output_dir=args.output_dir,
                    keep_mp4=args.keep_mp4,
                    clip_index=1,
                    total_clips=1,
                )
                created_gifs.append(gif_path)
            except Exception as e:
                console.print(f"   [red]✗ Error:[/] {e}")
                failed_clips.append(args.name)
        else:
            total = len(clips_info)
            console.print(f"\n[bold]Processing {total} clips...[/]")
            
            for idx, (name, url, start) in enumerate(clips_info, 1):
                try:
                    gif_path = create_gif(
                        name,
                        url,
                        start,
                        duration=args.duration,
                        width=args.width,
                        fps=args.fps,
                        output_dir=args.output_dir,
                        keep_mp4=args.keep_mp4,
                        clip_index=idx,
                        total_clips=total,
                    )
                    created_gifs.append(gif_path)
                except Exception as e:
                    console.print(f"   [red]✗ Error:[/] {e}")
                    failed_clips.append(name)

        # Summary
        console.print()
        if created_gifs:
            total_size = sum(p.stat().st_size for p in created_gifs) / (1024 * 1024)
            summary = Table(title="📊 Summary", box=box.ROUNDED, border_style="green")
            summary.add_column("Metric", style="bold")
            summary.add_column("Value", justify="right")
            summary.add_row("GIFs Created", f"[green]{len(created_gifs)}[/]")
            if failed_clips:
                summary.add_row("Failed", f"[red]{len(failed_clips)}[/]")
            summary.add_row("Total Size", f"{total_size:.1f} MB")
            console.print(summary)
        
        if failed_clips:
            console.print(f"\n[yellow]⚠ Failed clips:[/] {', '.join(failed_clips)}")
            return 1
        
        console.print("\n[bold green]✓ All done![/] 🎉")
        return 0
        
    except KeyboardInterrupt:
        console.print("\n[yellow]⚠ Interrupted by user[/]")
        return 130
    except Exception as e:
        console.print(f"\n[bold red]✗ Error:[/] {e}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())