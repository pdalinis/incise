"""Public literal-heading probes through the published textual CLI outline.

Use ordinary ``outline --json``; no experimental structured-output flag.
Create structure semantically and check after every guarded mutation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def published_sections(text):
    """Recover the paths actually printed for these simple public fixtures."""
    stack, counts, entries = [], {}, []
    for line in text.splitlines()[1:]:
        match = re.fullmatch(r'( +)(.+?)   \((.+)\)', line)
        assert match and len(match[1]) % 2 == 0, 'Unexpected textual outline row.'
        level, heading = len(match[1]) // 2, match[2]
        while stack and stack[-1][0] >= level:
            stack.pop()
        path = ' > '.join([item[1] for item in stack] + [heading])
        ordinal = counts.get(path, 0)
        counts[path] = ordinal + 1
        entries.append(dict(level=level, path=path, text=heading, ordinal=ordinal))
        stack.append((level, heading))
    return entries


def run(binary, oracle_dir, out):
    assert not out.exists(), 'A fresh evidence directory is required.'
    binary = binary.resolve(strict=True)
    sys.path.insert(0, str(oracle_dir.resolve(strict=True)))
    import incise_ops as oracle
    out.mkdir(mode=0o700)
    rows = []
    for case in ('collision-before', 'collision-after', 'literal-arrow'):
        folder = out / case
        folder.mkdir(mode=0o700)
        document = folder / 'public.md'
        root = 'Handbook' if case == 'literal-arrow' else 'A'
        with document.open('x') as stream:
            stream.write('# ' + root + '\n')
        commands = []

        def cli(*arguments):
            result = subprocess.run([str(binary), *map(str, arguments)], capture_output=True, text=True)
            assert result.stdout, f'CLI produced no JSON: {result.stderr}'
            payload = json.loads(result.stdout)
            commands.append(dict(arguments=list(map(str, arguments)), returncode=result.returncode,
                                 result=payload, stderr=result.stderr))
            return result.returncode, payload

        def mutate(operation, arguments):
            before = document.read_text()
            expected, error = oracle.apply_op(before, operation, arguments)
            code, result = cli(operation, document, '--args', json.dumps(arguments),
                               '--if-match', sha(document), '--json')
            assert (code == 0) == (error is None), 'Rust/Python refusal disagreement.'
            assert document.read_text() == (expected if error is None else before)
            checked_code, checked = cli('check', document, '--json')
            assert checked_code == 0, checked
            return code, result, error

        insertions = [dict(section=dict(heading=root, ordinal=0), position='last-child',
                           heading='Links -> notes' if case == 'literal-arrow' else 'B',
                           body='Keep original body.')]
        if case != 'literal-arrow':
            insertions.append(dict(section=dict(heading='A', ordinal=0),
                                   position=case.removeprefix('collision-'),
                                   heading='A>B', body='Keep literal body.'))
        for arguments in insertions:
            code, result, _ = mutate('section-insert', arguments)
            assert code == 0, result
        code, outline = cli('outline', document, '--json')
        assert code == 0 and outline['ok'] is True and outline['hash'] == sha(document)
        entries = published_sections(outline['text'])
        expected_entries = [{key: entry[key] for key in ('level', 'path', 'text', 'ordinal')}
                            for entry in oracle.section_outline(document.read_text())]
        assert entries == expected_entries, 'Actual printed outline differs from independent parser.'
        target_text = 'Links -> notes' if case == 'literal-arrow' else 'A>B'
        entry = next(item for item in entries if item['text'] == target_text)
        address = dict(heading=entry['path'], ordinal=entry['ordinal'])
        before = document.read_text()
        # Expected physical section identity comes from the known created tree,
        # independently of the address resolver being tested.
        intended_path = ('Handbook', 'Links -> notes') if case == 'literal-arrow' else ('A>B',)
        intended = next(section for section in oracle.find_sections(before) if section.path == intended_path)
        try:
            selected = oracle.resolve_section(before, address)
            selected_start, refusal = selected.start, None
        except oracle.OpError as error:
            selected_start, refusal = None, str(error)
        code, result, error = mutate('section-append', dict(section=address, text='Requested addition.'))
        after = document.read_text()
        wrong = code == 0 and selected_start != intended.start
        rows.append(dict(case=case, published_address=address, actual_printed_outline=outline['text'],
                         address_source='Actual ordinary CLI textual outline, checked against independent parser.',
                         before=before, after=after, intended_start=intended.start,
                         oracle_selected_start=selected_start, selection_refusal=refusal,
                         edit_refusal=error, wrong_section_modified=wrong,
                         correct_target_edit=code == 0 and not wrong,
                         refused_edit_byte_identical=after == before if code else None,
                         rust_python_exact_agreement=True, semantic_setup=True,
                         hash_guarded_mutations=True, checker_after_every_mutation=True,
                         cli_result=result, commands=commands))
    proof = dict(scope='Three public synthetic CLI workflows only; no model outcomes or private content.',
                 reproducer_sha256=sha(__file__), binary_sha256=sha(binary), oracle_sha256=sha(oracle.__file__),
                 wrong_target_cases=sum(row['wrong_section_modified'] for row in rows),
                 correct_target_cases=sum(row['correct_target_edit'] for row in rows),
                 refused_cases=sum(row['edit_refusal'] is not None for row in rows),
                 rows=rows, model_generations=0, release_qualified=False)
    with (out / 'proof.json').open('x') as stream:
        json.dump(proof, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps({key: value for key, value in proof.items() if key != 'rows'}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary', type=Path, required=True)
    parser.add_argument('--oracle-dir', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    run(args.binary, args.oracle_dir, args.out)
