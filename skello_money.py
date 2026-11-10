"""Estimation brute depuis un calendrier personnel Skello."""
import argparse
import json
import os
import sys
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from urllib.request import urlopen
from zoneinfo import ZoneInfo

from icalendar import Calendar
import recurring_ical_events
from dotenv import load_dotenv
from app_paths import data_directory


def number(value):
    result = Decimal(str(value).replace(',', '.'))
    if not result.is_finite() or result < 0:
        raise ValueError('Nombre positif ou nul attendu.')
    return result


def calculate(data, start, end, rate, pause, contains, zone):
    if not 0 <= pause < 60:
        raise ValueError('La pause par heure doit etre comprise entre 0 et 60 minutes (exclu).')
    calendar = Calendar.from_ical(data)
    source_dates = []
    for event in calendar.walk('VEVENT'):
        value = event.decoded('DTSTART', None)
        if isinstance(value, datetime):
            value = value.replace(tzinfo=zone) if value.tzinfo is None else value.astimezone(zone)
            source_dates.append(value.date())
        elif isinstance(value, date):
            source_dates.append(value)
    source_info = {
        'premier_evenement_source': min(source_dates).isoformat() if source_dates else None,
        'dernier_evenement_source': max(source_dates).isoformat() if source_dates else None,
    }
    rows = []
    seen = set()
    skipped = 0
    for event in recurring_ical_events.of(calendar).between(start, end):
        if str(event.get('STATUS', '')).upper() == 'CANCELLED':
            continue
        title = str(event.get('SUMMARY', 'Sans titre'))
        if contains and contains.casefold() not in title.casefold():
            continue
        a = event.decoded('DTSTART')
        b = event.decoded('DTEND', None)
        if b is None and event.get('DURATION') is not None:
            b = a + event.decoded('DURATION')
        if not isinstance(a, datetime) or not isinstance(b, datetime):
            skipped += 1
            continue
        a = a.replace(tzinfo=zone) if a.tzinfo is None else a.astimezone(zone)
        b = b.replace(tzinfo=zone) if b.tzinfo is None else b.astimezone(zone)
        if b <= start or a >= end:
            continue
        key = (str(event.get('UID', title)), a, b)
        if key in seen:
            continue
        seen.add(key)
        seconds = Decimal(str((b.astimezone(timezone.utc) - a.astimezone(timezone.utc)).total_seconds()))
        if seconds <= 0:
            raise ValueError('Un evenement a une duree nulle ou negative.')
        rows.append({'date': a.date().isoformat(), 'debut': a.isoformat(), 'fin': b.isoformat(), 'titre': title, '_seconds': seconds})
    rows.sort(key=lambda r: r['debut'])
    days = {}
    for row in rows:
        row.pop('_seconds')
        cursor = max(datetime.fromisoformat(row['debut']).astimezone(zone), start)
        finish = min(datetime.fromisoformat(row['fin']).astimezone(zone), end)
        while cursor < finish:
            midnight = datetime.combine(cursor.date() + timedelta(days=1), time.min, zone)
            segment_end = min(midnight, finish)
            day = cursor.date().isoformat()
            seconds = Decimal(str((segment_end.astimezone(timezone.utc) - cursor.astimezone(timezone.utc)).total_seconds()))
            days[day] = days.get(day, Decimal(0)) + seconds
            cursor = segment_end
    result = []
    total = Decimal(0)
    total_amount = Decimal(0)
    total_bonus = Decimal(0)
    for day, seconds in sorted(days.items()):
        planned = seconds / Decimal(3600)
        break_minutes = planned * pause
        hours = planned - break_minutes / Decimal(60)
        if hours < 0:
            raise ValueError('La pause depasse les heures du ' + day)
        total += hours
        sunday = date.fromisoformat(day).weekday() == 6
        bonus = hours * rate * (Decimal('0.30') if sunday else Decimal(0))
        amount = hours * rate + bonus
        total_amount += amount
        total_bonus += bonus
        result.append({'date': day, 'heures_planifiees': float(planned), 'pause_minutes': float(break_minutes), 'heures_payees': float(hours), 'majoration_pct': 30 if sunday else 0, 'majoration_euros': float(bonus.quantize(Decimal('.01'), rounding=ROUND_HALF_UP)), 'brut_euros': float(amount.quantize(Decimal('.01'), rounding=ROUND_HALF_UP))})
    return {**source_info, 'jours': result, 'shifts': rows, 'heures_total': float(total), 'majoration_total_euros': float(total_bonus.quantize(Decimal('.01'), rounding=ROUND_HALF_UP)), 'brut_total_euros': float(total_amount.quantize(Decimal('.01'), rounding=ROUND_HALF_UP)), 'evenements_sans_horaires_ignores': skipped}


def main():
    load_dotenv(data_directory() / '.env')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fichier', help='Calendrier ICS local ; sinon le lien est demande au lancement.')
    p.add_argument('--debut', required=True, type=date.fromisoformat)
    p.add_argument('--fin', required=True, type=date.fromisoformat, help='Dernier jour inclus')
    p.add_argument('--taux', default=os.getenv('TAUX_HORAIRE') or None, type=number, help='Taux horaire BRUT')
    p.add_argument('--pause', default=os.getenv('PAUSE_MINUTES_PAR_HEURE') or '3', type=number, help='Minutes non payees par heure planifiee ; 0 si deja exclues du calendrier')
    p.add_argument('--contient', default='', help='Ne garder que les titres contenant ce texte')
    p.add_argument('--zone', default=os.getenv('TIMEZONE') or 'Europe/Paris')
    p.add_argument('--sortie', help='Chemin JSON facultatif')
    args = p.parse_args()
    try:
        if args.taux is None:
            raise ValueError('Renseigne TAUX_HORAIRE dans .env ou --taux.')
        if args.pause is None:
            raise ValueError('Renseigne PAUSE_MINUTES_PAR_HEURE dans .env ou --pause.')
        if args.fin < args.debut:
            raise ValueError('La fin doit suivre le debut.')
        if args.fichier:
            data = Path(args.fichier).read_bytes()
        else:
            from getpass import getpass
            url = (os.getenv('SKELLO_URL') or getpass('Lien personnel Skello (saisie masquee) : ')).strip()
            if url.startswith('webcal://'):
                url = 'https://' + url[9:]
            if not url.startswith('https://'):
                raise ValueError('Un lien HTTPS ou webcal est requis.')
            try:
                with urlopen(url, timeout=30) as response:
                    data = response.read(10_000_001)
                if len(data) > 10_000_000:
                    raise ValueError()
            except Exception:
                raise ValueError('Lecture du calendrier impossible. Verifie le lien et la connexion.') from None
        zone = ZoneInfo(args.zone)
        start = datetime.combine(args.debut, time.min, zone)
        end = datetime.combine(args.fin + timedelta(days=1), time.min, zone)
        report = calculate(data, start, end, args.taux, args.pause, args.contient, zone)
        print(f"Dates des evenements du fichier source : {report['premier_evenement_source']} au {report['dernier_evenement_source']} (ne garantit pas un historique complet).")
        if not report['jours']:
            print('Aucune donnee exploitable pour cette selection : montant indetermine, pas de conclusion sur les heures travaillees. Importer un calendrier historique ou verifier dates et filtre.')
            return 0
        print('Estimation brute : dimanche +30 % inclus, hors autres majorations et primes.')
        for row in report['jours']:
            print(f"{row['date']} : {row['heures_payees']:.2f} h | {row['brut_euros']:.2f} EUR" + (' (dimanche +30 %)' if row['majoration_pct'] else ''))
        print(f"Majoration dimanche incluse : {report['majoration_total_euros']:.2f} EUR")
        print(f"TOTAL : {report['heures_total']:.2f} h | {report['brut_total_euros']:.2f} EUR brut")
        print('Evenements sans horaires ignores :', report['evenements_sans_horaires_ignores'])
        if not report['jours']:
            print('Aucun shift trouve : verifier la periode et le contenu du flux.')
        if args.sortie:
            Path(args.sortie).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    except Exception as exc:
        print('Erreur : ' + (str(exc) if isinstance(exc, ValueError) else 'Calendrier illisible ou configuration invalide.'), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
