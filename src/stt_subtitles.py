"""Local STT word-level alignment and styled ASS subtitle generation."""

from pathlib import Path
from faster_whisper import WhisperModel


def _format_ass_time(seconds: float) -> str:
    """Format seconds as H:MM:SS.cc for ASS subtitles."""
    cs_total = max(0, int(round(seconds * 100)))
    cs = cs_total % 100
    s_total = cs_total // 100
    s = s_total % 60
    m_total = s_total // 60
    m = m_total % 60
    h = m_total // 60
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def extract_word_timestamps(
    audio_path: Path,
    model_size: str = "tiny",
    compute_type: str = "int8",
) -> list[dict]:
    """Run Faster-Whisper locally on CPU to obtain word-level timestamps."""
    model = WhisperModel(model_size, device="cpu", compute_type=compute_type)
    segments, _ = model.transcribe(str(audio_path), word_timestamps=True, language="en")

    words: list[dict] = []
    for segment in segments:
        if not segment.words:
            continue
        for w in segment.words:
            text = w.word.strip()
            if text:
                words.append({"word": text, "start": float(w.start), "end": float(w.end)})
    return words


def write_animated_ass_subtitles(
    words: list[dict],
    output_ass: Path,
    video_width: int,
    video_height: int,
    words_per_line: int = 3,
    font_size: int = 56,
    primary_color: str = "&H00FFFFFF",
    highlight_color: str = "&H0000D4FF",
    margin_v_ratio: float = 0.27,
    boxed: bool = False,
) -> Path:
    """Create an ASS subtitle file that highlights the currently spoken word."""
    margin_v = int(video_height * margin_v_ratio)
    align = 2  # Bottom center (clear of bottom-right character when scaled nicely)
    border_style = 3 if boxed else 1
    outline_size = 8 if boxed else 4
    shadow_size = 0 if boxed else 2
    back_color = "&H80000000"

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {video_width}
PlayResY: {video_height}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,{font_size},{primary_color},{highlight_color},&H00000000,{back_color},-1,0,0,0,100,100,0,0,{border_style},{outline_size},{shadow_size},{align},40,40,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events: list[str] = []
    for i in range(0, len(words), words_per_line):
        chunk = words[i : i + words_per_line]
        for active_idx, active_word in enumerate(chunk):
            start = _format_ass_time(active_word["start"])
            # Extend slightly to next word start to avoid flicker
            if active_idx + 1 < len(chunk):
                end_sec = max(active_word["end"], chunk[active_idx + 1]["start"])
            else:
                end_sec = active_word["end"] + 0.05
            end = _format_ass_time(end_sec)

            parts = []
            for j, w in enumerate(chunk):
                safe_text = w["word"].replace("{", "(").replace("}", ")")
                if j == active_idx:
                    parts.append(f"{{\\c{highlight_color}\\fscx110\\fscy110}}{safe_text}{{\\c{primary_color}\\fscx100\\fscy100}}")
                else:
                    parts.append(safe_text)
            line_text = " ".join(parts)
            events.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{line_text}")

    output_ass.parent.mkdir(parents=True, exist_ok=True)
    output_ass.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return output_ass
