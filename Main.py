"""
HyperInSPACE Community Processor (HyperCP) is the successor to the
Hyperspectral In situ Support for PACE (HyperInSPACE) project. It is
designed to process above-water, hyperspectral radiometry from
Satlantic/Sea-Bird HyperSAS instruments and TriOS RAMSES instruments.
See README.md for installation instructions and processor guide.
See Changelog.md for software updates.
See HyperCP_Project_guidelines.md and HyperCP_Project_guidelines_APPENDIX.md
for collaboration guidelines and contact information.
See the Discussions tab on GitHub for software support and development
forum.
"""

import argparse
import os
import sys
import time
from PyQt5 import QtCore, QtGui, QtWidgets

from Source import PACKAGE_DIR as CODE_HOME
from Source import PATH_TO_DATA
from Source.MainConfig import MainConfig
from Source.Controller import Controller
from Source.ConfigFile import ConfigFile
from Source.ConfigWindow import ConfigWindow
from Source.GetAnc_credentials import GetAnc_credentials
from Source.SeaBASSHeader import SeaBASSHeader
from Source.SeaBASSHeaderWindow import SeaBASSHeaderWindow
# from Source.Utilities import Utilities
import Source.utils.filing as filing

# import traceback

VERSION = "1.2.19a"


class Window(QtWidgets.QWidget):
    """Window is the main GUI container"""

    def __init__(self, parent=None):
        super().__init__(parent)

        self._initial_load_done = False
        self._is_updating_config = False
        self.inputDirectory = ""
        self.outputDirectory = ""
        self.ancFile = ""
        self.ancFileDir = ""

        icon_path = os.path.join(os.path.dirname(__file__), 'Data', 'Img', 'logo.ico')
        self.setWindowIcon(QtGui.QIcon(icon_path))

        # Create - if inexistent - directories Plots, Config and Logs
        hypercpDirs = ["Config", "Logs"]
        for directory in hypercpDirs:
            dirPath = os.path.join(CODE_HOME, directory)
            if not os.path.exists(dirPath):
                os.makedirs(dirPath)

        # Confirm that core data files are in place. Download if necessary.
        fpfZhang = os.path.join(CODE_HOME, "Data", "Zhang_rho_db_expanded.mat")
        if not os.path.exists(fpfZhang):
            filing.downloadZhangDB(fpfZhang)

        # Confirm that core data files are in place. Download if necessary.
        fpfZhangLUT = os.path.join(CODE_HOME, "Data", "Z17_LUT_40.nc")
        if not os.path.exists(fpfZhangLUT):
            filing.downloadZhangLUT(fpfZhangLUT)

        # Confirm that core data files are in place. Download if necessary.
        fpfZhangLUT = os.path.join(CODE_HOME, "Data", "Z17_LUT_30.nc")
        if not os.path.exists(fpfZhangLUT):
            filing.downloadZhangLUT(fpfZhangLUT)

        self.initUI()


    def initUI(self):
        """Initialize the user interface"""
        # Main window configuration restore
        MainConfig.loadConfig(
            MainConfig.fileName, VERSION
        )
        MainConfig.settings["version"] = VERSION

        # Test that current In/Out folders and ancillary file are valid
        if not os.path.isdir(MainConfig.settings["inDir"]):
            MainConfig.settings["inDir"] = CODE_HOME
        if not os.path.isdir(MainConfig.settings["outDir"]):
            MainConfig.settings["outDir"] = CODE_HOME
        if not os.path.isdir(MainConfig.settings["ancFileDir"]):
            MainConfig.settings["ancFileDir"] = CODE_HOME
        if not os.path.isfile(
            os.path.join(MainConfig.settings["ancFileDir"],MainConfig.settings["ancFile"])):
            MainConfig.settings["ancFile"] = ""

        # Banner
        banner = QtWidgets.QLabel(self)
        pixmap = QtGui.QPixmap(
            os.path.join(CODE_HOME, "Data", "Img", "banner_530x151.png")
        )
        banner.setPixmap(pixmap)
        banner.setAlignment(QtCore.Qt.AlignCenter)

        # Configuration File section
        configLabel = QtWidgets.QLabel("Select/Create Configuration File", self)
        configLabel_font = configLabel.font()
        configLabel_font.setPointSize(10)
        configLabel_font.setBold(True)
        configLabel.setFont(configLabel_font)

        self.fsm = QtWidgets.QFileSystemModel()
        self.fsm.setNameFilters(["*.cfg"])
        self.fsm.setNameFilterDisables(False)  # This activates the Filter (on Win10)
        self.fsm.setFilter(QtCore.QDir.NoDotAndDotDot | QtCore.QDir.Files)

        self.configComboBox = QtWidgets.QComboBox(self)
        self.configComboBox.setModel(self.fsm)
        self.configComboBox.setRootModelIndex(
            self.fsm.setRootPath(os.path.join(CODE_HOME, "Config"))
        )
        self.fsm.directoryLoaded.connect(self.on_directoryLoaded)
        self.configComboBox.currentTextChanged.connect(self.comboBox1Changed)

        self.configNewButton = QtWidgets.QPushButton("New", self)
        self.configEditButton = QtWidgets.QPushButton("Edit", self)
        self.configDeleteButton = QtWidgets.QPushButton("Delete", self)

        self.configNewButton.clicked.connect(self.configNewButtonPressed)
        self.configEditButton.clicked.connect(self.configEditButtonPressed)
        self.configDeleteButton.clicked.connect(self.configDeleteButtonPressed)

        self.inDirLabel = QtWidgets.QLabel("Input Data Parent Directory", self)
        self.inputDirectory = MainConfig.settings["inDir"]
        self.inDirButton = QtWidgets.QPushButton(self.inputDirectory, self)
        self.inDirButton.clicked.connect(self.inDirButtonPressed)

        self.outDirLabel = QtWidgets.QLabel("Output Directory", self)
        self.outputDirectory = MainConfig.settings["outDir"]
        self.outDirButton = QtWidgets.QPushButton(self.outputDirectory, self)
        self.outDirButton.clicked.connect(self.outDirButtonPressed)
        # self.outDirButton.setGeometry(200, 150, 100, 40)
        self.outDirButton.resize(50, 100)

        self.outInDirButton = QtWidgets.QPushButton("^^^ Mimic Input Dir. vvv", self)
        self.outInDirButton.clicked.connect(self.outInDirButtonPressed)

        self.ancFileLabel = QtWidgets.QLabel(
            "Ancillary Data File (SeaBASS format; MUST USE UTC)"
        )
        self.ancFileLineEdit = QtWidgets.QLineEdit()
        self.ancFileLineEdit.setText(MainConfig.settings["ancFile"]) # Should not contain full path
        self.ancFileDir = MainConfig.settings["ancFileDir"]
        self.ancAddButton = QtWidgets.QPushButton("Add", self)
        self.ancRemoveButton = QtWidgets.QPushButton("Remove", self)

        self.ancAddButton.clicked.connect(self.ancAddButtonPressed)
        self.ancRemoveButton.clicked.connect(self.ancRemoveButtonPressed)

        singleLevelLabel = QtWidgets.QLabel("Single-Level Processing", self)
        singleLevelLabel_font = singleLevelLabel.font()
        singleLevelLabel_font.setPointSize(14)
        singleLevelLabel_font.setBold(True)
        singleLevelLabel.setFont(singleLevelLabel_font)

        self.singleL1aButton = QtWidgets.QPushButton(
            "Level 0 (Raw) --> Level 1A (HDF5)", self
        )
        self.singleL1aqcButton = QtWidgets.QPushButton("L1A --> L1AQC", self)
        self.singleL1bButton = QtWidgets.QPushButton("L1AQC --> L1B", self)
        self.singleL1bqcButton = QtWidgets.QPushButton("L1B --> L1BQC", self)
        self.singleL2Button = QtWidgets.QPushButton("L1BQC --> L2", self)

        self.singleL1aButton.clicked.connect(self.singleL1aClicked)
        self.singleL1aqcButton.clicked.connect(self.singleL1aqcClicked)
        self.singleL1bButton.clicked.connect(self.singleL1bClicked)
        self.singleL1bqcButton.clicked.connect(self.singleL1bqcClicked)
        self.singleL2Button.clicked.connect(self.singleL2Clicked)

        multiLevelLabel = QtWidgets.QLabel("Multi-Level Processing", self)
        multiLevelLabel_font = multiLevelLabel.font()
        multiLevelLabel_font.setPointSize(14)
        multiLevelLabel_font.setBold(True)
        multiLevelLabel.setFont(multiLevelLabel_font)

        self.multi2Button = QtWidgets.QPushButton("Raw (BIN) ----->> L2 (HDF5)", self)

        self.multi2Button.clicked.connect(self.multi2Clicked)

        popQueryLabel = QtWidgets.QLabel(
            "Suppress pop-up window on processing fail?", self
        )
        self.popQueryCheckBox = QtWidgets.QCheckBox("", self)
        if int(MainConfig.settings["popQuery"]) == 1:
            self.popQueryCheckBox.setChecked(True)
        # self.popQueryCheckBoxUpdate() ##### BUG: <----- For some reason this breaks ConfigFile.saveConfig
        self.popQueryCheckBox.clicked.connect(self.popQueryCheckBoxUpdate)

        ########################################################################################
        # Add QtWidgets to the Window
        ########################################################################################
        vBox = QtWidgets.QVBoxLayout()

        vBox.addWidget(banner)
        vBox.addWidget(configLabel)
        vBox.addWidget(self.configComboBox)

        # Horizontal Box; New Edit Delete Buttons
        configHBox = QtWidgets.QHBoxLayout()
        configHBox.addWidget(self.configNewButton)
        configHBox.addWidget(self.configEditButton)
        configHBox.addWidget(self.configDeleteButton)
        vBox.addLayout(configHBox)
        # vBox.addStretch(1) # allows vBox to stretch open here when resized

        inDataHBox = QtWidgets.QHBoxLayout()
        inDataHBox.addWidget(self.inDirLabel)
        inDataHBox.addWidget(self.inDirButton)
        vBox.addLayout(inDataHBox)

        vBox.addWidget(self.outInDirButton)

        outHBox = QtWidgets.QHBoxLayout()
        outHBox.addWidget(self.outDirLabel)
        outHBox.addWidget(self.outDirButton)
        vBox.addLayout(outHBox)

        vBox.addWidget(self.ancFileLabel)
        vBox.addWidget(self.ancFileLineEdit)

        # vBox.addStretch(1)

        ancHBox = QtWidgets.QHBoxLayout()
        ancHBox.addWidget(self.ancAddButton)
        ancHBox.addWidget(self.ancRemoveButton)

        vBox.addLayout(ancHBox)

        singleHBox = QtWidgets.QHBoxLayout()
        singleHBox.addWidget(singleLevelLabel)

        singleVBox = QtWidgets.QVBoxLayout()
        singleVBox.addWidget(self.singleL1aButton)
        singleVBox.addWidget(self.singleL1aqcButton)
        singleVBox.addWidget(self.singleL1bButton)
        singleVBox.addWidget(self.singleL1bqcButton)
        singleVBox.addWidget(self.singleL2Button)

        singleHBox.addLayout(singleVBox)
        vBox.addLayout(singleHBox)

        multiHBox = QtWidgets.QHBoxLayout()
        multiHBox.addWidget(multiLevelLabel)
        multiHBox.addWidget(self.multi2Button)
        vBox.addLayout(multiHBox)

        popQueryBox = QtWidgets.QHBoxLayout()
        popQueryBox.addWidget(popQueryLabel)
        popQueryBox.addWidget(self.popQueryCheckBox)
        vBox.addLayout(popQueryBox)

        # vBox.setContentsMargins(0, 0, 0, 0)
        # vBox.addStretch(1)
        self.setLayout(vBox)

        # self.setGeometry(300, 300, 290, 600)
        self.setWindowTitle(f"HyperCP Main v{MainConfig.settings['version']}")
        # self.setFixedSize(self.sizeHint())
        self.show()

    ########################################################################################
    # Build functionality methods
    def on_directoryLoaded(self):
        index = self.configComboBox.findText(MainConfig.settings["cfgFile"])
        self.configComboBox.setCurrentIndex(index)
        # MainConfig.saveConfig(MainConfig.fileName)

    def comboBox1Changed(self, value):
        if self._is_updating_config or not value:
            return

        # Echo loop guard
        if self._initial_load_done and value == MainConfig.settings.get('cfgFile'):
            return

        index = self.configComboBox.findText(value)

        # FSM signal block
        self.configComboBox.blockSignals(True)

        # Secondary echo loop guard
        self._is_updating_config = True


        # Save prior Config
        configPath = os.path.join(CODE_HOME, "Config", value)
        if value != MainConfig.settings.get('cfgFile'):
            # if not MainConfig.settings.get('cfgFile'):
            #     # In case the prior combo box was empty
            #     MainConfig.settings['cfgFile'] = value
            # Allow for deleting the old config, and should block saving over new config
            if MainConfig.settings.get('deleteConfig', False) is False and MainConfig.settings.get('cfgFile'):
                ConfigFile.saveConfig(MainConfig.settings['cfgFile'])
            MainConfig.settings["cfgFile"] = value
            # Save as relative. cfgPath includes path and file (unlike ancFilePath)
            MainConfig.settings["cfgPath"] = configPath.replace(CODE_HOME,'.')

        if os.path.isfile(configPath):
            # Load in the new configuration from file
            ConfigFile.loadConfig(value)

            # Set all sample data (internal repo) configuration paths to be relative for users
            for key in ['inDir', 'outDir', 'ancFileDir']:
                if key in ConfigFile.settings and PATH_TO_DATA in ConfigFile.settings[key]:
                    ConfigFile.settings[key] = ConfigFile.settings[key].replace(PATH_TO_DATA, './Data')

            # Check existence without breaking relative paths
            def validate_dir(path_str):
                if not path_str:
                    return ''
                # Convert back to absolute path JUST for the os check, to prevent false negatives
                check_path = path_str.replace('./Data', PATH_TO_DATA) if path_str.startswith('./Data') else path_str
                return path_str if os.path.isdir(check_path) else './Data'

            ConfigFile.settings['inDir'] = validate_dir(ConfigFile.settings.get('inDir', './Data'))
            ConfigFile.settings['outDir'] = validate_dir(ConfigFile.settings.get('outDir', './Data'))
            ConfigFile.settings['ancFileDir'] = validate_dir(ConfigFile.settings.get('ancFileDir', ''))
            anc_dir_check = \
                ConfigFile.settings['ancFileDir'].replace('./Data', PATH_TO_DATA) if \
                    ConfigFile.settings['ancFileDir'].startswith('./Data') else ConfigFile.settings['ancFileDir']
            anc_file = ConfigFile.settings.get('ancFile', '')
            if not os.path.isfile(os.path.join(anc_dir_check, anc_file)):
                ConfigFile.settings['ancFile'] = ''

            # Update memory
            MainConfig.settings["inDir"] = ConfigFile.settings['inDir']
            MainConfig.settings["outDir"] = ConfigFile.settings['outDir']
            MainConfig.settings["ancFileDir"] = ConfigFile.settings['ancFileDir']
            MainConfig.settings["ancFile"] = ConfigFile.settings['ancFile']
            self.inputDirectory = ConfigFile.settings['inDir']
            self.outputDirectory = ConfigFile.settings['outDir']
            self.ancFileDir = ConfigFile.settings['ancFileDir']
            self.ancFile = ConfigFile.settings['ancFile']

            # Update GUI
            self.inDirButton.setText(self.inputDirectory)
            self.outDirButton.setText(self.outputDirectory)
            # anc_to_paint = os.path.join(self.ancFileDir, ConfigFile.settings['ancFile']) if\
            #      ConfigFile.settings['ancFile'] else ""
            self.ancFileLineEdit.setText(ConfigFile.settings['ancFile'])

        ConfigFile.saveConfig(value)
        MainConfig.saveConfig(MainConfig.fileName)

        self._initial_load_done = True
        self.configComboBox.blockSignals(False)
        # Sync combobox
        if index >= 0:
            self.configComboBox.setCurrentIndex(index)
        # Unlock it after a tiny delay so the file system echo gets ignored
        QtCore.QTimer.singleShot(100, self._unlock_config)

    def _unlock_config(self):
        """Helper to release the lock after echoes have passed."""
        self._is_updating_config = False


    def configNewButtonPressed(self):
        # print("New Config Dialogue")
        fileName, ok = QtWidgets.QInputDialog.getText(
            self, "New Config File", "Enter File Name"
        )
        if ok:
            if not fileName.endswith(".cfg"):
                fileName = fileName + ".cfg"
            fp = os.path.join(CODE_HOME, "Config", fileName)
            if os.path.exists(fp):
                ret = QtWidgets.QMessageBox.question(
                    self,
                    "File Exists",
                    "Overwrite Config File?",
                    QtWidgets.QMessageBox.Yes
                    | QtWidgets.QMessageBox.No
                    | QtWidgets.QMessageBox.Cancel,
                    QtWidgets.QMessageBox.Cancel,
                )

                if ret == QtWidgets.QMessageBox.Yes:
                    print("Overwriting Config File:", fileName)
                    ConfigFile.createDefaultConfig(fileName, 1)
                    MainConfig.settings["cfgFile"] = ConfigFile.filename
                    seaBASSHeaderFileName = ConfigFile.settings["seaBASSHeaderFileName"]
                    print("Overwriting SeaBASSHeader File: ", seaBASSHeaderFileName)
                    SeaBASSHeader.createDefaultSeaBASSHeader(seaBASSHeaderFileName)
            else:
                print("Create New Config File: ", fileName)
                ConfigFile.createDefaultConfig(fileName, 1)
                MainConfig.settings["cfgFile"] = ConfigFile.filename
                seaBASSHeaderFileName = ConfigFile.settings["seaBASSHeaderFileName"]
                print("Creating New SeaBASSHeader File: ", seaBASSHeaderFileName)
                SeaBASSHeader.createDefaultSeaBASSHeader(seaBASSHeaderFileName)
            # MainConfig.saveConfig(MainConfig.fileName)

    def configEditButtonPressed(self):
        # print("Edit Config Dialogue")

        MainConfig.saveConfig(MainConfig.fileName)
        ConfigFile.saveConfig(ConfigFile.filename)

        configFileName = self.configComboBox.currentText()

        inputDir = self.inputDirectory
        configPath = os.path.join(CODE_HOME, "Config", configFileName)
        if os.path.isfile(configPath):
            configDialog = ConfigWindow(configFileName, inputDir, self)
            configDialog.show()
        else:
            message = "Not a Config File: " + configFileName
            QtWidgets.QMessageBox.critical(self, "Error", message)

    def configDeleteButtonPressed(self):
        # print("Delete Config Dialogue")

        if self._is_updating_config:
            return

        configFileName = self.configComboBox.currentText()
        configPath = os.path.join(CODE_HOME, "Config", configFileName)
        if os.path.isfile(configPath):
            configDeleteMessage = "Delete " + configFileName + "?"

            reply = QtWidgets.QMessageBox.question(
                self,
                "Message",
                configDeleteMessage,
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
                QtWidgets.QMessageBox.No,
            )

            if reply == QtWidgets.QMessageBox.Yes:
                ConfigFile.deleteConfig(configFileName)
                print(f'{configFileName} deleted')
        else:
            message = "Not a Config File: " + configFileName
            QtWidgets.QMessageBox.critical(self, "Error", message)
        # MainConfig.saveConfig(MainConfig.fileName)

        QtCore.QTimer.singleShot(100, self._unlock_config) # Sets _is_updating_config to False

    def inDirButtonPressed(self):
        newDir = QtWidgets.QFileDialog.getExistingDirectory(
            self, "Choose Directory.", self.inputDirectory,options=QtWidgets.QFileDialog.ShowDirsOnly
        )

        if self._is_updating_config or not newDir:
            return

        # Secondary echo loop guard
        self._is_updating_config = True

        if PATH_TO_DATA in newDir:
            newDir = newDir.replace(PATH_TO_DATA,'./Data')
        self.inputDirectory = newDir
        MainConfig.settings["inDir"] = newDir
        ConfigFile.settings["inDir"] = newDir

        current_config_file = self.configComboBox.currentText()
        ConfigFile.saveConfig(current_config_file)
        MainConfig.saveConfig(MainConfig.fileName)

        self.inDirButton.setText(self.inputDirectory)

        # Unlock it after a tiny delay so the file system echo gets ignored
        QtCore.QTimer.singleShot(100, self._unlock_config) # Sets _is_updating_config to False

        return self.inputDirectory

    def outDirButtonPressed(self):
        newDir = QtWidgets.QFileDialog.getExistingDirectory(
            self,
            "SUBDIRECTORIES FOR DATA LEVELS WILL BE CREATED HERE AUTOMATICALLY.",
            self.outputDirectory,
            options=QtWidgets.QFileDialog.ShowDirsOnly
        )

        if self._is_updating_config or not newDir:
            return

        # Secondary echo loop guard
        self._is_updating_config = True

        if PATH_TO_DATA in newDir:
            newDir = newDir.replace(PATH_TO_DATA,'./Data')
        self.outputDirectory = newDir
        MainConfig.settings["outDir"] = newDir
        ConfigFile.settings["outDir"] = newDir

        print("Data output directory changed: ", self.outputDirectory)
        print("NOTE: Subdirectories for data levels will be created here")
        print("      automatically, unless they already exist.")
        current_config_file = self.configComboBox.currentText()
        ConfigFile.saveConfig(current_config_file)
        MainConfig.saveConfig(MainConfig.fileName)

        self.outDirButton.setText(self.outputDirectory)

        # Unlock it after a tiny delay so the file system echo gets ignored
        QtCore.QTimer.singleShot(100, self._unlock_config)

        return self.outputDirectory

    def outInDirButtonPressed(self):

        if self._is_updating_config:
            return

        self.outputDirectory = self.inputDirectory
        print("Data output directory changed: ", self.outputDirectory)
        print("NOTE: Subdirectories for data levels will be created here")
        print("      automatically, unless they already exist.")

        # Secondary echo loop guard
        self._is_updating_config = True

        MainConfig.settings["outDir"] = self.outputDirectory
        ConfigFile.settings["outDir"] = self.outputDirectory
        current_config_file = self.configComboBox.currentText()
        ConfigFile.saveConfig(current_config_file)
        MainConfig.saveConfig(MainConfig.fileName)

        self.outDirButton.setText(self.outputDirectory)

        # Unlock it after a tiny delay so the file system echo gets ignored
        QtCore.QTimer.singleShot(100, self._unlock_config)

        return self.outputDirectory

    def ancAddButtonPressed(self):
        '''Ancillary File Add Dialogue")'''

        if self._is_updating_config:
            return

        # Secondary echo loop guard
        self._is_updating_config = True

        if self.ancFileDir == "" or self.ancFileLineEdit.text() == "":
            # Reverts to Input directory first
            self.ancFileDir = self.inputDirectory
            # Falls back to ./Data/Sample_Data
            if self.ancFileDir == "":
                self.ancFileDir = os.path.join(PATH_TO_DATA, "Sample_Data")
        # MainConfig.settings["ancFileDir"] = self.ancFileDir
        # ConfigFile.settings["ancFileDir"] = self.ancFileDir

        fnames = QtWidgets.QFileDialog.getOpenFileNames(
            self, "Select Ancillary Data File", self.ancFileDir,
            # options=self.options
        )
        if any(fnames):
            print(f'Ancillary file added: {fnames[0][0]}')
            ancDir = os.path.split(fnames[0][0])[0]
            ancFile = os.path.split(fnames[0][0])[1]
            if PATH_TO_DATA in ancDir:
                ancDir = ancDir.replace(PATH_TO_DATA,'./Data')
            MainConfig.settings["ancFileDir"] = ancDir
            MainConfig.settings["ancFile"] = ancFile
            ConfigFile.settings["ancFileDir"] = ancDir
            ConfigFile.settings["ancFile"] = ancFile
            MainConfig.saveConfig(MainConfig.fileName)
            ConfigFile.saveConfig(ConfigFile.filename)
            self.ancFileDir = ancDir
            self.ancFile = ancFile

            self.ancFileLineEdit.setText(ancFile)

        # Unlock it after a tiny delay so the file system echo gets ignored
        QtCore.QTimer.singleShot(100, self._unlock_config)

    def ancRemoveButtonPressed(self):
        # print("Wind File Remove Dialogue")

        if self._is_updating_config:
            return

        # Secondary echo loop guard
        self._is_updating_config = True

        MainConfig.settings["ancFile"] = ""
        ConfigFile.settings["ancFile"] = ""
        self.ancFileDir = ""
        MainConfig.settings["ancFileDir"] = ""
        ConfigFile.settings["ancFileDir"] = ""
        MainConfig.saveConfig(MainConfig.fileName)
        ConfigFile.saveConfig(ConfigFile.filename)

        self.ancFileLineEdit.setText("")

        # Unlock it after a tiny delay so the file system echo gets ignored
        QtCore.QTimer.singleShot(100, self._unlock_config)

    def processSingle(self, lvl):
        # print("Process Single-Level")

        t0Single = time.time()
        # Load Config file
        configFileName = self.configComboBox.currentText()
        #NOTE: Unline ancillary path/file, cfgPath is a full path WITH filename
        MainConfig.settings["cfgPath"] = os.path.join("./Config", configFileName)
        if not os.path.isfile(MainConfig.settings["cfgPath"]):
            message = "Not valid Config File: " + configFileName
            QtWidgets.QMessageBox.critical(self, "Error", message)
            return
        MainConfig.saveConfig(MainConfig.fileName)
        ConfigFile.loadConfig(configFileName)
        seaBASSHeaderFileName = ConfigFile.settings["seaBASSHeaderFileName"]
        SeaBASSHeader.loadSeaBASSHeader(seaBASSHeaderFileName)

        if lvl == "L1A":
            inLevel = "raw"
        elif lvl == "L1AQC":
            inLevel = "L1A"
        elif lvl == "L1B":
            inLevel = "L1AQC"
        elif lvl == "L1BQC":
            inLevel = "L1B"
        elif lvl == "L2":
            inLevel = "L1BQC"
        else:
            inLevel = None

        # Check for subdirectory associated with level chosen
        subInputDir = os.path.join(self.inputDirectory, inLevel)
        if os.path.exists(subInputDir):
            openFileNames = QtWidgets.QFileDialog.getOpenFileNames(
                self, "Open File", subInputDir
            )
            fileNames = openFileNames[0]  # The first element is the whole list

        else:
            openFileNames = QtWidgets.QFileDialog.getOpenFileNames(
                self, "Open File", self.inputDirectory
            )
            fileNames = openFileNames[0]  # The first element is the whole list

        print("Files:", openFileNames)
        if not fileNames:
            return

        print("Process Calibration Files")
        calFiles = ConfigFile.settings["CalibrationFiles"]

        # if flag_Trios == 0:
        calibrationMap = None
        if ConfigFile.settings["SensorType"].lower() in ["seabird", "dalec"]:
            calibrationMap = Controller.processCalibrationConfig(
                configFileName, calFiles
            )
        elif ConfigFile.settings["SensorType"].lower() in ["sorad", "trios", "trios es only"]:
            calibrationMap = Controller.processCalibrationConfigTrios(calFiles)

        if not calibrationMap:
            print(
                "No calibration files found. \n"
                "Check Config directory for your instrument files.\n"
                "Check that calibration files are enabled in the Configuration window.\n"
            )
            return

        print("Output Directory:", os.path.abspath(self.outputDirectory))
        if not self.outputDirectory[0]:
            print("Bad output directory.")
            return

        Controller.processFilesSingleLevel(
            self.outputDirectory, fileNames, calibrationMap, lvl)
        t1Single = time.time()
        print(f"Time elapsed: {str(round((t1Single-t0Single)/60))} minutes")

    def closeEvent(self, event):
        configFileName = self.configComboBox.currentText()
        # MainConfig.settings["cfgPath"] = os.path.join("./Config", configFileName)
        MainConfig.saveConfig(MainConfig.fileName)
        ConfigFile.saveConfig(configFileName)
        event.accept()

    def singleL1aClicked(self):
        self.processSingle("L1A")

    def singleL1aqcClicked(self):
        self.processSingle("L1AQC")

    def singleL1bClicked(self):
        self.processSingle("L1B")

    def singleL1bqcClicked(self):
        self.processSingle("L1BQC")

    def singleL2Clicked(self):
        self.processSingle("L2")

    def processMulti(self):
        # print("Process Multi-Level")
        MainConfig.saveConfig(MainConfig.fileName)
        t0Multi = time.time()
        # Load Config file
        configFileName = self.configComboBox.currentText()
        configPath = os.path.join("./Config", configFileName)
        MainConfig.settings["cfgPath"] = configPath
        if not os.path.isfile(configPath):
            message = "Not valid Config File: " + configFileName
            QtWidgets.QMessageBox.critical(self, "Error", message)
            return
        ConfigFile.loadConfig(configFileName)

        # Select data files
        if not self.inputDirectory[0]:
            print("Bad input directory.")
            return

        openFileNames = QtWidgets.QFileDialog.getOpenFileNames(
            self, "Open File", self.inputDirectory
            # options=self.options
            )

        print("Files:", openFileNames)

        if not openFileNames[0]:
            return
        fileNames = openFileNames[0]

        print("Output Directory:", self.outputDirectory)
        if not self.outputDirectory:
            return

        calFiles = ConfigFile.settings["CalibrationFiles"]
        # To check instrument type
        if ConfigFile.settings["SensorType"].lower() in ["sorad", "trios", "trios es only"]:
            calibrationMap = Controller.processCalibrationConfigTrios(calFiles)
        elif ConfigFile.settings["SensorType"].lower() == "seabird":
            print("Process Calibration Files")
            filename = ConfigFile.filename
            calibrationMap = Controller.processCalibrationConfig(filename, calFiles)
        elif ConfigFile.settings["SensorType"].lower() == "dalec":
            filename = ConfigFile.filename
            calibrationMap = Controller.processCalibrationConfig(filename, calFiles)
        else:
            print("Error in configuration file: Sensor type not specified")
            # sys.exit()
            return

        Controller.processFilesMultiLevel(
            self.outputDirectory, fileNames, calibrationMap)
        t1Multi = time.time()
        print(f"Time elapsed: {str(round((t1Multi-t0Multi)/60))} Minutes")

    def multi2Clicked(self):
        """Sneaky work around until I can pass signals btw. windows"""
        self.processMulti()

    def popQueryCheckBoxUpdate(self):
        # print("Main - popQueryCheckBoxUpdate")
        MainConfig.settings["popQuery"] = int(self.popQueryCheckBox.isChecked())
        MainConfig.saveConfig(MainConfig.fileName)

    # def saveButtonClicked(self):
    #     print("Main - saveButtonClicked")
    #     MainConfig.saveConfig(MainConfig.fileName)


###################################################################################


class Command:
    """Class for batching without using the GUI. Scripted calls preferred, but
    direct call possible."""

    def __init__(
        self,
        configFP,
        from_level,
        iFile,
        dataDirectory,
        to_level,
        anc='',
        processMultiLevel=False,
    ):

        self.configFilename = configFP
        self.inputFile = iFile
        self.inputDirectory = os.path.join(dataDirectory, from_level)
        self.outputDirectory = dataDirectory
        self.level = to_level
        self.ancFileDir = os.path.split(anc)[0]
        self.ancFile = os.path.split(anc)[1]

        super().__init__()

        # Confirm that core data files are in place. Download if necessary.
        fpfZhang = os.path.join(CODE_HOME, "Data", "Zhang_rho_db_expanded.mat")
        if not os.path.exists(fpfZhang):
            # Utilities.downloadZhangDB(fpfZhang, force=True)
            filing.downloadZhangDB(fpfZhang, force=True)

        # Confirm that core data files are in place. Download if necessary.
        # fpfZhangLUT = os.path.join(CODE_HOME, "Data", "Zhang_rho_LUT.nc")
        fpfZhangLUT = os.path.join(CODE_HOME, "Data", "Z17_LUT_40.nc")
        if not os.path.exists(fpfZhangLUT):
            # Utilities.downloadZhangLUT(fpfZhangLUT, force=True)
            filing.downloadZhangLUT(fpfZhangLUT, force=True)

        # Confirm that core data files are in place. Download if necessary.
        fpfZhangLUT = os.path.join(CODE_HOME, "Data", "Z17_LUT_30.nc")
        if not os.path.exists(fpfZhangLUT):
            # Utilities.downloadZhangLUT(fpfZhangLUT, force=True)
            filing.downloadZhangLUT(fpfZhangLUT, force=True)

        # Create a default main config to be filled with cmd argument
        # to avoid reading the one generated with the GUI
        MainConfig.createDefaultConfig("cmdline_main.config", VERSION)
        MainConfig.fileName = "cmdline_main.config"

        # Update main configuration path with cmd line input
        MainConfig.settings["cfgFile"] = os.path.split(configFP)[-1]
        MainConfig.settings["cfgPath"] = configFP
        MainConfig.settings["version"] = VERSION
        MainConfig.settings["ancFile"] = self.ancFile
        MainConfig.settings["ancFileDir"] = self.ancFileDir
        MainConfig.settings["outDir"] = self.outputDirectory

        if isinstance(iFile,list):
            # Process the entire directory of the first file in the list
            MainConfig.settings["inDir"] = os.path.dirname(iFile[0])
        else:
            # Single file
            MainConfig.settings["inDir"] = os.path.dirname(iFile)
        # Now make it a list as it is expected to be
        # inputFile = [inputFile]

        ConfigFile.loadConfig(self.configFilename)

        # No GUI used: error message are display in prompt and not in graphical window
        MainConfig.settings["popQuery"] = 1 # 1 suppresses popup
        MainConfig.saveConfig(MainConfig.fileName)
        print("MainConfig - Config updated with cmd line arguments")

        calFiles = ConfigFile.settings["CalibrationFiles"]

        if ConfigFile.settings["SensorType"].lower() in ["sorad", "trios", "trios es only"]:
            calibrationMap = Controller.processCalibrationConfigTrios(calFiles)
        elif ConfigFile.settings["SensorType"].lower() == "seabird":
            # print("Process Calibration Files")
            filename = ConfigFile.filename
            calibrationMap = Controller.processCalibrationConfig(filename, calFiles)
        elif ConfigFile.settings["SensorType"].lower() == "dalec":
            # print("Process Calibration Files")
            filename = ConfigFile.filename
            calibrationMap = Controller.processCalibrationConfig(filename, calFiles)
        else:
            print(f'CalibrationConfig is not yet ready for {ConfigFile.settings["SensorType"]}')
            sys.exit()

        # Update the SeaBASS .hdr file in case changes were made to the configuration without using the GUI
        SeaBASSHeader.loadSeaBASSHeader(ConfigFile.settings["seaBASSHeaderFileName"])
        SeaBASSHeaderWindow.configUpdateButtonPressed(self, "config1")
        SeaBASSHeader.saveSeaBASSHeader(ConfigFile.settings["seaBASSHeaderFileName"])

        if processMultiLevel:
            if ConfigFile.settings["SensorType"].lower() in ["trios", "trios es only"] and to_level == "L1A":
                Controller.processFilesMultiLevel(
                    self.outputDirectory, iFile, calibrationMap)
            else:
                Controller.processFilesMultiLevel(
                    self.outputDirectory, [iFile], calibrationMap)
        else:
            # processSingleLevel is only prepared for a singleton file at a time
            Controller.processSingleLevel(
                self.outputDirectory, iFile, calibrationMap, to_level)


if __name__ == "__main__":
    # Arguments declaration
    ######## This section is not up to date. Scripted calls to Command are preferred. ##########
    parser = argparse.ArgumentParser(description="Arguments description")
    # Mandatory arguments
    required = parser.add_argument_group("Required arguments")
    required.add_argument(
        "-cmd",
        action="store_true",
        dest="cmd",
        help="To use for commandline mode. If not given, the GUI mode is run",
        default=None,
    )
    required.add_argument(
        "-c",
        action="store",
        dest="configFilePath",
        help="Path of the configuration file",
        default=None,
        type=str,
    )
    required.add_argument(
        "-i",
        action="store",
        dest="inputFile",
        help="Path of the input file",
        default=None,
        type=str,
    )
    required.add_argument(
        "-o",
        action="store",
        dest="outputDirectory",
        help="Path of the output folder",
        default=None,
        type=str,
    )
    required.add_argument(
        "-l",
        action="store",
        dest="level",
        help="Level of the generated file. e.g.: Computing RAW to L1A means -l L1A",
        choices=["L1A", "L1AQC", "L1B", "L1BQC", "L2"],
        default=None,
        type=str,
    )
    required.add_argument(
        "-m",
        action="store",
        dest="multiLevel",
        help="Single or multilevel processing (L0-L2): -m False",
        choices=["True", "False"],
        default="False",
        type=str,
    )
    required.add_argument(
        "-a",
        action="store",
        dest="ancFile",
        help="Path of the ancillary file",
        default=None,
        type=str,
    )

    args = parser.parse_args()

    # If the commandline option is given, check if all needed information are given
    if args.cmd and (
        args.configFilePath is None
        or args.inputFile is None
        or args.multiLevel is None
        or args.outputDirectory is None
        or args.level is None
    ):
        parser.error(
            "-cmd requires -c config -i inputFile -m multiLevel -o outputDirectory -l processingLevel"
        )
    # If the commandline option is given, check if all needed information are given
    if (
        args.cmd
        and args.level == "L1BQC"
        and (args.username is None or args.password is None)
    ):
        parser.error(
            "L1BQC processing requires username and password for https://oceancolor.gsfc.nasa.gov/"
        )

    # We store all arguments in variables
    cmd = args.cmd
    configFilePath = args.configFilePath
    inputFile = args.inputFile
    outputDirectory = args.outputDirectory
    level = args.level
    ancFile = args.ancFile #Full path file
    multiLevel = args.multiLevel

    # If the cmd argument is given, run the Command class without the GUI
    if cmd:
        os.environ["HYPERINSPACE_CMD"] = "TRUE" # Must be a string

        # Pop up credential windows if credentials not stored...
        GetAnc_credentials.credentialsWindow('NASA_Earth_Data')
        GetAnc_credentials.credentialsWindow('ECMWF_ADS')

        Command(configFilePath, inputFile, multiLevel, outputDirectory, level, ancFile)
    else:
        os.environ["HYPERINSPACE_CMD"] = "FALSE" # Must be a string

        app = QtWidgets.QApplication(sys.argv)
        win = Window()

        # Close the PyInstaller splash screen (only exists in the bundled app)
        try:
            import pyi_splash
            pyi_splash.close()
        except ImportError:
            pass

        sys.exit(app.exec_())
