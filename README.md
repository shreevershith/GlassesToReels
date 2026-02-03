# GlassesToReels

Turn video from your smart glasses (e.g. Snap Spectacles) into short, shareable clips with captions and graphics added right on the video—ready to post on Instagram, TikTok, or similar.

---

## What it does

1. **You upload** raw first-person video from your glasses.
2. **AI watches** the video and finds the best moments (scores, dunks, celebrations) and writes short captions.
3. **The app edits** each clip: crops to vertical (phone) format, adds a caption box and a small “score” style tag on the video so they’re part of the file (no separate subtitles).
4. **You can also** combine several clips into one short “highlight reel” with music.

There’s a simple web page to upload clips, see what the AI found, and download the finished videos.

---

## What the captions look like

Captions and the score-style tag are **drawn onto the video** (baked into the image), so they show up everywhere—Instagram, TikTok, any player—without dealing with subtitle files.

- **Caption box:** A white box with the AI-written headline (e.g. “JAMO TAKES FLIGHT! Spectacular dive for the score! #NFLHighlights”) near the bottom of the frame.
- **Score tag:** A small red sports-style label (e.g. “TD +6”).

| From glasses | After processing (caption + score style) |
|--------------|----------------------------------------|
| ![Scorebug / bottom bar example](assets/readme-caption-scorebug.png) | ![Burned-in caption box example](assets/readme-caption-overlay.png) |

---

## What you need

- **Python 3.9+**
- **A Google Gemini API key** — get one at [Google AI Studio](https://aistudio.google.com/)
- **ImageMagick** (draws the text onto the video) — [imagemagick.org](https://imagemagick.org/script/download.php#windows)  
  - **Windows:** When installing, turn on **“Install legacy utilities (e.g. convert)”**.  
  - **macOS:** `brew install imagemagick`

---

## Quick setup

### 1. Get the project

```bash
git clone <your-repo-url>
cd GlassesToReels
```

### 2. Python environment and packages

```bash
python -m venv venv
# Windows:
.\venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Add your API key

```bash
cp .env.example .env
```

Edit `.env` and set:

```env
GOOGLE_API_KEY=your_gemini_api_key_here
```

**Do not commit `.env`** (it’s in `.gitignore`).

### 4. Start the app

```bash
uvicorn main:app --reload --port 8000
```

- API: **http://localhost:8000**
- API docs: **http://localhost:8000/docs**

### 5. Use the dashboard

Open `frontend/index.html` in your browser. It talks to the API at `http://localhost:8000`.

---

## Project layout

```
GlassesToReels/
├── main.py              # Web API: upload, process, download
├── agent_logic.py       # Calls Gemini to analyze video and pick moments
├── editor.py            # Builds clips and draws captions onto video
├── requirements.txt
├── .env.example         # Copy to .env and add GOOGLE_API_KEY
├── uploads/             # Your uploaded videos
├── processed/           # Finished clips and the highlight reel
├── assets/              # Music used in the highlight reel
├── frontend/
│   └── index.html       # Upload / history / download page
├── README.md
├── STARTUP.md           # Short runbook for getting started
└── LICENSE
```

---

## How it works (in short)

- **Process one clip:** Upload a video → Gemini picks the best moment and writes caption + tag → the app crops to vertical and draws that text onto the video → you get a download link.
- **Make a highlight reel:** After you’ve processed several clips, one button asks Gemini to pick the best 3–5 seconds from each and a music track, then the app builds one short reel (music + a bit of original sound) and you get a download link.

Details and exact API request/response shapes are in the **API docs** at http://localhost:8000/docs once the server is running.

---

## API at a glance

| What | How |
|------|-----|
| Process one video | `POST /process-moment` with the video file |
| Build highlight reel | `GET /generate-highlights` |
| List processed clips | `GET /history` |
| Clear clip list (for a new reel) | `POST /clear-history` |
| Download a file | `GET /download/{filename}` |

---

## If something goes wrong

| Problem | Try this |
|--------|----------|
| No captions on the video | Install ImageMagick and make sure it’s on your PATH. On Windows, enable “legacy utilities” during install. |
| Gemini / API errors | Check `GOOGLE_API_KEY` in `.env`. Keep test videos under ~20MB. |
| Page can’t reach the API | Start the backend (`uvicorn main:app --reload --port 8000`) and ensure the frontend uses `http://localhost:8000`. |
| MoviePy or ImageMagick not found | On Windows, `editor.py` can set the ImageMagick path; adjust it for your install if needed. |

---

## License

MIT License.
