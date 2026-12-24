"""Regression tests for splitting DALEC files into hourly files."""
import os
from tempfile import TemporaryDirectory
import unittest

from Source.prepDALEC import split_csv_hourly


HEADER = (
    "DALEC (SN:12)\n"
    "---------OUTPUT FORMAT---------\n"
    "DeviceID,SerialNumber,Type,UTCtimestamp,Lat,Lon\n"
)


class TestSplitCsvHourly(unittest.TestCase):
    def test_output_written_to_output_directory(self):
        with TemporaryDirectory() as tmp:
            raw_dir = os.path.join(tmp, 'RAW')
            out_dir = os.path.join(tmp, 'hourly')
            os.makedirs(raw_dir)
            os.makedirs(out_dir)
            input_file = os.path.join(raw_dir, 'DALEC_12_2024-05-19_232814Z.TXT')
            with open(input_file, 'w', encoding='utf-8') as f:
                f.write(HEADER)
                for minute in range(0, 60, 2):
                    f.write(f"DALEC,12,Ed,2024-05-20T20:{minute:02d}:00.000Z,29.9,-87.1\n")
                    f.write(f"DALEC,12,Ed,2024-05-20T21:{minute:02d}:00.000Z,29.9,-87.1\n")

            split_csv_hourly(input_file, out_dir)

            self.assertEqual(
                sorted(os.listdir(out_dir)),
                ['DALEC_12_2024-05-20_2000.TXT', 'DALEC_12_2024-05-20_2100.TXT'])


if __name__ == '__main__':
    unittest.main()
