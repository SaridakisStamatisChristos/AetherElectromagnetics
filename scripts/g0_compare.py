"""Paired source-tree comparison with exact native output equality."""
import argparse
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile
from time import perf_counter
import zipfile

BASE = '62f96d50fbd6a662a1b30153e9cb8fc187aded47'
MODULES = ('engine', 'figure', 'cli', 'studio', 'sdk', 'workspace', 'video', 'views')


def worker(repeats):
    import numpy as np
    from scipy.sparse import issparse
    from aetherelectromagnetics.yee import yee1d, tmz2d
    from aetherelectromagnetics.constants import EPS0, MU0
    from aetherelectromagnetics.fv import electrostatic

    def digest(value):
        h = hashlib.sha256()

        def visit(item):
            if isinstance(item, dict):
                for key in sorted(item):
                    visit(key)
                    visit(item[key])
            elif issparse(item):
                matrix = item.tocsr()
                for part in (matrix.shape, matrix.indptr, matrix.indices, matrix.data):
                    visit(part)
            elif isinstance(item, np.ndarray):
                h.update(str((item.shape, item.dtype.str)).encode())
                h.update(item.tobytes(order='C'))
            elif isinstance(item, (list, tuple)):
                for part in item:
                    visit(part)
            elif isinstance(item, np.generic):
                visit(item.item())
            else:
                h.update(repr(item).encode())
                h.update(b'\0')

        visit(value)
        return h.hexdigest()

    def measured(call):
        call()
        times, signatures = [], []
        for _ in range(repeats):
            start = perf_counter()
            result = call()
            times.append(perf_counter() - start)
            signatures.append(digest(result))
        if len(set(signatures)) != 1:
            raise AssertionError('nondeterministic output')
        return dict(seconds=times, sha256=signatures[0])

    def source1(t):
        result = np.zeros(65)
        result[19] = 0.001 * np.cos(t * 1e9)
        return result

    def source2(t):
        result = np.zeros((25, 21))
        result[10, 10] = 0.001 * np.cos(t * 1e9)
        return result

    def cancelled():
        count = 0
        progress = []

        def cancel():
            nonlocal count
            count += 1
            return count == 12

        result = tmz2d((1., 1.), (24, 24), 40, stride=5, mode=(1, 2),
                       cancel=cancel, progress=lambda i, n: progress.append((i, n)))
        return result, progress, count

    def invalid_source():
        try:
            tmz2d((1., 1.), (16, 16), 5, current=lambda t: np.ones((17, 17)))
        except ValueError as exc:
            return type(exc).__name__, str(exc)
        raise AssertionError('invalid PEC current accepted')

    bc = {s: {'kind': 'neumann', 'value': 0.} for s in ('xmin', 'xmax', 'ymin', 'ymax')}
    plates = {**bc, 'xmin': {'kind': 'dirichlet', 'value': 0., 'label': 'low'},
              'xmax': {'kind': 'dirichlet', 'value': 1., 'label': 'high'}}
    eps = np.full((32, 24), EPS0)
    eps[16:] *= 4
    cases = {
        'yee_4096_5000': lambda: yee1d(1., 4096, 5000, stride=100, mode=3),
        'tmz_128_1000': lambda: tmz2d((1., 1.), (128, 128), 1000, stride=50, mode=(1, 2)),
        'tmz_256_400': lambda: tmz2d((1., 1.), (256, 256), 400, stride=100, mode=(1, 2)),
        'tmz_512_200': lambda: tmz2d((1., 1.), (512, 512), 200, stride=200, mode=(1, 2)),
        'yee_loss_source': lambda: yee1d(1., 64, 40, stride=5, boundary='pec', sigma=0.01, current=source1),
        'tmz_loss_source': lambda: tmz2d((1., 1.), (24, 20), 40, stride=5, sigma=0.01, current=source2),
        'tmz_anisotropic': lambda: tmz2d((1., 1.), (24, 20), 40, stride=5,
                                        mu_x=MU0*2, mu_y=MU0*3, current=source2),
        'tmz_cancel_progress': cancelled,
        'invalid_pec_source': invalid_source,
        'fv_layered': lambda: electrostatic((1., 1.), (32, 24), eps=eps, boundaries=plates),
        'fv_neumann': lambda: electrostatic((1., 1.), (32, 24), boundaries=bc),
    }
    return {name: measured(call) for name, call in cases.items()}


def compare(base, candidate, repeats):
    for mod in MODULES:
        name = f'aetherelectromagnetics/{mod}.py'
        old = ast.parse((base / name).read_text(encoding='utf-8'), type_comments=True)
        new = ast.parse((candidate / name).read_text(encoding='utf-8'), type_comments=True)
        if ast.dump(old) != ast.dump(new):
            raise AssertionError(f'format-only AST differs: {name}')
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
    reports = {}
    with tempfile.TemporaryDirectory() as work:
        for label, src in [('baseline', base), ('candidate', candidate)]:
            payload = subprocess.check_output(
                [sys.executable, str(Path(__file__).resolve()), '--worker', '--repeats', str(repeats)],
                env=dict(env, PYTHONPATH=str(src.resolve())), cwd=work, text=True,
            )
            reports[label] = json.loads(payload)
    results = {}
    for name, old in reports['baseline'].items():
        new = reports['candidate'][name]
        if old['sha256'] != new['sha256']:
            raise AssertionError(f'native output differs: {name}')
        a, b = statistics.median(old['seconds']), statistics.median(new['seconds'])
        results[name] = dict(baseline=old, candidate=new, median_baseline_s=a,
                             median_candidate_s=b, speedup=a/b)
    return dict(python=sys.version, platform=platform.platform(), processor=platform.processor(),
                logical_cpus=os.cpu_count(), repeats=repeats, identical_native_outputs=True,
                identical_ast_modules=list(MODULES), cases=results,
                caveat='Sequential same-host runs; timing is observational, not a hard speedup gate.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', action='store_true')
    parser.add_argument('--repeats', type=int, default=3)
    parser.add_argument('--baseline-source', type=Path)
    parser.add_argument('--candidate-source', type=Path, default=Path('src'))
    parser.add_argument('--out', type=Path, default=Path('g0-comparison.json'))
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error('repeats must be positive')
    if args.worker:
        print(json.dumps(worker(args.repeats)))
        return
    with tempfile.TemporaryDirectory() as tmp:
        if args.baseline_source is None:
            archive = subprocess.check_output(['git', 'archive', '--format=zip', BASE, 'src'])
            with zipfile.ZipFile(io.BytesIO(archive)) as z:
                z.extractall(tmp)
            base = Path(tmp) / 'src'
        else:
            base = args.baseline_source
        result = compare(base, args.candidate_source, args.repeats)
    args.out.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    for name, data in result['cases'].items():
        print(f"{name}: exact output parity, {data['median_baseline_s']:.5f}s -> "
              f"{data['median_candidate_s']:.5f}s ({data['speedup']:.2f}x)")


if __name__ == '__main__':
    main()
