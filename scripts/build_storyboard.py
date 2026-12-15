#!/usr/bin/env python3
"""Generate a self-contained, zero-render visual storyboard.html from storyboard.json.

Color coding follows the motion-craft storyboard contract:
- Blue   : Voiceover lines + word anchors
- Yellow : Camera move, hero 3D/2D subject, running device state, what moves
- Green  : Exact transition / shape morph into the next shot
- Purple : Music state + SFX cues

Usage:
  python scripts/build_storyboard.py --storyboard work/<slug>/storyboard.json \
      --out work/<slug>/storyboard.html [--audio voice.wav]
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Any

REQUIRED_SHOT_FIELDS = (
    "id",
    "act",
    "startSec",
    "endSec",
    "stage",
    "accent",
    "kicker",
    "headline",
    "voLines",
    "cameraMove",
    "heroSubject",
    "whatMoves",
    "transitionOut",
    "musicState",
    "sfxCues",
)


def validate_storyboard(data: dict[str, Any]) -> None:
    if not isinstance(data.get("shots"), list) or not data["shots"]:
        raise ValueError("storyboard.json must contain a non-empty 'shots' list.")
    for idx, shot in enumerate(data["shots"], start=1):
        missing = [k for k in REQUIRED_SHOT_FIELDS if k not in shot]
        if missing:
            raise ValueError(f"Shot #{idx} ({shot.get('id', '?')}) missing required fields: {missing}")
        if float(shot["endSec"]) <= float(shot["startSec"]):
            raise ValueError(f"Shot #{idx} ({shot['id']}) has endSec <= startSec.")


def esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def render_wireframe_svg(shot: dict[str, Any]) -> str:
    is_dark = str(shot.get("stage", "dark")).lower() == "dark"
    bg = "#0B0D0C" if is_dark else "#F6F7F5"
    fg = "#F6F7F5" if is_dark else "#0B0D0C"
    muted = "rgba(246,247,245,0.45)" if is_dark else "rgba(11,13,12,0.45)"
    grid = "rgba(255,255,255,0.08)" if is_dark else "rgba(0,0,0,0.08)"
    accent = esc(shot.get("accent", "#0D7A5F"))
    kicker = esc(str(shot.get("kicker", ""))[:34])
    headline = esc(str(shot.get("headline", ""))[:26])
    sub = esc(str(shot.get("sub", ""))[:36])
    subject = esc(str(shot.get("heroSubject", ""))[:28])
    device = esc(str(shot.get("runningDeviceState", ""))[:30])

    return f"""
    <svg viewBox="0 0 270 480" width="216" height="384" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Shot {esc(shot['id'])} wireframe">
      <rect width="270" height="480" rx="18" fill="{bg}" stroke="{grid}" stroke-width="2"/>
      <line x1="0" y1="120" x2="270" y2="120" stroke="{grid}" stroke-dasharray="4 4"/>
      <line x1="0" y1="240" x2="270" y2="240" stroke="{grid}" stroke-dasharray="4 4"/>
      <line x1="0" y1="360" x2="270" y2="360" stroke="{grid}" stroke-dasharray="4 4"/>
      <line x1="90" y1="0" x2="90" y2="480" stroke="{grid}" stroke-dasharray="4 4"/>
      <line x1="180" y1="0" x2="180" y2="480" stroke="{grid}" stroke-dasharray="4 4"/>
      <rect x="20" y="54" width="230" height="352" rx="10" fill="none" stroke="{accent}" stroke-opacity="0.35" stroke-dasharray="6 4"/>
      <rect x="14" y="62" width="4" height="336" rx="2" fill="{accent}" fill-opacity="0.8"/>
      <rect x="30" y="66" width="210" height="24" rx="12" fill="{accent}" fill-opacity="0.16" stroke="{accent}" stroke-opacity="0.5"/>
      <text x="135" y="82" text-anchor="middle" fill="{fg}" font-size="10" font-family="system-ui,sans-serif" font-weight="600">{device or 'RUNNING DEVICE'}</text>
      <text x="135" y="124" text-anchor="middle" fill="{accent}" font-size="10" font-family="system-ui,sans-serif" font-weight="700" letter-spacing="1.2">{kicker}</text>
      <text x="135" y="160" text-anchor="middle" fill="{fg}" font-size="18" font-family="system-ui,sans-serif" font-weight="800">{headline}</text>
      <text x="135" y="182" text-anchor="middle" fill="{muted}" font-size="11" font-family="system-ui,sans-serif">{sub}</text>
      <rect x="42" y="206" width="186" height="148" rx="14" fill="{accent}" fill-opacity="0.10" stroke="{accent}" stroke-width="1.5"/>
      <circle cx="135" cy="268" r="28" fill="{accent}" fill-opacity="0.22" stroke="{accent}" stroke-width="1.5"/>
      <text x="135" y="272" text-anchor="middle" fill="{fg}" font-size="10" font-family="system-ui,sans-serif" font-weight="700">HERO VISUAL</text>
      <text x="135" y="330" text-anchor="middle" fill="{fg}" font-size="11" font-family="system-ui,sans-serif" font-weight="600">{subject}</text>
      <text x="135" y="438" text-anchor="middle" fill="{muted}" font-size="10" font-family="system-ui,sans-serif">9:16 SAFE ZONE PREVIEW (NO RENDER)</text>
    </svg>
    """


def render_html(data: dict[str, Any], audio_src: str | None) -> str:
    title = esc(data.get("title", "Untitled Reel Storyboard"))
    slug = esc(data.get("slug", "reel"))
    thesis = esc(data.get("thesis", ""))
    running_device = esc(data.get("runningDevice", "None specified"))
    visual_world = esc(data.get("visualWorld", ""))
    ending_cta = esc(data.get("endingCta", ""))
    neuro_status = esc(data.get("neuroCopyStatus", "Pending verification"))
    ml = data.get("motionLanguage") or {}
    motion_html = ""
    if ml:
        spring = ml.get("springConfig", {})
        spring_str = (
            f"stiffness {spring.get('stiffness')}, damping {spring.get('damping')}, "
            f"mass {spring.get('mass')} — {esc(spring.get('note', ''))}"
            if isinstance(spring, dict) else esc(str(spring))
        )
        trans = ", ".join(str(x) for x in ml.get("transitionFamily", []))
        restraint = "; ".join(str(x) for x in ml.get("restraintList", []))
        motion_html = f"""
        <div class="meta-grid">
          <div class="meta-box"><strong>Motion Language · Tone</strong>{esc(ml.get('toneAxis', '—'))}<br/>enter {esc(ml.get('enterEase', ''))} · exit {esc(ml.get('exitEase', ''))}</div>
          <div class="meta-box"><strong>Spring / Units</strong>{spring_str}<br/>base {esc(ml.get('baseUnitMs', ''))}ms · stagger {esc(ml.get('staggerMs', ''))}ms · holdMin {esc(ml.get('holdMinSec', ''))}s</div>
          <div class="meta-box"><strong>Transitions (max 2 families)</strong>{esc(trans)}</div>
          <div class="meta-box"><strong>Restraint List</strong>{esc(restraint)}</div>
        </div>
        """
    shots = data["shots"]
    total_sec = max(float(s["endSec"]) for s in shots)

    audio_block = ""
    if audio_src:
        audio_block = f"""
        <div class="audio-bar">
          <strong>Voice Preview:</strong>
          <audio id="voAudio" controls preload="metadata" src="{esc(audio_src)}"></audio>
          <span id="audioStatus" class="muted">Click any shot's Play button to audition its timing.</span>
        </div>
        """

    cards_html: list[str] = []
    for idx, shot in enumerate(shots, start=1):
        start_s = float(shot["startSec"])
        end_s = float(shot["endSec"])
        dur_s = round(end_s - start_s, 2)
        vo_lines = shot.get("voLines", [])
        if isinstance(vo_lines, str):
            vo_lines = [vo_lines]
        vo_html = "<br/>".join(f"&ldquo;{esc(line)}&rdquo;" for line in vo_lines)
        anchors = shot.get("wordAnchors", [])
        anchor_html = ""
        if anchors:
            pills = " ".join(f'<span class="pill">{esc(a)}</span>' for a in anchors)
            anchor_html = f'<div class="anchors"><strong>Anchors:</strong> {pills}</div>'
        sfx = shot.get("sfxCues", [])
        sfx_str = ", ".join(str(x) for x in sfx) if isinstance(sfx, list) else str(sfx)
        # Engineering fields (motion-language spec): camera / 3D objects / layers / safe zones / sub-beats
        cam = shot.get("camera") or {}
        cam_str = ""
        if cam:
            cam_str = (
                f"from {cam.get('fromPos')} → to {cam.get('toPos')} · lookAt {cam.get('lookAt')} · fov {cam.get('fov')}"
            )
        layers = shot.get("layers") or {}
        layers_str = ""
        if layers:
            layers_str = (
                f"hero: {layers.get('hero', '—')} · support: {layers.get('support', '—')} · texture: {layers.get('texture', '—')}"
            )
        zones = shot.get("safeZoneBands") or {}
        zones_str = ""
        if zones:
            zones_str = (
                f"headline {zones.get('headlineY')} · focal3D {zones.get('focal3DY')} · citation {zones.get('citationY')}"
            )
        subs = shot.get("subBeats") or []
        subs_html = ""
        if subs:
            items = "<br/>".join(
                f"@{esc(s.get('atSec'))}s &ldquo;{esc(s.get('word'))}&rdquo; — {esc(s.get('action'))}"
                for s in subs if isinstance(s, dict)
            )
            subs_html = f'<div style="margin-top:6px"><strong>Sub-beats (word-locked):</strong><br/>{items}</div>'
        eng_html = ""
        if cam_str or shot.get("threeJsObjects") or layers_str or zones_str or subs:
            eng_html = f"""
              <div class="track track-eng">
                <div class="track-label">ENGINEERING · CAMERA / 3D OBJECTS / LAYERS / SAFE ZONES / SUB-BEATS</div>
                <div class="track-content">
                  <div><strong>Camera:</strong> {esc(cam_str or '—')}</div>
                  <div><strong>3D Objects:</strong> {esc(shot.get('threeJsObjects', '—'))}</div>
                  <div><strong>Layers:</strong> {esc(layers_str or '—')}</div>
                  <div><strong>Safe Zones (px @1080x1920):</strong> {esc(zones_str or '—')}</div>
                  {subs_html}
                </div>
              </div>
            """
        play_btn = (
            f'<button class="play-btn" onclick="playSegment({start_s:.3f}, {end_s:.3f}, {idx})">Play {start_s:.2f}s–{end_s:.2f}s</button>'
            if audio_src
            else ""
        )

        cards_html.append(f"""
        <article class="shot-card" data-shot="{idx}">
          <div class="shot-header">
            <div>
              <span class="badge act">{esc(shot['act'])}</span>
              <span class="badge id">Shot {idx:02d} · {esc(shot['id'])}</span>
              <span class="badge time">{start_s:.2f}s → {end_s:.2f}s ({dur_s:.2f}s)</span>
              <span class="badge stage">{esc(shot['stage']).upper()}</span>
            </div>
            {play_btn}
          </div>
          <div class="shot-body">
            <div class="wireframe">{render_wireframe_svg(shot)}</div>
            <div class="tracks">
              <div class="track track-blue">
                <div class="track-label">BLUE · VOICEOVER &amp; WORD ANCHORS</div>
                <div class="track-content">{vo_html}{anchor_html}</div>
              </div>
              <div class="track track-yellow">
                <div class="track-label">YELLOW · WHAT MOVES (CAMERA + HERO SUBJECT + RUNNING DEVICE)</div>
                <div class="track-content">
                  <div><strong>Hero Subject:</strong> {esc(shot['heroSubject'])}</div>
                  <div><strong>Camera Move:</strong> {esc(shot['cameraMove'])}</div>
                  <div><strong>Motion:</strong> {esc(shot['whatMoves'])}</div>
                  <div><strong>Running Device:</strong> {esc(shot.get('runningDeviceState', '—'))}</div>
                </div>
              </div>
              <div class="track track-green">
                <div class="track-label">GREEN · HOW THIS SHOT BECOMES THE NEXT</div>
                <div class="track-content">{esc(shot['transitionOut'])}</div>
              </div>
              {eng_html}
              <div class="track track-purple">
                <div class="track-label">PURPLE · MUSIC ARC &amp; SFX CUES</div>
                <div class="track-content">
                  <div><strong>Music:</strong> {esc(shot['musicState'])}</div>
                  <div><strong>SFX:</strong> {esc(sfx_str or 'None')}</div>
                </div>
              </div>
            </div>
          </div>
        </article>
        """)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title} — Storyboard</title>
  <style>
    :root {{
      --bg: #0f1115; --card: #171a21; --border: #272c38; --text: #eef1f6; --muted: #98a2b3;
      --blue-bg: rgba(59,130,246,.12); --blue-bd: #3b82f6;
      --yellow-bg: rgba(245,158,11,.12); --yellow-bd: #f59e0b;
      --green-bg: rgba(16,185,129,.12); --green-bd: #10b981;
      --purple-bg: rgba(168,85,247,.12); --purple-bd: #a855f7;
      --eng-bg: rgba(236,72,153,.12); --eng-bd: #ec4899;
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; background: var(--bg); color: var(--text); line-height: 1.45; }}
    .wrap {{ max-width: 1180px; margin: 0 auto; padding: 28px 20px 64px; }}
    .hero {{ background: var(--card); border: 1px solid var(--border); border-radius: 16px; padding: 22px 24px; margin-bottom: 20px; }}
    .hero h1 {{ margin: 0 0 6px; font-size: 26px; }}
    .meta-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; margin-top: 14px; }}
    .meta-box {{ background: rgba(255,255,255,.03); border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px; font-size: 13px; }}
    .meta-box strong {{ display: block; color: var(--muted); font-size: 11px; text-transform: uppercase; letter-spacing: .06em; margin-bottom: 3px; }}
    .legend {{ display: flex; flex-wrap: wrap; gap: 10px; margin: 14px 0 0; font-size: 12px; }}
    .legend span {{ padding: 4px 10px; border-radius: 999px; border: 1px solid var(--border); }}
    .audio-bar {{ display: flex; flex-wrap: wrap; align-items: center; gap: 12px; background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 12px 16px; margin-bottom: 20px; position: sticky; top: 10px; z-index: 10; }}
    .shot-card {{ background: var(--card); border: 1px solid var(--border); border-radius: 16px; padding: 18px; margin-bottom: 18px; }}
    .shot-header {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 14px; }}
    .badge {{ display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 12px; font-weight: 600; margin-right: 6px; background: rgba(255,255,255,.07); }}
    .badge.act {{ background: #2563eb; color: #fff; }}
    .play-btn {{ background: #10b981; color: #062118; border: 0; border-radius: 8px; padding: 6px 12px; font-weight: 700; cursor: pointer; font-size: 12px; }}
    .shot-body {{ display: grid; grid-template-columns: 224px 1fr; gap: 18px; align-items: start; }}
    .wireframe {{ display: flex; justify-content: center; }}
    .tracks {{ display: grid; gap: 10px; }}
    .track {{ border-radius: 10px; padding: 10px 12px; border-left: 4px solid; font-size: 14px; }}
    .track-blue {{ background: var(--blue-bg); border-color: var(--blue-bd); }}
    .track-yellow {{ background: var(--yellow-bg); border-color: var(--yellow-bd); }}
    .track-green {{ background: var(--green-bg); border-color: var(--green-bd); }}
    .track-purple {{ background: var(--purple-bg); border-color: var(--purple-bd); }}
    .track-eng {{ background: var(--eng-bg); border-color: var(--eng-bd); }}
    .track-label {{ font-size: 11px; font-weight: 800; letter-spacing: .06em; opacity: .85; margin-bottom: 4px; }}
    .anchors {{ margin-top: 6px; font-size: 12px; }}
    .pill {{ display: inline-block; padding: 1px 7px; border-radius: 999px; background: rgba(255,255,255,.12); margin-right: 4px; }}
    .muted {{ color: var(--muted); font-size: 12px; }}
    @media (max-width: 780px) {{ .shot-body {{ grid-template-columns: 1fr; }} }}
  </style>
</head>
<body>
  <div class="wrap">
    <section class="hero">
      <h1>{title} <span class="muted">({slug} · {len(shots)} shots · {total_sec:.2f}s · ZERO-RENDER SIGN-OFF)</span></h1>
      <div>{thesis}</div>
      <div class="meta-grid">
        <div class="meta-box"><strong>Visual World</strong>{visual_world or 'Custom per brief'}</div>
        <div class="meta-box"><strong>Running Device</strong>{running_device}</div>
        <div class="meta-box"><strong>Ending / CTA</strong>{ending_cta or '—'}</div>
        <div class="meta-box"><strong>Neuro-Copy Gate</strong>{neuro_status}</div>
      </div>
      <div class="legend">
        <span style="border-color:var(--blue-bd)">Blue = Voiceover &amp; Word Anchors</span>
        <span style="border-color:var(--yellow-bd)">Yellow = Camera, Hero Subject &amp; Motion</span>
        <span style="border-color:var(--green-bd)">Green = How This Shot Becomes The Next</span>
        <span style="border-color:var(--eng-bd)">Pink = Engineering (camera / 3D / layers / safe zones / sub-beats)</span>
        <span style="border-color:var(--purple-bd)">Purple = Music Arc &amp; SFX Cues</span>
      </div>
      {motion_html}
    </section>
    {audio_block}
    {''.join(cards_html)}
  </div>
  <script>
    let stopAt = null;
    function playSegment(start, end, shotIdx) {{
      const a = document.getElementById('voAudio');
      if (!a) return;
      stopAt = end;
      a.currentTime = start;
      a.play();
      const st = document.getElementById('audioStatus');
      if (st) st.textContent = 'Playing Shot ' + shotIdx + ' (' + start.toFixed(2) + 's → ' + end.toFixed(2) + 's)';
    }}
    const a = document.getElementById('voAudio');
    if (a) {{
      a.addEventListener('timeupdate', () => {{
        if (stopAt !== null && a.currentTime >= stopAt) {{
          a.pause();
          stopAt = null;
        }}
      }});
    }}
  </script>
</body>
</html>
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--storyboard", type=Path, required=True, help="Path to storyboard.json")
    ap.add_argument("--out", type=Path, required=True, help="Output storyboard.html path")
    ap.add_argument("--audio", type=str, default=None, help="Optional relative path or URL to voice.wav for inline preview")
    args = ap.parse_args()

    data = json.loads(args.storyboard.read_text(encoding="utf-8-sig"))
    validate_storyboard(data)

    # Phase-3 math/timing gate (exit non-zero on any failure).
    import subprocess as _sp
    import sys as _sys
    from pathlib import Path as _P

    _here = _P(__file__).resolve().parent
    _sb_dir = args.storyboard.resolve().parent
    _vj, _sc = _sb_dir / "voice.json", _sb_dir / "script.txt"
    if _vj.exists() and _sc.exists():
        _r = _sp.run([_sys.executable, str(_here / "validate_storyboard.py"),
                      "--storyboard", str(args.storyboard),
                      "--voice-json", str(_vj), "--script", str(_sc)],
                     capture_output=True, text=True, encoding="utf-8")
        print(_r.stdout)
        if _r.returncode != 0:
            print(_r.stderr, file=_sys.stderr)
            _sys.exit(1)
    out_html = render_html(data, args.audio)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(out_html, encoding="utf-8")
    print(json.dumps({
        "status": "OK",
        "out": str(args.out),
        "shots": len(data["shots"]),
        "duration_sec": round(max(float(s["endSec"]) for s in data["shots"]), 3),
        "bytes": args.out.stat().st_size,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
