import os
import re
import glob
from moviepy.editor import VideoFileClip
import yt_dlp

def parse_timestamps(description):
    pattern = r"(\d{1,2}:\d{2}(?::\d{2})?)\s+(.+)"
    timestamps = []
    for line in description.splitlines():
        match = re.match(pattern, line)
        if match:
            time_str, title = match.groups()
            seconds = time_to_seconds(time_str)
            timestamps.append((seconds, title.strip()))
    return timestamps

def time_to_seconds(time_str):
    parts = [int(p) for p in time_str.strip().split(":")]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    elif len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    return 0

def sanitize_filename(title):
    return re.sub(r'[\\/*?:"<>|]', "", title).replace(" ", "_")

def get_downloaded_filename(base_name):
    matches = glob.glob(base_name + ".*")
    for m in matches:
        if m.lower().endswith((".mp4", ".webm", ".mkv")):
            return m
    return None

def fetch_description_only(url):
    ydl_opts = {
        'quiet': True,
        'skip_download': True,
        'no_warnings': True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)
        return info.get('description', '')

def download_video_and_metadata(url):
    ydl_opts = {
        'format': 'bestvideo+bestaudio/best',
        'outtmpl': '%(title)s.%(ext)s',
        'merge_output_format': 'mp4',
        'quiet': True,
        'no_warnings': True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        video_title = info['title']
        description = info.get('description', '')
        base = ydl.prepare_filename(info).rsplit('.', 1)[0]
        filename = get_downloaded_filename(base)

        if not filename:
            raise FileNotFoundError("Could not locate the downloaded video file.")
        return filename, description, video_title

def main():
    already_downloaded = input("Do you already have the video downloaded? (yes/no): ").strip().lower()

    if already_downloaded == "yes":
        video_filename = input("Enter the path to your downloaded .mp4 file: ").strip()
        if not os.path.exists(video_filename):
            print(f"File '{video_filename}' not found.")
            return
        url = input("Enter the YouTube link for this video (to get the description): ").strip()
        try:
            description = fetch_description_only(url)
            video_title = os.path.splitext(os.path.basename(video_filename))[0]
        except Exception as e:
            print(f"Failed to fetch description: {e}")
            return
    else:
        url = input("Enter the YouTube video link: ").strip()
        try:
            print("Downloading video and metadata...")
            video_filename, description, video_title = download_video_and_metadata(url)
        except Exception as e:
            print(f"Error: {e}")
            return

    timestamps = parse_timestamps(description)
    if len(timestamps) < 2:
        print("Not enough timestamps found in the description.")
        return

    print("Loading video...")
    try:
        clip = VideoFileClip(video_filename)
    except Exception as e:
        print(f"Failed to load video: {e}")
        return

    output_dir = "segments"
    os.makedirs(output_dir, exist_ok=True)

    for i in range(len(timestamps)):
        start_time, title = timestamps[i]
        end_time = timestamps[i + 1][0] if i + 1 < len(timestamps) else clip.duration
        segment_filename = os.path.join(output_dir, f"{i+1:02d}_{sanitize_filename(title)}.mp4")

        print(f"Creating segment: {segment_filename} [{start_time}s - {end_time}s]")
        try:
            subclip = clip.subclip(start_time, end_time)
            subclip.write_videofile(segment_filename, codec="libx264", audio_codec="aac", verbose=False, logger=None)
        except Exception as e:
            print(f"Failed to create segment '{title}': {e}")

    print("✅ All segments created in the 'segments/' folder.")

if __name__ == "__main__":
    main()
