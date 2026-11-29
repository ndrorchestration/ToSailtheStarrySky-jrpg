"""Build a reversible, source-pinned opening timeline; never launches Unreal.

This is an editorial/authoring input, not a Level Sequence or a gameplay owner.
Source audio references and copy are preserved; audio is not rendered here.
"""
import argparse
import copy
import hashlib
import json
import re
from pathlib import Path


def _integer(value, name, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return value


def _shots_cover(shots, duration):
    if not isinstance(shots, list) or not shots:
        raise ValueError("shots must be a nonempty contiguous list")
    end = 0
    seen = set()
    for shot in shots:
        name = shot.get("id")
        if not isinstance(name, str) or not name.strip() or name in seen:
            raise ValueError("shot ids must be nonempty and unique")
        seen.add(name)
        start = _integer(shot.get("start_frame"), "shot start")
        next_end = _integer(shot.get("end_frame"), "shot end", 1)
        if start != end or next_end <= start or next_end > duration:
            raise ValueError("shots must be contiguous and inside the timeline")
        end = next_end
    if end != duration:
        raise ValueError("shots must be contiguous through the timeline end")


def _voices_valid(voices, duration):
    if not isinstance(voices, list) or not voices:
        raise ValueError("voice windows must be a nonempty list")
    previous_end = 0
    for index, voice in enumerate(voices, 1):
        if type(voice.get("cue")) is not int or voice["cue"] != index:
            raise ValueError("voice cues must be numbered in order")
        if not re.fullmatch(r"[0-9a-fA-F]{64}", str(voice.get("source_sha256", ""))):
            raise ValueError("voice identity SHA-256 is required")
        if not isinstance(voice.get("expected_text"), str) or not voice["expected_text"].strip():
            raise ValueError("voice text is required")
        if voice.get("mode") not in ("internal", "spoken"):
            raise ValueError("voice mode is required")
        start = _integer(voice.get("start_frame"), "voice start")
        end = _integer(voice.get("end_frame"), "voice end", 1)
        length = _integer(voice.get("audio_frames"), "audio frames", 1)
        if start < previous_end or start >= end or end > duration:
            raise ValueError("voice windows must be ordered and non-overlapping")
        if length > end - start:
            raise ValueError("audio must fit its voice window")
        previous_end = end


def build_candidate(source_bytes, expected_sha256, plan):
    """Insert quiet visual holds only at safe voice boundaries or gaps.

    `after_frame=N` means the half-open boundary before source frame N. Starts
    at a hold move to its far side; endings stay before it. Voice windows are
    not stretched. Holds in the output are labeled in both coordinate spaces.
    """
    digest = hashlib.sha256(source_bytes).hexdigest()
    if not isinstance(expected_sha256, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", expected_sha256) or digest != expected_sha256.lower():
        raise ValueError("source SHA-256 does not match the expected bytes")
    try:
        source = json.loads(source_bytes)
    except (ValueError, UnicodeDecodeError) as exc:
        raise ValueError("source is not valid JSON") from exc
    if not isinstance(source, dict) or not isinstance(plan, dict):
        raise ValueError("source and plan must be JSON objects")
    unsupported_tracks = ("audio_events", "sound_events", "music_cues", "caption_events", "subtitles")
    if any(source.get(name) for name in unsupported_tracks):
        raise ValueError("unsupported timed tracks require their own retiming")
    fps = _integer(source.get("fps"), "fps", 1)
    if "fps" in plan and (type(plan["fps"]) is not int or plan["fps"] != fps):
        raise ValueError("plan frame rate must match the source")
    original_duration = _integer(source.get("duration_frames"), "duration", 1)
    _shots_cover(source.get("shots"), original_duration)
    voices = source.get("voice_windows")
    _voices_valid(voices, original_duration)
    if any("timing_origin" in voice for voice in voices):
        raise ValueError("source already contains reserved timing_origin metadata")
    holds = plan.get("holds")
    if not isinstance(holds, list):
        raise ValueError("holds must be a list")
    last = -1
    for hold in holds:
        boundary = _integer(hold.get("after_frame"), "hold position")
        _integer(hold.get("duration_frames"), "hold duration", 1)
        if boundary <= last or boundary > original_duration:
            raise ValueError("holds must be unique, ordered, and inside the source")
        if any(v["start_frame"] < boundary < v["end_frame"] for v in voices):
            raise ValueError("cannot insert a hold inside a voice window")
        last = boundary
    duration = original_duration + sum(h["duration_frames"] for h in holds)
    output_intervals = []
    inserted = 0
    for hold in holds:
        start = hold["after_frame"] + inserted
        inserted += hold["duration_frames"]
        output_intervals.append({"start_frame": start, "end_frame": hold["after_frame"] + inserted})
    shots = copy.deepcopy(plan.get("shots"))
    _shots_cover(shots, duration)
    updated_voices = copy.deepcopy(voices)
    for voice in updated_voices:
        old_start, old_end = voice["start_frame"], voice["end_frame"]
        voice["timing_origin"] = {"start_frame": old_start, "end_frame": old_end}
        voice["start_frame"] = old_start + sum(h["duration_frames"] for h in holds if h["after_frame"] <= old_start)
        voice["end_frame"] = old_end + sum(h["duration_frames"] for h in holds if h["after_frame"] < old_end)
    _voices_valid(updated_voices, duration)
    return {
        "schema": "TSTSS_OPENING_RETIME_REVIEW_V1",
        "status": "SOURCE_ONLY_PROPOSAL_NOT_NATIVE",
        "native_authorization": False,
        "source_manifest_sha256": digest,
        "source_duration_frames": original_duration,
        "fps": fps,
        "duration_frames": duration,
        "hold_coordinate_space": "source_frame_boundaries_before_frame_N",
        "holds": copy.deepcopy(holds),
        "hold_intervals_output": output_intervals,
        "shots": shots,
        "voice_windows": updated_voices,
        "source_metadata_not_retimed": {k: copy.deepcopy(v) for k, v in source.items()
                                       if k not in ("fps", "duration_frames", "shots", "voice_windows")},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = build_candidate(args.source.read_bytes(), args.source_sha256,
                             json.loads(args.plan.read_text(encoding="utf-8")))
    with args.output.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(result, output, indent=2, ensure_ascii=False)
        output.write("\n")
    print(f"REVIEW_TIMELINE_SAVED frames={result['duration_frames']} fps={result['fps']} native_authorization=false")


if __name__ == "__main__":
    main()
