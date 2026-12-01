import os, time, json, random, asyncio, requests, edge_tts
import xml.etree.ElementTree as ET
from gtts import gTTS
import numpy as np
from scipy.io.wavfile import write as write_wav
from google import genai

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
PIXABAY_API_KEY = os.environ["PIXABAY_API_KEY"]

past_lines = [l.strip() for l in open("history.txt", encoding="utf-8").readlines() if l.strip()] if os.path.exists("history.txt") else []
past_history_text = "\n".join(past_lines[-30:])

# 6 Diverse Pure-Tech Pillars (Strictly NO YouTube growth & NO generic WhatsApp tips!)
tech_pillars = [
    "BREAKING TECH NEWS & BIG TECH ANNOUNCEMENT (explain the assigned real news headline below in exciting Telugu)",
    "NEW AI MODEL, ROBOTICS OR CHATGPT/GEMINI FEATURE (explain one specific AI breakthrough or new AI website)",
    "NEW SMARTPHONE LAUNCH, CHIPSET OR CAMERA TECH (Snapdragon, iPhone, Samsung, OnePlus, or battery breakthrough)",
    "CYBER CRIME, SCAM ALERT OR DIGITAL BANKING SAFETY (UPI scam warning, fake loan app alert, or Google security feature)",
    "FUTURE GADGETS, SPACE TECH, EV CARS OR ISRO/NASA UPDATE (electric vehicles, drones, satellites, or futuristic hardware)",
    "HIDDEN ANDROID SETTINGS, PC SHORTCUTS OR USEFUL FREE WEBSITES (developer options, Chrome flags, or time-saving websites)"
]
chosen_pillar = tech_pillars[len(past_lines) % len(tech_pillars)]
print("Selected Tech Pillar:", chosen_pillar, flush=True)

# Fetch 25+ fresh India & Global Technology News headlines and pick one NOT in history.txt
fresh_headlines = []
rss_feeds = [
    "https://" + "://google.com",
    "https://" + "://google.com"
]
for url in rss_feeds:
    try:
        xml_data = requests.get(url, timeout=15).text
        root = ET.fromstring(xml_data)
        for item in root.findall(".//item")[:15]:
            t_el = item.find("title")
            if t_el is not None and t_el.text:
                clean_t = t_el.text.split(" - ")[0].strip()
                if clean_t not in past_history_text and "WhatsApp" not in clean_t:
                    fresh_headlines.append(clean_t)
    except Exception:
        continue

assigned_headline = fresh_headlines[len(past_lines) % len(fresh_headlines)] if fresh_headlines else "Latest AI and Smartphone Hardware Breakthroughs"
print("Assigned Fresh Tech News:", assigned_headline, flush=True)

client = genai.Client(api_key=GEMINI_API_KEY)
prompt = f"""You are the #1 viral Telugu Tech News & Gadgets creator for @PakkaLocalTeluguTech.
MANDATORY TOPIC PILLAR: {chosen_pillar}
ASSIGNED NEWS / SUBJECT TO COVER: {assigned_headline}

STRICT BANNED TOPICS (NEVER talk about these):
- Do NOT talk about how to grow a YouTube channel, YouTube subscribers, or YouTube algorithm.
- Do NOT talk about basic WhatsApp tricks, WhatsApp privacy, or WhatsApp status.
- NEVER repeat anything from this past history:
{past_history_text}

VOICE & SCRIPT RULES:
- Write in natural, energetic everyday spoken Telugu ("వాడుక భాష") in Telugu script (తెలుగు లిపి), like a popular Hyderabad/Vijayawada tech YouTuber.
- Write English tech brand/product names phonetically in Telugu script so the voice reads them smoothly (e.g., "శాంసంగ్", "ఐఫోన్", "గూగుల్", "ఆర్టిఫిషియల్ ఇంటెలిజెన్స్", "స్మార్ట్‌ఫోన్", "ప్రాసెసర్", "సైబర్ క్రైమ్").
- Length: 120 to 135 words (45 to 52 seconds). Start with a punchy 3-second hook! NO brackets, NO emojis.

Return ONLY valid JSON with these exact keys:
- "title": catchy Telugu + English viral Shorts title under 50 characters (do NOT include #Shorts)
- "hook_banner": 2 to 3 bold Telugu words for top red header badge (e.g. "బ్రేకింగ్ టెక్ న్యూస్", "కొత్త AI అప్‌డేట్", "స్మార్ట్‌ఫోన్ న్యూస్", "సైబర్ అలర్ట్", or "ఫ్యూచర్ టెక్నాలజీ")
- "description": SEO-rich Telugu + English Shorts description with hashtags
- "tags": list of 10 Telugu & English tech tags
- "keywords": list of 6 dynamic English stock video search queries matching the exact tech topic (e.g. "microchip processor", "artificial intelligence robot", "electric car battery", "rocket launch space", "smartphone camera", "cyber security hacker")
- "script": natural spoken Telugu script following all rules above."""

pkg = None
for m in client.models.list():
    if "gemini" in m.name and "flash" in m.name and "image" not in m.name and "audio" not in m.name:
        try:
            raw = client.models.generate_content(model=m.name, contents=prompt).text
            pkg = json.loads(raw.strip().removeprefix("```json").removesuffix("```").strip())
            break
        except Exception:
            continue

if not pkg:
    raise RuntimeError("Gemini busy; will retry next scheduled run.")

final_title = (pkg.get("title", "Telugu Tech News") + " #Shorts")[:98]
meta_out = dict(
    title=final_title,
    hook_banner=pkg.get("hook_banner", "లేటెస్ట్ టెక్ న్యూస్"),
    description=pkg.get("description", ""),
    tags=pkg.get("tags", []),
    script=pkg.get("script", ""),
    headline_used=assigned_headline[:60]
)
json.dump(meta_out, open("video_meta.json", "w", encoding="utf-8"))

async def try_edge_tts(script_text, voice_name):
    communicate = edge_tts.Communicate(script_text, voice_name, rate="+2%", pitch="+0Hz")
    with open("voice.mp3", "wb") as f:
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                f.write(chunk.get("data"))

script_text = pkg.get("script", "")
audio_ok = False
for v_name in ["te-IN-MohanNeural", "te-IN-ShrutiNeural"]:
    for attempt in range(2):
        try:
            asyncio.run(try_edge_tts(script_text, v_name))
            if os.path.exists("voice.mp3") and os.path.getsize("voice.mp3") > 10000:
                print(f"1. Generated natural Telugu voiceover with {v_name}", flush=True)
                audio_ok = True
                break
        except Exception:
            time.sleep(3)
    if audio_ok:
        break

if not audio_ok:
    gTTS(text=script_text, lang="te").save("voice.mp3")

from moviepy.editor import AudioFileClip
va = AudioFileClip("voice.mp3")
target_duration = min(va.duration, 56.0)
va.close()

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
        shimmer = 0.3 * np.sin(2 * np.pi * (freq * 4) * local_t) * np.sin(np.pi * np.minimum(local_t / beat_len, 1.0))
        wave[mask] = pulse + shimmer
    write_wav(filename, sr, np.int16(wave * 0.16 * 32767))

generate_tech_bgm(target_duration)

total_vid_time, clip_count = 0.0, 0
vid_api = "/".join(["https:/", "pixabay.com", "api", "videos"]) + "/"
keywords = pkg.get("keywords", []) + ["microchip technology", "artificial intelligence", "futuristic neon", "coding screen", "space rocket"]

for kw in keywords:
    if total_vid_time >= target_duration:
        break
    try:
        res = requests.get(vid_api, params=dict(key=PIXABAY_API_KEY, q=kw, per_page=4), timeout=15).json()
        for v in res.get("hits", []):
            if total_vid_time >= target_duration:
                break
            vids = v.get("videos", {})
            v_url = vids.get("medium", {}).get("url") or vids.get("small", {}).get("url")
            if not v_url:
                continue
            v_file = f"clip_{clip_count}.mp4"
            with open(v_file, "wb") as f:
                f.write(requests.get(v_url, timeout=20).content)
            total_vid_time += min(float(v.get("duration", 4.0)), 4.0)
            clip_count += 1
    except Exception:
        continue
print(f"2. Downloaded {clip_count} HD tech motion clips!", flush=True)
