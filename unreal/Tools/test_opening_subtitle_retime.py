"""Check subtitle continuity using the same source-frame holds as the edit."""
import hashlib
import unittest

try:
    import opening_subtitle_retime as subtitles
except ImportError:
    subtitles = None

SRT = ("1\n00:00:00,000 --> 00:00:01,500\nFirst line\n\n"
       "2\n00:00:02,000 --> 00:00:03,000\nSecond line\n").encode()
TIMELINE = {"fps": 24, "source_duration_frames": 96, "duration_frames": 120,
            "hold_coordinate_space": "source_frame_boundaries_before_frame_N",
            "holds": [{"after_frame": 48, "duration_frames": 24}]}


class SubtitleAvailability(unittest.TestCase):
    def test_retimer_exists(self):
        self.assertIsNotNone(subtitles, "subtitle retiming has not been implemented")


@unittest.skipIf(subtitles is None, "subtitle retimer not yet implemented")
class SubtitleRetimeTests(unittest.TestCase):
    def test_shift_preserves_text_and_does_not_move_preceding_caption(self):
        result = subtitles.retime_srt(SRT, hashlib.sha256(SRT).hexdigest(), TIMELINE)
        self.assertIn("00:00:00,000 --> 00:00:01,500\nFirst line", result)
        self.assertIn("00:00:03,000 --> 00:00:04,000\nSecond line", result)

    def test_event_crossing_a_hold_is_not_silently_split(self):
        raw = b"1\n00:00:01,500 --> 00:00:02,500\nSome speech\n"
        with self.assertRaisesRegex(ValueError, "crosses"):
            subtitles.retime_srt(raw, hashlib.sha256(raw).hexdigest(), TIMELINE)

    def test_nonrepresentable_millisecond_shift_is_rejected(self):
        timeline = {**TIMELINE, "duration_frames": 97,
                    "holds": [{"after_frame": 0, "duration_frames": 1}]}
        with self.assertRaisesRegex(ValueError, "millisecond"):
            subtitles.retime_srt(SRT, hashlib.sha256(SRT).hexdigest(), timeline)

    def test_source_bytes_must_match_the_pin(self):
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            subtitles.retime_srt(SRT, "0" * 64, TIMELINE)

    def test_output_coordinate_space_or_inconsistent_duration_is_rejected(self):
        digest = hashlib.sha256(SRT).hexdigest()
        for altered in ({**TIMELINE, "hold_coordinate_space": "output_frames"},
                        {**TIMELINE, "duration_frames": 119}):
            with self.subTest(timeline=altered), self.assertRaisesRegex(ValueError, "timeline"):
                subtitles.retime_srt(SRT, digest, altered)

    def test_ending_at_boundary_stays_and_starting_there_moves(self):
        raw = ("1\n00:00:01,000 --> 00:00:02,000\nBefore\n\n"
               "2\n00:00:02,000 --> 00:00:03,000\nAfter\n").encode()
        result = subtitles.retime_srt(raw, hashlib.sha256(raw).hexdigest(), TIMELINE)
        self.assertIn("00:00:01,000 --> 00:00:02,000\nBefore", result)
        self.assertIn("00:00:03,000 --> 00:00:04,000\nAfter", result)


if __name__ == "__main__":
    unittest.main()
