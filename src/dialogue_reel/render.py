"""Pictures, sound and the final MP4, all made with FFmpeg."""
import hashlib
import json
import os
import shutil
import subprocess
import wave

from .tts import RATE

ENC = ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p']
# AAC encoding adds a fraction of a decibel to the true peak. Normalise this far
# under the ceiling so the finished MP4 still meets the setting.
AAC_PEAK_HEADROOM_DB = 0.4


class RenderError(RuntimeError):
    pass


def need_ffmpeg():
    for tool in ('ffmpeg', 'ffprobe'):
        if not shutil.which(tool):
            raise RenderError(f'{tool} not found: install FFmpeg and make sure it is on your PATH')


def run(cmd, cwd=None):
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if r.returncode:
        raise RenderError(f'ffmpeg failed ({r.returncode}):\n' + r.stderr[-2500:])
    return r.stderr


def _cover(w, h):
    return f'scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}'


def motion_filter(motion, frames, size, fps, zoom):
    """zoompan expressions for a slow, eased Ken Burns move across `frames` frames."""
    w, h = size
    n1 = max(frames - 1, 1)
    p = f'(on/{n1})'
    ease = f'({p}*{p}*(3-2*{p}))'
    centre_x, centre_y = 'iw/2-(iw/zoom/2)', 'ih/2-(ih/zoom/2)'
    if motion == 'zoom_in':
        z, x, y = f'1+{zoom}*{ease}', centre_x, centre_y
    elif motion == 'zoom_out':
        z, x, y = f'1+{zoom}*(1-{ease})', centre_x, centre_y
    elif motion == 'pan_right':
        z, x, y = f'{1 + zoom}', f'(iw-iw/zoom)*{ease}', '(ih-ih/zoom)/2'
    elif motion == 'pan_left':
        z, x, y = f'{1 + zoom}', f'(iw-iw/zoom)*(1-{ease})', '(ih-ih/zoom)/2'
    else:
        raise ValueError(motion)
    # work at twice the output size so the move is smooth rather than steppy
    return (f"{_cover(w * 2, h * 2)},zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={w}x{h}:fps={fps},"
            f'setsar=1,format=yuv420p')


def _seg_key(seg, size, fps, zoom):
    st = os.stat(seg.source)
    raw = json.dumps([os.path.abspath(seg.source), st.st_size, int(st.st_mtime), seg.kind, seg.frames, seg.motion, size, fps, zoom])
    return hashlib.sha1(raw.encode()).hexdigest()[:16]


def render_segment(seg, size, fps, zoom, out):
    w, h = size
    if seg.kind == 'image':
        cmd = ['ffmpeg', '-v', 'error', '-y', '-i', seg.source,
               '-vf', motion_filter(seg.motion, seg.frames, size, fps, zoom), '-frames:v', str(seg.frames)]
    else:
        cmd = ['ffmpeg', '-v', 'error', '-y', '-stream_loop', '-1', '-i', seg.source,
               '-vf', f'{_cover(w, h)},fps={fps},setsar=1,format=yuv420p', '-frames:v', str(seg.frames), '-an']
    run(cmd + ENC + ['-r', str(fps), out])


def render_video(plan, size, zoom, build_dir, log=print):
    seg_dir = os.path.join(build_dir, 'segments')
    os.makedirs(seg_dir, exist_ok=True)
    files = []
    for i, seg in enumerate(plan.segments):
        out = os.path.join(seg_dir, _seg_key(seg, size, plan.fps, zoom) + '.mp4')
        if not os.path.exists(out):
            log(f'  picture {i + 1}/{len(plan.segments)}: {os.path.basename(seg.source)} ({seg.frames / plan.fps:.1f}s, {seg.motion if seg.kind == "image" else "video"})')
            render_segment(seg, size, plan.fps, zoom, out + '.tmp.mp4')
            os.replace(out + '.tmp.mp4', out)
        files.append(out)
    lst = os.path.join(build_dir, 'segments.txt')
    with open(lst, 'w', encoding='utf-8') as f:
        for p in files:
            # The concat demuxer quotes paths with single quotes.
            quoted = os.path.abspath(p).replace("'", "'\\''")
            f.write(f"file '{quoted}'\n")
    video = os.path.join(build_dir, 'video.mp4')
    run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', video])
    return video


def build_voice_track(cues, speeches, total, out):
    """Place each line's audio at its exact start time in one mono WAV.

    Writing forwards and hoping the next line starts later drifts when a clip
    is longer than the gap, or when rounding puts the next start a few samples
    early. This lays each clip into a buffer at its sample, so a later line
    stays on time even if the previous one runs long.
    """
    total_samples = max(0, int(round(total * RATE)))
    buf = bytearray(total_samples * 2)
    for cue, sp in zip(cues, speeches):
        start = int(round(cue.start * RATE))
        with wave.open(sp.wav, 'rb') as r:
            if r.getframerate() != RATE or r.getnchannels() != 1 or r.getsampwidth() != 2:
                raise RenderError(f'{sp.wav} is not 48 kHz mono 16-bit')
            data = r.readframes(r.getnframes())
        if start < 0:
            data = data[(-start) * 2:]
            start = 0
        if start >= total_samples or not data:
            continue
        data = data[: (total_samples - start) * 2]
        end = start + len(data) // 2
        buf[start * 2:end * 2] = data
    with wave.open(out, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(bytes(buf))
    return out


def mix_audio(voice, music, total, music_volume, duck, build_dir):
    mix = os.path.join(build_dir, 'mix.wav')
    if music:
        fade_out = max(total - 3, 0)
        m = (f'[1:a]aresample={RATE},aformat=channel_layouts=stereo,atrim=0:{total:.3f},asetpts=PTS-STARTPTS,'
             f'volume={music_volume},afade=t=in:d=1.5,afade=t=out:st={fade_out:.3f}:d=3[m];'
             f'[0:a]aformat=channel_layouts=stereo,asplit=2[v][sc];')
        if duck:
            m += '[m][sc]sidechaincompress=threshold=0.02:ratio=8:attack=30:release=500[md];[v][md]'
        else:
            m += '[sc]anullsink;[v][m]'
        m += 'amix=inputs=2:normalize=0:duration=first[mx]'
        run(['ffmpeg', '-v', 'error', '-y', '-i', voice, '-stream_loop', '-1', '-i', music,
             '-filter_complex', m, '-map', '[mx]', '-ar', str(RATE), mix])
    else:
        run(['ffmpeg', '-v', 'error', '-y', '-i', voice, '-af', 'aformat=channel_layouts=stereo', '-ar', str(RATE), mix])
    return mix


def loudnorm(src, out, target=-14.0, true_peak=-1.5):
    """Two-pass EBU R128 loudness normalisation."""
    base = f'loudnorm=I={target}:TP={true_peak}:LRA=11'
    err = run(['ffmpeg', '-hide_banner', '-i', src, '-af', base + ':print_format=json', '-f', 'null', '-'])
    j = json.loads(err[err.rindex('{'):err.rindex('}') + 1])
    if j['input_i'] in ('-inf', 'inf') or float(j['input_i']) <= -70:
        # silent (for example --voices offline with no music): nothing to normalise
        run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-ar', str(RATE), out])
        return out
    second = (f"{base}:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:"
              f"measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
    run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-af', second + f',aresample={RATE}', '-ar', str(RATE), out])
    return out


def mux(video, audio, out, ass_path=None):
    vf = []
    cwd = None
    if ass_path:
        # run from the captions folder so the filter needs no path escaping
        cwd = os.path.dirname(os.path.abspath(ass_path))
        vf = ['-vf', f'subtitles={os.path.basename(ass_path)}']
    os.makedirs(os.path.dirname(os.path.abspath(out)) or '.', exist_ok=True)
    tmp = os.path.abspath(out) + '.part.mp4'
    run(['ffmpeg', '-v', 'error', '-y', '-i', os.path.abspath(video), '-i', os.path.abspath(audio)] + vf +
        ['-map', '0:v', '-map', '1:a', '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p',
         '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-shortest', tmp], cwd=cwd)
    os.replace(tmp, out)
    return out


def measure_loudness(path):
    err = run(['ffmpeg', '-hide_banner', '-i', path, '-af', 'ebur128=peak=true', '-f', 'null', '-'])
    s = err[err.rindex('Summary'):]
    import re
    i = re.search(r'I:\s+(-?[\d.]+|-inf) LUFS', s)
    p = re.search(r'Peak:\s+(-?[\d.]+|-inf) dBFS', s)
    return (float(i.group(1)) if i else None, float(p.group(1)) if p else None)


def probe_duration(path):
    out = subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path])
    return float(out)
