"""
GlassesToReels — Video editing pipeline (MoviePy + ImageMagick).

- create_vertical_clip: one POV clip → 9:16 vertical with burned-in caption + sports tag.
- create_reel: multiple segments → one sizzle reel with optional background music.

Burned-in graphics: text is rendered onto the video (not a separate subtitle track),
so it appears in any player and on social platforms.
"""

from moviepy.editor import (
    VideoFileClip,
    concatenate_videoclips,
    TextClip,
    CompositeVideoClip,
    ColorClip,
    AudioFileClip,
    CompositeAudioClip,
)
from moviepy.video.fx.all import crop
from moviepy.config import change_settings
import os
import glob

# -----------------------------------------------------------------------------
# ImageMagick (required for TextClip text rendering on Windows)
# -----------------------------------------------------------------------------

# MoviePy uses ImageMagick to draw text; we set the binary path for Windows.
IMAGEMAGICK_BINARY = r"C:\Program Files\ImageMagick-7.1.1-Q16-HDRI\magick.exe"
if os.path.exists(IMAGEMAGICK_BINARY):
    change_settings({"IMAGEMAGICK_BINARY": IMAGEMAGICK_BINARY})
else:
    # Fallback: use first ImageMagick found under Program Files
    possible_paths = glob.glob(r"C:\Program Files\ImageMagick-*\magick.exe")
    if possible_paths:
        change_settings({"IMAGEMAGICK_BINARY": possible_paths[0]})


def create_vertical_clip(
    input_path: str,
    output_path: str,
    start_t: float,
    end_t: float = None,
    metadata: dict = None,
) -> None:
    """
    Turn one raw POV clip into a story-ready vertical clip with burned-in graphics.

    Steps:
    1. Load video; use full duration (start_t/end_t can be used elsewhere; here we keep full clip).
    2. Resize to height 1920 and center-crop to 9:16 to hide circular lens edges.
    3. Add overlays: (a) white caption box (Gemini caption), (b) red sports tag (e.g. TD +6).
    4. Write output with libx264/aac, preset ultrafast.

    If TextClip/ImageMagick fails, overlays are skipped; if the whole pipeline fails,
    the input file is copied to output_path so something is still produced.
    """
    print(f"Creating Story-Ready clip: {input_path}")

    metadata = metadata or {}
    caption_text = metadata.get("caption", "Unreal Moment! 🏈")
    scoreboard_text = metadata.get("scoreboard_update", "LIVE")

    try:
        with VideoFileClip(input_path) as video:
            # Step 1: Use full clip duration for single-clip output
            start_t = 0
            end_t = video.duration
            clip = video.subclip(start_t, end_t)

            # Step 2: 9:16 vertical — resize by height then center-crop by width
            clip = clip.resize(height=1920)
            w, h = clip.size
            target_w = h * (9 / 16)
            center_x = w / 2
            clip = crop(
                clip,
                x1=center_x - (target_w / 2),
                y1=0,
                x2=center_x + (target_w / 2),
                y2=h,
            )

            # Step 3: Burned-in graphics (caption box + sports tag)
            overlays = []
            try:
                # Headline: white box, black bold text (Gemini caption)
                headline = (
                    TextClip(
                        caption_text,
                        fontsize=50,
                        color="black",
                        font="Arial-Bold",
                        method="caption",
                        size=(clip.w * 0.8, None),
                        bg_color="white",
                    )
                    .set_duration(clip.duration)
                    .set_position(("center", clip.h * 0.75))
                )
                overlays.append(headline)

                # Sports tag: red box, white text (e.g. TD +6, GOAL!)
                tag = (
                    TextClip(
                        scoreboard_text,
                        fontsize=60,
                        color="white",
                        font="Arial-Bold",
                        bg_color="red",
                    )
                    .set_duration(clip.duration)
                    .set_position((50, 100))
                    .margin(left=20, right=20, top=10, bottom=10, opacity=0)
                )
                overlays.append(tag)
            except Exception as e:
                print(f"Visual Overlay Warning: {e}. Ensure ImageMagick is installed.")

            # Composite base clip + overlays
            final_video = (
                CompositeVideoClip([clip] + overlays) if overlays else clip
            )

            # Step 4: Export
            final_video.write_videofile(
                output_path,
                codec="libx264",
                audio_codec="aac",
                preset="ultrafast",
                logger=None,
            )

    except Exception as e:
        print(f"Critical Editor Error: {e}")
        import shutil

        shutil.copy(input_path, output_path)


def create_reel(
    clip_instructions: list,
    output_path: str,
    music_path: str = None,
) -> None:
    """
    Build the sizzle reel from a list of segment instructions.

    Each instruction: path, start_t, end_t. We prefer raw upload path when
    available to avoid stacking captions from already-processed clips.

    Steps:
    1. Load each segment, apply 9:16 crop, trim to [start_t, end_t].
    2. Concatenate all segments (compose method).
    3. Trim to max 30 seconds if longer.
    4. If music_path is set: mix 80% music + 20% original audio over full reel duration.
    5. Write output to output_path.

    clip_instructions is built in main.generate_highlights from Gemini's sequence.
    """
    print(f"Creating Sizzle Reel with {len(clip_instructions)} unique peak moments...")

    clips = []
    try:
        for instr in clip_instructions:
            # Prefer raw file (uploads/) so we don't double-burn captions
            processed_path = instr.get("path")
            filename = os.path.basename(processed_path).replace("processed_", "")
            raw_path = os.path.join("uploads", filename)
            path_to_use = raw_path if os.path.exists(raw_path) else processed_path

            if os.path.exists(path_to_use):
                v_clip = VideoFileClip(path_to_use)

                # Same 9:16 crop as single clips
                v_clip = v_clip.resize(height=1920)
                w, h = v_clip.size
                target_w = h * (9 / 16)
                center_x = w / 2
                v_clip = crop(
                    v_clip,
                    x1=center_x - (target_w / 2),
                    y1=0,
                    x2=center_x + (target_w / 2),
                    y2=h,
                )

                # Trim to AI-selected peak moment
                start = instr.get("start_t", 0)
                end = instr.get("end_t", v_clip.duration)
                if end <= start:
                    end = min(v_clip.duration, start + 3)

                clips.append(v_clip.subclip(start, end))

        if not clips:
            raise ValueError("No clips found.")

        # Concatenate and cap at 30s
        final_clip = concatenate_videoclips(clips, method="compose")
        if final_clip.duration > 30:
            final_clip = final_clip.subclip(0, 30)

        # Audio: 80% music, 20% original
        if music_path and os.path.exists(music_path):
            music = AudioFileClip(music_path).subclip(0, final_clip.duration)
            original_audio = (
                final_clip.audio.volumex(0.2) if final_clip.audio else None
            )
            background_music = music.volumex(0.8)

            final_audio = (
                CompositeAudioClip([original_audio, background_music])
                if original_audio
                else background_music
            )
            final_clip = final_clip.set_audio(final_audio)

        final_clip.write_videofile(
            output_path,
            codec="libx264",
            audio_codec="aac",
            preset="ultrafast",
            logger=None,
        )
    finally:
        for clip in clips:
            clip.close()
