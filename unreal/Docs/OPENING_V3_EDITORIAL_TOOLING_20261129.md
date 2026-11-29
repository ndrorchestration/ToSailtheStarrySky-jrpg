# Opening V3 — private editorial timing tools

**Status: source and offline review only.** No Unreal sequence, gameplay handoff,
native render, human accessibility review, or creator approval is established
by these tools. The existing V1 and V2 materials remain unchanged.

The current candidate builds on draft PR #896 and dependency correction #898.
The recovered V2 source manifest is 1,776 frames at 24 fps, SHA-256
`69444c3144fcd853bc3fe29b07fcffe89649c49450e988f2dfd8eea7804265bb`.
Its narration aside from the creator-specified final thought remains draft.
Voice-recording identity, alignment, casting and rights require verification.
The source metadata includes private paths; do not publish the recovered manifest
or generated candidate to this public repository.

`opening_timeline_retime.py` compiles the proposed shot plan against exact
source bytes. It retains the existing voice copy, mode, recording hashes and
window lengths; it rejects a hold inside a voice window, invalid shot coverage,
missing voice identity, unsupported timed tracks and existing output files.
Its JSON pins and describes the source; it does **not** inspect audio files or
render audio. It carries non-timed source metadata separately, unretimed.

`opening_v3_editorial_plan.json` is one **provisional** 2,184-frame (91-second)
experiment, not a duration requirement. It adds four holds at source-frame
boundaries 480, 912, 1200 and 1416. `after_frame=N` means the half-open
boundary immediately **before** source frame N; hold inputs are always in the
original coordinate space. Generated `hold_intervals_output` shows their new
positions. Shot and voice windows use output frames. Future adjustments should
start from the pinned V2 source, not retime an already-retimed output.

`opening_subtitle_retime.py` applies the same holds to a separately hash-pinned
SRT. It preserves text, rejects events crossing a hold, and rejects changes that
cannot be represented exactly in SRT milliseconds. Captions are derived from
the earlier estimated timing; a person must check them against the actual audio.
Sound and music events are not retimed by these tools. In particular, an older
mixed track has a staff sound spanning the last hold; it needs a stem-based mix,
not a claim of a finished sound design.

Example, with private source, caption and output paths supplied separately:

```sh
python3 unreal/Tools/opening_timeline_retime.py --source PRIVATE_V2.json \
  --source-sha256 EXPECTED_SOURCE_SHA256 \
  --plan unreal/Tools/opening_v3_editorial_plan.json --output PRIVATE_V3.json
python3 unreal/Tools/opening_subtitle_retime.py --source PRIVATE_V2.srt \
  --source-sha256 EXPECTED_SUBTITLE_SHA256 --timeline PRIVATE_V3.json \
  --timeline-sha256 EXPECTED_TIMELINE_SHA256 --output PRIVATE_V3.srt
```

Next native work depends on the real V3 stage, verified camera anchors and
voice assets, owner/resource admission, and a versioned sequencer/clock contract.
The existing opening director expects an 86-second sequence and opens the
Prelude map; using the 91-second candidate with that director is not supported.
Normal completion, skip, pause and failure must be checked against the same
verified gameplay state in native PIE before any handoff is described as
seamless. Terrain collision, lighting, audio and creator visual acceptance have
independent gates. Follow the current queue and DemiJoule admission rules.
