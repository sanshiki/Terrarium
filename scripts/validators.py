"""Execute consumer-owned validators and fail closed on missing, malformed or inconsistent reports."""
import json
from pathlib import Path
import subprocess
import sys


def run_validators(run, validators, timeout):
    checks = []
    for ordinal, validator in enumerate(validators):
        output = run / f'validator-{ordinal}.json'
        try:
            process = subprocess.run([sys.executable, str(Path(validator).resolve()), '--run-dir', str(run),
                                      '--config', str(run / 'validation-config.json'), '--output', str(output)],
                                     cwd=run, check=False, timeout=timeout)
            report = json.loads(output.read_text(encoding='utf-8'))
            declared = report['checks']
            if not isinstance(declared, list) or not declared or any(
                not isinstance(c, list) or len(c) < 2 or not isinstance(c[1], bool) for c in declared):
                raise ValueError('validator checks must be a nonempty list of [description, boolean, details]')
            checks.extend(declared)
            if process.returncode and all(c[1] for c in declared):
                checks.append((f'validator {ordinal} exited successfully', False, process.returncode))
        except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as error:
            checks.append((f'validator {ordinal} produced a valid report', False, str(error)))
    return checks
