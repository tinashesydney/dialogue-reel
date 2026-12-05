"""Command line: dialogue-reel check | build | voices."""
import argparse
import json
import os
import sys
import time

from . import __version__
from .captions import build_captions, to_ass, to_srt
from .config import ASPECTS, ConfigError, load_project
from .plan import build_plan
from .script import ScriptError, load_script, speakers
from .render import AAC_PEAK_HEADROOM_DB
from .tts import estimate_seconds, synthesise


def log(*a):
    print(*a, flush=True)


def _load(args):
    proj = load_project(args.project, aspect=getattr(args, 'aspect', None), height=getattr(args, 'height', None),
                        output=os.path.abspath(args.output) if getattr(args, 'output', None) else None)  # relative to where you run it
    if getattr(args, 'no_burn', False):
        proj.burn_captions = False
    if getattr(args, 'no_names', False):
        proj.speaker_names = False
    if getattr(args, 'no_music', False):
        proj.music = None
    events = load_script(proj.script)
    missing = [s for s in speakers(events) if s not in proj.characters]
    if missing:
        raise ConfigError(f'no voice set for: {", ".join(missing)}. Add them under "characters" in {args.project}')
    if proj.music and not os.path.isfile(proj.music):
        raise ConfigError(f'music file not found: {proj.music}')
    return proj, events


def caption_names(proj):
    if not proj.speaker_names:
        return {k: None for k in proj.characters}
    return {k: ((c.display_name or k) if c.show_name else None) for k, c in proj.characters.items()}


def cmd_check(args):
    proj, events = _load(args)
    lines = [(e.value, e.text) for e in events if e.kind == 'line']
    durs = [estimate_seconds(t, proj.characters[s].rate) for s, t in lines]
    plan = build_plan(events, durs, proj.assets, proj.fps, proj.lead_in, proj.gap, proj.scene_gap, proj.tail)
    w, h = proj.size
    log(f'script OK: {len(lines)} line(s), {len(speakers(events))} speaker(s), {len(plan.segments)} picture segment(s)')
    log(f'output: {w}x{h} ({proj.aspect}) at {proj.fps} fps, estimated length {plan.total:.1f}s (real voices will differ a little)')
    for s in plan.segments:
        log(f'  {s.start:7.2f}-{s.end:7.2f}s  {s.kind:5}  {os.path.relpath(s.source, proj.root)}')
    return 0


def cmd_build(args):
    t0 = time.time()
    from . import render
    render.need_ffmpeg()
    proj, events = _load(args)
    size = proj.size
    build = proj.build_dir
    os.makedirs(build, exist_ok=True)
    lines = [(e.value, e.text) for e in events if e.kind == 'line']
    log(f'{len(lines)} line(s), output {size[0]}x{size[1]} ({proj.aspect})')
    try:
        speech = synthesise(lines, proj.characters, os.path.join(build, 'voices'), backend=args.voices,
                            concurrency=proj.tts_concurrency, log=log)
    except RuntimeError as e:
        log(f'error: {e}')
        return 1
    plan = build_plan(events, [s.duration for s in speech], proj.assets, proj.fps, proj.lead_in, proj.gap,
                      proj.scene_gap, proj.tail, words=[s.words for s in speech])
    with open(os.path.join(build, 'plan.json'), 'w', encoding='utf-8') as f:
        json.dump(plan.to_dict(), f, indent=1)
    caps = build_captions(plan.cues, proj.caption_max_chars)
    names = caption_names(proj)
    srt = os.path.splitext(proj.output)[0] + '.srt'
    os.makedirs(os.path.dirname(srt) or '.', exist_ok=True)
    with open(srt, 'w', encoding='utf-8') as f:
        f.write(to_srt(caps, names))
    ass = None
    if proj.burn_captions:
        ass = os.path.join(build, 'captions.ass')
        colours = {k: c.colour for k, c in proj.characters.items()}
        with open(ass, 'w', encoding='utf-8') as f:
            f.write(to_ass(caps, size, names, colours, proj.caption_font))
    log(f'pictures: {len(plan.segments)} segment(s), {plan.total:.1f}s')
    video = render.render_video(plan, size, proj.zoom, build, log=log)
    log('sound: voices, music and loudness')
    voice = render.build_voice_track(plan.cues, speech, plan.total, os.path.join(build, 'voice.wav'))
    mix = render.mix_audio(voice, proj.music, plan.total, proj.music_volume, proj.duck, build)
    # Leave a little room under the true-peak ceiling. AAC encoding adds some back.
    peak_target = max(-9.0, proj.true_peak - AAC_PEAK_HEADROOM_DB)
    final_audio = render.loudnorm(mix, os.path.join(build, 'final_audio.wav'), proj.loudness, peak_target)
    log('final video' + (' with captions' if ass else ''))
    render.mux(video, final_audio, proj.output, ass)
    lufs, peak = render.measure_loudness(proj.output)
    log(f'done in {time.time() - t0:.0f}s')
    log(f'  video:    {proj.output} ({render.probe_duration(proj.output):.2f}s, {lufs} LUFS, true peak {peak} dBFS)')
    log(f'  captions: {srt}')
    if args.voices == 'offline':
        log('  note: built with --voices offline, so the voices are silent placeholders')
    return 0


def cmd_voices(args):
    from .tts import list_voices
    for name, gender in list_voices(args.prefix):
        log(f'{name}\t{gender}')
    return 0


def parser():
    ap = argparse.ArgumentParser(prog='dialogue-reel', description=(
        'Turn a dialogue script and a folder of pictures into a narrated video with captions.\n\n'
        'Typical use:\n'
        '  dialogue-reel check project.yaml     check the script, voices and pictures (no internet)\n'
        '  dialogue-reel build project.yaml     make the MP4 and SRT\n'
        '  dialogue-reel voices en-AU           list available voices'),
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--version', action='version', version=f'%(prog)s {__version__}')
    sub = ap.add_subparsers(dest='cmd', required=True)

    def common(p):
        p.add_argument('project', help='project file (YAML or JSON)')
        p.add_argument('--aspect', choices=list(ASPECTS), help='override the aspect ratio, for example 9:16 for vertical video')
        p.add_argument('--height', type=int, help='override the short side in pixels (for example 720 for a quick preview)')

    c = sub.add_parser('check', help='check the project without making anything (no internet needed)')
    common(c)
    c.set_defaults(func=cmd_check)
    b = sub.add_parser('build', help='make the video and captions')
    common(b)
    b.add_argument('--output', help='override the output MP4 path (the SRT is written next to it)')
    b.add_argument('--voices', choices=['edge', 'offline'], default='edge',
                   help='edge: real voices via edge-tts (needs internet). offline: silent placeholders sized to the words')
    b.add_argument('--no-burn', action='store_true', help='do not burn captions into the picture (the SRT is still written)')
    b.add_argument('--no-names', action='store_true', help='leave speaker names out of the captions')
    b.add_argument('--no-music', action='store_true', help='leave out the background music')
    b.set_defaults(func=cmd_build)
    v = sub.add_parser('voices', help='list edge-tts voices (needs internet)')
    v.add_argument('prefix', nargs='?', default='en-', help='only voices starting with this, for example en-AU')
    v.set_defaults(func=cmd_voices)
    return ap


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        return args.func(args)
    except (ConfigError, ScriptError) as e:
        log(f'error: {e}')
        return 2
    except FileNotFoundError as e:
        log(f'error: file not found: {e.filename or e}')
        return 2
    except Exception as e:
        from .render import RenderError
        if isinstance(e, RenderError):
            log(f'error: {e}')
            return 1
        raise


if __name__ == '__main__':
    sys.exit(main())
