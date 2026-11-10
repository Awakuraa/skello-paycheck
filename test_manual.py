import unittest
import tempfile
from pathlib import Path
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo
import manual_shifts as m

class ManualTests(unittest.TestCase):
    def test_persistence_sunday_and_overlap(self):
        z = ZoneInfo('Europe/Paris')
        row = m.create('2026-11-29', '09:00', '17:00', z)
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / 'manual.json'
            m.save(p, [row])
            self.assertEqual(m.load(p), [row])
        args = (datetime(2026,11,1,tzinfo=z), datetime(2026,12,1,tzinfo=z), Decimal('10'), Decimal('3'), '', z)
        r = m.estimate(m.EMPTY, [row], *args)
        self.assertEqual(r['brut_total_euros'], 98.8)
        self.assertEqual(r['heures_total'], 7.6)
        self.assertTrue(r['jours'][0]['manuel'])
        with self.assertRaises(ValueError):
            m.estimate(m.EMPTY, [row,row], *args)
        data = b'BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nUID:skello\r\nDTSTART:20261129T080000Z\r\nDTEND:20261129T160000Z\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n'
        with self.assertRaises(ValueError):
            m.estimate(data, [row], *args)
        self.assertEqual(m.estimate(data, [], *args)['brut_total_euros'], 98.8)
        self.assertEqual(m.estimate(m.EMPTY, [], *args)['jours'], [])

if __name__ == '__main__':
    unittest.main()
