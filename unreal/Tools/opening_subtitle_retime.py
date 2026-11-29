"""Retime existing SRT review captions without changing their words.

The supplied timing candidate provides half-open source-frame boundaries.
This does not validate actual speech alignment or perform accessibility review.
"""
import argparse
import hashlib
import json
import re
from fractions import Fraction
from pathlib import Path


TIME = re.compile(r"^(\d{2,}):(\d{2}):(\d{2}),(\d{3})$")


def _milliseconds(value):
    match = TIME.fullmatch(value)
    if not match:
        raise ValueError("invalid SRT timestamp")
    hours, minutes, seconds, millis = map(int, match.groups())
    if minutes > 59 or seconds > 59:
        raise ValueError("invalid SRT timestamp")
    return ((hours * 60 + minutes) * 60 + seconds) * 1000 + millis


def _format_time(value):
    if value.denominator != 1:
        raise ValueError("retimed caption requires sub-millisecond precision")
    milliseconds = value.numerator
    seconds, ms = divmod(milliseconds, 1000)
    minutes, sec = divmod(seconds, 60)
    hours, minute = divmod(minutes, 60)
    return f"{hours:02d}:{minute:02d}:{sec:02d},{ms:03d}"


def retime_srt(data, expected_sha256, timeline):
    if not isinstance(expected_sha256, str) or hashlib.sha256(data).hexdigest() != expected_sha256.lower():
        raise ValueError("subtitle SHA-256 does not match")
    fps = timeline.get("fps")
    duration = timeline.get("source_duration_frames")
    if type(fps) is not int or fps <= 0 or type(duration) is not int or duration <= 0:
        raise ValueError("invalid source frame rate or duration")
    if timeline.get("hold_coordinate_space") != "source_frame_boundaries_before_frame_N":
        raise ValueError("timeline hold coordinates must use source frame boundaries")
    holds = timeline.get("holds")
    if not isinstance(holds, list):
        raise ValueError("holds must be a list")
    converted = []
    last = -1
    for hold in holds:
        at, length = hold.get("after_frame"), hold.get("duration_frames")
        if type(at) is not int or type(length) is not int or at <= last or at > duration or length <= 0:
            raise ValueError("holds must be ordered valid frame boundaries")
        converted.append((Fraction(at * 1000, fps), Fraction(length * 1000, fps)))
        last = at
    if type(timeline.get("duration_frames")) is not int or timeline["duration_frames"] != duration + sum(h["duration_frames"] for h in holds):
        raise ValueError("timeline output duration does not match its holds")
    try:
        text = data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n").strip()
    except UnicodeDecodeError as exc:
        raise ValueError("SRT must be UTF-8") from exc
    if not text:
        raise ValueError("SRT contains no captions")
    output = []
    previous_end = 0
    for number, block in enumerate(re.split(r"\n\s*\n", text), 1):
        lines = block.split("\n")
        if len(lines) < 3 or lines[0] != str(number) or " --> " not in lines[1]:
            raise ValueError("invalid or non-sequential SRT caption")
        pair = lines[1].split(" --> ")
        if len(pair) != 2:
            raise ValueError("invalid SRT timing")
        start, end = map(_milliseconds, pair)
        if start < previous_end or end <= start or Fraction(end * fps, 1000) > duration:
            raise ValueError("captions must be ordered within source duration")
        if any(start < at < end for at, _ in converted):
            raise ValueError("caption crosses a hold; review and split it explicitly")
        new_start = Fraction(start) + sum((length for at, length in converted if at <= start), Fraction())
        new_end = Fraction(end) + sum((length for at, length in converted if at < end), Fraction())
        output.append("\n".join([str(number), f"{_format_time(new_start)} --> {_format_time(new_end)}", *lines[2:]]))
        previous_end = end
    return "\n\n".join(output) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--timeline", type=Path, required=True)
    parser.add_argument("--timeline-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    timeline_bytes = args.timeline.read_bytes()
    if hashlib.sha256(timeline_bytes).hexdigest() != args.timeline_sha256.lower():
        raise ValueError("timeline SHA-256 does not match")
    result = retime_srt(args.source.read_bytes(), args.source_sha256, json.loads(timeline_bytes))
    with args.output.open("x", encoding="utf-8", newline="\n") as output:
        output.write(result)
    print("REVIEW_SUBTITLES_SAVED alignment_and_accessibility_review=pending")


if __name__ == "__main__":
    main()
