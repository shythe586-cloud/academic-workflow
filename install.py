"""Install the single academic-workflow skill from a local checkout. Python 3.9+."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parent
NAME = 'academic-workflow'
MANIFEST = 'manifest.json'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(folder, manifest):
    for name, checksum in manifest['files'].items():
        if Path(name).anchor or '..' in Path(name).parts or '\\' in name or ':' in name:
            raise ValueError(f'Invalid package path: {name}')
        path = folder / name
        if path.resolve() != path or not path.is_file() or digest(path) != checksum:
            raise ValueError(f'Missing or changed: {path}')
    modules = folder / 'references/modules'
    actual = sorted(d.name for d in modules.iterdir() if d.is_dir() and d.name != '__pycache__')
    if actual != manifest['modules']:
        raise ValueError('Unexpected module list: ' + str(actual))
    for name in actual:
        guide = 'reviewer-backends.md' if name == 'shared-references' else 'guide.md'
        if not (modules / name / guide).is_file():
            raise ValueError(f'No guide for {name}')
    if list(folder.glob('references/**/SKILL.md')):
        raise ValueError('Unexpected nested skill entry')
    if folder != ROOT and (folder / MANIFEST).read_bytes() != (ROOT / MANIFEST).read_bytes():
        raise ValueError('Installed manifest differs from this release.')


def skills_dir(args):
    if args.skills_dir:
        return args.skills_dir.expanduser().resolve()
    if args.target == 'claude':
        return (Path.home() / '.claude/skills').resolve()
    standard = (Path.home() / '.agents/skills').resolve()
    if args.target == 'codex':
        legacy = (Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex') / 'skills').expanduser().resolve()
        if legacy != standard and os.path.lexists(legacy / NAME):
            if os.path.lexists(standard / NAME):
                raise ValueError(f'Two installations found: {standard / NAME} and {legacy / NAME}. Select --skills-dir.')
            return legacy
    return standard


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', choices=['codex', 'claude', 'agents'], default='codex')
    parser.add_argument('--skills-dir', type=Path, help='Explicit parent directory of skills')
    parser.add_argument('--check', action='store_true', help='Verify the installed copy without writing')
    args = parser.parse_args()
    parent = skills_dir(args)
    dst = parent / NAME
    manifest = json.loads((ROOT / MANIFEST).read_text(encoding='utf-8'))
    validate(ROOT, manifest)
    if dst.is_symlink() or dst.resolve() != dst:
        raise ValueError(f'Linked installation; left unchanged: {dst}')
    if args.check or dst.exists():
        if not dst.is_dir():
            raise ValueError(f'No skill directory: {dst}')
        try:
            validate(dst, manifest)
        except (ValueError, OSError) as error:
            raise ValueError(f'{error}. Existing installation left unchanged.') from error
    else:
        if dst.is_relative_to(ROOT):
            raise ValueError('Choose a skills directory outside the source checkout.')
        parent.mkdir(parents=True, exist_ok=True)
        stage = parent / ('.install-' + uuid.uuid4().hex)
        stage.mkdir()
        for name in [*manifest['files'], MANIFEST]:
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target)
        validate(stage, manifest)
        # Windows can briefly hold newly written files open after validation.
        for attempt in range(6):
            if os.path.lexists(dst):
                raise FileExistsError(dst)
            try:
                stage.rename(dst)
                break
            except PermissionError as exc:
                if getattr(exc, 'winerror', None) not in (5, 32) or attempt == 5:
                    raise
                time.sleep(0.15 * 2**attempt)
    print(f"Verified {NAME}: {len(manifest['modules'])} modules, {len(manifest['files'])} files. {dst}")


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
