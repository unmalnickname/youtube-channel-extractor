"""Tests for the YouTube channel video extractor."""

import pytest
from youtube_extractor import VideoMetadata, parse_channel, get_videos, export_json, export_csv
from pathlib import Path
import json
import tempfile


class TestParseChannel:
    """Tests for parse_channel function."""

    def test_parse_handle_with_at(self):
        """Test parsing @handle format."""
        assert parse_channel("@mkbhd") == "@mkbhd"

    def test_parse_handle_without_at(self):
        """Test parsing handle without @ prefix."""
        assert parse_channel("mkbhd") == "@mkbhd"

    def test_parse_channel_id(self):
        """Test parsing channel ID (UC...) format."""
        channel_id = "UCBcRF18a7Qf58cCRy5xuWwQ"
        assert parse_channel(channel_id) == channel_id

    def test_parse_full_url_handle(self):
        """Test parsing full YouTube URL with handle."""
        assert parse_channel("https://youtube.com/@mkbhd") == "@mkbhd"
        assert parse_channel("https://www.youtube.com/@mkbhd") == "@mkbhd"

    def test_parse_full_url_channel(self):
        """Test parsing full YouTube URL with channel ID."""
        url = "https://youtube.com/channel/UCBcRF18a7Qf58cCRy5xuWwQ"
        assert parse_channel(url) == "UCBcRF18a7Qf58cCRy5xuWwQ"

    def test_parse_empty_raises_error(self):
        """Test that empty input raises ValueError."""
        with pytest.raises(ValueError, match="required"):
            parse_channel("")

    def test_parse_none_raises_error(self):
        """Test that None input raises ValueError."""
        with pytest.raises(ValueError):
            parse_channel(None)  # type: ignore

    def test_parse_invalid_handle_raises_error(self):
        """Test that single @ raises ValueError."""
        with pytest.raises(ValueError, match="Invalid"):
            parse_channel("@")

    def test_parse_whitespace_stripped(self):
        """Test that whitespace is stripped."""
        assert parse_channel("  @mkbhd  ") == "@mkbhd"


class TestVideoMetadata:
    """Tests for VideoMetadata dataclass."""

    def test_create_video_metadata(self):
        """Test creating VideoMetadata instance."""
        video = VideoMetadata(
            video_id="abc123",
            title="Test Video",
            url="https://youtube.com/watch?v=abc123",
        )
        assert video.video_id == "abc123"
        assert video.title == "Test Video"
        assert video.view_count is None

    def test_to_dict(self):
        """Test converting VideoMetadata to dict."""
        video = VideoMetadata(
            video_id="abc123",
            title="Test Video",
            url="https://youtube.com/watch?v=abc123",
            view_count=1000,
        )
        d = video.to_dict()
        assert d["video_id"] == "abc123"
        assert d["title"] == "Test Video"
        assert d["view_count"] == 1000
        assert "url" in d


class TestExportFunctions:
    """Tests for export functions."""

    def test_export_json(self):
        """Test exporting videos to JSON."""
        videos = [
            VideoMetadata(
                video_id="abc123",
                title="Test Video 1",
                url="https://youtube.com/watch?v=abc123",
            ),
            VideoMetadata(
                video_id="def456",
                title="Test Video 2",
                url="https://youtube.com/watch?v=def456",
            ),
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "output.json"
            export_json(videos, str(output_path))

            assert output_path.exists()
            with open(output_path, encoding="utf-8") as f:
                data = json.load(f)

            assert len(data) == 2
            assert data[0]["video_id"] == "abc123"
            assert data[1]["title"] == "Test Video 2"

    def test_export_csv(self):
        """Test exporting videos to CSV."""
        videos = [
            VideoMetadata(
                video_id="abc123",
                title="Test Video 1",
                url="https://youtube.com/watch?v=abc123",
            ),
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "output.csv"
            export_csv(videos, str(output_path))

            assert output_path.exists()
            with open(output_path, encoding="utf-8") as f:
                content = f.read()

            assert "video_id" in content
            assert "abc123" in content
            assert "Test Video 1" in content

    def test_export_csv_empty_list(self):
        """Test that exporting empty list does nothing."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "output.csv"
            export_csv([], str(output_path))
            assert not output_path.exists()

    def test_export_creates_parent_dirs(self):
        """Test that export creates parent directories."""
        videos = [
            VideoMetadata(
                video_id="abc123",
                title="Test",
                url="https://youtube.com/watch?v=abc123",
            ),
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "nested" / "dir" / "output.json"
            export_json(videos, str(output_path))
            assert output_path.exists()


class TestGetVideos:
    """Tests for get_videos function."""

    def test_get_videos_invalid_channel_raises_error(self):
        """Test that invalid channel raises ValueError."""
        with pytest.raises(ValueError):
            get_videos("")

    def test_get_videos_returns_list(self):
        """Test that get_videos returns a list (integration test - may be skipped)."""
        # This is an integration test that requires network access
        # Skip if scrapetube is not installed or network unavailable
        pytest.importorskip("scrapetube")

        try:
            result = get_videos("@mkbhd", limit=1)
            assert isinstance(result, list)
            if result:
                assert isinstance(result[0], VideoMetadata)
                assert result[0].video_id
                assert result[0].title
                assert result[0].url
        except RuntimeError:
            pytest.skip("Network unavailable or channel not accessible")
