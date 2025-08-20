# Final Cut Pro Highlights Extractor

This tool automates the extraction of highlight segments from Final Cut Pro timelines by leveraging transcript timecodes and large language models (LLMs). It generates JSON segments suitable for creating concise highlights reels.

## Usage

The following example command processes a Final Cut Pro XML project and a JSON file containing highlight ranges, then outputs a trimmed XML with extended context around each highlight:

```
python3 fcpxxml_keep_ranges.py --in project.fcpxmld/Info.fcpxml --highlights project.json --out trimmed.fcpxml --pre 2 --post 3
```

- `--in`: Input FCPXML file.
- `--highlights`: JSON file with highlight segments.
- `--out`: Output trimmed FCPXML file.
- `--pre` and `--post`: Seconds of context to include before and after each highlight.

## LLM Prompt Template

Use the following prompt template to guide the LLM in selecting interesting, self-contained highlight segments from a transcript with precise timeline timecodes:

```
You are an editor. Given a transcript with precise timeline timecodes (in seconds, relative to 00:00 of the timeline),
select the most interesting, self-contained moments suitable for a highlights reel.

Rules:
- Return STRICT JSON: {"segments":[{"start":float,"end":float,"title":string,"reason":string}]}
- "start"/"end" are timeline seconds (not per-clip), non-overlapping, 7–180s each, ordered ASC.
- Prefer clear topic shifts, strong claims, punchlines, Q&A peaks, and high information density.
- Avoid partial sentences at boundaries; snap to the nearest sentence boundary within ±1s.

Transcript:
[0.00 - 6.52] (intro music)
[6.52 - 22.10] Добро пожаловать...
[22.10 - 45.35] Сегодня обсудим...
...
```