"""
GlassesToReels Backend — FastAPI application for social content from smart glasses.

Orchestrates: uploads, Gemini video analysis, MoviePy editing (vertical clips +
burned-in captions), metadata persistence, and sizzle reel generation.
"""

import os
import shutil
import json
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

# Import modular components for AI (Gemini) and video editing (MoviePy)
import agent_logic
import editor

# Load environment variables from .env (e.g. GOOGLE_API_KEY for Gemini)
load_dotenv()

# -----------------------------------------------------------------------------
# FastAPI app and CORS
# -----------------------------------------------------------------------------

app = FastAPI(title="GlassesToReels Backend")

# Allow frontend (e.g. index.html) to call this API from any origin (dev only)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -----------------------------------------------------------------------------
# Paths and directories
# -----------------------------------------------------------------------------

UPLOAD_DIR = "uploads"       # Raw videos from smart glasses
PROCESSED_DIR = "processed"  # Story-ready clips and final reel
METADATA_FILE = "clips_metadata.json"  # Persisted clip list for reel generation

# Create directories on startup if they do not exist
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(PROCESSED_DIR, exist_ok=True)


def save_clip_metadata(metadata: dict) -> None:
    """
    Append one clip's metadata to clips_metadata.json.

    Used so the system can later build the sizzle reel from all processed clips.
    Creates the file with a single-item list if it does not exist.
    """
    try:
        if os.path.exists(METADATA_FILE):
            with open(METADATA_FILE, "r") as f:
                data = json.load(f)
        else:
            data = []

        data.append(metadata)

        with open(METADATA_FILE, "w") as f:
            json.dump(data, f, indent=4)
    except Exception as e:
        print(f"Error saving metadata: {e}")


# -----------------------------------------------------------------------------
# Endpoints
# -----------------------------------------------------------------------------


@app.post("/process-moment")
async def process_moment(file: UploadFile = File(...)):
    """
    Process a single POV clip from smart glasses.

    Flow:
    1. Save uploaded file to UPLOAD_DIR.
    2. Call Gemini (agent_logic.analyze_video) for segment + caption + tag.
    3. Call editor.create_vertical_clip to crop 9:16 and burn in captions.
    4. Append metadata to clips_metadata.json.
    5. Return analysis and download URL for the processed clip.
    """
    temp_input_path = os.path.join(UPLOAD_DIR, file.filename)
    output_filename = f"processed_{file.filename}"
    output_path = os.path.join(PROCESSED_DIR, output_filename)

    try:
        # Step 1: Save the raw upload to disk
        with open(temp_input_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Step 2: Gemini analyzes video and returns editing instructions
        analysis = await agent_logic.analyze_video(temp_input_path)

        # Step 3: Create vertical clip with burned-in caption and sports tag
        editor.create_vertical_clip(
            input_path=temp_input_path,
            output_path=output_path,
            start_t=analysis.get("start_t", 0),
            end_t=analysis.get("end_t", None),
            metadata=analysis,
        )

        # Step 4: Store metadata so we can build the reel later
        clip_metadata = {
            "filename": output_filename,
            "path": output_path,
            "analysis": analysis,
        }
        save_clip_metadata(clip_metadata)

        return {
            "status": "success",
            "analysis": analysis,
            "download_url": f"/download/{output_filename}",
        }

    except Exception as e:
        print(f"Error processing moment: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/generate-highlights")
async def generate_highlights():
    """
    Build the sizzle reel from all stored clips.

    Flow:
    1. Read clips_metadata.json.
    2. Gemini picks peak 3–5s per clip and selects music (agent_logic.sequence_highlights).
    3. De-duplicate by filename and map to file paths.
    4. editor.create_reel stitches segments, mixes music, writes final_highlight_reel.mp4.
    5. Return reel info and download URL.
    """
    if not os.path.exists(METADATA_FILE):
        raise HTTPException(status_code=404, detail="No clips found to generate highlights.")

    try:
        with open(METADATA_FILE, "r") as f:
            clips_metadata = json.load(f)

        if not clips_metadata:
            raise HTTPException(status_code=404, detail="No clips found.")

        # Step 1: Gemini sequences clips and picks music
        sequencing_result = await agent_logic.sequence_highlights(clips_metadata)
        sequence_instructions = sequencing_result.get("sequence", [])

        # Step 2: Map filenames to paths and de-duplicate
        path_map = {c["filename"]: c["path"] for c in clips_metadata}
        final_instructions = []
        seen_filenames = set()

        for item in sequence_instructions:
            fname = item.get("filename")
            if fname in path_map and fname not in seen_filenames:
                final_instructions.append({
                    "path": path_map[fname],
                    "start_t": item.get("start_t", 0),
                    "end_t": item.get("end_t", 5),
                })
                seen_filenames.add(fname)

        if not final_instructions:
            final_instructions = [
                {"path": c["path"], "start_t": 0, "end_t": 5}
                for c in clips_metadata
            ]

        # Step 3: Render reel with optional music
        reel_filename = "final_highlight_reel.mp4"
        reel_output_path = os.path.join(PROCESSED_DIR, reel_filename)

        selected_music_name = sequencing_result.get(
            "selected_music", "Mama Said Knock You Out.mp3"
        )
        music_path = os.path.join("assets", selected_music_name)
        if not os.path.exists(music_path):
            import glob
            fallback_music = glob.glob("assets/*.mp3")
            music_path = fallback_music[0] if fallback_music else None

        editor.create_reel(final_instructions, reel_output_path, music_path=music_path)

        return {
            "status": "success",
            "reel_info": sequencing_result,
            "download_url": f"/download/{reel_filename}",
        }

    except Exception as e:
        print(f"Error generating reel: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/history")
async def get_history():
    """
    Return the list of all processed clips (metadata only).

    Used by the dashboard to show capture history and replay/download links.
    """
    if not os.path.exists(METADATA_FILE):
        return []
    try:
        with open(METADATA_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return []


@app.post("/clear-history")
async def clear_history():
    """
    Reset session by deleting clips_metadata.json.

    No clip files are deleted; only the list used for reel generation is cleared.
    """
    try:
        if os.path.exists(METADATA_FILE):
            os.remove(METADATA_FILE)
        return {"status": "success"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/download/{filename}")
async def download_video(filename: str):
    """
    Serve a processed file (clip or final reel) from PROCESSED_DIR.

    Used by the frontend for playback and download links.
    """
    file_path = os.path.join(PROCESSED_DIR, filename)
    if os.path.exists(file_path):
        return FileResponse(file_path)
    raise HTTPException(status_code=404, detail="File not found")
