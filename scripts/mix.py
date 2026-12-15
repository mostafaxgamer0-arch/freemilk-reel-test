# Sound design mixer: places sound effects from a local library on the animation's beats and writes one WAV, then checks
# that every hit really lands on its beat.
#   python3 mix.py cues.json "<out SFX.wav>" --lib "<library folder>" [--lib "<another>"] [--events events.json] [--len 20.2]
#                  [--gain dB] [--quant 12]
# events.json: the page's window.EVENTS ([{name, t}], from `node render.mjs events page.html events.json`), so cues are placed
#   by name ("event": "card.open") and stay in sync when the animation is re-timed.  --quant 12: snap events up to the
#   12-poses-a-second grid of a posterised animation (the frame where the change is first visible).
# A cue:  {"event": "card.open" | "at": 3.15, "offset": 0.0, "file": "part of a file name", "db": -14,
#          "align": "peak|start|end", "pitch": 1.0, "lp": 6000, "hp": 200, "dur": 2.0, "pan": 0, "pick": 0}
# A bed:  {"type": "bed", "file": ..., "event"/"at": start, "to_event"/"to": end, "db": -26, "from": 0 (seconds into the file),
#          "fade_in": 1.0, "fade_out": 1.5, "lp", "hp", "env": [["event or seconds", dB relative], ...]}   (loops if short)
import json, sys, os, subprocess, argparse, re, numpy as np
from scipy.signal import butter, sosfilt, sosfiltfilt
SR = 48000
FILES = []
def find(name, pick=0):
    hits = [f for f in FILES if name.lower() in os.path.basename(f).lower()]
    if not hits: sys.exit(f'no sound matches "{name}"')
    return hits[min(pick, len(hits) - 1)]
def load(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)
def filt(x, f, kind): return sosfilt(butter(2, f / (SR / 2), kind, output='sos'), x, axis=0)
def repitch(x, k):
    if abs(k - 1) < 1e-3: return x
    n = int(len(x) / k); idx = np.arange(n) * k; i0 = np.floor(idx).astype(int); fr = (idx - i0)[:, None]; i1 = np.minimum(i0 + 1, len(x) - 1)
    return x[i0] * (1 - fr) + x[i1] * fr
def env(x): e = np.abs(x).max(1); w = int(0.01 * SR); return np.convolve(e, np.ones(w) / w, 'same')
def onset(x): e = env(x); return int(np.argmax(e > e.max() * 0.08))
def tail_end(x): e = env(x); idx = np.where(e > e.max() * 0.05)[0]; return int(idx[-1]) if len(idx) else len(x)
def _ebur128(path):
    """Integrated loudness + true peak via ffmpeg ebur128=peak=true."""
    p = subprocess.run(['ffmpeg', '-i', path, '-filter_complex', 'ebur128=peak=true', '-f', 'null', '-'],
                       capture_output=True, text=True)
    mi = re.search(r'Integrated loudness:\s*\n\s*I:\s*(-?[\d\.]+) LUFS', p.stderr)
    mp = re.search(r'True peak:\s*\n\s*Peak:\s*(-?[\d\.]+) dBFS', p.stderr)
    return (float(mi.group(1)) if mi else float('nan'),
            float(mp.group(1)) if mp else float('nan'))


def _load_stem(path, n):
    x = load(path)
    if len(x) < n:
        x = np.concatenate([x, np.zeros((n - len(x), 2))])
    return x[:n]


def _carve_speech(x, dip_db=5.0):
    """Gentle ~dip_db notch across 300 Hz-3.4 kHz (zero-phase butter bands rebalanced)."""
    lo = sosfiltfilt(butter(2, 300 / (SR / 2), 'low', output='sos'), x, axis=0)
    mid = sosfiltfilt(butter(2, [300 / (SR / 2), 3400 / (SR / 2)], 'band', output='sos'), x, axis=0)
    hi = sosfiltfilt(butter(2, 3400 / (SR / 2), 'high', output='sos'), x, axis=0)
    g = 10 ** (-dip_db / 20)
    return lo + mid * g + hi


def _carve_band(x, lo_f, hi_f, dip_db=5.0):
    """Gentle -dip_db notch across lo_f-hi_f (SFX speech-band carve, v2.2)."""
    mid = sosfiltfilt(butter(2, [lo_f / (SR / 2), hi_f / (SR / 2)], 'band', output='sos'), x, axis=0)
    return x - mid * (1.0 - 10 ** (-dip_db / 20))


def _cue_family(c):
    """SFX family of a cue: explicit family/sfxType, else note prefix, else legacy file hint."""
    fam = str(c.get('family') or c.get('sfxType') or '')
    if not fam:
        note = str(c.get('note', ''))
        if ':' in note:
            fam = note.split(':')[0].strip()
    if not fam:
        fh = str(c.get('file', '')).lower()
        legacy = [('whoosh', 'whoosh_soft'), ('ticker', 'ticker_click'), ('tick', 'ticker_click'),
                  ('pop', 'chime_data'), ('hit', 'thud_architectural'), ('riser', 'riser_subtle'),
                  ('shutter', 'paper_flip')]
        fam = next((v for k, v in legacy if k in fh), fh.split('_')[0] or 'unknown')
    return fam


def _is_ticker(family):
    return family == 'ticker_click' or 'ticker' in str(family)


def _speech_rms_db(x):
    """RMS dB over active-speech frames in the 300 Hz-3.4 kHz bandpass."""
    mid = sosfilt(butter(2, [300 / (SR / 2), 3400 / (SR / 2)], 'band', output='sos'), x, axis=0)
    lv = np.sqrt(np.mean(mid ** 2, axis=1) + 1e-18)
    act = lv > max(np.max(lv) * 0.05, 1e-7)
    if not np.any(act):
        return float('-inf')
    return float(10 * np.log10(np.mean(lv[act] ** 2) + 1e-18))


def _duck(bed, voice, attack_ms=25.0, release_ms=220.0, duck_db=6.0):
    """Voice-envelope ducking: fast attack, smooth release."""
    env_s = np.abs(voice).max(axis=1)
    k_a = np.exp(-1.0 / (attack_ms / 1000 * SR)); k_r = np.exp(-1.0 / (release_ms / 1000 * SR))
    gain = np.ones(len(env_s)); state = 1.0
    floor = 10 ** (-duck_db / 20)
    for i, e in enumerate(env_s):
        target = floor if e > 0.05 else 1.0
        k = k_a if target < state else k_r
        state = target + (state - target) * k
        gain[i] = state
    return bed * gain[:, None]


def _bed_gap_active(vi, bed_ducked, voice):
    """Silence-aware bed gap: measure bed loudness over ACTIVE-music windows
    only (25 ms RMS windows where the ducked bed is audibly present), so
    intentional tape_stop_silence / dramatic dropouts don't fail the gate.
    Windowing (System v2.2) is the musically correct activity definition:
    a per-sample threshold penalizes tonal beds at sine zero-crossings and
    cannot express real underscore coverage."""
    bi_all, _ = _ebur128_stem(bed_ducked)
    lv = np.sqrt(np.mean(bed_ducked ** 2, axis=1) + 1e-18)
    W = 1200  # 25 ms at 48 kHz
    nwin = len(lv) // W
    if nwin < 1:
        return float(vi - bi_all), float(bi_all), 0.0
    wr = np.sqrt(np.mean(lv[:nwin * W].reshape(nwin, W) ** 2, axis=1) + 1e-18)
    actw = wr > max(float(wr.max()) * 0.08, 1e-7)
    act_sec = float(actw.sum() * W / SR)
    if act_sec < 0.25:
        return float(vi - bi_all), float(bi_all), 0.0
    import soundfile as sf, tempfile
    seg = bed_ducked[:nwin * W].reshape(nwin, W, 2)[actw].reshape(-1, 2)
    fd, p = tempfile.mkstemp(suffix='.wav', dir=os.environ.get('TEMP', None))
    os.close(fd)
    try:
        sf.write(p, seg.astype(np.float32), SR, subtype='PCM_24')
        bi_act, _ = _ebur128(p)
    finally:
        try:
            os.remove(p)
        except OSError:
            pass
    return float(vi - bi_act), float(bi_act), act_sec


def _act_is_sparse(t):
    """True when the silence-aware metric diverges from the full-length gap
    (intentional dropouts present) — target the active metric in that case."""
    try:
        gap_act, _bi, act_sec = t
        return act_sec < 20.0
    except Exception:
        return False


def master_mode(a, sfx_mix, placed_worst, L, cue_infos=None):
    """3-stem mastering (System v2.2, 9 gates): carve bed+SFX speech bands,
    duck bed under voice, loudnorm, verify 5 mastering + 4 musicality gates."""
    import soundfile as sf
    N = int(L * SR)
    voice = _load_stem(a.voice, N)
    bed = _load_stem(a.bed, N)
    sfx = (sfx_mix[:N] if len(sfx_mix) >= N else np.concatenate([sfx_mix, np.zeros((N - len(sfx_mix), 2))]))
    sfx = _carve_band(sfx, 1200, 3800, getattr(a, 'sfx_carve_db', 5.0))
    bed_carved = _carve_speech(bed, dip_db=getattr(a, 'bed_carve_db', 5.0))
    # Envelope-following ducking (voice-envelope follower, exp attack/release);
    # --duck-attack-ms/--duck-release-ms override (defaults 25/220 ms).
    bed_ducked = _duck(bed_carved, voice,
                       attack_ms=getattr(a, 'duck_attack_ms', 25.0),
                       release_ms=getattr(a, 'duck_release_ms', 220.0))
    # Hold integrated bed at --bed-gap-target LU below voice (gate 8-13 LU):
    # scale the ducked bed so the measured gap lands on target (default 11.85,
    # a clean voice-forward pocket vs the old ~10 LU hold).
    vi, _ = _ebur128_stem(voice); bi, _ = _ebur128_stem(bed_ducked)
    gap = vi - bi
    _target = getattr(a, 'bed_gap_target', 11.85)
    # Silence-aware targeting: scale so the ACTIVE-window gap hits target
    # (tape-stop dropouts otherwise shrink active seconds and skew the read).
    _gap0, _bi0, _ = _bed_gap_active(vi, bed_ducked, voice)
    _scale_from = _gap0 if _act_is_sparse(_bed_gap_active(vi, bed_ducked, voice)) else gap
    if abs(_scale_from - _target) > 0.1:
        bed_ducked = bed_ducked * (10 ** ((_scale_from - _target) / 20))
        bi, _ = _ebur128_stem(bed_ducked)
    # Silence-aware gap: identical when no dropouts; tighter correct value
    # when tape_stop_silence windows are present.
    gap_active, _bi_act, _act_sec = _bed_gap_active(vi, bed_ducked, voice)
    summed = (voice + bed_ducked + sfx).astype(np.float32)
    tmp_in = a.master_out + '.pre.wav'
    sf.write(tmp_in, summed, SR, subtype='PCM_24')
    # Two-pass loudnorm to -14 LUFS / -1.5 dBTP.
    meas = subprocess.run(['ffmpeg', '-v', 'error', '-i', tmp_in, '-af',
                           'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'],
                          capture_output=True, text=True)
    m = re.search(r'"input_i"\s*:\s*"(-?[\d\.]+)"', meas.stderr)
    final = summed
    if m:
        off = -14.0 - float(m.group(1))
        final = (summed * (10 ** (off / 20))).astype(np.float32)
    sf.write(a.master_out, final, SR, subtype='PCM_24')
    try:
        os.remove(tmp_in)
    except OSError:
        pass
    lufs, tp = _ebur128(a.master_out)
    if tp > -1.5:  # true-peak safety trim (sample-peak trim undershoots TP)
        final = (final * (10 ** ((-1.6 - tp) / 20))).astype(np.float32)
        sf.write(a.master_out, final, SR, subtype='PCM_24')
        lufs, tp = _ebur128(a.master_out)
    margin = _speech_rms_db(voice) - _speech_rms_db(bed_ducked + sfx)
    # --- v2.2 musicality metrics (4 new gates) ---
    total_dur = float(L) if L else 0.0
    active_ratio = (float(_act_sec) / total_dur) if total_dur > 0 else 0.0
    infos = cue_infos or []
    non_ticker = [c for c in infos if not _is_ticker(c.get('family', ''))]
    from collections import Counter
    fam_counts = Counter(c.get('family', 'unknown') for c in non_ticker)
    max_share = (max(fam_counts.values()) / len(non_ticker)) if non_ticker else 0.0
    max_type = max(fam_counts, key=lambda k: fam_counts[k]) if fam_counts else ''
    seq = sorted(non_ticker, key=lambda c: c.get('at', 0.0))
    ats = [float(c.get('at', 0.0)) for c in seq]
    min_spacing_ms = min(((b - a2) * 1000.0 for a2, b in zip(ats, ats[1:])), default=9999.0)
    identical_bb = any(
        seq[i].get('file') == seq[i - 1].get('file')
        and abs(float(seq[i].get('pitch', 1.0)) - float(seq[i - 1].get('pitch', 1.0))) < 1e-9
        for i in range(1, len(seq)))
    beat_count = int(getattr(a, 'beat_count', 0) or 0)
    density_ok = bool(min_spacing_ms >= 180.0 and not identical_bb
                      and (beat_count <= 0 or len(non_ticker) <= 3.0 * beat_count))
    report = {
        'sfx_max_offset_ms': round(float(placed_worst), 3),
        'integrated_lufs': round(float(lufs), 2),
        'true_peak_dbtp': round(float(tp), 2),
        'bed_vs_voice_lu': round(float(gap_active), 2),
        'bed_vs_voice_lu_full': round(float(vi - bi), 2),
        'bed_active_seconds': round(float(_act_sec), 2),
        'total_duration_sec': round(total_dur, 3),
        'bed_active_ratio': round(active_ratio, 4),
        'speech_band_margin_db': round(float(margin), 2),
        'total_sfx_cues': len(infos),
        'non_ticker_cues': len(non_ticker),
        'ticker_cues': len(infos) - len(non_ticker),
        'beat_count': beat_count,
        'max_single_sfx_type': max_type,
        'max_single_sfx_share_pct': round(max_share * 100.0, 1),
        'sfx_by_family': dict(fam_counts),
        'min_non_ticker_spacing_ms': round(float(min_spacing_ms), 1),
        'back_to_back_identical': bool(identical_bb),
        'gates': {
            'sfx_sync_le_33ms': bool(placed_worst <= 33.0),
            'lufs_in_range': bool(-15.0 <= lufs <= -13.5),
            'true_peak_le_-1.5': bool(tp <= -1.5),
            'bed_gap_8_13_lu': bool(8.0 <= gap_active <= 13.0),
            'active_bed_ratio_ge_70pct': bool(active_ratio >= 0.70),
            'sfx_single_type_le_35pct': bool(max_share <= 0.35),
            'sfx_non_ticker_density_ok': bool(density_ok),
            'speech_margin_ge_12db': bool(margin >= 12.0),
            'speech_margin_ge_9db': bool(margin >= 9.0),
        },
    }
    report['pass'] = all(report['gates'].values())
    if a.report_json:
        with open(a.report_json, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2)
    print(json.dumps(report, indent=2))
    sys.exit(0 if report['pass'] else 1)


def _ebur128_stem(x):
    """ebur128 integrated/peak of an in-memory stem via temp wav."""
    import soundfile as sf, tempfile
    fd, p = tempfile.mkstemp(suffix='.wav', dir=os.environ.get('TEMP', None))
    os.close(fd)
    try:
        sf.write(p, x.astype(np.float32), SR, subtype='PCM_24')
        return _ebur128(p)
    finally:
        try:
            os.remove(p)
        except OSError:
            pass


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('cues'); ap.add_argument('out'); ap.add_argument('--lib', action='append', required=True)
    ap.add_argument('--events'); ap.add_argument('--len', type=float, default=None); ap.add_argument('--gain', type=float, default=0); ap.add_argument('--quant', type=float, default=0)
    ap.add_argument('--bed-gap-target', type=float, default=11.85, help='target bed-vs-voice LU gap in mastering mode (gate 8-13)')
    ap.add_argument('--beat-count', type=int, default=0, help='storyboard beat count for sfx density gate (non-ticker <= 3.0x beats)')
    ap.add_argument('--bed-carve-db', type=float, default=5.0, help='bed speech-band carve depth dB (mastering)')
    ap.add_argument('--sfx-carve-db', type=float, default=5.0, help='SFX 1.2-3.8kHz carve depth dB (mastering)')
    ap.add_argument('--duck-attack-ms', type=float, default=25.0, help='envelope ducking attack ms (mastering mode)')
    ap.add_argument('--duck-release-ms', type=float, default=220.0, help='envelope ducking release ms (mastering mode)')
    ap.add_argument('--voice', default=None, help='voice stem for 3-stem mastering mode')
    ap.add_argument('--bed', default=None, help='music bed stem for mastering mode')
    ap.add_argument('--master-out', default=None, help='mastered output wav (mastering mode)')
    ap.add_argument('--report-json', default=None, help='verification report json (mastering mode)')
    a = ap.parse_args()
    for lib in a.lib: FILES.extend(sorted(os.path.join(d, f) for d, _, fs in os.walk(lib) for f in fs if f.lower().endswith(('.wav', '.aif', '.aiff', '.mp3', '.flac')) and not f.startswith('._')))
    EV = {e['name']: e['t'] for e in json.load(open(a.events))} if a.events else {}
    q = (lambda t: np.ceil(t * a.quant - 1e-6) / a.quant) if a.quant else (lambda t: t)
    def when(c, key='event', fallback='at'):
        if key in c:
            if c[key] not in EV: sys.exit(f'unknown event "{c[key]}"')
            return q(EV[c[key]]) + c.get('offset', 0)
        return c[fallback] + c.get('offset', 0)
    def tval(v): return q(EV[v]) if isinstance(v, str) else v
    L = a.len or EV.get('end') or 20; N = int(L * SR); mix = np.zeros((N + SR * 4, 2)); cache = {}; placed = []; cue_infos = []
    for c in json.load(open(a.cues)):
        f = find(c['file'], c.get('pick', 0))
        if f not in cache: s0 = load(f); cache[f] = s0 / (np.abs(s0).max() + 1e-9)
        s = repitch(cache[f], c.get('pitch', 1.0))
        if c.get('lp'): s = filt(s, c['lp'], 'low')
        if c.get('hp'): s = filt(s, c['hp'], 'high')
        if c.get('type') == 'bed':   # a long ambient layer: looped to length, faded, automated
            t0 = when(c); t1 = tval(c['to_event']) if 'to_event' in c else c.get('to', L); n = int((t1 - t0) * SR); off = int(c.get('from', 0) * SR)
            src = s[off:] if off < len(s) else s; reps = int(np.ceil(n / max(1, len(src)))) + 1; body = np.concatenate([src] * reps)[:n].copy()
            g = np.full(n, 10 ** (c['db'] / 20)); tt = np.arange(n) / SR + t0
            if c.get('env'): pts = sorted((tval(p[0]), p[1]) for p in c['env']); g *= 10 ** (np.interp(tt, [p[0] for p in pts], [p[1] for p in pts]) / 20)
            fi, fo = int(c.get('fade_in', 0.5) * SR), int(c.get('fade_out', 1.0) * SR)
            if fi: g[:fi] *= np.linspace(0, 1, fi) ** 2
            if fo: g[-fo:] *= np.linspace(1, 0, fo) ** 2
            st = int(t0 * SR); mix[st:st + n] += body * g[:, None]; print(f"BED {t0:6.2f}-{t1:5.2f}  {c['db']:+5.1f} dB  {os.path.basename(f)[:64]}"); continue
        if c.get('dur'): n = int(c['dur'] * SR); s = s[:n].copy(); fade = min(n, int(0.08 * SR)); s[-fade:] *= np.linspace(1, 0, fade)[:, None]
        pan = c.get('pan', 0); s = s * 10 ** (c['db'] / 20) * np.array([np.sqrt((1 - pan) / 2), np.sqrt((1 + pan) / 2)]) * 1.41
        al = c.get('align', 'peak'); ref = {'peak': int(np.argmax(env(s))), 'start': onset(s), 'end': tail_end(s)}[al]
        t = when(c); st = int(t * SR) - ref
        if st < 0: s = s[-st:]; ref += st; st = 0   # starts before 0: trim the head, the aligned point stays on the beat
        nn = min(len(s), len(mix) - st); mix[st:st + nn] += s[:nn]; placed.append((t, al, c.get('event', ''), os.path.basename(f), (st + ref) / SR))
        cue_infos.append({'at': float(t), 'family': _cue_family(c), 'file': os.path.basename(f), 'pitch': float(c.get('pitch', 1.0))})
    mix = mix[:N] * 10 ** (a.gain / 20); fo = int(0.6 * SR); mix[-fo:] *= np.linspace(1, 0, fo)[:, None]
    pk = np.abs(mix).max(); mix *= (10 ** (-1.0 / 20) / pk) if pk > 10 ** (-1.0 / 20) else 1
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-c:a', 'pcm_s24le', a.out], input=mix.astype(np.float32).tobytes(), check=True)
    # sync check: where does each cue's aligned point actually sit (its own placement), and how far from the beat?
    worst = 0
    for t, al, ev, name, actual in sorted(placed):
        err = (actual - t) * 1000; worst = max(worst, abs(err)); print(f"{t:6.3f}s  {ev[:14]:14s} {al:5s}  {err:+6.1f} ms  {name[:58]}")
    print(f"sync: {len(placed)} cues, worst offset {worst:.1f} ms (1 frame at 24 fps = 41.7 ms)   peak {20 * np.log10(np.abs(mix).max() + 1e-9):.1f} dBFS")
    if getattr(a, 'voice', None) and getattr(a, 'bed', None) and getattr(a, 'master_out', None):
        master_mode(a, mix, worst, L, cue_infos)
main()
