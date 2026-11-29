"""Engine-free behavioral checks for preserving speech during retiming."""
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import opening_timeline_retime as timeline
except ImportError:
    timeline = None


def fixture():
    source = {
        "fps": 24,
        "duration_frames": 240,
        "shots": [{"id": "old", "start_frame": 0, "end_frame": 240}],
        "voice_windows": [
            {"cue": 1, "start_frame": 24, "end_frame": 72, "audio_frames": 40,
             "mode": "internal", "source_sha256": "a" * 64, "expected_text": "first"},
            {"cue": 2, "start_frame": 72, "end_frame": 120, "audio_frames": 40,
             "mode": "spoken", "source_sha256": "b" * 64, "expected_text": "second"},
        ],
    }
    data = json.dumps(source).encode()
    plan = {"holds": [{"after_frame": 72, "duration_frames": 24}],
            "shots": [{"id": "new_a", "start_frame": 0, "end_frame": 96},
                      {"id": "new_b", "start_frame": 96, "end_frame": 264}]}
    return data, hashlib.sha256(data).hexdigest(), plan


class TimelineAvailability(unittest.TestCase):
    def test_retime_module_is_available(self):
        self.assertIsNotNone(timeline, "frame-accurate retiming tool is not implemented")


@unittest.skipIf(timeline is None, "retiming tool not yet implemented")
class TimelineRetimeTests(unittest.TestCase):
    def test_hold_at_boundary_preserves_audio_and_voice_order(self):
        data, digest, plan = fixture()
        result = timeline.build_candidate(data, digest, plan)
        first, second = result["voice_windows"]
        self.assertEqual((first["start_frame"], first["end_frame"]), (24, 72))
        self.assertEqual((second["start_frame"], second["end_frame"]), (96, 144))
        self.assertEqual([first["source_sha256"], second["source_sha256"]], ["a" * 64, "b" * 64])
        self.assertEqual([first["expected_text"], second["expected_text"]], ["first", "second"])
        self.assertEqual([first["mode"], second["mode"]], ["internal", "spoken"])
        self.assertEqual(result["duration_frames"], 264)
        self.assertFalse(result["native_authorization"])
        self.assertEqual(result["hold_intervals_output"], [{"start_frame": 72, "end_frame": 96}])
        self.assertIn("source", result["hold_coordinate_space"])

    def test_expected_source_hash_must_match(self):
        data, _, plan = fixture()
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            timeline.build_candidate(data, "0" * 64, plan)

    def test_hold_inside_voice_window_is_refused(self):
        data, digest, plan = fixture()
        plan["holds"][0]["after_frame"] = 48
        with self.assertRaisesRegex(ValueError, "voice window"):
            timeline.build_candidate(data, digest, plan)

    def test_non_contiguous_new_shots_are_refused(self):
        data, digest, plan = fixture()
        plan["shots"][1]["start_frame"] = 97
        with self.assertRaisesRegex(ValueError, "contiguous"):
            timeline.build_candidate(data, digest, plan)

    def test_plan_and_source_frame_rates_must_match(self):
        data, digest, plan = fixture()
        plan["fps"] = 30
        with self.assertRaisesRegex(ValueError, "frame rate"):
            timeline.build_candidate(data, digest, plan)

    def test_overlong_voice_is_refused(self):
        data, _, plan = fixture()
        source = json.loads(data)
        source["voice_windows"][0]["audio_frames"] = 49
        data = json.dumps(source).encode()
        with self.assertRaisesRegex(ValueError, "fit"):
            timeline.build_candidate(data, hashlib.sha256(data).hexdigest(), plan)

    def test_missing_voice_custody_is_refused(self):
        data, _, plan = fixture()
        source = json.loads(data)
        del source["voice_windows"][0]["source_sha256"]
        data = json.dumps(source).encode()
        with self.assertRaisesRegex(ValueError, "identity"):
            timeline.build_candidate(data, hashlib.sha256(data).hexdigest(), plan)

    def test_unsupported_audio_event_track_is_refused(self):
        data, _, plan = fixture()
        source = json.loads(data)
        source["audio_events"] = [{"at_frame": 72}]
        data = json.dumps(source).encode()
        with self.assertRaisesRegex(ValueError, "unsupported"):
            timeline.build_candidate(data, hashlib.sha256(data).hexdigest(), plan)

    def test_existing_origin_metadata_is_not_overwritten(self):
        data, _, plan = fixture()
        source = json.loads(data)
        source["voice_windows"][0]["timing_origin"] = {"custom": "keep"}
        data = json.dumps(source).encode()
        with self.assertRaisesRegex(ValueError, "timing_origin"):
            timeline.build_candidate(data, hashlib.sha256(data).hexdigest(), plan)

    def test_holds_at_start_end_and_in_a_gap_do_not_stretch_speech(self):
        data, digest, plan = fixture()
        plan["holds"] = [{"after_frame": 0, "duration_frames": 12},
                         {"after_frame": 144, "duration_frames": 12},
                         {"after_frame": 240, "duration_frames": 12}]
        plan["shots"] = [{"id": "whole", "start_frame": 0, "end_frame": 276}]
        result = timeline.build_candidate(data, digest, plan)
        self.assertEqual([(v["start_frame"], v["end_frame"]) for v in result["voice_windows"]],
                         [(36, 84), (84, 132)])
        self.assertTrue(all(v["end_frame"] - v["start_frame"] == 48 for v in result["voice_windows"]))

    def test_existing_output_is_never_replaced(self):
        data, digest, plan = fixture()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "source.json").write_bytes(data)
            (root / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
            (root / "output.json").write_text("keep", encoding="utf-8")
            run = subprocess.run([sys.executable, timeline.__file__, "--source", str(root / "source.json"),
                                  "--plan", str(root / "plan.json"), "--source-sha256", digest,
                                  "--output", str(root / "output.json")], capture_output=True, text=True)
            self.assertNotEqual(run.returncode, 0)
            self.assertEqual((root / "output.json").read_text(encoding="utf-8"), "keep")


if __name__ == "__main__":
    unittest.main()
