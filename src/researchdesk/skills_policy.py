"""Freeze a small approved skill library and use native Deep Agents discovery."""
import json
import os
import re
from pathlib import Path

from .storage import RecoveryError, atomic_text
from .verification import digest

ROOT = Path(__file__).with_name('research_skills')
NAMES = ('technology-comparison', 'mechanism-research', 'evidence-verification')
MODES = ('off', 'all', 'on-demand')


def select(question):
    if re.search(r'citation|evidence|verify|\u5f15\u7528|\u6838\u67e5|\u8bc1\u636e', question, re.I):
        return 'evidence-verification'
    if re.search(r'compar|trade.off|\u9009\u578b|\u5bf9\u6bd4|\u6bd4\u8f83|\u65b9\u6848', question, re.I):
        return 'technology-comparison'
    return 'mechanism-research'


def freeze(directory, mode, question):
    if mode not in MODES:
        raise RecoveryError('Unsupported research skill mode.')
    selected = list(NAMES) if mode == 'all' else [select(question)] if mode == 'on-demand' else []
    snapshot = directory / 'skills'
    for name in selected:
        source = (ROOT / name / 'SKILL.md').read_text(encoding='utf-8')
        registry = os.getenv('RESEARCHDESK_SKILL_REGISTRY')
        if registry:
            path = Path(registry) / (name + '.json')
            if path.is_file():
                record = json.loads(path.read_bytes())
                if digest(record['active']) != record['active_sha256']:
                    raise RecoveryError('Active skill content differs from the registered version.')
                source = record['active']
        folder = snapshot / name
        folder.mkdir(parents=True, exist_ok=False)
        atomic_text(folder / 'SKILL.md', source)
    return dict(version='research-skills-v1', mode=mode, selected=selected,
                hashes={name: digest((snapshot / name / 'SKILL.md').read_text(encoding='utf-8'))
                        for name in selected})


def options(ledger):
    path = ledger.directory / 'run.json'
    spec = json.loads(path.read_bytes()).get('skills_policy') if path.is_file() else None
    with ledger.store.transaction() as conn:
        row = conn.execute("SELECT payload FROM records WHERE kind='skills_policy' AND id='singleton'").fetchone()
        if row is not None and json.loads(row[0]) != spec:
            raise RecoveryError('Skill selection differs from its durable binding.')
        if spec is None:
            return {}
        if spec.get('version') != 'research-skills-v1' or spec.get('mode') not in MODES:
            raise RecoveryError('Unsupported saved skill policy.')
        selected = spec['selected']
        expected = len(NAMES) if spec['mode'] == 'all' else 1 if spec['mode'] == 'on-demand' else 0
        if len(selected) != expected or len(set(selected)) != expected or not set(selected) <= set(NAMES):
            raise RecoveryError('Invalid saved skill selection.')
        directory = ledger.directory / 'skills'
        if selected:
            if {p.name for p in directory.iterdir()} != set(selected):
                raise RecoveryError('Skill snapshot inventory changed.')
            for name in selected:
                skill = directory / name / 'SKILL.md'
                if not skill.resolve().is_relative_to(directory.resolve()) or digest(
                        skill.read_text(encoding='utf-8')) != spec['hashes'].get(name):
                    raise RecoveryError('Frozen skill content changed.')
        if row is None:
            if any(json.loads(raw[0]).get('event') == 'model_started'
                   for raw in conn.execute("SELECT payload FROM events")):
                raise RecoveryError('Cannot attach skills after a model request.')
            conn.execute("INSERT INTO records VALUES ('skills_policy','singleton',?)", (json.dumps(spec),))
    if not selected:
        return {}
    from deepagents.backends import FilesystemBackend
    return dict(backend=FilesystemBackend(root_dir=directory.resolve(), virtual_mode=True), skills=['/'])

