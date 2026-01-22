#!/usr/bin/env python3
"""YouTube Channel Video Extractor - Extract video metadata from YouTube channels."""

import argparse
import csv
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterator, List, Optional


@dataclass
class VideoMetadata:
    """Data class representing video metadata."""

    video_id: str
    title: str
    url: str
    thumbnail_url: Optional[str] = None
    view_count: Optional[int] = None
    duration: Optional[int] = None
    description_snippet: Optional[str] = None
    transcript: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return asdict(self)


def get_transcript(video_id: str, verbose: bool = False) -> Optional[str]:
    """
    Extract transcript/captions from a YouTube video.

    Args:
        video_id: YouTube video ID
        verbose: Print progress information

    Returns:
        Transcript text or None if unavailable
    """
    try:
        import yt_dlp
    except ImportError:
        if verbose:
            print("yt-dlp not installed, skipping transcript")
        return None

    url = f"https://www.youtube.com/watch?v={video_id}"

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitleslangs": ["en"],
        "skip_download": True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

            # Try to get manual subtitles first, then auto-generated
            subtitles = info.get("subtitles", {})
            auto_captions = info.get("automatic_captions", {})

            # Prefer manual English subtitles
            sub_info = None
            if "en" in subtitles:
                sub_info = subtitles["en"]
            elif "en" in auto_captions:
                sub_info = auto_captions["en"]

            if not sub_info:
                if verbose:
                    print(f"  No English captions for {video_id}")
                return None

            # Find a text format (json3, vtt, or srv1)
            sub_url = None
            for fmt in sub_info:
                if fmt.get("ext") in ["json3", "vtt", "srv1"]:
                    sub_url = fmt.get("url")
                    sub_ext = fmt.get("ext")
                    break

            if not sub_url:
                return None

            # Download and parse the subtitles
            import urllib.request

            with urllib.request.urlopen(sub_url, timeout=30) as response:
                sub_content = response.read().decode("utf-8")

            # Parse based on format
            if sub_ext == "json3":
                import json as json_module

                sub_data = json_module.loads(sub_content)
                events = sub_data.get("events", [])
                lines = []
                for event in events:
                    segs = event.get("segs", [])
                    for seg in segs:
                        text = seg.get("utf8", "").strip()
                        if text and text != "\n":
                            lines.append(text)
                return " ".join(lines)
            else:
                # VTT/SRV format - extract text lines
                lines = []
                for line in sub_content.split("\n"):
                    line = line.strip()
                    # Skip timestamps, headers, and empty lines
                    if (
                        not line
                        or "-->" in line
                        or line.startswith("WEBVTT")
                        or line.startswith("Kind:")
                        or line.startswith("Language:")
                        or line.isdigit()
                    ):
                        continue
                    # Remove HTML tags
                    clean_line = re.sub(r"<[^>]+>", "", line)
                    if clean_line:
                        lines.append(clean_line)
                return " ".join(lines)

    except Exception as e:
        if verbose:
            print(f"  Failed to get transcript for {video_id}: {e}")
        return None


def parse_channel(channel_input: str) -> str:
    """
    Parse and validate channel input.

    Args:
        channel_input: Channel URL, @handle, or channel ID

    Returns:
        Normalized channel identifier

    Raises:
        ValueError: If channel input is invalid
    """
    if not channel_input:
        raise ValueError("Channel input is required")

    channel_input = channel_input.strip()

    # Handle full YouTube URLs
    url_patterns = [
        r"(?:https?://)?(?:www\.)?youtube\.com/@([\w.-]+)",
        r"(?:https?://)?(?:www\.)?youtube\.com/channel/(UC[\w-]+)",
        r"(?:https?://)?(?:www\.)?youtube\.com/c/([\w.-]+)",
        r"(?:https?://)?(?:www\.)?youtube\.com/user/([\w.-]+)",
    ]

    for pattern in url_patterns:
        match = re.match(pattern, channel_input)
        if match:
            extracted = match.group(1)
            # Return with @ prefix for handles
            if not extracted.startswith("UC"):
                return f"@{extracted}" if not extracted.startswith("@") else extracted
            return extracted

    # Handle @handle format
    if channel_input.startswith("@"):
        if len(channel_input) < 2:
            raise ValueError("Invalid channel handle")
        return channel_input

    # Handle channel ID (UC...)
    if channel_input.startswith("UC") and len(channel_input) == 24:
        return channel_input

    # Assume it's a handle without @
    if re.match(r"^[\w.-]+$", channel_input):
        return f"@{channel_input}"

    raise ValueError(
        f"Invalid channel format: {channel_input}. "
        "Use @handle, channel ID (UC...), or full YouTube URL"
    )


def get_videos(
    channel: str,
    limit: Optional[int] = None,
    verbose: bool = False,
    fetch_transcripts: bool = False,
) -> List[VideoMetadata]:
    """
    Fetch videos from a YouTube channel.

    Args:
        channel: Channel identifier (@handle, channel ID, or URL)
        limit: Maximum number of videos to fetch (None for all)
        verbose: Print progress information

    Returns:
        List of VideoMetadata objects

    Raises:
        ValueError: If channel is invalid
        RuntimeError: If fetching fails
    """
    try:
        import scrapetube
    except ImportError as e:
        raise RuntimeError(
            "scrapetube is not installed. Run: pip install -r requirements.txt"
        ) from e

    # Parse and validate channel
    parsed_channel = parse_channel(channel)

    if verbose:
        print(f"Fetching videos from: {parsed_channel}")

    try:
        # Determine if it's a channel ID or handle
        if parsed_channel.startswith("UC"):
            videos_iter: Iterator = scrapetube.get_channel(channel_id=parsed_channel)
        else:
            # Remove @ prefix for scrapetube
            channel_handle = (
                parsed_channel[1:]
                if parsed_channel.startswith("@")
                else parsed_channel
            )
            videos_iter = scrapetube.get_channel(channel_username=channel_handle)

        videos: List[VideoMetadata] = []
        count = 0

        for video in videos_iter:
            if limit and count >= limit:
                break

            video_id = video.get("videoId", "")
            title = video.get("title", {})
            if isinstance(title, dict):
                title = title.get("runs", [{}])[0].get("text", "Unknown")

            # Extract view count
            view_count_text = video.get("viewCountText", {})
            view_count = None
            if isinstance(view_count_text, dict):
                view_str = view_count_text.get("simpleText", "")
                # Parse "1,234 views" or "1.2M views"
                view_match = re.search(r"([\d,.]+[KMB]?)", view_str.replace(",", ""))
                if view_match:
                    view_str_clean = view_match.group(1)
                    try:
                        if "K" in view_str_clean:
                            view_count = int(float(view_str_clean.replace("K", "")) * 1000)
                        elif "M" in view_str_clean:
                            view_count = int(
                                float(view_str_clean.replace("M", "")) * 1000000
                            )
                        elif "B" in view_str_clean:
                            view_count = int(
                                float(view_str_clean.replace("B", "")) * 1000000000
                            )
                        else:
                            view_count = int(view_str_clean)
                    except ValueError:
                        pass

            # Extract duration
            duration = None
            duration_text = video.get("lengthText", {})
            if isinstance(duration_text, dict):
                duration_str = duration_text.get("simpleText", "")
                # Parse "12:34" or "1:23:45"
                parts = duration_str.split(":")
                try:
                    if len(parts) == 2:
                        duration = int(parts[0]) * 60 + int(parts[1])
                    elif len(parts) == 3:
                        duration = (
                            int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
                        )
                except ValueError:
                    pass

            # Extract thumbnail
            thumbnail_url = None
            thumbnails = video.get("thumbnail", {}).get("thumbnails", [])
            if thumbnails:
                thumbnail_url = thumbnails[-1].get("url")

            # Extract description snippet
            description_snippet = None
            desc = video.get("descriptionSnippet", {})
            if isinstance(desc, dict):
                runs = desc.get("runs", [])
                if runs:
                    description_snippet = runs[0].get("text", "")

            # Fetch transcript if requested
            transcript = None
            if fetch_transcripts:
                if verbose:
                    print(f"  Fetching transcript for: {title}")
                transcript = get_transcript(video_id, verbose=verbose)

            metadata = VideoMetadata(
                video_id=video_id,
                title=title,
                url=f"https://www.youtube.com/watch?v={video_id}",
                thumbnail_url=thumbnail_url,
                view_count=view_count,
                duration=duration,
                description_snippet=description_snippet,
                transcript=transcript,
            )
            videos.append(metadata)
            count += 1

            if verbose:
                print(f"  [{count}] {title}")

        if verbose:
            print(f"Fetched {len(videos)} videos")

        return videos

    except Exception as e:
        raise RuntimeError(f"Failed to fetch videos: {e}") from e


def export_json(videos: List[VideoMetadata], output_path: str) -> None:
    """
    Export videos to JSON file.

    Args:
        videos: List of VideoMetadata objects
        output_path: Path to output file
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    data = [v.to_dict() for v in videos]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def export_csv(videos: List[VideoMetadata], output_path: str) -> None:
    """
    Export videos to CSV file.

    Args:
        videos: List of VideoMetadata objects
        output_path: Path to output file
    """
    if not videos:
        return

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    data = [v.to_dict() for v in videos]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=data[0].keys())
        writer.writeheader()
        writer.writerows(data)


def main() -> int:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Extract video metadata from YouTube channels",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s @mkbhd --limit 10
  %(prog)s @mkbhd -f json -o videos.json
  %(prog)s https://youtube.com/@mkbhd -l 5 -f csv -o videos.csv
  %(prog)s UCBcRF18a7Qf58cCRy5xuWwQ --limit 20
        """,
    )
    parser.add_argument(
        "channel",
        help="Channel URL, @handle, or channel ID (e.g., @mkbhd, UCxxx)",
    )
    parser.add_argument(
        "-l",
        "--limit",
        type=int,
        default=10,
        help="Maximum number of videos to fetch (default: 10)",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="Output file path (default: print to stdout)",
    )
    parser.add_argument(
        "-f",
        "--format",
        choices=["json", "csv"],
        default="json",
        help="Output format (default: json)",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Print progress information",
    )
    parser.add_argument(
        "-t",
        "--transcript",
        action="store_true",
        help="Fetch video transcripts/captions",
    )

    args = parser.parse_args()

    try:
        videos = get_videos(
            args.channel,
            limit=args.limit,
            verbose=args.verbose,
            fetch_transcripts=args.transcript,
        )

        if not videos:
            print("No videos found", file=sys.stderr)
            return 1

        if args.output:
            if args.format == "json":
                export_json(videos, args.output)
            else:
                export_csv(videos, args.output)
            print(f"Exported {len(videos)} videos to {args.output}")
        else:
            # Print to stdout
            if args.format == "json":
                data = [v.to_dict() for v in videos]
                print(json.dumps(data, indent=2, ensure_ascii=False))
            else:
                # Print simple table for stdout
                for v in videos:
                    print(f"{v.video_id}\t{v.title}\t{v.url}")

        return 0

    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except RuntimeError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
