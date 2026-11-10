"""Sauvegarde locale atomique de la dernière session."""
import base64
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

FIELDS = ('start', 'end', 'rate', 'pause', 'net_percent', 'filter', 'url')

def save(path, fields, data, zone):
    path = Path(path)
    payload = {'version': 1, 'saved_at': datetime.now(timezone.utc).isoformat(), 'fields': fields, 'zone': zone, 'calendar': base64.b64encode(data).decode('ascii')}
    fd, temporary = tempfile.mkstemp(prefix='session-', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

def load(path):
    path = Path(path)
    if not path.exists():
        return None
    payload = json.loads(path.read_text(encoding='utf-8'))
    if payload.get('version') != 1:
        raise ValueError('Version de session non reconnue.')
    if not all(isinstance(payload['fields'].get(key), str) for key in FIELDS):
        raise ValueError('Paramètres de session invalides.')
    payload['data'] = base64.b64decode(payload['calendar'], validate=True)
    if len(payload['data']) > 10_000_000:
        raise ValueError('Calendrier trop volumineux.')
    from icalendar import Calendar
    from zoneinfo import ZoneInfo
    Calendar.from_ical(payload['data'])
    ZoneInfo(payload['zone'])
    return payload
