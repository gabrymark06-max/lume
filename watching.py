"""Avanzamento condiviso, con aggiornamenti atomici per titolo e profilo."""
import hashlib
import math
import os
from pathlib import Path
import time
import unicodedata
from urllib.parse import urlsplit

import psycopg
from psycopg.types.json import Jsonb


def clean_change(change):
    if not isinstance(change, dict) or not isinstance(change.get('url'), str) or len(change['url']) > 4096:
        raise ValueError('Titolo non valido.')
    url = urlsplit(change['url'])
    if url.scheme not in ('http', 'https') or not url.hostname or url.username or url.password:
        raise ValueError('Titolo non valido.')
    updated_at = float(change.get('updated_at', -1))
    if not math.isfinite(updated_at) or updated_at < 0:
        raise ValueError('Data di avanzamento non valida.')
    change_id = change.get('change_id')
    if not isinstance(change_id, str) or len(change_id) > 100:
        raise ValueError('Aggiornamento non valido.')
    result = {'url': change['url'], 'updated_at': min(updated_at, time.time() * 1000),
              'change_id': change_id, 'deleted': change.get('deleted') is True}
    if result['deleted']:
        return result
    position, duration = float(change.get('position') or 0), float(change.get('duration') or 0)
    if not all(math.isfinite(value) and 0 <= value <= 1e8 for value in (position, duration)):
        raise ValueError('Avanzamento non valido.')
    original = change.get('media') or {}
    if not isinstance(original, dict):
        raise ValueError('Titolo non valido.')
    media = {}
    for field in ('id', 'title', 'poster', 'backdrop', 'year', 'kind', 'channel_id', 'channel_name', 'series_url', 'imdb', 'imdb_id'):
        value = original.get(field)
        if isinstance(value, str) and len(value) <= 4096 or isinstance(value, (int, float)) and math.isfinite(value):
            media[field] = value
    episode = original.get('episode')
    if isinstance(episode, dict):
        media['episode'] = {field: episode[field] for field in ('url', 'label', 'kind')
                            if isinstance(episode.get(field), str) and len(episode[field]) <= 4096}
    media['url'] = change['url']
    return {**result, 'position': position, 'duration': duration, 'media': media, 'watched': change.get('watched') is True}


def connect():
    url = os.environ.get('LUME_DATABASE_URL')
    if not url:
        raise RuntimeError('Archivio di sincronizzazione non configurato.')
    return psycopg.connect(url, connect_timeout=8, sslmode='verify-full',
                           sslrootcert=str(Path(__file__).with_name('supabase-root.crt')),
                           options='-c statement_timeout=10000', prepare_threshold=None)


def sync(data):
    profile, changes = data.get('profile'), data.get('changes')
    if not isinstance(profile, str) or len(profile) > 80 or not isinstance(changes, list) or len(changes) > 1000:
        raise ValueError('Profilo o avanzamenti non validi.')
    profile = unicodedata.normalize('NFKC', profile).strip().lower() or 'principale'
    profile_key = hashlib.sha256(profile.encode()).hexdigest()
    changes = [clean_change(change) for change in changes]
    with connect() as connection:
        if changes:
            connection.execute('select pg_advisory_xact_lock(%s)', (int(profile_key[:16], 16) - 2**63,))
            with connection.cursor() as cursor:
                cursor.executemany('''
                    insert into lume.watching (profile, media_key, entry, updated_at)
                    values (%s, %s, %s, %s)
                    on conflict (profile, media_key) do update
                    set entry = excluded.entry, updated_at = excluded.updated_at
                    where lume.watching.updated_at < excluded.updated_at
                ''', [(profile_key, hashlib.sha256(row['url'].encode()).hexdigest(), Jsonb(row), row['updated_at']) for row in changes])
        entries = [row[0] for row in connection.execute(
            'select entry from lume.watching where profile=%s order by updated_at desc limit 1000', (profile_key,))]
    return {'entries': entries, 'server_time': time.time() * 1000}


def sync_state(state, deleted=()):
    """Importa anche la cronologia inviata dalle TV con il vecchio client."""
    profile = next((p for p in state.get('profiles', [])
                    if p.get('id') == state.get('active_profile')), None)
    changes = []
    for row in state.get('history', [])[:1000]:
        try:
            media = row.get('media', row)
            url = media.get('url', '')
            progress = state.get('progress', {}).get(url, {})
            changes.append(clean_change({**progress, 'url': url, 'media': media,
                                        'watched': row.get('watched', False),
                                        'updated_at': float(row.get('watched_at') or 0) * 1000,
                                        'change_id': 'legacy'}))
        except (ValueError, TypeError, AttributeError, OverflowError):
            continue
    changes.extend({'url': url, 'deleted': True, 'updated_at': time.time() * 1000,
                    'change_id': 'legacy-delete'} for url in deleted)
    result = sync({'profile': (profile or {}).get('name') or 'Principale', 'changes': changes})
    progress = {url: value for url, value in state.get('progress', {}).items()
                if urlsplit(url).scheme not in ('http', 'https')}
    history = [row for row in state.get('history', [])
               if urlsplit(row.get('media', row).get('url', '')).scheme not in ('http', 'https')]
    for entry in result['entries']:
        if entry.get('deleted'):
            continue
        progress[entry['url']] = {'position': entry['position'], 'duration': entry['duration']}
        if entry['media'].get('title'):
            history.append({'media': entry['media'], 'watched': entry['watched'],
                            'watched_at': entry['updated_at'] / 1000})
    history.sort(key=lambda row: row.get('watched_at', 0), reverse=True)
    state.update(progress=progress, history=history)
    if profile is not None:
        profile.setdefault('data', {}).update(progress=progress, history=history)
