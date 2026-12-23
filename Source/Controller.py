"""The controller module in Model-View-Controller"""
import os
import datetime
import collections
import threading
import numpy as np

from Source import PATH_TO_CONFIG, PACKAGE_DIR
from Source.HDFRoot import HDFRoot
from Source.MainConfig import MainConfig
from Source.ConfigFile import ConfigFile
from Source.ProcessL1aSeaBird import ProcessL1aSeaBird
from Source.ProcessL1aDALEC import ProcessL1aDALEC
from Source.ProcessL1aTriOS import ProcessL1aTriOS
from Source.ProcessL1aSoRad import ProcessL1aSoRad
from Source.AncillaryReader import AncillaryReader
from Source.ProcessL1aqc import ProcessL1aqc
from Source.CalibrationFileReader import CalibrationFileReader
from Source.CalibrationFile import CalibrationFile
from Source.ProcessL1b import ProcessL1b
from Source.ProcessL1bTriOS import ProcessL1bTriOS
from Source.ProcessL1bDALEC import ProcessL1bDALEC
from Source.ProcessL1bqc import ProcessL1bqc
from Source.ProcessL2 import ProcessL2
from Source.SeaBASSWriter import SeaBASSWriter
from Source.SeaBASSHeader import SeaBASSHeader
from Source.PDFreport import PDF
import Source.utils.loggingHCP as logging
import Source.utils.filing as filing
import Source.utils.plotting as plotting


class Controller:
    """The controller class in Model-View-Controller"""

    trios_L1A_files = []

    @staticmethod
    def writeReport(fileName, pathOut, outFilePath, level, inFilePath):
        print('Writing PDF Report...')
        numLevelDict = {'L1A':1,'L1AQC':2,'L1B':3,'L1BQC':4,'L2':5}
        numLevel = numLevelDict[level]

        # Reports are written during failure at any level or success at L2.
        # The highest level succesfully processed will have the correct configurations in the HDF attributes.

        #   Try to open current level. If this fails, open the previous level and use all the parameters
        #   from the attributes up to that level, then use the ConfigFile.settings for the current level parameters.
        try:
            # Processing successful at this level
            root = HDFRoot.readHDF5(outFilePath)
            fail = 0
            root.attributes['Fail'] = 0
        except FileNotFoundError:
            fail =1
            # Processing failed at this level. Open the level below it
            #   This won't work for ProcessL1A looking back for RAW...
            if level != 'L1A':
                try:
                    # Processing successful at the next lower level
                    # Shift from the output to the input directory
                    root = HDFRoot.readHDF5(inFilePath)
                except FileNotFoundError:
                    msg = "Controller.writeReport: Unable to open HDF file. May be open in another application."
                    if MainConfig.settings["popQuery"] == 0 and os.getenv('HYPERINSPACE_CMD') != 'TRUE':
                        logging.errorWindow("File Error", msg)
                    logging.writeLogFileAndPrint(msg)
                    return

            else:
                # Create a root with nothing but the fail flag in the attributes to pass to PDF reporting
                #   PDF will contain parameters from ConfigFile.settings
                root = HDFRoot()
                root.id = "/"
                root.attributes["HYPERINSPACE"] = MainConfig.settings["version"]
                root.attributes['TIME-STAMP'] = 'Null' # Collection time not preserved in failed RAW>L1A
            root.attributes['Fail'] = 1

        try:
            timeStamp = root.attributes['TIME-STAMP']
        except KeyError:
            timeStamp = 'Null'
        title = f'File: {fileName} Collected: {timeStamp}'

        # Reports
        reportPath = os.path.join(pathOut, 'Reports')
        if os.path.isdir(reportPath) is False:
            os.mkdir(reportPath)
        inLogPath = os.path.join(PACKAGE_DIR, 'Logs')

        inPlotPath = os.path.join(pathOut,'Plots')
        # # The inPlotPath is going to be different for L1A-L1E than L2 for many cruises...
        # # In that case, move up one directory
        # if os.path.isdir(os.path.join(inPlotPath, 'L1AQC_Anoms')) is False:
        #     inPlotPath = os.path.join(pathOut,'..','Plots')

        outHDF = os.path.split(outFilePath)[1]

        if fail:
            outPDF = os.path.join(reportPath, f'{os.path.splitext(outHDF)[0]}_fail.pdf')
        else:
            outPDF = os.path.join(reportPath, f'{os.path.splitext(outHDF)[0]}.pdf')

        pdf = PDF()
        pdf.set_title(title)
        pdf.set_author(f'HyperCP_{MainConfig.settings["version"]}')

        inLog = os.path.join(inLogPath,f'{fileName}_L1A.log')
        if os.path.isfile(inLog):
            print('Level 1A')
            pdf.print_chapter('L1A', 'Process RAW to L1A', inLog, inPlotPath, fileName, root)

        if numLevel > 1:
            print('Level 1AQC')
            inLog = os.path.join(inLogPath,f'{fileName}_L1A_L1AQC.log')
            if os.path.isfile(inLog):
                pdf.print_chapter('L1AQC', 'Process L1A to L1AQC', inLog, inPlotPath, fileName, root)

        if numLevel > 2:
            print('Level 1B')
            inLog = os.path.join(inLogPath,f'{fileName}_L1AQC_L1B.log')
            if os.path.isfile(inLog):
                pdf.print_chapter('L1B', 'Process L1AQC to L1B', inLog, inPlotPath, fileName, root)

        if numLevel > 3:
            print('Level 1BQC')
            inLog = os.path.join(inLogPath,f'{fileName}_L1B_L1BQC.log')
            if os.path.isfile(inLog):
                pdf.print_chapter('L1BQC', 'Process L1B to L1BQC', inLog, inPlotPath, fileName, root)

        if numLevel > 4:
            print('Level 2')
            # For L2, reset Plot directory
            inPlotPath = os.path.join(pathOut,'Plots')
            if 'STATION' in outFilePath:
                inLog = os.path.join(inLogPath,f'Stations_{fileName}_L1BQC_L2.log')
            else:
                inLog = os.path.join(inLogPath,f'{fileName}_L1BQC_L2.log')
            if os.path.isfile(inLog):
                pdf.print_chapter('L2', 'Process L1BQC to L2', inLog, inPlotPath, fileName, root)

        try:
            # pdf.output(name=outPDF, dest='F')
            pdf.output(name=outPDF)
        except Exception:
            msg = '**********************Unable to write the PDF file. It may be open in another program.**********************'
            logging.errorWindow("File Error", msg)
            logging.writeLogFileAndPrint(msg)

    @staticmethod
    def generateContext(calibrationMap):
        ''' Generate a calibration context map for the instrument suite '''

        for key in calibrationMap:
            cf = calibrationMap[key]
            cf.printd()
            # Satlantic HyperSAS-specific definitions
            if cf.id.startswith("SATHED"):
                cf.instrumentType = "Reference"
                cf.media = "Air"
                cf.measMode = "Surface"
                cf.frameType = "ShutterDark"
                cf.sensorType = cf.getSensorType()
            elif cf.id.startswith("SATHSE"):
                cf.instrumentType = "Reference"
                cf.media = "Air"
                cf.measMode = "Surface"
                cf.frameType = "ShutterLight"
                cf.sensorType = cf.getSensorType()
            elif cf.id.startswith("SATHLD"):
                cf.instrumentType = "SAS"
                cf.media = "Air"
                cf.measMode = "VesselBorne"
                cf.frameType = "ShutterDark"
                cf.sensorType = cf.getSensorType()
            elif cf.id.startswith("SATHSL"):
                cf.instrumentType = "SAS"
                cf.media = "Air"
                cf.measMode = "VesselBorne"
                cf.frameType = "ShutterLight"
                cf.sensorType = cf.getSensorType()
            elif cf.id.startswith("$GPRMC") or cf.id.startswith("$GPGGA"):
                cf.instrumentType = "GPS"
                cf.media = "Not Required"
                cf.measMode = "Not Required"
                cf.frameType = "Not Required"
                cf.sensorType = cf.getSensorType()
            elif cf.id.startswith("SATPYR"):
                cf.instrumentType = "SATPYR"
                cf.media = "Not Required"
                cf.measMode = "Not Required"
                cf.frameType = "Not Required"
                cf.sensorType = cf.getSensorType()
            elif cf.id.startswith("SATTHS"):
                cf.instrumentType = "SATTHS"
                cf.media = "Not Required"
                cf.measMode = "Not Required"
                cf.frameType = "Not Required"
                cf.sensorType = cf.getSensorType()
            else:
                cf.instrumentType = "SAS"
                cf.media = "Air"
                cf.measMode = "VesselBorne"
                cf.frameType = "LightAncCombined"
                cf.sensorType = cf.getSensorType()

    @staticmethod
    def processCalibrationConfig(configFileName, calFiles):
        ''' Read in SeaBird calibration files/configuration '''

        # print("processCalibrationConfig")
        calFolder = os.path.splitext(configFileName)[0] + "_Calibration"
        calPath = os.path.join(PATH_TO_CONFIG, calFolder)
        print("Read CalibrationFile ", calPath)
        calibrationMap = CalibrationFileReader.read(calPath)
        Controller.generateContext(calibrationMap)

        # Settings from Config file
        print("Apply ConfigFile settings")
        # print("calibrationMap keys:", calibrationMap.keys())
        # print("config keys:", calFiles.keys())

        for key in list(calibrationMap.keys()):
            # print(key)
            if key in calFiles.keys():
                if calFiles[key]["enabled"]:
                    calibrationMap[key].frameType = calFiles[key]["frameType"]
                else:
                    del calibrationMap[key]
            else:
                del calibrationMap[key]

        return calibrationMap

    @staticmethod
    def processCalibrationConfigTrios(calFiles):
        ''' Write calibration/configuration map for TriOS'''

        configFileName = ConfigFile.filename
        calFolder = os.path.splitext(configFileName)[0] + "_Calibration"
        calPath = os.path.join(PATH_TO_CONFIG, calFolder)
        print("Read CalibrationFile ", calPath)

        # print("processCalibrationConfig")
        calibrationMap = collections.OrderedDict()

        for key in list(calFiles.keys()):
            cf = CalibrationFile()
            if '.ini' in key:
                if calFiles[key]["enabled"]:
                    cf.id = key
                    cf.sensorType = calFiles[key]["frameType"]
                    cf.name = key
                    if calFiles[key]["frameType"] == 'ES':
                        cf.instrumentType = "Reference"
                    else:
                        cf.instrumentType = "TriOS"
                    cf.media = "Air"
                    cf.measMode = "Surface"
                    cf.frameType = calFiles[key]["frameType"]
                    calibrationMap[key] = cf

            # elif '.tdf' in key: # accounts for pseudo so-rad tdf
            #     if calFiles[key]["enabled"]:
            #         cf.id = key
            #         cf.name = key
            #         calibrationMap[key] = cf
        if ConfigFile.settings['SensorType'].lower() == 'sorad': # accounts for pseudo so-rad tdf
            cf = CalibrationFile()
            cf.id = 'sorad'
            cf.name = 'sorad'
            calibrationMap['sorad'] = cf

        return calibrationMap

    # @staticmethod
    # def processCalibrationConfigDalec(configFileName, calFiles):
    #     ''' Write pseudo calibration/configuration map for Dalec'''
    #     calFolder = os.path.splitext(configFileName)[0] + "_Calibration"
    #     calPath = os.path.join(PATH_TO_CONFIG, calFolder)

    #     # print("processCalibrationConfig")
    #     calibrationMap = collections.OrderedDict()

    #     for key in list(calFiles.keys()):
    #         cf = CalibrationFile()
    #         cf.id=key
    #         cf.name=os.path.join(calPath,key)
    #         cf.instrumentType = "Dalec"
    #         calibrationMap[key] = cf

    #     return calibrationMap

    @staticmethod
    def processAncData(fp):
        ''' Read in the ancillary field data file '''

        if fp is None or fp=='':
            return None
        elif not os.path.isfile(fp):
            logging.writeLogFileAndPrint("Specified ancillary file not found: " + fp)
            return None
        ancillaryData = AncillaryReader.readAncillary(fp)
        return ancillaryData

    @staticmethod
    # def processL1a(inFilePath, outFilePath, calibrationMap):
    def processL1a(inFilePath, outFilePath, calibrationMap):
        root = None

        # test = Utilities.checkInputFiles(inFilePath,flag_Trios, level="L1A")
        # test = Utilities.checkInputFiles(inFilePath,level="L1A")
        test = filing.checkInputFiles(inFilePath,level="L1A")
        if test is False:
            return None, None

        logging.writeLogFileAndPrint("ProcessL1a")

        # Process the data
        outFFPs = None
        if ConfigFile.settings["SensorType"].lower() == "seabird":
            root = ProcessL1aSeaBird.processL1a(inFilePath, calibrationMap)
            outFFPs = outFilePath
        elif ConfigFile.settings["SensorType"].lower() in ["trios", "trios es only"]:
            root, outFFPs = ProcessL1aTriOS.processL1a(inFilePath, outFilePath)
        elif ConfigFile.settings["SensorType"].lower() == "sorad":
            root, outFFPs = ProcessL1aSoRad.processL1a(inFilePath, outFilePath, calibrationMap)
        elif ConfigFile.settings["SensorType"].lower() == "dalec":
            root = ProcessL1aDALEC.processL1a(inFilePath, calibrationMap)
            outFFPs = outFilePath
        else:
            root = None

        if root is not None:
            try:
                if ConfigFile.settings["SensorType"].lower() not in ["trios", "trios es only"]:
                    # TriOS L1a files are written in ProcessL1aTriOS
                    root.writeHDF5(outFFPs)
            except Exception:
                msg = '**********************Unable to write L1A file. It may be open in another program.**********************'
                if MainConfig.settings["popQuery"] == 0 and os.getenv('HYPERINSPACE_CMD') != 'TRUE':
                    logging.errorWindow("File Error", msg)
                logging.writeLogFileAndPrint(msg)
                return None, None
        else:
            msg = "L1a processing failed. Nothing to output."
            if MainConfig.settings["popQuery"] == 0 and os.getenv('HYPERINSPACE_CMD') != 'TRUE':
                logging.errorWindow("File Error", msg)
            logging.writeLogFileAndPrint(msg)
            return None, None

        return root, outFFPs

    @staticmethod
    def processL1aqc(inFilePath, outFilePath, calibrationMap, ancillaryData):
        root = None
        # test = Utilities.checkInputFiles(inFilePath)
        test = filing.checkInputFiles(inFilePath)
        if test is False:
            return None

        # Process the data
        print("ProcessL1aqc")
        try:
            root = HDFRoot.readHDF5(inFilePath)
        except FileNotFoundError:
            msg = "Unable to open file. May be open in another application."
            logging.errorWindow("File Error", msg)
            logging.writeLogFileAndPrint(msg)

            return None

        # At this stage the Anomanal parameterizations are current in ConfigFile.settings,
        #   regardless of who called this method.  This method will promote them to root.attributes.
        root = ProcessL1aqc.processL1aqc(root, calibrationMap, ancillaryData)

        # Write output file
        if root is not None:
            try:
                root.writeHDF5(outFilePath)
            except Exception:
                msg = "Controller.processL1aqc: Unable to open HDF file. May be open in another application."
                if MainConfig.settings["popQuery"] == 0 and os.getenv('HYPERINSPACE_CMD') != 'TRUE':
                    logging.errorWindow("File Error", msg)
                logging.writeLogFileAndPrint(msg)
                return None
        else:
            msg = "L1aqc processing failed. Nothing to output."
            if MainConfig.settings["popQuery"] == 0 and os.getenv('HYPERINSPACE_CMD') != 'TRUE':
                logging.errorWindow("File Error", msg)
            logging.writeLogFileAndPrint(msg)
            return None

        return root

    @staticmethod
    def processL1b(inFilePath, outFilePath):
        root = None
        if not os.path.isfile(inFilePath):
            print('No such input file: ' + inFilePath)
            return None

        # Read in the L1AQC file
        logging.writeLogFileAndPrint(f"ProcessL1b: {inFilePath}")
        try:
            root = HDFRoot.readHDF5(inFilePath)
        except FileNotFoundError:
            msg = "Controller.processL1b: Unable to open HDF file. May be open in another application."
            logging.errorWindow("File Error", msg)
            logging.writeLogFileAndPrint(msg)
            return None
        
        if ConfigFile.settings["SensorType"].lower() in ["sorad", "trios", "trios es only"]:
            root = ProcessL1bTriOS.processL1b(root, outFilePath)
        elif ConfigFile.settings["SensorType"].lower() == "dalec":
            root = ProcessL1bDALEC.processL1b(root, outFilePath)
        else:
            root = ProcessL1b.processL1bSeaBird(root, outFilePath)

        # Write output file
        if root is not None:
            # Homogenize L1AQC carryover datasets by setting all waveband naming to 3 decimal places
            for gp in root.groups:
                if 'L1AQC' in gp.id:
                    sensor = gp.id[0:2]
                    ds = gp.datasets[sensor]
                    cols = ds.columns.copy()
                    for k in cols:
                        band = float(k)
                        ds.columns[f'{band:.3f}'] = ds.columns.pop(k)
                    ds.columnsToDataset()
            try:
                root.writeHDF5(outFilePath)
            except Exception:
                msg = "**********************Controller.ProcessL1b: Unable to write file. May be open in another application.**********************"
                logging.errorWindow("File Error", msg)
                logging.writeLogFileAndPrint(msg)
                return None
        else:
            msg = "L1b processing failed. Nothing to output."
            if MainConfig.settings["popQuery"] == 0 and os.getenv('HYPERINSPACE_CMD') != 'TRUE':
                logging.errorWindow("File Error", msg)
            logging.writeLogFileAndPrint(msg)
            return None

        return root

    @staticmethod
    def processL1bqc(inFilePath, outFilePath):
        root = None

        if not os.path.isfile(inFilePath):
            print('No such input file: ' + inFilePath)
            return None

        # Process the data
        print("ProcessL1bqc")
        try:
            root = HDFRoot.readHDF5(inFilePath)
        except FileNotFoundError:
            msg = "Unable to open file. May be open in another application."
            logging.errorWindow("File Error", msg)
            logging.writeLogFileAndPrint(msg)
            return None

        root.attributes['In_Filepath'] = inFilePath
        root = ProcessL1bqc.processL1bqc(root)

        # Write output file
        if root is not None:
            try:
                root.writeHDF5(outFilePath)
            except Exception:
                msg = "**********************Unable to write file. May be open in another application.**********************"
                logging.errorWindow("File Error", msg)
                logging.writeLogFileAndPrint(msg)
                return None
        else:
            msg = "L1bqc processing failed. Nothing to output."
            if MainConfig.settings["popQuery"] == 0 and os.getenv('HYPERINSPACE_CMD') != 'TRUE':
                logging.errorWindow("File Error", msg)
            logging.writeLogFileAndPrint(msg)
            return None

        return root


    @staticmethod
    def processL2(root,outFilePath,station=None):

        node = ProcessL2.processL2(root,station)

        _, filename = os.path.split(outFilePath)
        if node is not None:

            if  ConfigFile.settings['SensorType'].lower() in ["dalec", "sorad", "trios", "trios es only"] and ConfigFile.settings['fL1bCal'] == 1:
                plotDeltaBool = False
            else:
                plotDeltaBool = True

            # Create Plots
            # Radiometry
            if (
                ConfigFile.settings['bL2UncertaintyBreakdownPlot']  # unc selected in config
                and plotDeltaBool  # we can do plots
                and ConfigFile.settings["SensorType"].lower() != "trios es only"  # unc breakdown plots not implemented for ES only
            ):
                plotting.plotUncertainties(node, filename)

            if ConfigFile.settings['bL2PlotRrs']==1:
                if ConfigFile.settings["SensorType"].lower() == "trios es only":
                    logging.writeLogFileAndPrint("Rrs plot is not available for TriOS ES-Only. Skipping plot.")
                else:
                    plotting.plotRadiometry(node, filename, rType='Rrs', plotDelta = plotDeltaBool)
            if ConfigFile.settings['bL2PlotnLw']==1:
                if ConfigFile.settings["SensorType"].lower() == "trios es only":
                    logging.writeLogFileAndPrint("nLw plot is not available for TriOS ES-Only. Skipping plot.")
                else:
                    plotting.plotRadiometry(node, filename, rType='nLw', plotDelta = plotDeltaBool)
            if ConfigFile.settings['bL2PlotEs']==1:
                plotting.plotRadiometry(node, filename, rType='ES', plotDelta = plotDeltaBool)
            if ConfigFile.settings['bL2PlotLi']==1:
                if ConfigFile.settings["SensorType"].lower() == "trios es only":
                    logging.writeLogFileAndPrint("Li plot is not available for TriOS ES-Only. Skipping plot.")
                else:
                    plotting.plotRadiometry(node, filename, rType='LI', plotDelta = plotDeltaBool)
            if ConfigFile.settings['bL2PlotLt']==1:
                if ConfigFile.settings["SensorType"].lower() == "trios es only":
                    logging.writeLogFileAndPrint("Lt plot is not available for TriOS ES-Only. Skipping plot.")
                else:
                    plotting.plotRadiometry(node, filename, rType='LT', plotDelta = plotDeltaBool)

            # IOPs
            if ConfigFile.products["bL2PlotProd"] == 1 and ConfigFile.settings["SensorType"].lower() != "trios es only":
                print('Plotting L2 Derived Products')
                if ConfigFile.products["bL2ProdadgQaa"]:
                    plotting.plotIOPs(node, filename, algorithm = 'qaa', iopType='adg', plotDelta = False)
                if ConfigFile.products["bL2ProdaphQaa"]:
                    plotting.plotIOPs(node, filename, algorithm = 'qaa', iopType='aph', plotDelta = False)
                if ConfigFile.products["bL2ProdbbpQaa"]:
                    plotting.plotIOPs(node, filename, algorithm = 'qaa', iopType='bbp', plotDelta = False)

                # Puts ag, Sg, and DOC on the same plot
                if ConfigFile.products["bL2Prodgocad"] and ConfigFile.products["bL2ProdSg"] \
                    and ConfigFile.products["bL2Prodag"] and ConfigFile.products["bL2ProdDOC"]:
                    plotting.plotIOPs(node, filename, algorithm = 'gocad', iopType='ag', plotDelta = False)
                    # Plot uncertainties if selected in config

        # Write output file
        if node is not None:
            try:
                node.writeHDF5(outFilePath)
                return node
            except Exception:
                msg = "**********************Unable to write file. May be open in another application.**********************"
                logging.errorWindow("File Error", msg)
                logging.writeLogFileAndPrint(msg)
                return None
        else:
            msg = "L2 processing failed. Nothing to output."
            if MainConfig.settings["popQuery"] == 0 and os.getenv('HYPERINSPACE_CMD') != 'TRUE':
                logging.errorWindow("File Error", msg)
            logging.writeLogFileAndPrint(msg)
            return None



    @staticmethod
    def processSingleLevel(pathOut, inFilePath, calibrationMap, level):
        # Find the absolute path to the output directory
        pathOut = os.path.abspath(pathOut)

        # Check for base output directory
        if os.path.isdir(pathOut):
            pathOutLevel = os.path.join(pathOut, level)
        else:
            logging.writeLogFileAndPrint("Bad output destination. Select new Output Data Directory.")
            return False

        # Add output level directory if necessary
        lock = threading.Lock()
        with lock:
            os.makedirs(pathOutLevel,exist_ok=True)

        # Redeploying flag_Trios here as it's the only SensorType/Platform that requires triplets at L1A so far
        if ConfigFile.settings["SensorType"].lower() in ["trios", "trios es only"]:
            flag_Trios = True
        else:
            flag_Trios = False

        if flag_Trios and level == "L1A":
            # inFilePath is a list of filepath strings at L1A
            # Grab input name and extension of first file
            inFileName = os.path.split(inFilePath[0])[1]
        else:
            # inFilePath is a singleton filepath string
            inFilePath = os.path.abspath(inFilePath)
            inFileName = os.path.split(inFilePath)[1]

        # Grab input name and extension
        fileName,extension = os.path.splitext(inFileName)

        # Initialize the Utility logger, overwriting it if necessary
        if ConfigFile.settings["bL2Stations"] == 1 and level == 'L2':
            os.environ["LOGFILE"] = f'Stations_{fileName}_{level}.log'
        else:
            os.environ["LOGFILE"] = fileName + '_' + level + '.log'
        logging.writeLogFileAndPrint("Process Single Level",mode='w')# <<---- Logging initiated here

        testExts = ['.raw','.mlb','.hdf','.txt']

        if extension.lower() not in testExts:
            logging.writeLogFileAndPrint("Unrecognized file type. Aborting.")
            return False#, None

        # If this is an HDF, assume it is not RAW, drop the level from fileName
        if extension=='.hdf':
            fileName = fileName.rsplit('_',1)[0]

        if not flag_Trios or (flag_Trios and level != "L1A"):
            # SeaBird contains filename here. TriOS does not at L1A.
            outFilePath = os.path.join(pathOutLevel,fileName + "_" + level + ".hdf")
        else:
            outFilePath = pathOutLevel # Just the path to first file; no files

        if level == "L1A" or level == "L1AQC" or level == "L1B" or level == "L1BQC":

            if level == "L1A":
                # root, outFFPs = Controller.processL1a(inFilePath, outFilePath, calibrationMap, flag_Trios)
                root, outFFPs = Controller.processL1a(inFilePath, outFilePath, calibrationMap)
                if not flag_Trios:
                    # Checked in TriosL1A for TriOS
                    filing.checkOutputFiles(outFilePath)
                else:
                    # Set the class variable for use in moving on from L1A trios
                    Controller.trios_L1A_files = outFFPs

            elif level == "L1AQC":
                ancillaryData = Controller.processAncData(
                    os.path.join(MainConfig.settings["ancFileDir"],MainConfig.settings["ancFile"]))
                # If called locally from Controller and not AnomalyDetection.py, then
                #   try to load the parameter file for this cruise/configuration and update
                #   ConfigFile.settings to reflect the appropriate parameterizations for this
                #   particular file. If no parameter file exists, or this SAS file is not in it,
                #   then fall back on the default ConfigFile.settings.

                if ConfigFile.settings["bL1aqcDeglitch"]:
                    anomAnalFileName = os.path.splitext(ConfigFile.filename)[0]
                    anomAnalFileName = anomAnalFileName + '_anoms.csv'
                    fp = os.path.join(PATH_TO_CONFIG, anomAnalFileName)
                    if os.path.exists(fp):
                        logging.writeLogFileAndPrint(f"Deglitching file {fp} found for {ConfigFile.filename.split('.', maxsplit=1)[0]}. Using these parameters.")
                        params = filing.readAnomAnalFile(fp)
                        # If a parameterization has been saved in the AnomAnalFile, set the properties in the local object
                        # for all sensors
                        l1aqcfileName = fileName + '_L1AQC'
                        if l1aqcfileName in params:
                            ref = 0
                            for sensor in ['ES','LI','LT']:
                                print(f'{sensor}: Setting ConfigFile.settings to match saved parameterization. ')
                                ConfigFile.settings[f'fL1aqc{sensor}WindowDark'] = params[l1aqcfileName][ref+0]
                                ConfigFile.settings[f'fL1aqc{sensor}WindowLight'] = params[l1aqcfileName][ref+1]
                                ConfigFile.settings[f'fL1aqc{sensor}SigmaDark'] = params[l1aqcfileName][ref+2]
                                ConfigFile.settings[f'fL1aqc{sensor}SigmaLight'] = params[l1aqcfileName][ref+3]
                                ConfigFile.settings[f'fL1aqc{sensor}MinDark'] = params[l1aqcfileName][ref+4]
                                ConfigFile.settings[f'fL1aqc{sensor}MaxDark'] = params[l1aqcfileName][ref+5]
                                ConfigFile.settings[f'fL1aqc{sensor}MinMaxBandDark'] = params[l1aqcfileName][ref+6]
                                ConfigFile.settings[f'fL1aqc{sensor}MinLight'] = params[l1aqcfileName][ref+7]
                                ConfigFile.settings[f'fL1aqc{sensor}MaxLight'] = params[l1aqcfileName][ref+8]
                                ConfigFile.settings[f'fL1aqc{sensor}MinMaxBandLight'] = params[l1aqcfileName][ref+9]
                                ref += 10
                        else:
                            logging.writeLogFileAndPrint(f'{l1aqcfileName} not found in parameter file {anomAnalFileName}. Resort to values in ConfigFile.settings.')
                    else:
                        logging.writeLogFileAndPrint('No deglitching parameter file found. Resorting to default values. NOT RECOMMENDED. RUN ANOMALY ANALYSIS.')
                else:
                    logging.writeLogFileAndPrint('No deglitching will be performed.')
                root = Controller.processL1aqc(inFilePath, outFilePath, calibrationMap, ancillaryData)
                filing.checkOutputFiles(outFilePath)

            elif level == "L1B":
                root = Controller.processL1b(inFilePath, outFilePath)
                filing.checkOutputFiles(outFilePath)

            elif level == "L1BQC":
                root = Controller.processL1bqc(inFilePath, outFilePath)
                filing.checkOutputFiles(outFilePath)

        elif level == "L2":
            # Ancillary data from metadata have been read in at L1C,
            # and will be extracted from the ANCILLARY_METADATA group later

            root = None
            if not os.path.isfile(inFilePath):
                print('No such input file: ' + inFilePath)
                return False#None, outFilePath

            logging.writeLogFileAndPrint("ProcessL2: " + inFilePath)
            try:
                # root variable is replaced by L2 node unless station extraction, in which case
                #   it is retained and node is returned from ProcessL2
                root = HDFRoot.readHDF5(inFilePath)
                root.attributes['L1BQC_FILE_NAME'] = inFileName
                del root.attributes["In_Filepath"]
            except FileNotFoundError:
                msg = "Unable to open file. May be open in another application."
                logging.errorWindow("File Error", msg)
                logging.writeLogFileAndPrint(msg)
                return False#None, outFilePath

            # Check for new 6S model group
            test = root.getGroup('SIXS_MODEL')
            if test is None:
                logging.writeLogFileAndPrint("6S model not found, probably because lower level data was processed before v1.2.5. ")
                return False

            # Check L2 file for low-level uncertainty processing matching the uncertainty processing
            # called here
            if ConfigFile.settings["fL1bCal"] == 3:
                currentRegime = 'Sensor-specific'
            elif ConfigFile.settings["fL1bCal"] == 2:
                currentRegime = 'Class-specific'
            else:
                currentRegime = 'Factory'
            if ConfigFile.settings["fL1bCal"] == 3 and 'FRM-Full' not in root.attributes['CAL_TYPE']:
                logging.writeLogFileAndPrint(f"Low-level processing {root.attributes['CAL_TYPE']} does not match "\
                    f"uncertainty pathway in configuration. Currently set to {currentRegime} regime.")
                return False
            if ConfigFile.settings["fL1bCal"] == 2 and 'FRM-Class' not in root.attributes['CAL_TYPE']:
                logging.writeLogFileAndPrint(f"Low-level processing {root.attributes['CAL_TYPE']} does not match "\
                    f"uncertainty pathway in configuration. Currently set to {currentRegime} regime.")
                return False
            if ConfigFile.settings["fL1bCal"] == 1 and 'Factory' not in root.attributes['CAL_TYPE']:
                logging.writeLogFileAndPrint(f"Low-level processing {root.attributes['CAL_TYPE']} does not match "\
                    f"uncertainty pathway in configuration. Currently set to {currentRegime} regime.")
                return False

            # Update SeaBassHeaders
            if int(ConfigFile.settings["bL2SaveSeaBASS"]) == 1:
                # Update SeaBASS headers
                # We have up to three calibration dates, but SB only has one header. Use Es.
                # if ConfigFile.settings['SensorType'].lower() == 'seabird':
                    # NOTE: Now pulling from L1BQC file
                    # CalDate = root.attributes['ES_LIGHT_L1AQC_CalibrationDate'][0:8]
                CalDate = root.getGroup('IRRADIANCE').datasets['ES'].attributes['CalibrationDate'][0:8]
                # else:
                #     CalDate = root.attributes['ES_L1AQC_CalibrationDate'][0:8]
                SeaBASSHeader.settings['calibration_date'] = CalDate
                # SeaBASSHeader.settings['original_file_name'] = root.attributes['L0_FILENAME']
                # SeaBASSHeader.settings['original_file_name'] = os.path.split(root.attributes['RAW_FILE_NAME'][-1])
                SeaBASSHeader.settings['original_file_name'] = root.attributes['RAW_FILE_NAME']
                if SeaBASSHeader.settings['revision'] == 'R0':
                    SeaBASSHeader.settings['data_status'] = 'preliminary'
                else:
                    SeaBASSHeader.settings['data_status'] = 'final'
                if ConfigFile.settings['bL2WriteReport']:
                    SeaBASSHeader.settings['associated_archives'] = \
                        f"{SeaBASSHeader.settings['experiment']}_{SeaBASSHeader.settings['cruise']}_L2_HDF_associated.tgz," \
                            + f"{SeaBASSHeader.settings['experiment']}_{SeaBASSHeader.settings['cruise']}_Reports_associated.tgz"
                else:
                    SeaBASSHeader.settings['associated_archives'] = \
                        f"{SeaBASSHeader.settings['experiment']}_{SeaBASSHeader.settings['cruise']}_L2_HDF_associated.tgz"
                SeaBASSHeader.saveSeaBASSHeader(ConfigFile.settings["seaBASSHeaderFileName"])


            ##### Loop over this whole section for each station in the file where appropriate ####
            if ConfigFile.settings["bL2Stations"]:
                ancGroup = root.getGroup("ANCILLARY")
                for ds in ancGroup.datasets:
                    try:
                        ancGroup.datasets[ds].datasetToColumns()
                    except Exception:
                        logging.writeLogFileAndPrint('Error: Something wrong with root ANCILLARY')
                if root.getGroup("ANCILLARY").getDataset("STATION") is not None:
                    stations = np.array(root.getGroup("ANCILLARY").getDataset("STATION").columns["STATION"])
                    stations = np.unique(stations[~np.isnan(stations)]).tolist()
                else:
                    stations = []

                if len(stations) > 0:

                    for station in stations:
                        stationStr = str( round(station*100)/100 )
                        stationStr = stationStr.replace('.','_')
                        # Current SeaBASS convention experiment_cruise_measurement_datetime_Revision#.sb
                        # For HDF, leave off measurement; add at SeaBASS writer
                        outPath, filename = os.path.split(outFilePath)
                        filename,_ = filename.split('.')
                        filename = f'{filename}_STATION_{stationStr}.hdf'
                        outFilePathStation = os.path.join(outPath,filename)

                        logging.writeLogFileAndPrint(f'Processing station: {stationStr}: \n')

                        # Cannot overwrite root here, in case there is more than one station in the file.
                        Controller.processL2(root, outFilePathStation,station)
                        # Utilities.checkOutputFiles(outFilePathStation)
                        filing.checkOutputFiles(outFilePathStation)

                        if os.path.isfile(outFilePathStation):
                            # Ensure that the L2 on file is recent before continuing with
                            # SeaBASS files or reports
                            modTime = os.path.getmtime(outFilePathStation)
                            nowTime = datetime.datetime.now()
                            if nowTime.timestamp() - modTime < 60:
                                logging.writeLogFileAndPrint(f'{level} file produced: \n{outFilePathStation}')

                                # Write SeaBASS
                                if int(ConfigFile.settings["bL2SaveSeaBASS"]) == 1:
                                    # # Update SeaBASS headers
                                    # # We have up to three calibration dates, but SB only has one header. Use Es.
                                    # if ConfigFile.settings['SensorType'].lower() == 'seabird':
                                    #     CalDate = root.attributes['ES_LIGHT_L1AQC_CalibrationDate'][0:8]
                                    # else:
                                    #     CalDate = root.attributes['ES_L1AQC_CalibrationDate'][0:8]
                                    # SeaBASSHeader.settings['calibration_date'] = CalDate
                                    # # SeaBASSHeader.settings['original_file_name'] = root.attributes['L0_FILENAME']
                                    # if SeaBASSHeader.settings['version'] == 'R0':
                                    #     SeaBASSHeader.settings['data_status'] = 'preliminary'
                                    # else:
                                    #     SeaBASSHeader.settings['data_status'] = 'final'
                                    # if ConfigFile.settings['bL2WriteReport']:
                                    #     SeaBASSHeader.settings['associated_archives'] = \
                                    #         f"{SeaBASSHeader.settings['experiment']}_{SeaBASSHeader.settings['cruise']}_L2_HDF_associated.tgz,\
                                    #             {SeaBASSHeader.settings['experiment']}_{SeaBASSHeader.settings['cruise']}_Reports_associated.tgz"
                                    # else:
                                    #     SeaBASSHeader.settings['associated_archives'] = \
                                    #         f"{SeaBASSHeader.settings['experiment']}_{SeaBASSHeader.settings['cruise']}_L2_HDF_associated.tgz"
                                    # SeaBASSHeader.saveSeaBASSHeader(ConfigFile.settings["seaBASSHeaderFileName"])
                                    logging.writeLogFileAndPrint(f'Output SeaBASS for HDF: \n{outFilePathStation}')
                                    sbFileName = SeaBASSWriter.outputTXT_Type2(outFilePathStation)

                                    # If this is being output to SeaBASS later, add a root attribute with the SeaBASS filename base (i.e., not Rrs or Es)
                                    baseName = sbFileName[0:sbFileName.find('L2')-1]
                                    # Need to reopen the station L2 to update the attribute
                                    stationRoot = HDFRoot.readHDF5(outFilePathStation)
                                    stationRoot.attributes['SeaBASS_File_Name_Base'] = baseName
                                    stationRoot.writeHDF5(outFilePathStation)

                        # Write L2 report for each station, regardless of pass/fail
                        if ConfigFile.settings["bL2WriteReport"] == 1:
                            Controller.writeReport(fileName, pathOut, outFilePathStation, level, inFilePath)
                else:
                    logging.writeLogFileAndPrint(f'No stations found in: {fileName}')

            else:
                # Even where not extracting stations, processL2 returns PL2 node, not root, but to comply with expectations
                # below based on the other levels and PDF reporting, overwrite root with node
                root = Controller.processL2(root,outFilePath)

                filing.checkOutputFiles(outFilePath)

                if os.path.isfile(outFilePath):
                    # Ensure that the L2 on file is recent before continuing with
                    # SeaBASS files or reports
                    modTime = os.path.getmtime(outFilePath)
                    nowTime = datetime.datetime.now()
                    if nowTime.timestamp() - modTime < 60:
                        logging.writeLogFileAndPrint(f'{level} file produced: \n{outFilePath}')

                        # Write SeaBASS
                        if int(ConfigFile.settings["bL2SaveSeaBASS"]) == 1:
                            # # Update SeaBASS headers
                            # # We have up to three calibration dates, but SB only has one header. Use Es.
                            # if ConfigFile.settings['SensorType'].lower() == 'seabird':
                            #     CalDate = root.attributes['ES_LIGHT_L1AQC_CalibrationDate'][0:8]
                            # else:
                            #     CalDate = root.attributes['ES_L1AQC_CalibrationDate'][0:8]
                            # SeaBASSHeader.settings['calibration_date'] = CalDate
                            # # SeaBASSHeader.settings['original_file_name'] = root.attributes['L0_FILENAME']
                            # if SeaBASSHeader.settings['version'] == 'R0':
                            #     SeaBASSHeader.settings['data_status'] = 'preliminary'
                            # else:
                            #     SeaBASSHeader.settings['data_status'] = 'final'
                            # SeaBASSHeader.saveSeaBASSHeader(ConfigFile.settings["seaBASSHeaderFileName"])
                            logging.writeLogFileAndPrint(f'Output SeaBASS for HDF: \n{outFilePath}')
                            sbFileName = SeaBASSWriter.outputTXT_Type2(outFilePath)

                            # Add a root attribute with the SeaBASS filename base (i.e., not Rrs or Es)
                            baseName = sbFileName[0:sbFileName.find('L2')-1]
                            root.attributes['SeaBASS_File_Name_Base'] = baseName
                            root.writeHDF5(outFilePath)

        # If the process failed at any level, write a report and return
        if root is None and ConfigFile.settings["bL2Stations"] == 0:
            if ConfigFile.settings["bL2WriteReport"] == 1:
                Controller.writeReport(fileName, pathOut, outFilePath, level, inFilePath)
            return False

        # If L2 successful and not station extraction, write a report
        if level == "L2" and ConfigFile.settings["bL2Stations"] == 0:
            if ConfigFile.settings["bL2WriteReport"] == 1:
                Controller.writeReport(fileName, pathOut, outFilePath, level, inFilePath)

        return True


    # Process every file in a list of files from L0 to L2
    @staticmethod
    def processFilesMultiLevel(pathOut,inFiles, calibrationMap):
        print("processFilesMultiLevel")

        L1A_complete = False
        if ConfigFile.settings["SensorType"].lower() in ["trios", "trios es only"]:
            # TriOS Raw files are triplets. Process all to L1A and then continue normally
            if Controller.processSingleLevel(pathOut, inFiles, calibrationMap, 'L1A'):
                L1A_complete = True
                inFiles = Controller.trios_L1A_files

        for fp in inFiles:
            print("Processing: " + fp)

            if not ConfigFile.settings["SensorType"].lower() in ["trios", "trios es only"]:
                # Process to L1A unless it's trios, which is handled above
                L1A_complete = False
                if Controller.processSingleLevel(pathOut, fp, calibrationMap, 'L1A'):
                    L1A_complete = True

            if L1A_complete:

                inFileName = os.path.split(fp)[1]
                if ConfigFile.settings["SensorType"].lower() in ["trios", "trios es only"]:
                    # For TriOS, need to parse the L1A names, not L0
                    fileName = os.path.join('L1A',f'{os.path.splitext(inFileName)[0]}'+'.hdf')
                elif ConfigFile.settings["SensorType"].lower() == 'sorad':
                    fileName = os.path.join('L1A', os.path.split(fp)[1][0:-7] + '_L1A.hdf')
                else:
                    # Going from L0 to L1A, need to account for the underscore
                    fileName = os.path.join('L1A',f'{os.path.splitext(inFileName)[0]}'+'_L1A.hdf')
                fp = os.path.join(os.path.abspath(pathOut),fileName)
                if Controller.processSingleLevel(pathOut, fp, calibrationMap, 'L1AQC'):
                    inFileName = os.path.split(fp)[1]
                    fileName = os.path.join('L1AQC',f"{os.path.splitext(inFileName)[0].rsplit('_',1)[0]}"+'_L1AQC.hdf')
                    fp = os.path.join(os.path.abspath(pathOut),fileName)
                    if Controller.processSingleLevel(pathOut, fp, calibrationMap, 'L1B'):
                        inFileName = os.path.split(fp)[1]
                        fileName = os.path.join('L1B',f"{os.path.splitext(inFileName)[0].rsplit('_',1)[0]}"+'_L1B.hdf')
                        fp = os.path.join(os.path.abspath(pathOut),fileName)
                        if Controller.processSingleLevel(pathOut, fp, calibrationMap, 'L1BQC'):
                            inFileName = os.path.split(fp)[1]
                            fileName = os.path.join('L1BQC',f"{os.path.splitext(inFileName)[0].rsplit('_',1)[0]}"+'_L1BQC.hdf')
                            fp = os.path.join(os.path.abspath(pathOut),fileName)
                            Controller.processSingleLevel(pathOut, fp, calibrationMap, 'L2')
        print("processFilesMultiLevel - DONE")


    # Process every file in a list of files 1 level
    @staticmethod
    # def processFilesSingleLevel(pathOut, inFiles, calibrationMap, level, flag_Trios):
    def processFilesSingleLevel(pathOut, inFiles, calibrationMap, level):

        if level == "L1A":
            srchStr = ['raw', 'mlb', 'txt']
            if ConfigFile.settings['SensorType'].lower() == 'sorad':
                srchStr = ['hdf']
        elif level == 'L1AQC':
            srchStr = ['L1A']
        elif level == 'L1B':
            srchStr = ['L1AQC']
        elif level == 'L1BQC':
            srchStr = ['L1B']
        elif level == 'L2':
            srchStr = ['L1BQC']

        # TriOS raw data have 1 file per instrument. Need to find common identifiers to send
        #   the triplet for processing and end up with 1 L1A HDF file
        #   The way TriosL1A.py is written, it needs the whole list of files, not a single file

        if ConfigFile.settings["SensorType"].lower() in ["trios", "trios es only"] and level == "L1A":
            for fp in inFiles:
                # Check that the input file matches what is expected for this processing level
                # Not case sensitive
                fileName = str.lower(os.path.split(fp)[1])

                if np.sum([fileName.find(str.lower(s)) for s in srchStr] ) < 0 :
                    logging.writeLogFileAndPrint(f'{fileName} does not match expected input level for outputing {level}')
                    return

            #Pass entire list L0 files
            # print("Processing: " + fp)
            Controller.processSingleLevel(pathOut, inFiles, calibrationMap, level)
            print("processFilesSingleLevel, all files - DONE")

        else:
            for fp in inFiles:
                # Check that the input file matches what is expected for this processing level
                # Not case sensitive
                fileName = str.lower(os.path.split(fp)[1])

                if np.sum([fileName.find(str.lower(s)) for s in srchStr] ) < 0 :
                    logging.writeLogFileAndPrint(f'{fileName} does not match expected input level for outputing {level}')
                    return

                print("Processing: " + fp)
                # Pass singleton file
                Controller.processSingleLevel(pathOut, fp, calibrationMap, level)

                print("processFilesSingleLevel, single file - DONE")
