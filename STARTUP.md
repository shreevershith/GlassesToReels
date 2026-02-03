# 🚀 Getting Started with GlassesToReels

This guide will help you get **GlassesToReels** up and running, whether you're at a hackathon or setting it up for future use.

## 1. Prerequisites
- **Python 3.9+**
- **Google Gemini API Key**: Get one at [aistudio.google.com](https://aistudio.google.com/)
- **ImageMagick (Optional)**: Required if you want the "Scoreboard" and "Player Tag" text overlays to work.
    - *Windows*: Download the installer from [imagemagick.org](https://imagemagick.org/script/download.php) (check "Install legacy utilities (e.g. convert)").
    - *Mac*: `brew install imagemagick`

## 2. Installation

1. **Clone the repository** (or navigate to the folder).
2. **Create a virtual environment**:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```
3. **Install dependencies**:
   ```bash
   pip install fastapi uvicorn python-multipart google-generativeai moviepy python-dotenv
   ```
4. **Configure Environment**:
   Create a `.env` file in the root directory:
   ```env
   GOOGLE_API_KEY=your_api_key_here
   ```

## 3. Running the Application

Start the FastAPI server:
```bash
python -m uvicorn main:app --reload
```
The server will be live at `http://127.0.0.1:8000`.

---

## 4. Testing with your Reels

Since you have existing reels, you can test the full pipeline using **cURL** or **Postman**.

### Step A: Process an individual clip
Upload one of your reels to see if Gemini can analyze it and if the editor can crop it.
```bash
curl -X POST "http://127.0.0.1:8000/process-moment" \
     -F "file=@path/to/your/reel.mp4"
```
*Check the `processed/` folder to see the output!*

### Step B: Generate the Highlight Reel
After you've uploaded 2-3 clips, trigger the narrative sequencer:
```bash
curl -X GET "http://127.0.0.1:8000/generate-highlights"
```
*This will return a download link for `final_highlight_reel.mp4`.*

---

## 5. Future Use & Extensibility
- **Antigravity Agents**: You can add more specialized agents in `agent_logic.py` (e.g., a "Commentary Agent" that generates audio voiceovers).
- **Frontend**: Build a simple React or Flutter app that hits these endpoints to allow fans to upload directly from their phones.
- **Cloud Deployment**: Move the `uploads/` and `processed/` folders to AWS S3 for production scale.

---

## 🛠️ Troubleshooting
- **No Text Overlays?**: Ensure ImageMagick is installed and MoviePy can find it. If not, the app will still work but without the red scoreboard graphics.
- **Gemini Errors?**: Check your API key and ensure your video is under 20MB for the fastest processing during testing.
