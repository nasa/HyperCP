import os
import glob
import unittest

# Command line usage:
# python -m unittest Tests.test_sample_data
#
# Will run the sample configurations however they were left at run time.

os.environ['HYPERINSPACE_CMD'] = 'TRUE'
root = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir))


class TestManualTriOS(unittest.TestCase):
    def setUp(self):
        # Load files to process
        self.path_to_data = os.path.join(root, 'Data', 'Sample_Data', 'Manual_TriOS')
        self.anc_filename = os.path.join(self.path_to_data, 'FICE22_manual_TriOS_Ancillary.sb')
        self.cfg_filename = os.path.join(root, 'Config', 'sample_TRIOS_NOTRACKER.cfg')
        self.files = sorted(glob.glob(os.path.join(self.path_to_data, 'RAW', '*.mlb')))

    def test_manual_trios(self):
        from Main import Command
        os.chdir(root)  # Need to switch to root as path in Config files are relative
        Command(self.cfg_filename, 'RAW', self.files, self.path_to_data,'L1A',
                self.anc_filename, processMultiLevel=True)


class TestTriOSEsOnly(unittest.TestCase):
    def setUp(self):
        # Load files to process
        self.path_to_data = os.path.join(root, 'Data', 'Sample_Data', 'TriOS_EsOnly')
        self.anc_filename = os.path.join(self.path_to_data, 'ANC', 'PVST_VDIUP_Ancillary_20250409.sb')
        self.cfg_filename = os.path.join(root, 'Config', 'sample_TRIOS_ESONLY.cfg')
        self.files = sorted(glob.glob(os.path.join(self.path_to_data, 'RAW', '*.mlb')))

    def test_trios_es_only(self):
        from Main import Command
        os.chdir(root)  # Need to switch to root as path in Config files are relative
        Command(self.cfg_filename, 'RAW', self.files, self.path_to_data,'L1A',
                self.anc_filename, processMultiLevel=True)


class TestPySAS(unittest.TestCase):
    def setUp(self):
        # Load files to process
        self.path_to_data = os.path.join(root, 'Data', 'Sample_Data', 'pySAS')
        self.anc_filename = os.path.join(self.path_to_data, 'FICE22_pySAS_Ancillary.sb')
        self.cfg_filename = os.path.join(root, 'Config', 'sample_SEABIRD_pySAS.cfg')
        self.files = sorted(glob.glob(os.path.join(self.path_to_data, 'RAW', '*.raw')))

    def test_pysas(self):
        from Main import Command
        os.chdir(root)  # Need to switch to root as path in Config files are relative
        for file in self.files:
            Command(self.cfg_filename, 'RAW', file, self.path_to_data,'L1A',
                    self.anc_filename, processMultiLevel=True)


class TestSeabirdSolarTracker(unittest.TestCase):
    def setUp(self):
        # Load files to process
        self.path_to_data = os.path.join(root, 'Data', 'Sample_Data', 'SolarTracker')
        self.anc_filename = os.path.join(self.path_to_data, 'KORUS_SOLARTRACKER_Ancillary.sb')
        self.cfg_filename = os.path.join(root, 'Config', 'sample_SEABIRD_SOLARTRACKER.cfg')
        self.files = sorted(glob.glob(os.path.join(self.path_to_data, 'RAW', '*.RAW')))

    def test_seabird_solar_tracker(self):
        from Main import Command
        os.chdir(root)  # Need to switch to root as path in Config files are relative
        for file in self.files:
            Command(self.cfg_filename, 'RAW', file, self.path_to_data,'L1A',
                    self.anc_filename, processMultiLevel=True)


class TestInsituMarineOpticsDALEC(unittest.TestCase):
    def setUp(self):
        # Load files to process
        self.path_to_data = os.path.join(root, 'Data', 'Sample_Data', 'DALEC')
        self.anc_filename = os.path.join(self.path_to_data, 'VIIRS2024_DALEC_Ancillary.sb')
        # print(f'Ancillary FILE: {self.anc_filename}\n\n')
        self.cfg_filename = os.path.join(root, 'Config', 'sample_DALEC.cfg')
        self.files = sorted(glob.glob(os.path.join(self.path_to_data, 'RAW', '*.TXT')))

    def test_marine_optics_dalec(self):
        from Main import Command
        os.chdir(root)  # Need to switch to root as path in Config files are relative
        for file in self.files:
            Command(self.cfg_filename, 'RAW', file, self.path_to_data,'L1A',
                    self.anc_filename, processMultiLevel=True)

class TestPMLSoRad(unittest.TestCase):
    def setUp(self):
        # Load files to process
        self.path_to_data = os.path.join(root, 'Data', 'Sample_Data', 'SoRad')
        self.anc_filename = os.path.join(self.path_to_data, 'Robot_Shakedown_Ancillary.sb')
        self.cfg_filename = os.path.join(root, 'Config', 'sample_TRIOS_SoRad.cfg')
        self.files = sorted(glob.glob(os.path.join(self.path_to_data, 'RAW', '*.hdf')))

    def test_marine_optics_dalec(self):
        from Main import Command
        os.chdir(root)  # Need to switch to root as path in Config files are relative
        for file in self.files:
            Command(self.cfg_filename, 'RAW', file, self.path_to_data,'L1A',
                    self.anc_filename, processMultiLevel=True)

if __name__ == '__main__':
    unittest.main()
