"""Créneaux prévisionnels locaux, sans modification du compte Skello."""
import json
import uuid
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from icalendar import Calendar, Event
import recurring_ical_events
from skello_money import calculate

EMPTY = b'BEGIN:VCALENDAR\r\nVERSION:2.0\r\nEND:VCALENDAR\r\n'


def interval(item, zone):
    day = date.fromisoformat(item['date'])
    start = datetime.combine(day, time.fromisoformat(item['start']), zone)
    end = datetime.combine(day, time.fromisoformat(item['end']), zone)
    if end == start:
        raise ValueError('Les heures de début et fin doivent être différentes.')
    if end < start:
        end += timedelta(days=1)
    return start, end


def load(path):
    path = Path(path)
    if not path.exists():
        return []
    rows = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(rows, list):
        raise ValueError('Fichier des ajouts invalide.')
    return rows


def save(path, rows):
    path = Path(path)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(path)


def create(day, start, end, zone):
    item = {'id': str(uuid.uuid4()), 'date': day, 'start': start, 'end': end}
    interval(item, zone)
    return item


def estimate(data, manual, start, end, rate, pause, contains, zone):
    source = calculate(data, start, end, rate, pause, contains, zone)
    combined = Calendar()
    combined.add('version', '2.0')
    occupied = []
    for shift in source['shifts']:
        a, b = datetime.fromisoformat(shift['debut']), datetime.fromisoformat(shift['fin'])
        occupied.append((a, b))
        event = Event()
        event.add('uid', str(uuid.uuid4()))
        event.add('dtstart', a)
        event.add('dtend', b)
        combined.add_component(event)
    manual_days = set()
    count = 0
    for item in manual:
        a, b = interval(item, zone)
        if b <= start or a >= end:
            continue
        if any(a < y and b > x for x, y in occupied):
            raise ValueError(f"Le créneau manuel du {item['date']} ({item['start']}–{item['end']}) chevauche un autre créneau. Supprime le doublon dans « Mes ajouts ».")
        occupied.append((a, b))
        event = Event()
        event.add('uid', item['id'])
        event.add('dtstart', a)
        event.add('dtend', b)
        combined.add_component(event)
        cursor = max(a, start)
        while cursor < min(b, end):
            manual_days.add(cursor.date().isoformat())
            cursor = datetime.combine(cursor.date() + timedelta(days=1), time.min, zone)
        count += 1
    result = calculate(combined.to_ical(), start, end, rate, pause, '', zone)
    for key in ('premier_evenement_source', 'dernier_evenement_source', 'evenements_sans_horaires_ignores'):
        result[key] = source[key]
    for row in result['jours']:
        row['manuel'] = row['date'] in manual_days
    result['manual_count'] = count
    return result
