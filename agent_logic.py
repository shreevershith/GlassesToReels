"""
GlassesToReels — Gemini integration for video analysis and reel sequencing.

Uses the Google GenAI SDK to:
- Upload video to Gemini and wait until it is processable.
- Analyze a single clip (best segment, caption, vibe, player, action, score tag).
- Sequence multiple clips into a sizzle reel (peak moments + music choice).
"""

import os
import time
import json
from google import genai
from google.genai import types
from dotenv import load_dotenv

# -----------------------------------------------------------------------------
# Environment and API client
# -----------------------------------------------------------------------------

load_dotenv()

# Gemini API key must be set in .env (see .env.example)
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
if not GOOGLE_API_KEY:
    raise ValueError("GOOGLE_API_KEY not found in .env file")

# GenAI client (google-genai SDK)
client = genai.Client(api_key=GOOGLE_API_KEY)

# Model used for vision and text (fast, multimodal)
MODEL_NAME = "gemini-flash-latest"


def upload_to_gemini(path: str, mime_type: str = "video/mp4"):
    """
    Upload a local video file to Gemini's API and wait until it is ready.

    Gemini must finish processing the file before we can use it in generate_content.
    Polls file state until it is no longer PROCESSING; raises if FAILED.

    Returns the file resource (with .uri and .mime_type) for use in prompts.
    """
    print(f"Uploading {path} to Gemini via new SDK...")
    file = client.files.upload(file=path)

    while file.state == "PROCESSING":
        print("Waiting for Gemini to 'watch' the video...")
        time.sleep(2)
        file = client.files.get(name=file.name)

    if file.state == "FAILED":
        raise ValueError(f"Video processing failed on Gemini side: {file.error}")

    return file


async def analyze_video(video_path: str) -> dict:
    """
    Analyze a single POV clip and return editing instructions.

    Flow:
    1. Upload video to Gemini (upload_to_gemini).
    2. Send a structured prompt asking for: start_t, end_t, caption, vibe,
       player_name, action_type, scoreboard_update.
    3. Parse JSON response; on parse error return a safe default dict.

    Used by main.process_moment to drive the editor (segment + burned-in text).
    """
    video_file = upload_to_gemini(video_path)

    prompt = """
    You are an Antigravity-powered AI Sports Producer.
    Watch this raw POV footage from a fan at a major sporting event.

    Your goal is to identify the 'Play of the Game' or the most viral crowd reaction.

    Return a JSON object with the following fields:
    - start_t: (float) start time in seconds of the best segment.
    - end_t: (float) end time in seconds of the best segment.
    - caption: (string) a viral, high-energy sports caption with emojis.
    - vibe: (string) 'cinematic', 'hype', 'clutch', or 'reaction'.
    - player_name: (string) Name of the key player visible (if any).
    - action_type: (string) e.g., 'Touchdown', 'Dunk', 'Save', 'Celebration'.
    - scoreboard_update: (string) A short string like 'TD +6' or 'GOAL!' to overlay.

    Ensure the segment is 3-10 seconds long.
    """

    print("Gemini is analyzing the sports moment...")

    # Multimodal request: video (by URI) + text prompt; response as JSON
    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=[
            types.Content(
                role="user",
                parts=[
                    types.Part.from_uri(
                        file_uri=video_file.uri, mime_type=video_file.mime_type
                    ),
                    types.Part.from_text(text=prompt),
                ],
            )
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
        ),
    )

    try:
        return json.loads(response.text)
    except Exception as e:
        print(f"JSON Parse Error: {e}. Response text: {response.text}")
        return {
            "start_t": 0,
            "end_t": None,
            "caption": "Game Day Vibes! #GlassesToReels",
            "vibe": "hype",
        }


async def sequence_highlights(clips_metadata: list) -> dict:
    """
    Plan the sizzle reel from a list of clip metadata.

    Sends clip summaries to Gemini and asks for:
    - One 3–5 second peak moment per unique clip (filename, start_t, end_t).
    - A music choice from the assets list.
    - reel_caption, theme, and a sequence list (no duplicate filenames).

    Used by main.generate_highlights; result drives editor.create_reel.
    """
    if not clips_metadata:
        return {}

    # Music files available in assets/ for the model to choose from
    music_assets = [
        "U Don't Know.mp3",
        "Mama Said Knock You Out.mp3",
        "I Ain't No Joke.mp3",
    ]

    clips_summary = [
        {"index": i, "filename": c["filename"], "analysis": c["analysis"]}
        for i, c in enumerate(clips_metadata)
    ]

    prompt = f"""
    You are an expert sports highlight producer. I have a collection of sports clips.
    Your goal is to create a 30-second 'Sizzle Reel' by picking the absolute best moments from EACH UNIQUE clip.

    Clips metadata:
    {json.dumps(clips_summary, indent=2)}

    Available Music:
    {json.dumps(music_assets)}

    Strict Instructions:
    1. Look at the list of clips. Each clip has a unique 'index' and 'filename'.
    2. For EACH UNIQUE filename in the list, identify exactly ONE 3-5 second 'Peak Moment'.
    3. MANDATORY: The 'sequence' list MUST NOT contain duplicate filenames.
    4. Sequence these unique peak moments to tell a story (e.g., build-up -> action -> climax).
    5. Select the best music track from the list.

    Return a JSON object:
    - reel_caption: (string) A viral caption for the whole reel.
    - selected_music: (string) The filename of the chosen track.
    - theme: (string) Overall theme of the reel.
    - sequence: A list of objects (one for each unique clip), each with:
        - filename: (string) The clip filename.
        - start_t: (float) The start of the peak moment in this clip.
        - end_t: (float) The end of the peak moment in this clip.
    """

    print("Gemini is sequencing the sizzle reel...")

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
        ),
    )

    try:
        return json.loads(response.text)
    except Exception as e:
        print(f"Sizzle Reel Parse Error: {e}")
        return {
            "reel_caption": "Game Day Highlights! 🏈",
            "selected_music": "Mama Said Knock You Out.mp3",
            "theme": "Sports Highlights",
            "sequence": [
                {"filename": c["filename"], "start_t": 0, "end_t": 5}
                for c in clips_metadata
            ],
        }
