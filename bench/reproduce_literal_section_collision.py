"""Public synthetic probe for literal headings that also parse as legacy paths.

Use semantic CLI setup and hash-guarded mutations, checking after every edit.
Reports behavior without asserting that the historical defect must persist.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(binary, oracle_dir, out):
    assert not out.exists(), 'A new evidence directory is required.'
    binary = binary.resolve(strict=True)
    sys.path.insert(0, str(oracle_dir.resolve(strict=True)))
    import incise_ops as oracle
    out.mkdir(mode=0o700)
    rows = []
    for position in ('before', 'after'):
        directory = out / position
        directory.mkdir(mode=0o700)
        document = directory / 'public.md'
        with document.open('x') as stream:
            stream.write('# A\n')
        commands = []

        def cli(*arguments):
            result = subprocess.run([str(binary), *map(str, arguments)],
                                    capture_output=True, text=True)
            payload = json.loads(result.stdout)
            commands.append(dict(arguments=list(map(str, arguments)),
                                 returncode=result.returncode, result=payload))
            return result.returncode, payload

        def mutate(operation, arguments):
            before = document.read_text()
            expected, error = oracle.apply_op(before, operation, arguments)
            code, result = cli(operation, document, '--args', json.dumps(arguments),
                               '--if-match', sha(document), '--json')
            assert (code == 0) == (error is None), 'Rust/Python refusal disagreement.'
            assert document.read_text() == (expected if error is None else before)
            code_check, checked = cli('check', document, '--json')
            assert code_check == 0, checked
            return code, result, error

        for arguments in (
            dict(section=dict(heading='A', ordinal=0), position='last-child',
                 heading='B', body='Nested body.'),
            dict(section=dict(heading='A', ordinal=0), position=position,
                 heading='A>B', body='Literal root.'),
        ):
            code, result, _ = mutate('section-insert', arguments)
            assert code == 0, result
        code, outline = cli('outline', document, '--structured', '--json')
        assert code == 0, outline
        entry = next(e for e in outline['sections'] if e['text'] == 'A>B')
        address = dict(heading=entry['path'], ordinal=entry['ordinal'])
        before = document.read_text()
        intended = next(s for s in oracle.find_sections(before) if s.path == ('A>B',))
        try:
            selected = oracle.resolve_section(before, address)
            selected_start, selection_refusal = selected.start, None
        except oracle.OpError as error:
            selected_start, selection_refusal = None, str(error)
        code, result, error = mutate('section-append',
                                    dict(section=address, text='Requested literal-root addition.'))
        after = document.read_text()
        wrong_target = code == 0 and selected_start != intended.start
        rows.append(dict(position=position, published_address=address,
                         before=before, after=after, intended_start=intended.start,
                         oracle_selected_start=selected_start,
                         selection_refusal=selection_refusal, edit_refusal=error,
                         rust_python_exact_agreement=True,
                         correct_target_edit=code == 0 and not wrong_target,
                         wrong_section_modified=wrong_target,
                         refused_edit_byte_identical=after == before if code else None,
                         semantic_setup=True, hash_guarded_mutations=True,
                         checker_after_every_mutation=True, cli_result=result,
                         commands=commands))
    proof = dict(scope='Two new public synthetic documents only; not model outcomes or private content.',
                 reproducer_sha256=sha(__file__), binary_sha256=sha(binary),
                 oracle_sha256=sha(oracle.__file__), model_generations=0,
                 wrong_target_cases=sum(r['wrong_section_modified'] for r in rows),
                 correct_target_cases=sum(r['correct_target_edit'] for r in rows),
                 refused_cases=sum(r['edit_refusal'] is not None for r in rows),
                 rows=rows, release_qualified=False)
    with (out / 'proof.json').open('x') as stream:
        json.dump(proof, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps({k: v for k, v in proof.items() if k != 'rows'}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary', type=Path, required=True)
    parser.add_argument('--oracle-dir', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    run(args.binary, args.oracle_dir, args.out)
