"""CPU-only report of whether emitted section paths containing > round-trip.

Creates a new public synthetic fixture through guarded semantic CLI operations.
This reports observed behavior, rather than asserting a known defect persists.
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(binary, oracle_dir, out):
    assert not out.exists(), 'A new output directory is required.'
    binary = binary.resolve(strict=True)
    sys.path.insert(0, str(oracle_dir.resolve(strict=True)))
    import incise_ops as oracle
    out.mkdir(mode=0o700)
    document = out/'handbook.md'
    # Minimal initial root; subsequent structure is created semantically.
    with document.open('x') as stream:
        stream.write('# Handbook\n')
    commands = []

    def cli(*arguments):
        result = subprocess.run([str(binary), *map(str, arguments)], capture_output=True, text=True)
        payload = json.loads(result.stdout)
        commands.append(dict(arguments=list(map(str, arguments)), exit_code=result.returncode, result=payload))
        return result.returncode, payload

    code, outline = cli('outline', document, '--structured', '--json')
    assert code == 0 and len(outline['sections']) == 1
    anchor = outline['sections'][0]
    insert = dict(section=dict(heading=anchor['path'], ordinal=anchor['ordinal']),
                  position='last-child', heading='Links -> notes', body='Reference.')
    original = document.read_text()
    expected, error = oracle.apply_op(original, 'section-insert', insert)
    assert error is None
    code, created = cli('section-insert', document, '--args', json.dumps(insert), '--if-match', sha(document), '--json')
    assert code == 0 and document.read_text() == expected
    code, check = cli('check', document, '--json')
    assert code == 0
    code, outline = cli('outline', document, '--structured', '--json')
    assert code == 0
    entry = next(item for item in outline['sections'] if item['text'] == 'Links -> notes')
    append = dict(section=dict(heading=entry['path'], ordinal=entry['ordinal']), text='Additional reference.')
    before, before_hash = document.read_text(), sha(document)
    expected, oracle_error = oracle.apply_op(before, 'section-append', append)
    code, observed = cli('section-append', document, '--args', json.dumps(append), '--if-match', before_hash, '--json')
    assert (code == 0) == (oracle_error is None), 'Rust/Python round-trip outcomes disagree.'
    if code == 0:
        assert document.read_text() == expected
    else:
        assert sha(document) == before_hash, 'A refused edit changed the document.'
    code_check, final_check = cli('check', document, '--json')
    assert code_check == 0
    proof = dict(schema_version=1, created_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        scope='New public synthetic document only; not a model outcome or private source.',
        reproducer_sha256=sha(__file__), binary_sha256=sha(binary), oracle_source_sha256=sha(oracle.__file__),
        emitted_section=entry, emitted_address_roundtrips=code == 0,
        rust_python_outcomes_agree=True, refused_edit_byte_identical=(sha(document) == before_hash if code else None),
        oracle_refusal=oracle_error, cli_result=observed,
        semantic_setup_exact_oracle=True, guarded_mutations=True, checker_after_each_mutation=True,
        initial_checker=check, final_checker=final_check,
        model_generations=0, release_qualified=False)
    for name, value in [('proof.json', proof), ('commands-private.json', commands)]:
        with (out/name).open('x') as stream:
            json.dump(value, stream, indent=2, allow_nan=False)
            stream.write('\n')
    print(json.dumps({key: value for key, value in proof.items()
                      if key not in ('initial_checker', 'final_checker', 'cli_result')}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary', type=Path, required=True)
    parser.add_argument('--oracle-dir', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--out', type=Path, required=True)
    arguments = parser.parse_args()
    run(arguments.binary, arguments.oracle_dir, arguments.out)
