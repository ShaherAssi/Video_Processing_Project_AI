from __future__ import annotations
import argparse, os, sys
from typing import List, Optional, Tuple
import pandas as pd
from rich import print
from moviepy.editor import VideoFileClip, ColorClip, CompositeVideoClip, concatenate_videoclips
from .utils import parse_size, has_ffmpeg

def fit_to_size(clip, target_size):
    # Unpack target width & height
    target_w, target_h = target_size
    clip_w, clip_h = clip.size

    # Scale proportionally to fit inside the target size
    scale = min(target_w / clip_w, target_h / clip_h)
    new_w, new_h = int(clip_w * scale), int(clip_h * scale)
    clip = clip.resize((new_w, new_h))

    # Letterbox / pad with black bars if needed
    if (new_w, new_h) != (target_w, target_h):
        x = (target_w - new_w) // 2
        y = (target_h - new_h) // 2
        bg = ColorClip((target_w, target_h), color=(0, 0, 0)).set_duration(clip.duration)
        clip = CompositeVideoClip([bg, clip.set_position((x, y))], size=(target_w, target_h)).set_duration(clip.duration)

    return clip

def pick_clip(row, cat: pd.DataFrame, used_ids: set) -> Optional[pd.Series]:
    def match(df, cond):
        r = df.query(cond) if cond else df
        # prefer unseen
        r = pd.concat([r[~r['clip_id'].isin(used_ids)], r[r['clip_id'].isin(used_ids)]], ignore_index=True)
        return r.head(1)

    if pd.notna(row.get('clip_id_override')) and str(row['clip_id_override']).strip():
        hit = cat[cat['clip_id'] == str(row['clip_id_override']).strip()]
        if not hit.empty: return hit.iloc[0]

    base = cat[cat['action'] == str(row['action']).lower()]
    if base.empty: return None

    tp = str(row.get('tool_pref') or '').lower().strip()
    hp = row.get('hands_pref')
    conds = []
    if tp and hp in (1,2):
        conds.append(f"tool == '{tp}' and hands == {int(hp)}")
    if tp:
        conds.append(f"tool == '{tp}'")
    if hp in (1,2):
        conds.append(f"hands == {int(hp)}")
    conds.append("")  # fallback any

    for c in conds:
        r = match(base, c)
        if not r.empty:
            return r.iloc[0]
    return None

def main():
    # --- NEW: per-step summary logs ---
    messages: list[str] = []
    found_count = 0

    ap = argparse.ArgumentParser()
    ap.add_argument('--catalog', required=True)
    ap.add_argument('--script', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--size', default='1280x720')
    ap.add_argument('--fps', type=int, default=30)
    ap.add_argument('--transition', default='none')  # none | hardcut | crossfade:sec
    ap.add_argument('--overlay', default='none')     # none | simple (requires ImageMagick)
    ap.add_argument('--mute', action='store_true', default=True)
    args = ap.parse_args()

    if not has_ffmpeg():
        print('[red]ffmpeg not found in PATH. Please install it first.'); sys.exit(2)

    W, H = parse_size(args.size)

    cat = pd.read_csv(args.catalog)
    cat['action'] = cat['action'].astype(str).str.lower()
    script = pd.read_csv(args.script)
    total_steps = len(script)

    # normalize prefs
    if 'hands_pref' in script.columns:
        script['hands_pref'] = script['hands_pref'].apply(lambda x: int(x) if pd.notna(x) and str(x).strip() else None)

    used_ids = set()
    picked = []

    for i, row in script.iterrows():
        step_no = int(row.get('step', i+1))
        action  = str(row.get('action', '')).lower()
        device  = str(row.get('device', row.get('location', '')) or '').strip()

        hit = pick_clip(row, cat, used_ids)

        if hit is None:
            messages.append(f"[✗] Step {step_no}: action='{action}' device='{device}' -> No clip found")
            print(f"[yellow]Warning:[/] No clip found for action '{action}' (step {step_no}). Skipping.")
            continue

        # record chosen and avoid reusing if possible
        used_ids.add(hit['clip_id'])
        picked.append((row, hit))
        found_count += 1
        messages.append(f"[✓] Step {step_no}: action='{action}' device='{device}' -> {hit['clip_id']} ({hit['path']})")

    if not picked:
        print('[red]No matching clips. Nothing to render.'); sys.exit(3)

    clips = []
    cf_dur = 0.0
    trans = args.transition
    if trans.startswith('crossfade:'):
        try:
            cf_dur = float(trans.split(':',1)[1])
        except:
            cf_dur = 0.25

    for idx, (row, meta) in enumerate(picked):
        c = VideoFileClip(meta['path'])
        if args.mute:
            c = c.without_audio()
        c = fit_to_size(c, (W,H))

        # Optional overlay (requires ImageMagick); off by default
        if args.overlay == 'simple':
            try:
                # MoviePy v2: TextClip in editor, and set_position is the correct method
                from moviepy.editor import TextClip
                caption = f"Step {int(row.get('step', idx+1))}: {row['action']}\\n{str(row.get('location') or '').strip()}".strip()
                if caption:
                    txt = TextClip(caption, fontsize=36, color='white', stroke_color='black', stroke_width=2, method='caption', size=(int(W*0.9), None))
                    txt = txt.set_position((int(W*0.05), int(H*0.05))).set_duration(c.duration)
                    c = CompositeVideoClip([c, txt]).set_duration(c.duration)
            except Exception as e:
                print(f"[yellow]Overlay disabled (TextClip unavailable): {e}")

        if cf_dur > 0 and idx > 0:
            c = c.crossfadein(cf_dur)
        clips.append(c)

    if cf_dur > 0:
        final = concatenate_videoclips(clips, method='compose', padding=-cf_dur)
    else:
        final = concatenate_videoclips(clips, method='compose')

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    final.write_videofile(args.out, fps=args.fps, codec='libx264', audio_codec='aac', threads=4)
    print(f"[green]Done:[/] {args.out}")

    # --- NEW: print per-step summary at the very end ---
    print("\n========== ACTION LOOKUP SUMMARY ==========")
    for m in messages:
        print(m)
    print(f"\n[=] Found {found_count}/{total_steps} steps.")

if __name__ == '__main__':
    main()
