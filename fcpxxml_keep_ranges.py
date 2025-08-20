#!/usr/bin/env python3
import json, sys
from pathlib import Path
from fractions import Fraction
import xml.etree.ElementTree as ET
import argparse

# ---------- helpers ----------
def fcpx_to_seconds(s):
    # supports "12s" or "123/25s"
    assert s.endswith("s")
    core = s[:-1]
    if "/" in core:
        num, den = core.split("/")
        return float(Fraction(int(num), int(den)))
    return float(core)

def seconds_to_fcpx(sec):
    frac = Fraction(sec).limit_denominator(100000)
    return f"{frac.numerator}s" if frac.denominator == 1 else f"{frac.numerator}/{frac.denominator}s"

def parse_args():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", required=True, help="Input FCPXML (original assembly)")
    ap.add_argument("--highlights", required=True, help="JSON with selected segments (timeline seconds)")
    ap.add_argument("--out", required=True, help="Path for new FCPXML")
    ap.add_argument("--pre", type=float, default=2.0, help="add seconds BEFORE each segment")
    ap.add_argument("--post", type=float, default=3.0, help="add seconds AFTER each segment")
    return ap.parse_args()

# ---------- core ----------
def load_spine(inp_xml):
    tree = ET.parse(inp_xml)
    root = tree.getroot()

    # Namespaces (FCPXML 1.10 usually without prefix, but just in case)
    ns = {"x":"*"}
    # Find resources/asset, project/sequence/spine/asset-clip
    resources = root.find("./resources")
    if resources is None:
        raise RuntimeError("No <resources> found in FCPXML")

    # Build map asset id -> asset element
    assets = {}
    for a in resources.findall("./asset"):
        assets[a.attrib["id"]] = a

    seq = root.find(".//project/sequence")
    if seq is None:
        raise RuntimeError("No <sequence> found in project (expecting one project/sequence)")

    spine = seq.find("./spine")
    if spine is None:
        raise RuntimeError("No <spine> found in sequence")

    # Iterate over asset-clip in original order: offset — position on timeline
    clips = []
    for ac in spine.findall("./asset-clip"):
        ref = ac.attrib["ref"]
        offset = fcpx_to_seconds(ac.attrib.get("offset","0s"))
        start = fcpx_to_seconds(ac.attrib.get("start","0s"))  # offset inside original asset
        dur = fcpx_to_seconds(ac.attrib["duration"])
        clips.append({
            "el": ac,
            "ref": ref,
            "offset": offset,
            "start": start,
            "duration": dur,
            "name": ac.attrib.get("name","")
        })

    # Calculate total timeline duration (by last clip)
    total = 0.0
    for c in clips:
        total = max(total, c["offset"] + c["duration"])

    return tree, root, resources, assets, seq, spine, clips, total

def intersect(a0, a1, b0, b1):
    s = max(a0, b0); e = min(a1, b1)
    return (s, e) if e > s else None

def make_new_sequence(tree, root, resources, assets, old_seq, old_spine, clips, keep_ranges):
    # keep_ranges: list of (start,end) in seconds on timeline
    # Cut only by hits
    new_seq = ET.Element("sequence", old_seq.attrib)
    # reset duration, recalc later
    if "duration" in new_seq.attrib: del new_seq.attrib["duration"]

    new_spine = ET.Element("spine")
    timeline_offset = 0.0
    for (ks, ke) in keep_ranges:
        for c in clips:
            c0 = c["offset"]; c1 = c["offset"] + c["duration"]
            inter = intersect(c0, c1, ks, ke)
            if not inter: 
                continue
            # Slice inside asset:
            k0, k1 = inter
            inner_start = c["start"] + (k0 - c0)
            inner_dur = (k1 - k0)
            # Form new asset-clip
            new_ac = ET.Element("asset-clip", {
                "ref": c["ref"],
                "name": c["name"] or assets[c["ref"]].attrib.get("name","clip"),
                "start": seconds_to_fcpx(inner_start),
                "duration": seconds_to_fcpx(inner_dur),
                "offset": seconds_to_fcpx(timeline_offset),
            })
            new_spine.append(new_ac)
            timeline_offset += inner_dur

    # duration = sum of durations
    new_seq.set("duration", seconds_to_fcpx(timeline_offset))
    new_seq.append(new_spine)

    # Replace old sequence with new one
    parent_proj = old_seq.getparent() if hasattr(old_seq, "getparent") else None
    # xml.etree.ElementTree does not support getparent, so find manually
    proj = root.find(".//project")
    proj.remove(old_seq)
    proj.append(new_seq)
    return tree

def main():
    args = parse_args()
    # 1) read intervals
    segs = json.loads(Path(args.highlights).read_text(encoding="utf-8")).get("segments", [])
    # normalize and extend prefix/postfix
    ranges = []
    for s in segs:
        a = max(0.0, float(s["start"]) - args.pre)
        b = float(s["end"]) + args.post
        if b - a > 0.01:
            ranges.append((a,b))
    # merge overlapping intervals (just in case)
    ranges.sort()
    merged = []
    for rng in ranges:
        if not merged or rng[0] > merged[-1][1]:
            merged.append(list(rng))
        else:
            merged[-1][1] = max(merged[-1][1], rng[1])
    keep_ranges = [tuple(x) for x in merged]

    # 2) parse original timeline
    tree, root, resources, assets, seq, spine, clips, total = load_spine(args.inp)

    # 3) build new sequence
    tree = make_new_sequence(tree, root, resources, assets, seq, spine, clips, keep_ranges)

    # 4) save
    Path(args.out).write_text(ET.tostring(tree.getroot(), encoding="unicode"), encoding="utf-8")
    print(f"Written: {args.out}")

if __name__ == "__main__":
    main()