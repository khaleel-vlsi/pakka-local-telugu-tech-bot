import os, glob, json, asyncio, requests, edge_tts
import xml.etree.ElementTree as ET
import numpy as np
from scipy.io.wavfile import write as write_wav
from PIL import Image, ImageDraw, ImageFont
Image.ANTIALIAS = Image.LANCZOS

from google import genai
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from moviepy.editor import (
    VideoFileClip, AudioFileClip, ImageClip,
    CompositeVideoClip, CompositeAudioClip, concatenate_videoclips
)

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
PIXABAY_API_KEY = os.environ["PIXABAY_API_KEY"]
VOICE = "te-IN-MohanNeural"

telugu_fonts = glob.glob("/usr/share/fonts/**/NotoSansTelugu*.ttf", recursive=True)
FONT_PATH = next(iter(telugu_fonts)) if telugu_fonts else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
print("Using font:", FONT_PATH)

past_lines = [l.strip() for l in open("history.txt", encoding="utf-8").readlines() if l.strip()] if os.path.exists("history.txt") else []
past_topics = "\n".join(past_lines[-20:])

categories = [
    "BREAKING TECH NEWS & AI UPDATES (summarize one real trending headline below in exciting conversational Telugu)",
    "HIDDEN ANDROID & IPHONE SMARTPHONE SECRET TRICK (practical setting or feature most users don't know)",
    "POWERFUL FREE AI TOOL OR WEBSITE (explain one useful AI tool and how to use it step-by-step)",
    "CYBER SECURITY, WHATSAPP OR APP PRIVACY TRICK (important safety or hidden app feature)",
    "LATEST GADGETS, SOFTWARE OR FUTURE TECH UPDATE (explain one cool technology update from the headlines below)",
    "YOUTUBE GROWTH & ALGORITHM SECRET FOR CREATORS (one specific actionable YouTube tip)"
]
chosen_category = categories[len(past_lines) % len(categories)]
print("Selected Category for this Short:", chosen_category)

live_headlines = ""
try:
    rss_url = "https://" + "://google.com"
    rss_xml = requests.get(rss_url, timeout=15).text
    root = ET.fromstring(rss_xml)
    titles = [item.find("title").text for item in root.findall(".//item")[:8] if item.find("title") is not None]
    live_headlines = "\n".join(f"- {t}" for t in titles)
except Exception as e:
    print("RSS fetch note:", e)

W, H = 720, 1280

client = genai.Client(api_key=GEMINI_API_KEY)
prompt = f"""You are a friendly, energetic Telugu Tech YouTuber speaking naturally to viewers in Hyderabad and Vijayawada for @PakkaLocalTeluguTech.
MANDATORY CATEGORY FOR THIS VIDEO: {chosen_category}

Here are today's live technology news headlines:
{live_headlines}

NEVER repeat any of these past topics:
{past_topics}

CRITICAL VOICE NATURALNESS RULES FOR "script":
- Write in casual, everyday spoken Telugu ("వాడుక భాష"), NOT formal bookish/newsreader Telugu!
- Write common English tech words phonetically in Telugu script so the voice pronounces them smoothly like a real Telugu creator (e.g., use "స్మార్ట్‌ఫోన్", "యాప్", "సెట్టింగ్స్", "అప్‌డేట్", "ట్రిక్", "ఫ్రెండ్స్", "వీడియో", "ఫీచర్" instead of heavy Sanskrit/formal Telugu words).
- Use natural conversational fillers and pauses with commas, exclamation marks, and ellipses (`...`) so the voice has human rhythm and emotion.
- Length: 120 to 135 words (45 to 55 seconds). NO brackets, NO emojis.

Return ONLY valid JSON with these exact keys:
- "title": catchy Telugu + English viral Shorts title under 52 characters (do NOT include #Shorts)
- "hook_banner": 2 to 3 bold Telugu words for top header badge (e.g. "లేటెస్ట్ టెక్ న్యూస్", "సీక్రెట్ మొబైల్ ట్రిక్", "కొత్త AI టూల్")
- "description": SEO-rich Telugu + English Shorts description with viral hashtags
- "tags": list of 10 Telugu & English tech tags
- "keywords": list of 6 dynamic English stock video search queries matching the exact tech topic
- "script": natural spoken Telugu script following all rules above."""

pkg = None
for m in client.models.list():
    if "gemini" in m.name and "flash" in m.name and "image" not in m.name and "audio" not in m.name:
        try:
            raw = client.models.generate_content(model=m.name, contents=prompt).text
            clean_json = raw.strip().removeprefix("```json").removesuffix("```").strip()
            pkg = json.loads(clean_json)
            break
        except Exception:
            continue

if not pkg:
    raise RuntimeError("Gemini busy; will retry next scheduled run.")

with open("history.txt", "a", encoding="utf-8") as h:
    h.write(pkg.get("title", "") + "\n")

async def make_audio_and_subs():
    communicate = edge_tts.Communicate(pkg.get("script"), VOICE, rate="+2%", pitch="+0Hz")
    submaker = edge_tts.SubMaker()
    with open("voice.mp3", "wb") as f:
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                f.write(chunk.get("data"))
            elif chunk.get("type") == "WordBoundary":
                submaker.feed(chunk)
    with open("captions.srt", "w", encoding="utf-8") as srt:
        srt.write(submaker.get_srt())

asyncio.run(make_audio_and_subs())
voice_audio = AudioFileClip("voice.mp3")
target_duration = min(voice_audio.duration, 58.0)
voice_audio = voice_audio.subclip(0, target_duration)

def generate_tech_bgm(duration_sec, filename="tech_bgm.wav"):
    sr = 22050
    t = np.linspace(0, duration_sec, int(sr * duration_sec), endpoint=False)
    bass_notes = [65.41, 73.42, 82.41, 55.0]
    beat_len = 0.5
    wave = np.zeros_like(t)
    for i, start in enumerate(np.arange(0, duration_sec, beat_len)):
        mask = (t >= start) & (t < start + beat_len)
        local_t = t[mask] - start
        freq = bass_notes[(i // 4) % len(bass_notes)]
        pulse = np.exp(-local_t * 5.5) * np.sin(2 * np.pi * freq * local_t)
        shimmer = 0.25 * np.sin(2 * np.pi * (freq * 4) * local_t) * np.sin(np.pi * np.minimum(local_t / beat_len, 1.0))
        wave[mask] = pulse + shimmer
    write_wav(filename, sr, np.int16(wave * 0.11 * 32767))

generate_tech_bgm(target_duration)
final_audio = CompositeAudioClip([voice_audio, AudioFileClip("tech_bgm.wav")])

clips, total_vid_time, clip_count = [], 0, 0
base_endpoint = "/".join(["https:/", "pixabay.com", "api", "videos"]) + "/"
for kw in pkg.get("keywords", ["smartphone technology", "artificial intelligence", "coding screen", "neon futuristic"]):
    if total_vid_time >= target_duration:
        break
    res = requests.get(base_endpoint, params=dict(key=PIXABAY_API_KEY, q=kw, per_page=4)).json()
    for v in res.get("hits", []):
        if total_vid_time >= target_duration:
            break
        vids = v.get("videos", {})
        vid_url = vids.get("medium", {}).get("url") or vids.get("small", {}).get("url")
        if not vid_url:
            continue
        fname = f"clip_{clip_count}.mp4"
        with open(fname, "wb") as f:
            f.write(requests.get(vid_url).content)
        raw_clip = VideoFileClip(fname).without_audio()
        raw_clip = raw_clip.subclip(0, min(raw_clip.duration, 4.5))
        clip = raw_clip.resize(height=H)
        clip = clip.crop(x_center=clip.w / 2, width=W, height=H)
        clips.append(clip)
        total_vid_time += clip.duration
        clip_count += 1

base_video = concatenate_videoclips(clips, method="compose").subclip(0, target_duration)

top_banner = Image.new("RGBA", (W, 110), (210, 25, 25, 230))
bd = ImageDraw.Draw(top_banner)
font_top = ImageFont.truetype(FONT_PATH, 42)
bd.text((W // 2, 55), pkg.get("hook_banner", "లేటెస్ట్ టెక్ న్యూస్"), fill=(255, 255, 255, 255), font=font_top, anchor="mm")
top_banner.save("top_banner.png")
top_clip = ImageClip("top_banner.png").set_start(0).set_duration(target_duration).set_position(("center", 85))

def srt_time_to_sec(t):
    h, m, s_ms = t.split(":")
    s, ms = s_ms.split(",")
    return int(h)*3600 + int(m)*60 + int(s) + int(ms)/1000.0

with open("captions.srt", "r", encoding="utf-8") as f:
    blocks = f.read().strip().split("\n\n")

sub_clips = [base_video, top_clip]
font_sub = ImageFont.truetype(FONT_PATH, 40)

for idx, b in enumerate(blocks):
    lines = b.split("\n")
    if len(lines) >= 3:
        it = iter(lines)
        next(it)
        timestamp_line = next(it)
        text = " ".join(it).strip()
        if "-->" in timestamp_line and text:
            start_str, end_str = timestamp_line.split("-->")
            start_s = srt_time_to_sec(start_str.strip())
            end_s = min(srt_time_to_sec(end_str.strip()), target_duration)
            if end_s <= start_s:
                continue
            cap_img = Image.new("RGBA", (W, 130), (0, 0, 0, 200))
            d = ImageDraw.Draw(cap_img)
            d.text(
                (W // 2, 65),
                text[:38],
                fill=(255, 230, 50, 255),
                font=font_sub,
                anchor="mm",
                stroke_width=2,
                stroke_fill=(0, 0, 0, 255)
            )
            cap_path = f"sub_{idx}.png"
            cap_img.save(cap_path)
            sub_clips.append(
                ImageClip(cap_path)
                .set_start(start_s)
                .set_duration(end_s - start_s)
                .set_position(("center", 900))
            )

final_video = CompositeVideoClip(sub_clips).set_audio(final_audio)
final_video.write_videofile("youtube_ready_short.mp4", fps=24, codec="libx264", audio_codec="aac")

creds = Credentials.from_authorized_user_info(json.loads(os.environ["YOUTUBE_TOKEN"]))
youtube = build("youtube", "v3", credentials=creds)

final_title = (pkg.get("title", "Telugu Tech Update") + " #Shorts")[:98]
snippet_data = dict(
    title=final_title,
    description=pkg.get("description", ""),
    tags=pkg.get("tags", []),
    categoryId="28"
)
status_data = dict(privacyStatus="public")
upload_body = dict(snippet=snippet_data, status=status_data)

vid_res = youtube.videos().insert(
    part="snippet,status",
    body=upload_body,
    media_body=MediaFileUpload("youtube_ready_short.mp4", chunksize=-1, resumable=True)
).execute()

