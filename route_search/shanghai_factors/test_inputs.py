import json
import unittest
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path

P = Path(__file__).resolve().parent
spec = spec_from_file_location('shanghai_factor_build', P/'build.py')
b = module_from_spec(spec)
spec.loader.exec_module(b)


class ArchivedFactors(unittest.TestCase):
    def test_holidays_cross_year_wait_until_both_notices(self):
        rows = {str(r[1]):r for r in b.holiday_rows(json.loads((P/'holidays.json').read_text(encoding='utf8')))}
        self.assertEqual((rows['2026-12-28'][2],rows['2026-12-28'][3]),('2026-11-05T17:00:00+08:00',3))
        self.assertEqual(rows['2026-12-14'][3],0)
        self.assertEqual(rows['2026-02-16'][3],7)
        self.assertNotIn('2027-12-27',rows)

    def test_archived_correction_not_available_in_first_week(self):
        rows=list(b.fuel_rows(P/'alfred_wjfuelusgulf.csv'))
        selected=[r for r in rows if str(r[1])=='2024-05-27']
        self.assertEqual([r[3] for r in selected],['2.349','1.762','2.349','2.335'])
        self.assertEqual(selected[-1][2][:10],'2024-07-10')
        delayed=[r for r in rows if str(r[1])=='2024-06-03']
        self.assertEqual([(r[2][:10],r[3]) for r in delayed],[('2024-07-10','2.253')])


if __name__=='__main__':unittest.main()
