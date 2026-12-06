"""Application-neutral analysis of raw multiplayer observations."""
import json
import math
from pathlib import Path


def read_observations(path):
    projectiles, npcs = {}, {}
    if not Path(path).exists():
        return projectiles, npcs
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        row = json.loads(line)
        for p in row.get('projectiles', []):
            projectiles.setdefault(p.get('qualifiedType', p['type']), []).append(dict(p, frame=row['frame']))
        for n in row.get('npcs', []):
            npcs.setdefault(str(n['whoAmI']), []).append(n)
    return projectiles, npcs


def summarize(samples):
    previous = {}
    intervals = 0
    maximum_step = 0.0
    owners_by_frame = {}
    points_by_identity = {}
    for p in samples:
        key = (p['owner'], p['identity'])
        old = previous.get(key)
        if old is None or p['frame'] > old['frame'] + 1:
            intervals += 1
        if old is not None and p['frame'] == old['frame'] + 1:
            maximum_step = max(maximum_step, math.dist((p['x'], p['y']), (old['x'], old['y'])))
        previous[key] = p
        points_by_identity.setdefault(key, []).append((p['x'], p['y']))
        owners_by_frame.setdefault(p['frame'], set()).add(p['owner'])
    points = [(p['x'], p['y']) for p in samples]
    finite = bool(points) and all(math.isfinite(v) for point in points for v in point)
    motion = max((math.hypot(max(x for x, _ in group) - min(x for x, _ in group),
                            max(y for _, y in group) - min(y for _, y in group))
                  for group in points_by_identity.values()), default=0.0) if finite else 0.0
    return {'identities': sorted({(p['owner'], p['identity']) for p in samples}),
            'owners': sorted({p['owner'] for p in samples}), 'samples': len(samples),
            'active_intervals': intervals, 'motion_pixels': motion,
            'max_step_pixels': maximum_step if finite else float('inf'),
            'max_simultaneous_owners': max(map(len, owners_by_frame.values()), default=0),
            'last_position': points[-1] if points else None, 'finite': finite}


def matching(summary, name):
    if name in summary: return summary[name]
    candidates = [v for k, v in summary.items() if k.split('/')[-1] == name]
    if len(candidates) > 1:
        raise ValueError(f'Ambiguous projectile name {name}; use Mod/Name')
    return candidates[0] if candidates else {}


def verify(run, args, result, observer_result, observer_reconnected_result=None):
    server, server_npcs = read_observations(run / 'server-projectiles.jsonl')
    observer, observer_npcs = read_observations(run / 'observer-projectiles.jsonl')
    summaries = {'server': {k: summarize(v) for k, v in server.items()},
                 'observer': {k: summarize(v) for k, v in observer.items()}}
    sides = ['server', 'observer'] if args.observer else ['server']
    npc_records = {'server': server_npcs, 'observer': observer_npcs}
    if observer_reconnected_result is not None:
        returned, returned_npcs = read_observations(run / 'reconnected-observer-projectiles.jsonl')
        summaries['reconnected_observer'] = {k: summarize(v) for k, v in returned.items()}
        npc_records['reconnected_observer'] = returned_npcs
        sides.append('reconnected_observer')
    checks = [('client scenario passed', bool(result.get('success')), result.get('errors', []))]
    if args.observer_scenario:
        checks.append(('observer scenario passed', bool(observer_result and observer_result.get('success')), None))
    if observer_reconnected_result is not None:
        checks.append(('reconnected observer scenario passed', observer_reconnected_result.get('success') is True,
                       observer_reconnected_result.get('errors', [])))
        for spec in args.expect_unique:
            name, _ = spec.split('=', 1)
            first = matching(summaries['observer'], name).get('identities')
            second = matching(summaries['reconnected_observer'], name).get('identities')
            checks.append((f'{name} identities persist across observer reconnect', bool(first) and first == second,
                           {'before': first, 'after': second}))
    for side in sides:
        summary = summaries[side]
        for option, field, mode in [('expect_unique', 'identities', 'length'), ('expect_owners', 'owners', 'length'),
                                    ('expect_simultaneous', 'max_simultaneous_owners', 'minimum'),
                                    ('expect_spawns', 'active_intervals', 'equal'), ('expect_motion', 'motion_pixels', 'minimum'),
                                    ('expect_max_step', 'max_step_pixels', 'maximum')]:
            for spec in getattr(args, option):
                name, expected = spec.split('=', 1)
                row = matching(summary, name)
                actual = row.get(field)
                if mode == 'length': actual = len(actual) if actual is not None else None
                passed = actual is not None and (actual >= float(expected) if mode == 'minimum' else
                    actual <= float(expected) if mode == 'maximum' else actual == float(expected))
                checks.append((f'{side} {name} {field} {mode} {expected}', passed, actual))
        for name, row in summary.items():
            checks.append((f'{side} {name} finite positions', row['finite'], None))
        for spec in args.expect_total_min:
            names, minimum = spec.split('=', 1)
            actual = sum(matching(summary, name).get('active_intervals', 0) for name in names.split(','))
            checks.append((f'{side} {names} total intervals >= {minimum}', actual >= float(minimum), actual))
    npc_summaries = {}
    for side in sides:
        records = npc_records[side]
        health = {}
        for key, rows in records.items():
            baseline = next((i for i, row in enumerate(rows) if row['life'] == row['lifeMax']), None)
            measured = rows[baseline:] if baseline is not None else rows
            health[key] = {'baseline_found': baseline is not None, 'min_life': min(r['life'] for r in measured),
                           'last_life': rows[-1]['life'], 'life_max': rows[-1]['lifeMax']}
        npc_summaries[side] = health
        if args.expect_damaged_npcs is not None or args.expect_undamaged_npcs is not None:
            checks.append((f'{side} NPC health baseline exists', bool(health) and all(n['baseline_found'] for n in health.values()), health))
        for option, damaged in [('expect_damaged_npcs', True), ('expect_undamaged_npcs', False)]:
            expected = getattr(args, option)
            if expected is not None:
                actual = sum((n['min_life'] < n['life_max']) == damaged for n in health.values())
                checks.append((f'{side} {option}', actual == expected, actual))
    if args.observer and (args.expect_damaged_npcs is not None or args.expect_undamaged_npcs is not None):
        for side in sides[1:]:
            checks.append((f'{side} NPC health matches server', npc_summaries['server'] == npc_summaries[side], npc_summaries))
    if args.expect_viewer_excursion is not None:
        positions = []
        for line in (run / 'server-projectiles.jsonl').read_text(encoding='utf-8').splitlines():
            positions.extend((p['x'], p['y']) for p in json.loads(line).get('players', []) if p['name'] == 'Viewer')
        actual = max((math.dist(positions[0], p) for p in positions), default=0)
        checks.append(('server observes second actor movement', bool(positions) and actual >= args.expect_viewer_excursion, actual))
    if args.capture_type:
        count = len(list((run / 'observer-frames').glob('*.png')))
        checks.append(('observer captured requested frames', count > 0, count))
    for spec in args.expect_final_distance:
        name, maximum = spec.split('=', 1)
        a = matching(summaries['server'], name).get('last_position')
        b = matching(summaries['observer'], name).get('last_position')
        distance = math.dist(a, b) if a and b else float('inf')
        checks.append((f'{name} final server/observer distance', distance <= float(maximum), distance))
    return {'run': str(run), **summaries, 'npc_health': npc_summaries, 'client_success': result.get('success'), 'checks': checks}
