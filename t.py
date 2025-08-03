import os
import re
from typing import List, Tuple

def parse_line(line: str) -> Tuple[float, float, str]:
    """
    Parse a line like '[5.00–14.00] some text' into start, end, text.
    """
    pattern = r"\[(\d+(?:\.\d+)?)–(\d+(?:\.\d+)?)\]\s*(.*)"
    match = re.match(pattern, line.strip())
    if not match:
        raise ValueError(f"Line not in expected format: {line}")
    start = float(match.group(1))
    end = float(match.group(2))
    text = match.group(3)
    return start, end, text

def evenly_distribute_timestamps(
    start: float,
    end: float,
    text: str,
    segments: int = None,
    segment_length: float = None
) -> List[Tuple[str, float, float]]:
    words = text.split()
    total_duration = end - start

    if segments is None and segment_length is None:
        segment_length = 5.0

    if segments is None:
        segments = max(1, int(total_duration // segment_length))
    if segments == 0:
        segments = 1

    segment_times = [start + i * total_duration / segments for i in range(segments + 1)]
    words_per_segment = len(words) / segments

    output = []
    for i in range(segments):
        segment_start = segment_times[i]
        segment_end = segment_times[i + 1]

        start_idx = int(round(i * words_per_segment))
        end_idx = int(round((i + 1) * words_per_segment))

        segment_words = words[start_idx:end_idx]
        segment_text = ' '.join(segment_words)

        output.append((segment_text, segment_start, segment_end))

    return output

def format_segments(segments: List[Tuple[str, float, float]]) -> List[str]:
    lines = []
    for text, start, end in segments:
        if text.strip():
            line = f"[{start:.2f}–{end:.2f}] {text}"
            lines.append(line)
    return lines

def process_file(input_path: str, output_path: str, segments_per_block: int = 4):
    with open(input_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    output_lines = []
    for line in lines:
        if not line.strip():
            output_lines.append('')  # preserve blank lines
            continue
        try:
            start, end, text = parse_line(line)
            segments = evenly_distribute_timestamps(start, end, text, segments=segments_per_block)
            formatted_segments = format_segments(segments)
            output_lines.extend(formatted_segments)
        except ValueError:
            # If line does not match expected format, keep it as is
            output_lines.append(line.strip())

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(output_lines))
    print(f"Processed {input_path} -> {output_path}")

def batch_process_folder(input_folder: str, output_folder: str, segments_per_block: int = 4):
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)

    for filename in os.listdir(input_folder):
        if filename.lower().endswith('.txt'):
            input_path = os.path.join(input_folder, filename)
            output_path = os.path.join(output_folder, filename)
            process_file(input_path, output_path, segments_per_block=segments_per_block)

if __name__ == "__main__":
    input_folder = "transcripts"   # replace with your input folder path
    output_folder = "transcripts" # replace with your output folder path
    segments_per_block = 4         # customize how many segments per block

    batch_process_folder(input_folder, output_folder, segments_per_block)
