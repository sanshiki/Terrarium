"""Consumer-owned test manifests. The runner knows paths and environment, never consumer semantics."""
import json
from pathlib import Path


def load_project(mod_src, extra_sources=()):
    manifest = mod_src / 'TerrariumTests' / 'terrarium.json' if mod_src else None
    data = json.loads(manifest.read_text(encoding='utf-8')) if manifest and manifest.exists() else {}
    sources = [Path(p).resolve() for p in extra_sources]
    for entry in data.get('test_mods', []):
        sources.append((manifest.parent / entry).resolve())
    sources = list(dict.fromkeys(sources))
    for source in sources:
        if not (source / 'build.txt').is_file():
            raise ValueError(f'Test mod source has no build.txt: {source}')
    environment = data.get('environment', {})
    if not isinstance(environment, dict) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in environment.items()):
        raise ValueError('Test manifest environment must contain string keys and values')
    return sources, environment
