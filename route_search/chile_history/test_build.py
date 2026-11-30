import unittest

from build import verify_original


class FrozenOverlapTest(unittest.TestCase):
    def setUp(self):
        self.old = [
            {'reference_month': '2026-08', 'freight': '101', 'archive_sha256': 'old8'},
            {'reference_month': '2026-09', 'freight': '102', 'archive_sha256': 'old9'},
        ]

    def test_new_month_is_accepted_without_skipping_older_frozen_months(self):
        original_months = [dict(row, freight=int(row['freight'])) for row in self.old]
        october = {'reference_month': '2026-10', 'freight': 105, 'archive_sha256': 'new'}
        verify_original(self.old, [*original_months, october])
        with self.assertRaisesRegex(ValueError, 'missing.*2026-09'):
            verify_original(self.old, [original_months[0], october])

    def test_revision_of_archive_rejected_even_if_amount_unchanged(self):
        with self.assertRaisesRegex(ValueError, '2026-09 differs: archive_sha256'):
            verify_original(self.old, [self.old[0], dict(self.old[1], archive_sha256='revised')])


if __name__ == '__main__':
    unittest.main()
