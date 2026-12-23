"""Headless processing entry shared by source and packaged applications."""
import argparse
import contextlib
import io
import json
import math
import sys
from pathlib import Path


def bounded(lo, hi):
    def parse(value):
        number = float(value)
        if not math.isfinite(number) or not lo <= number <= hi:
            raise argparse.ArgumentTypeError(f"expected {lo}..{hi}")
        return number
    return parse


def audition_cli(backend, command, argv):
    parser = argparse.ArgumentParser(prog='ShadowBuster --cli ' + command,
        description='Measure audio with the mastering analyzer.' if command == 'inspect' else
                    'Prepare the desktop audition buffers (base64 float32 stereo, max 30 seconds).')
    parser.add_argument('audio', type=Path)
    parser.add_argument('--result-json', type=Path, help='Write the full result to a new file')
    if command == 'draft':
        parser.add_argument('--start', type=float, required=True)
        parser.add_argument('--end', type=float, required=True)
        parser.add_argument('--cpu', action='store_true')
        parser.add_argument('--quality', type=int, choices=(0,1,2), default=backend.DEFAULTS['quality'])
        parser.add_argument('--reference', type=Path)
    options = parser.parse_args(argv)
    try:
        if options.result_json and options.result_json.exists():
            raise ValueError('Result file already exists')
        if command == 'inspect':
            data = backend.measure_audio_file(options.audio)
        else:
            import draft_preview
            if not (math.isfinite(options.end) and 0 <= options.start < options.end):
                parser.error('Expected finite start < end')
            params = dict(quality=options.quality, device='cpu' if options.cpu else backend.auto_device(),
                          reference=options.reference, style_mode='styled' if options.reference else 'off')
            data = draft_preview.prepare(backend, options.audio, options.start, options.end, params)
        result = {'ok': True, 'schemaVersion': 1, 'data': data}
        if options.result_json:
            import os
            import tempfile
            with tempfile.NamedTemporaryFile(dir=options.result_json.parent, mode='w', encoding='utf-8', delete=False) as out:
                temp_path = Path(out.name)
                try:
                    json.dump(result, out, ensure_ascii=False, allow_nan=False)
                    out.flush()
                except BaseException:
                    out.close()
                    temp_path.unlink(missing_ok=True)
                    raise
            try:
                os.link(temp_path, options.result_json)
            finally:
                temp_path.unlink(missing_ok=True)
            result['data'] = {'path':str(options.result_json)}
        print(json.dumps(result, ensure_ascii=False, allow_nan=False))
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        print(json.dumps({'schemaVersion':1,'ok':False,'error':str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1

def main(argv=None):
    import studio_backend as backend
    args = list(sys.argv[1:] if argv is None else argv)
    business = [arg for arg in args if arg != '--cli']
    if business and business[0] == 'preset':
        from panel_presets import main as presets
        return presets(business[1:])
    if business and business[0] == 'cache':
        import pipeline_cache
        cache = argparse.ArgumentParser(prog='ShadowBuster --cli cache')
        ops = cache.add_subparsers(dest='op', required=True)
        ops.add_parser('info')
        ops.add_parser('clear',help='Remove processing cache entries')
        ops.add_parser('capacity',help='Set capacity in GiB (0..100)').add_argument('gib',type=bounded(0,100))
        config = cache.parse_args(business[1:])
        try:
            if config.op == 'clear':
                result = pipeline_cache.clear_cache()
            elif config.op == 'capacity':
                result = pipeline_cache.set_capacity_gb(config.gib)
            else:
                result = pipeline_cache.get_info()
        except (OSError, ValueError, TimeoutError) as error:
            print(json.dumps({'schemaVersion': 1, 'ok': False, 'error': str(error)}), file=sys.stderr)
            return 1
        print(json.dumps({'schemaVersion':1,'ok':True,'data':result}))
        return 0
    if business and business[0] in ('inspect','draft'):
        return audition_cli(backend, business[0], business[1:])
    parser = argparse.ArgumentParser(description="ShadowBuster headless audio processing",
        epilog="Additional commands: --cli preset --help; --cli cache --help; --cli inspect AUDIO --help; --cli draft AUDIO --help.")
    parser.add_argument('--cli', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--version', action='version', version=backend.APP_VERSION)
    parser.add_argument('-i', '--input', action='append', required=True)
    parser.add_argument('-o', '--output', required=True, help='Output directory')
    parser.add_argument('--result-json', type=Path, help='New JSON result file (recommended for windowed EXE)')
    parser.add_argument('--preset-slot',type=int,choices=range(1,10), help='Use a saved workbench panel slot; explicit processing options override its mapped values')
    parser.add_argument('--overwrite', action='store_true', help='Allow existing outputs and save a new numbered version')
    # 处理默认值来自 backend.DEFAULTS 单一来源（ENG-01）：CLI 与 GUI/后端
    # 解析结果一致，改动默认值只动一处。
    d = backend.DEFAULTS
    for flag, low, high, default in [('sub-db',0,12,d['sub_db']),
                                      ('punch-db',0,10,d['punch_db']),
                                      ('sat',0,1,d['sat']),
                                      ('trans',0,1,d['trans']),
                                      ('space-wet',0,1,d['space_wet']),
                                      ('space-denoise',0,1,d['space_denoise']),
                                      ('space-width-db',0,12,d['space_width_db']),
                                      ('vocal-gain-db',-6,6,d['vocal_gain_db']),
                                      ('guidance',0,2,d['guidance'])]:
        parser.add_argument('--'+flag, type=bounded(low, high), default=default)
    parser.add_argument('--vocal-comp-amount', type=bounded(0, 1), default=0.0,
                        help='bounded broadband vocal compression 0-1 (0=off, exact)')
    parser.add_argument('--vocal-deess-amount', type=bounded(0, 1), default=0.0,
                        help='bounded split-band vocal de-esser 0-1 (0=off, exact)')
    parser.add_argument('--vocal-defizz-amount', type=bounded(0, 1), default=0.0,
                        help='bounded >=5kHz harmonic-preserving vocal de-fizz 0-1 (0=off, exact)')
    parser.add_argument('--vocal-air-db', type=bounded(0, 3), default=None,
                        help='boost-only vocal air high-shelf dB (0-3); omit to disable')
    parser.add_argument('--bass-auto-clarity', action='store_true')
    parser.add_argument('--bass-sat-even', type=bounded(0, 1), default=0.0,
                        help='asymmetric 2nd-order even harmonic bass saturation warmth 0-1 (0=odd tanh)')
    parser.add_argument('--deshimmer', choices=('off', 'mix6'),
                        help='Independent mastering: linked 5-8 kHz peak suppression, up to 6 dB (default mix6)')
    parser.add_argument('--resonance-amount', type=bounded(0, 1), default=d['resonance_amount'],
                        help='独立母带自动共振修复强度 0–1，默认 %(default)s，0 为关闭')
    parser.add_argument('--low-side-amount', type=bounded(0, 1), default=None,
                        help='gentle low-end Side Mono-Maker tightening 0-1 (default 0.7 in mastering)')
    parser.add_argument('--low-side-hz', type=bounded(0, 250), default=None,
                        help='cutoff frequency Hz for low-end Side Mono-Maker (default 90 Hz)')
    parser.add_argument('--sidechain-amount', type=bounded(0, 1), default=0.0,
                        help='Kick/Bass 低频侧链强度，默认关闭')
    parser.add_argument('--sidechain-attack-ms', type=bounded(1, 50), default=5.0)
    parser.add_argument('--sidechain-release-ms', type=bounded(20, 500), default=150.0)
    parser.add_argument('--sidechain-max-duck-db', type=bounded(0, 12), default=6.0)
    parser.add_argument('--clarity-auth', type=bounded(0, 1), default=None,
                        help='auto-clarity authorization 0-1 (low-end knobs derived, '
                             'spec 6.3/6.4); omit to let the DSP derive from '
                             'sub/punch/trans/sat; 0 forces gains (0,0)')
    parser.add_argument('--space-amount', type=bounded(0, 1), default=None,
                        help='space intensity authorization 0-1 (spec 7.4): scales '
                             'width delta and authorizes bounded 200-700Hz other-stem '
                             'de-crowding (<=1.5*a dB, evidence-gated); defaults to '
                             '--space-wet when omitted')
    parser.add_argument('--noise-mode', choices=['other', 'adaptive_all'], default='other',
                        help='Stage3 opt-in noise denoise mode: other=legacy other-stem '
                             'denoise (default), adaptive_all=confidence-gated adaptive '
                             'high-band denoise on available stems')
    parser.add_argument('--noise-low-hz', type=bounded(8000, 20000), default=8000.0,
                        help='adaptive_all noise band lower edge (Hz)')
    parser.add_argument('--noise-high-hz', type=bounded(8000, 22000), default=20000.0,
                        help='adaptive_all noise band upper edge (Hz)')
    parser.add_argument('--noise-max-attenuation-db', type=bounded(0, 6), default=6.0,
                        help='adaptive_all maximum attenuation cap (dB)')
    parser.add_argument('--demucs-model', choices=['htdemucs', 'htdemucs_6s'], default=backend.default_demucs_model(),
                        help='Separation model: htdemucs=legacy 4-stem ('
                             'macOS offline default); htdemucs_6s=six-stem that also outputs '
                             'guitar/piano, routes a guitar enhancer and a synth group '
                             '(other+piano merged) enhancer')
    for prefix in ('guitar', 'synth'):
        parser.add_argument(f'--{prefix}-gain-db', type=bounded(-6, 6), default=0.0,
                            help=f'opt-in six-stem {prefix} gain (dB), 0=neutral')
        parser.add_argument(f'--{prefix}-mud-cut-db', type=bounded(0, 6), default=0.0,
                            help=f'opt-in six-stem {prefix} low-mid mud cut (dB), 0=neutral')
        parser.add_argument(f'--{prefix}-presence-db', type=bounded(0, 6), default=0.0,
                            help=f'opt-in six-stem {prefix} presence shelf (dB), 0=neutral')
        parser.add_argument(f'--{prefix}-harsh-cut-db', type=bounded(0, 6), default=0.0,
                            help=f'opt-in six-stem {prefix} high harshness shelf cut (dB), 0=neutral')
        parser.add_argument(f'--{prefix}-width-db', type=bounded(0, 6), default=0.0,
                            help=f'opt-in six-stem {prefix} side width (dB), 0=neutral')
    parser.add_argument('--quality', type=int, choices=[0,1,2], default=backend.DEFAULTS['quality'])
    parser.add_argument('--genre', default=backend.DEFAULTS['genre'])
    parser.add_argument('--loudness', choices=['soft','dynamic','normal','loud'],
                        default=backend.DEFAULTS['loudness'])
    parser.add_argument('--density', choices=['off', 'light', 'standard'],
                        default=backend.DEFAULTS['density'],
                        help='母带密度压缩强度，仅无风格/EQ/参考母带路径生效')
    parser.add_argument('--density-scope', type=backend.normalize_density_scope,
                        default=backend.DEFAULTS['density_scope'],
                        help='global 为全局宽带，分频可组合 low,mid,high，none 为空选')
    parser.add_argument('--eq-profile', default=backend.DEFAULTS['eq_profile'],
                        help='global user EQ, active with or without reference/style matching')
    parser.add_argument('--style-mode', choices=['styled','off','eq_only'], default='off')
    parser.add_argument('--style-blend', type=bounded(0,1), default=backend.DEFAULTS['style_blend'],
                        help='styled processing intensity 0-1: 0=no style processing, '
                             '1=full style; ignored by off/eq_only; 100%% is no longer '
                             'bit-identical to the legacy release')
    parser.add_argument('--reference')
    parser.add_argument('--lowpass-cutoff', type=bounded(20,22000))
    parser.add_argument('--hygiene-low-cut-hz', type=bounded(0, 500),
                        default=backend.DEFAULTS['hygiene_low_cut_hz'],
                        help='母带前低切（Hz，2 阶巴特沃斯高通；0=关闭）：收掉 <40Hz '
                             '次低频隆隆声，把限制器余量还给可听频段')
    parser.add_argument('--hygiene-lowpass-hz', type=bounded(0, 22050),
                        default=backend.DEFAULTS['hygiene_lowpass_hz'],
                        help='母带前低通（Hz，线性相位 FIR；0=关闭）：摘掉 20kHz 以上'
                             '上游生成的合成高频')
    parser.add_argument('--bypass', default='')
    parser.add_argument('--cpu', action='store_true')
    parser.add_argument('--no-cache', action='store_true', help='Do not read or write processing cache for this run')
    with contextlib.ExitStack() as stack:
        if sys.stdout is None:
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        if sys.stderr is None:
            stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
        opts = parser.parse_args(args)
        if opts.reference and not any(a == '--style-mode' or a.startswith('--style-mode=') for a in args):
            opts.style_mode = 'styled'
        report = {'version': backend.APP_VERSION, 'status': 'error', 'outputs': [], 'error': None}
        code = 1
        try:
            inputs = [Path(p).resolve() for p in opts.input]
            targets = [Path(opts.output).resolve() / (p.stem + '_shadowbuster.wav') for p in inputs]
            if opts.result_json:
                protected = inputs + targets + [backend.quality_report_path(p) for p in targets]
                protected += [backend._mastering_report_path(p) for p in targets]
                if opts.reference:
                    protected.append(Path(opts.reference).resolve())
                if opts.result_json.resolve() in protected:
                    opts.result_json = None  # Never write the error report over an audio path.
                    raise ValueError('Result JSON must be separate from audio and sidecar paths')
            # 自适应降噪为 opt-in：显式给的无效频带在任何处理开始前拒绝。
            if opts.noise_mode == 'adaptive_all' and \
                    not opts.noise_low_hz < opts.noise_high_hz:
                raise ValueError('adaptive_all requires --noise-low-hz < --noise-high-hz '
                                 f'(got {opts.noise_low_hz:g} >= {opts.noise_high_hz:g})')
            if opts.result_json and opts.result_json.exists():
                raise ValueError('Result JSON already exists; choose a new path')
            if len(set(str(p).casefold() for p in targets)) != len(targets):
                raise ValueError('Inputs would produce duplicate output names')
            if any(not p.is_file() for p in inputs):
                raise ValueError('An input file does not exist')
            if any(p in inputs for p in targets):
                raise ValueError('Output must not replace an input file')
            if not opts.overwrite and any(p.exists() for p in targets):
                raise ValueError('Output already exists; use --overwrite explicitly')
            kwargs = vars(opts).copy()
            for key in ('cli','input','output','result_json','overwrite','cpu'):
                kwargs.pop(key)
            kwargs['bypass'] = [p.strip() for p in opts.bypass.split(',') if p.strip()]
            kwargs['cache_enabled'] = not kwargs.pop('no_cache')
            kwargs['device'] = 'cpu' if opts.cpu else backend.auto_device()
            # --space-amount 缺省 = --space-wet（声场强度授权与宽度混合比例
            # 同源，规格 §7.2/§7.4；显式传参可解耦）。
            if kwargs.get('space_amount') is None:
                kwargs['space_amount'] = opts.space_wet
            # 输出目录与输入一致地解析为绝对路径：阶段子进程（Lew 等）的
            # 工作目录不在应用根，相对路径会在子进程里指错位置。
            kwargs.pop('preset_slot', None)
            if opts.preset_slot:
                from panel_presets import slots
                from panel_params import collect_pipeline_kwargs
                explicit = {arg.split('=',1)[0][2:].replace('-','_') for arg in args if arg.startswith('--')}
                params = slots('get',opts.preset_slot)['params']
                # Desktop slots omit reference and derive the mastering route at recall.
                params['reference'] = opts.reference
                params['style_mode'] = (opts.style_mode if opts.reference or 'style_mode' in explicit
                                        else 'off' if params.get('eq', 'Neutral') == 'Neutral' else 'eq_only')
                if 'bypass' in explicit:
                    params['bypass'] = kwargs['bypass']
                mapped, notices = collect_pipeline_kwargs(params)
                kwargs.update({key:value for key,value in mapped.items() if key not in explicit and key not in ('device','cache_enabled','reference')})
                if notices: report['notices'] = notices
            results = backend.run_batch(inputs, str(Path(opts.output).resolve()), **kwargs)
            report['outputs'] = []
            for i, o, e in results:
                item = {'input': i, 'output': o, 'error': e}
                if e is None:
                    quality = backend.read_quality_report(o)
                    item['quality_report'] = str(backend.quality_report_path(o)) if quality else None
                    item['quality'] = backend.quality_summary(quality)
                report['outputs'].append(item)
            code = 1 if any(e for _,_,e in results) else 0
            report['status'] = 'error' if code else 'success'
        except Exception as exc:
            report['error'] = str(exc)
        report['exit_code'] = code
        if opts.result_json and not opts.result_json.exists():
            try:
                opts.result_json.parent.mkdir(parents=True, exist_ok=True)
                with opts.result_json.open('x', encoding='utf-8') as stream:
                    json.dump(report, stream, ensure_ascii=False, indent=2)
            except OSError as exc:
                print(f'Cannot write result JSON: {exc}', file=sys.stderr)
                return 1
        print(json.dumps(report, ensure_ascii=False))
        return code


if __name__ == '__main__':
    raise SystemExit(main())
