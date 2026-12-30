"""Tests for the SeaBASS reader in Source/SB_support.py."""
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from Source.SB_support import readSB


HEADER = """/begin_header
/missing=-9999
/delimiter=comma
/start_date=20260203
/start_time=04:05:06[GMT]
/fields={fields},wind
/units={units},m/s
/end_header
"""

FULL = datetime(2026, 2, 3, 4, 5, 6, 250000)

# every layout named in the fd_datetime docstring , 2026-02-03 is day 34 of the year
LAYOUTS = (
    ('date,time', '20260203,04:05:06.25', FULL),
    ('year,month,day,hour,minute,second', '2026,2,3,4,5,6.25', FULL),
    ('year,month,day,time', '2026,2,3,04:05:06.25', FULL),
    ('date,hour,minute,second', '20260203,4,5,6.25', FULL),
    ('date_time', '2026-02-03 04:05:06.25', FULL),
    ('year,sdy,hour,minute,second', '2026,34,4,5,6.25', FULL),
    ('year,sdy,time', '2026,34,04:05:06.25', FULL),
    ('time', '04:05:06.25', FULL),
    ('hour,minute,second', '4,5,6.25', FULL),
    ('year,month,day,hour,minute', '2026,2,3,4,5', datetime(2026, 2, 3, 4, 5)),
    ('date,hour,minute', '20260203,4,5', datetime(2026, 2, 3, 4, 5)),
    ('year,sdy,hour,minute', '2026,34,4,5', datetime(2026, 2, 3, 4, 5)),
    ('year,month,day,hour', '2026,2,3,4', datetime(2026, 2, 3, 4)),
    ('date,hour', '20260203,4', datetime(2026, 2, 3, 4)),
    ('year,sdy,hour', '2026,34,4', datetime(2026, 2, 3, 4)),
    ('year,month,day', '2026,2,3', datetime(2026, 2, 3)),
    ('date', '20260203', datetime(2026, 2, 3)),
    ('year,sdy', '2026,34', datetime(2026, 2, 3)),
    ('station', '7', datetime(2026, 2, 3, 4, 5, 6)),
)


class TestReadSB(unittest.TestCase):
    """Read small SeaBASS files written on the fly."""

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'ancillary.sb'

    def read(self, fields, row):
        units = ','.join(['none'] * len(fields.split(',')))
        self.path.write_text(HEADER.format(fields=fields, units=units) + row + ',5.5\n')
        return readSB(str(self.path), no_warn=True)

    def test_fd_datetime_layouts(self):
        for fields, row, expected in LAYOUTS:
            with self.subTest(fields=fields):
                self.assertEqual(self.read(fields, row).fd_datetime(), [expected])

    def test_add_and_write(self):
        data = self.read('year,sdy', '2026,34')
        data.addDataToOutput(0, 'wt', 'degC', 12.5, False)

        out = self.path.with_name('out.sb')
        data.writeSBfile(str(out))

        again = readSB(str(out), no_warn=True)
        self.assertEqual(again.data['wt'], [12.5])
        self.assertEqual(again.data['wind'], [5.5])
        self.assertEqual(again.fd_datetime(), [datetime(2026, 2, 3)])


if __name__ == '__main__':
    unittest.main()
