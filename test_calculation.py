import unittest
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo
from skello_money import calculate


class PauseTests(unittest.TestCase):
    def compute(self, pause=3):
        data = b'BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nUID:a\r\nDTSTART:20261110T080000Z\r\nDTEND:20261110T120000Z\r\nSUMMARY:Travail\r\nEND:VEVENT\r\nBEGIN:VEVENT\r\nUID:b\r\nDTSTART:20261110T130000Z\r\nDTEND:20261110T170000Z\r\nSUMMARY:Travail\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n'
        zone = ZoneInfo('Europe/Paris')
        return calculate(data, datetime(2026, 11, 1, tzinfo=zone), datetime(2026, 12, 1, tzinfo=zone), Decimal('12.31'), Decimal(pause), '', zone)

    def test_split_day_proportional_pause(self):
        result = self.compute()
        self.assertEqual(result['jours'][0]['pause_minutes'], 24)
        self.assertEqual(result['heures_total'], 7.6)
        self.assertEqual(result['brut_total_euros'], 93.56)

    def test_breaks_already_excluded(self):
        self.assertEqual(self.compute(0)['heures_total'], 8)

    def test_invalid_pause(self):
        with self.assertRaises(ValueError):
            self.compute(60)

    def test_source_dates_survive_empty_selection(self):
        zone = ZoneInfo('Europe/Paris')
        data = b'BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nUID:later\r\nDTSTART:20260814T120000Z\r\nDTEND:20260814T160000Z\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n'
        result = calculate(data, datetime(2026,6,26,tzinfo=zone), datetime(2026,7,28,tzinfo=zone), Decimal('12.31'), Decimal(3), '', zone)
        self.assertEqual(result['jours'], [])
        self.assertEqual(result['premier_evenement_source'], '2026-08-14')

    def test_sunday_and_midnight(self):
        zone = ZoneInfo('Europe/Paris')
        # Samedi 22 h -> dimanche 02 h locales : deux heures de chaque cote.
        data = b'BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nUID:night\r\nDTSTART:20261107T210000Z\r\nDTEND:20261108T010000Z\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n'
        result = calculate(data, datetime(2026,11,1,tzinfo=zone), datetime(2026,12,1,tzinfo=zone), Decimal('10'), Decimal('3'), '', zone)
        self.assertEqual([d['majoration_pct'] for d in result['jours']], [0, 30])
        self.assertEqual([d['brut_euros'] for d in result['jours']], [19, 24.7])
        self.assertEqual(result['brut_total_euros'], 43.7)
        self.assertEqual(result['majoration_total_euros'], 5.7)
        clipped = calculate(data, datetime(2026,11,8,tzinfo=zone), datetime(2026,11,9,tzinfo=zone), Decimal('10'), Decimal('3'), '', zone)
        self.assertEqual(clipped['brut_total_euros'], 24.7)


if __name__ == '__main__':
    unittest.main()
