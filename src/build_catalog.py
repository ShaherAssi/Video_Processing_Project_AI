from __future__ import annotations
import argparse, os, sys
import pandas as pd
from rich import print
from moviepy import VideoFileClip
from .utils import parse_from_filename

def iter_video_files(root: str):
    exts = {'.mp4', '.mov', '.m4v', '.avi', '.mkv', '.MP4', '.MOV', '.M4V'}
    for dirpath, _, files in os.walk(root):
        for f in files:
            if os.path.splitext(f)[1] in exts:
                yield os.path.join(dirpath, f)

def maybe_read_sidecar(root: str) -> pd.DataFrame:
    candidates = [
        os.path.join(root, 'clips_metadata.csv'),
        os.path.join(os.path.dirname(root), 'clips_metadata.csv'),
        os.path.join('data', 'clips_metadata.csv'),
    ]
    for c in candidates:
        if os.path.exists(c):
            df = pd.read_csv(c)
            return df
    return pd.DataFrame(columns=['filename','action','tool','hands','notes'])

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--clips-root', required=True)
    ap.add_argument('--out', default='data/catalog.csv')
    args = ap.parse_args()

    sidecar = maybe_read_sidecar(args.clips_root)
    sidecar_map = {}
    if not sidecar.empty:
        for _, r in sidecar.iterrows():
            sidecar_map[(str(r.get('action','')).lower().strip(), os.path.basename(str(r['filename'])).lower().strip())] = {
                'action': str(r.get('action', '')).lower(),
                'tool': str(r.get('tool', '')).lower(),
                'hands': int(r['hands']) if pd.notna(r.get('hands')) and str(r['hands']).strip() else None,
            }
            

    rows = []
    for path in iter_video_files(args.clips_root):
        meta = parse_from_filename(path)
        # override with sidecar if available

        action_key = os.path.basename(os.path.dirname(path)).lower().strip()
        file_key   = os.path.basename(path).lower().strip()
        key = (action_key, file_key)

        if key in sidecar_map:
            m = sidecar_map[key]
            if m['action']: meta.action = m['action']; meta.source_meta = 'csv'
            if m['tool']: meta.tool = m['tool']; meta.source_meta = 'csv'
            if m['hands']: meta.hands = m['hands']; meta.source_meta = 'csv'
        try:
            with VideoFileClip(path) as clip:
                duration = clip.duration
                fps = clip.fps
                w, h = clip.size
        except Exception as e:
            print(f"[yellow]Warn:[/] Could not probe {path}: {e}")
            duration, fps, (w, h) = None, None, (None, None)
        rows.append({
            'clip_id': os.path.splitext(os.path.basename(path))[0],
            'path': path,
            'action': meta.action,
            'tool': meta.tool,
            'hands': meta.hands,
            'duration': duration,
            'fps': fps,
            'width': w,
            'height': h,
            'source_meta': meta.source_meta,
        })

    df = pd.DataFrame(rows)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    df.to_csv(args.out, index=False)
    print(f"[green]Wrote catalog:[/] {args.out} | {len(df)} rows")

if __name__ == '__main__':
    main()
