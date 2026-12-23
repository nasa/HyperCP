''' Process L1A to L1AQC '''
import math
import datetime
import copy
import bisect
import numpy as np
from pysolar.solar import get_azimuth, get_altitude

from Source.HDFDataset import HDFDataset
from Source.ProcessL1aqc_deglitch import ProcessL1aqc_deglitch
from Source.ConfigFile import ConfigFile
import Source.utils.loggingHCP as logging
import Source.utils.dating as dating
import Source.utils.comparing as comparing

class ProcessL1aqc:
    ''' Process L1A to L1AQC '''

    @staticmethod
    def filterBadTimes(node,badTimes):
        ''' For each dataset in each group, find the badTimes to remove and delete those rows
         Keep Ancillary Data in tact. This may help in L1B to capture better ancillary data '''
        if len(badTimes) > 0:
            logging.writeLogFileAndPrint("Eliminate combined filtered data from datasets.*****************************")

            for gp in node.groups:

                # SATMSG has an ambiguous timer POSFRAME.COUNT, cannot filter
                # Test: Keep Ancillary Data in tact. This may help in L1B to capture better ancillary data
                if gp.id not in ("SOLARTRACKER_STATUS", "ANCILLARY_METADATA", "CAL_COEF"):
                    fractionRemoved = ProcessL1aqc.filterData(gp, badTimes)

                    # Now test whether the overlap has eliminated all radiometric data
                    if fractionRemoved > 0.98 and (gp.id.startswith("ES") or gp.id.startswith("LI") or gp.id.startswith("LT")):
                        logging.writeLogFileAndPrint("Radiometric data >98'%' eliminated. Aborting.")
                        return None

                    gpTimeset  = gp.getDataset("TIMETAG2")

                    gpTime = gpTimeset.data["NONE"]
                    lenGpTime = len(gpTime)
                    logging.writeLogFileAndPrint(f'   Data end {lenGpTime} long, a loss of {round(100*(fractionRemoved))} %')

                    if 'FrameType' in gp.attributes and gp.attributes['FrameType'] == 'ShutterDark':
                        fractionRemoved = ProcessL1aqc.filterData_ADJUSTED(gp, badTimes)

                        # Now test whether the overlap has eliminated all radiometric data
                        if fractionRemoved > 0.98 and (gp.id.startswith("ES") or gp.id.startswith("LI") or gp.id.startswith("LT")):
                            logging.writeLogFileAndPrint("Radiometric data >98'%' eliminated. Aborting.")
                            return None

                        gpTimeset  = gp.getDataset("TIMETAG2")

                        gpTime = gpTimeset.data["NONE"]
                        lenGpTime = len(gpTime)
                        logging.writeLogFileAndPrint(f'   Data end {lenGpTime} long, a loss of {round(100*(fractionRemoved))} %')
        return node

    @staticmethod
    def filterData(group, badTimes):
        ''' Delete flagged records '''

        logging.writeLogFileAndPrint(f'Remove {group.id} Data')

        timeStamp = group.getDataset("DATETIME").data

        startLength = len(timeStamp)
        logging.writeLogFileAndPrint(f'   Length of dataset prior to removal {startLength} long')

        badTimes = comparing.uniquePairs(badTimes)
        # Couple of problems with this: 1) timestamps are not yet uniformly consecutive, 2) timestamps differ
        #   between instruments, so badTimes may have entries not found in timeStamp.
        # badTimes = Utilities.catConsecutiveBadTimes(badTimes, timeStamp)#.tolist())

        rowsToDelete = []
        for badTime in badTimes:
            # find the index of the first and last elements within the date range
            start_index = bisect.bisect_left(timeStamp, badTime[0])
            end_index = bisect.bisect_right(timeStamp, badTime[1])

            if end_index - start_index > 0:
                # end_index is non-inclusive
                newList = list(range(start_index,end_index))
                [rowsToDelete.append(x) for x in newList]

        finalCount = len(rowsToDelete)
        if rowsToDelete:
            group.datasetDeleteRow(rowsToDelete)

        logging.writeLogFileAndPrint(f'   Length of records removed from dataset: {finalCount}')

        return finalCount/startLength

    @staticmethod
    def filterData_ADJUSTED(group, badTimes):
        ''' Delete additional flagged records for Sea-Bird Darks with adjusted 
            timestamps to match Lights '''

        logging.writeLogFileAndPrint(f'Remove {group.id} Data')

        timeStamp = group.getDataset("DATETIME_ADJUSTED").data

        startLength = len(timeStamp)
        logging.writeLogFileAndPrint(f'   Length of dataset prior to removal {startLength} long')

        # Delete the records in badTime ranges from each dataset in the group
        finalCount = 0
        originalLength = len(timeStamp)
        for dateTime in badTimes:
            # Need to reinitialize for each loop
            startLength = len(timeStamp)
            newTimeStamp = []

            start = dateTime[0]
            stop = dateTime[1]

            if startLength > 0:
                rowsToDelete = []
                for i in range(startLength):
                    if start <= timeStamp[i] and stop >= timeStamp[i]:
                        rowsToDelete.append(i)
                        finalCount += 1
                    else:
                        newTimeStamp.append(timeStamp[i])
                group.datasetDeleteRow(rowsToDelete)
            else:
                logging.writeLogFileAndPrint('Data group is empty. Continuing.')
            timeStamp = newTimeStamp.copy()

        logging.writeLogFileAndPrint(f'   Length of records removed from dataset: {finalCount}')

        return finalCount/originalLength

    @staticmethod
    def renameGroup(gp, cf):
        ''' Rename the groups to more generic ids rather than the names of the cal files '''

        #NOTE: Attn. DALEC and SoRAD, you can update your group names here.
        if gp.id.startswith("GPRMC") or gp.id.startswith("GPGAA"):
            gp.id = "GPS"
        if ConfigFile.settings['SensorType'].lower() == 'seabird':
            if gp.id.startswith("UMTWR"):
                gp.id = "SunTracker_pySAS"
            if gp.id.startswith("SATNAV"):
                gp.id = "SunTracker_SOLARTRACKER"
            if gp.id.startswith("SATMSG"):
                gp.id = "SOLARTRACKER_STATUS"
            if gp.id.startswith("SATPYR"):
                gp.id = "PYROMETER"
            if gp.id.startswith("HED"):
                gp.id = "ES_DARK"
            if gp.id.startswith("HSE"):
                gp.id = "ES_LIGHT"
            if gp.id.startswith("HLD"):
                if cf.sensorType == "LI":
                    gp.id = "LI_DARK"
                if cf.sensorType == "LT":
                    gp.id = "LT_DARK"
            if gp.id.startswith("HSL"):
                if cf.sensorType == "LI":
                    gp.id = "LI_LIGHT"
                if cf.sensorType == "LT":
                    gp.id = "LT_LIGHT"
        elif ConfigFile.settings['SensorType'].lower() == 'dalec':
            if gp.id.endswith("CE"):
                gp.id = "CAL_COEF"
            if gp.id.endswith("ES"):
                gp.id = "ES"
            if gp.id.endswith("LI"):
                gp.id = "LI"
            if gp.id.endswith("LT"):
                gp.id = "LT"
            if gp.id.endswith("GP"):
                gp.id = "DALEC_GPS"
            if gp.id.endswith("ST"):
                #gp.id = "DALEC_TRACKER"
                gp.id = "SunTracker_DALEC"
        elif ConfigFile.settings['SensorType'].lower() == 'sorad':
            if  gp.id.startswith("sorad"):
                gp.id = "SunTracker_sorad"
            else:
                gp.id = cf.sensorType
        else:
            gp.id = cf.sensorType


    @staticmethod
    def processL1aqc(node, calibrationMap, ancillaryData=None):
        '''
        Order datasets chronologically. Screen for SunTracker data dropouts.
        Filter data for tilt, yaw, rotator, and azimuth. Deglitch (SeaBird).
        '''

        node.attributes["PROCESSING_LEVEL"] = "1aqc"
        now = datetime.datetime.now()
        timestr = now.strftime("%d-%b-%Y %H:%M:%S")
        node.attributes["FILE_CREATION_TIME"] = timestr
        logging.writeLogFileAndPrint(f"ProcessL1aqc.processL1aqc: {timestr}")

        # Add configuration parameters (L1C) to root/node attributes
        if ConfigFile.settings['bL1aqcSunTracker']:
            node.attributes['SunTracker'] = 'YES'

        if ConfigFile.settings['bL1aqcCleanPitchRoll']:
            node.attributes['PITCH_ROLL_FILTER'] = ConfigFile.settings['fL1aqcPitchRollPitch']
        node.attributes['HOME_ANGLE'] = ConfigFile.settings['fL1aqcRotatorHomeAngle']
        node.attributes['ROTATOR_DELAY_FILTER'] = ConfigFile.settings['fL1aqcRotatorDelay']
        if ConfigFile.settings['bL1aqcRotatorAngle']:
            node.attributes['ROT_ANGLE_MIN'] = ConfigFile.settings['fL1aqcRotatorAngleMin']
            node.attributes['ROT_ANGLE_MAX'] = ConfigFile.settings['fL1aqcRotatorAngleMax']
        if ConfigFile.settings['bL1aqcFilterRelAz']:
            node.attributes['RELATIVE_AZIMUTH_MIN'] = ConfigFile.settings['fL1aqcRelAzMin']
            node.attributes['RELATIVE_AZIMUTH_MAX'] = ConfigFile.settings['fL1aqcRelAzMax']

        # Reorganize groups with new names
        for gp in node.groups:
            # if not gp.id.startswith('GPS'):
            if not gp.id.startswith('GPS'):# and not gp.id.startswith('sorad')
                cf = calibrationMap[gp.attributes["CalFileName"]]
                ProcessL1aqc.renameGroup(gp,cf)

        # Add a dataset to each group for DATETIME, as defined by TIMETAG2 and DATETAG
        node  = dating.rootAddDateTime(node)

        #############################################################################################
        # Sort groups chronologically and removes duplicate timestamps
        #############################################################################################
        logging.writeLogFileAndPrint('Sorting all datasets chronologically')
        for gp in node.groups:
            gp = dating.sortDateTime(gp)
            if not gp:
                return None

        # Include ANCILLARY_METADATA in all datasets, regardless of whether they are SunTracker or not
        #   or if they have an ancillary file or not
        compass = None
        esDateTime = None
        gpsStatus = None
        ancTimeTag2 = None
        ancDateTag = None
        for gp in node.groups:
            if gp.id.startswith('GP'):
                print(gp.id)
                ancLat = []
                ancLon = []
                gpsDateTime = gp.getDataset('DATETIME').data
                ancTimeTag2 = [dating.datetime2TimeTag2(dt) for dt in gpsDateTime]
                ancDateTag = [dating.datetime2DateTag(dt) for dt in gpsDateTime]
                if ConfigFile.settings['SensorType'].lower() == 'trios':
                    # Rarely(?) used lat/lon in MSDA acquisition.
                    ancLat = gp.getDataset('LATITUDE') # These will be replaced by ancillary file, if present
                    ancLon = gp.getDataset('LONGITUDE')
                else:
                    gpsLat = gp.getDataset('LATPOS')
                    latHemiData = gp.getDataset('LATHEMI')
                    gpsLon = gp.getDataset('LONPOS')
                    lonHemiData = gp.getDataset('LONHEMI')

                    for i in range(gpsLat.data.shape[0]):
                        latDM = gpsLat.data["NONE"][i]
                        latDirection = latHemiData.data["NONE"][i]
                        latDD = dating.dmToDd(latDM, latDirection)
                        lonDM = gpsLon.data["NONE"][i]
                        lonDirection = lonHemiData.data["NONE"][i]
                        lonDD = dating.dmToDd(lonDM, lonDirection)
                        ancLat.append(latDD)
                        ancLon.append(lonDD)

                    if gp.attributes['CalFileName'].startswith('GPRMC'):
                        gpsStatus = gp.getDataset('STATUS')
                    else:
                        gpsStatus = gp.getDataset('FIXQUAL')

            elif gp.id.startswith('ES'):
                esDateTime = gp.getDataset('DATETIME').data
            elif gp.id.startswith('SATTHS'):
                # Fluxgate on the THS:
                compass = gp.getDataset('COMP')
            elif gp.id.startswith('DALEC_GP'):
                gpsDateTime = gp.getDataset('DATETIME').data
                ancLat=gp.getDataset('LAT').data
                ancLon=gp.getDataset('LON').data

                ancTimeTag2 = [dating.datetime2TimeTag2(dt) for dt in gpsDateTime]
                ancDateTag = [dating.datetime2DateTag(dt) for dt in gpsDateTime]
            elif gp.id.startswith("SunTracker_sorad"): # So-rad GPS
                # Note - So-Rad Lat, Lon are already in decimal format
                gpsDateTime = gp.getDataset('DATETIME').data
                gpsLat = np.array(gp.getDataset('LATITUDE').data.tolist()).ravel()
                gpsLon = np.array(gp.getDataset('LONGITUDE').data.tolist()).ravel()

                ancTimeTag2 = [dating.datetime2TimeTag2(dt) for dt in gpsDateTime]
                ancDateTag = [dating.datetime2DateTag(dt) for dt in gpsDateTime]

                ancLat = []
                ancLon = []
                for i in range(gpsLat.data.shape[0]):
                    ancLat.append(gpsLat[i])
                    ancLon.append(gpsLon[i])

        if esDateTime is None:
            logging.writeLogFileAndPrint('Required Es data is missing. Check L1A and raw input files. Abort.')
            return None

        # Solar geometry from GPS alone; No Tracker, no Ancillary
        relAzAnc = []
        if not ConfigFile.settings["bL1aqcSunTracker"] and not ancillaryData:
            # Only proceed if GPS is present
            if 'gpsDateTime' in locals():
                # Solar geometry is preferentially acquired from SunTracker or pySAS
                # Otherwise resorts to ancillary data. Otherwise processing fails.
                # Run Pysolar to obtain solar geometry.
                sunAzimuthAnc = []
                sunZenithAnc = []
                for i, dt_utc in enumerate(gpsDateTime):
                    sunAzimuthAnc.append(get_azimuth(ancLat[i],ancLon[i],dt_utc,0)) # ancLat ancLon from GPS, not ancillary file
                    sunZenithAnc.append(90 - get_altitude(ancLat[i],ancLon[i],dt_utc,0))

                # SATTHS fluxgate compass on SAS
                if compass is None:
                    logging.writeLogFileAndPrint('Required ancillary data for sensor offset missing. Abort.')
                    return None
                else:
                    relAzAnc = compass - sunAzimuthAnc
            else:
                # TODO: Make sure DALEC, So-Rad can get the datetime from the GPS.
                logging.writeLogFileAndPrint('Required GPS data is missing. Check tdf files and ancillary data. Abort.')
                return None

        # If ancillary file is provided, use it. Otherwise fill in what you can using the datetime, lat, lon from GPS

        #   Certain ancillary datasets do not get used in PL1aqc other than to be folded into the new HDF. These include:
        #       shipAzimuth,station,salt,sst,wind,aod,airTemp,cloud,wave, and speed_f_w
        passThruData = ['HEADING','STATION','SALINITY','SST','WINDSPEED','AOD','AIRTEMP','CLOUD','WAVE_HT','SPEED_F_W','TILT']
        pitch, roll = None,None
        if ancillaryData is not None:
            # Reinitialize with new, smaller ancillary dataset trimmed to match sensor data
            # NOTE: Essential ancillary data for non-SunTracker file includes
            #    lat, lon, datetime, ship heading and offset between bow and
            #    sensor from which sensor azimuth is calculated.
            #    Alternatively, can use the azimuth of the sensor from fluxgate
            #    compass (e.g., SATTHS) as a last resort
            ancData = HDFDataset()
            ancData.attributes = copy.deepcopy(ancillaryData.attributes)
            ancData.data = copy.deepcopy(ancillaryData.data)
            ancData.datasetToColumns()
            ancData.id = 'AncillaryData'
            ancDateTime = ancData.columns["DATETIME"][0].copy()

            # Remove all ancillary data that does not intersect ES data
            print('Removing non-pertinent ancillary data.')
            lower = comparing.find_nearest(ancDateTime,min(esDateTime))
            lower = list(range(0,lower-1))                  # keep one record before that
            upper = comparing.find_nearest(ancDateTime,max(esDateTime))
            upper = list(range(upper+2,len(ancDateTime)))   # keep one record after that
            ancData.colDeleteRow(upper)
            ancData.colDeleteRow(lower)

            # Test if any data remaining
            if not ancData.columns["DATETIME"][0]:
                logging.writeLogFileAndPrint("No coincident ancillary data found. Check ancillary file. Aborting")
                return None

            timeStamp = ancData.columns["DATETIME"][0]
            ancTimeTag2 = [dating.datetime2TimeTag2(dt) for dt in timeStamp]
            ancDateTag = [dating.datetime2DateTag(dt) for dt in timeStamp]
            ancLat = ancData.columns["LATITUDE"][0]
            ancLon = ancData.columns["LONGITUDE"][0]

            # Solar geometry is preferentially acquired from SunTracker
            # Otherwise resorts to ancillary data. Otherwise processing fails.
            # Run Pysolar to obtain solar geometry.
            sunAzimuthAnc = []
            sunZenithAnc = []
            for i, dt_utc in enumerate(timeStamp):
                sunAzimuthAnc.append(get_azimuth(ancLat[i],ancLon[i],dt_utc,0))
                sunZenithAnc.append(90 - get_altitude(ancLat[i],ancLon[i],dt_utc,0))

            # relAzAnc either from ancillary relZz, ancillary sensorAz, (or THS compass above ^^)
            relAzAnc,sasAzAnc  = None,None
            if "REL_AZ" in ancData.columns:
                relAzAnc = ancData.columns["REL_AZ"][0]

            # This is a new SeaBASS field
            if "SENSOR_AZ" in ancData.columns:
                sasAzAnc = ancData.columns["SENSOR_AZ"][0]

            if ConfigFile.settings['SensorType'].lower() != 'trios es only':
                if not ConfigFile.settings["bL1aqcSunTracker"] and not relAzAnc and not sasAzAnc:
                    logging.writeLogFileAndPrint('Required ancillary sensor geometries missing or incorrect ancillary file used. Abort.')
                    return None
                elif not ConfigFile.settings["bL1aqcSunTracker"] and not relAzAnc:
                    # Corrected below for +/- solar-sensor orientation
                    for i, sasAz in enumerate(sasAzAnc):
                        if not relAzAnc:
                            relAzAnc = [sasAz - sunAzimuthAnc[i]]
                        else:
                            relAzAnc.append(sasAz - sunAzimuthAnc[i])

            if "PITCH" in ancData.columns:
                pitch = ancData.columns["PITCH"][0]
            if "ROLL" in ancData.columns:
                roll = ancData.columns["ROLL"][0]
        else:
            # If no ancillary file is provided, create an ancillary group from GPS
            # Generate HDFDataset
            # NOTE: Where no ancillary data file is present, GPS data required.
            #   NOTE: Autonomous SUNTRACKER systems (pySAS, soRad, DALEC, etc.) should have gpsDateTime here.
            ancData = None
            ancillaryData = HDFDataset()
            ancillaryData.id = "AncillaryData"

            timeStamp = gpsDateTime
            ancillaryData.appendColumn("DATETIME", gpsDateTime)

            ancillaryData.appendColumn("LATITUDE", ancLat)
            ancillaryData.attributes["LATITUDE_UNITS"]='degrees'
            ancillaryData.appendColumn("LONGITUDE", ancLon)
            ancillaryData.attributes["LONGITUDE_UNITS"]='degrees'

        if ConfigFile.settings['SensorType'].lower() == 'trios es only' and not ancillaryData:
            logging.writeLogFileAndPrint("Required ancillary data for GPS location with sensor 'TriOS Es Only'. Abort.")
            return None

        if not ConfigFile.settings["bL1aqcSunTracker"] and not ancillaryData:
            logging.writeLogFileAndPrint('Required ancillary metadata for sensor offset missing. Abort.')
            return None

        if relAzAnc:
            # Correct relAzAnc to reflect an angle from the sun to the sensor, positive (+) clockwise
            relAzAnc = np.array(relAzAnc)
            relAzAnc[relAzAnc>180] = relAzAnc[relAzAnc>180] - 360
            relAzAnc[relAzAnc<-180] = relAzAnc[relAzAnc<-180] + 360
            relAzAnc.tolist()

        #############################################################################################
        # Begin Filtering
        #############################################################################################

        # For QC with badTimes when badTimes has only one record per interval (rather than a time span),
        #   L1AQC dark timestamps for Sea-Bird will not be captured by the exact badTimes. Therefore, set each dark
        #   sample timestamp to the nearest light sample.
        if ConfigFile.settings["SensorType"].lower() == "seabird":
            groupDict = {}
            for iGp, gp in enumerate(node.groups):
                groupDict[gp.id] = iGp
            for gp in node.groups:
                if "DARK" in gp.id:
                    if "LI" in gp.id:
                        lightGroup = node.groups[groupDict["LI_LIGHT"]]
                    elif "LT" in gp.id:
                        lightGroup = node.groups[groupDict["LT_LIGHT"]]
                    elif "ES" in gp.id:
                        lightGroup = node.groups[groupDict["ES_LIGHT"]]
                    else:
                        lightGroup = None
                    gp = dating.fixDarkTimes(gp,lightGroup)

        # Apply Filter for lack of Suntracker data while Es is collecting when Suntracker in use
        if node is not None and ConfigFile.settings["bL1aqcSunTracker"]:
            sunTrackerDateTime = None
            esDateTime = None
            for group in node.groups:
                if group.id.startswith("SunTracker"):
                    sunTrackerDateTime = group.datasets['DATETIME'].data
                if group.id.startswith("ES"):
                    esDateTime = group.datasets['DATETIME'].data

            if sunTrackerDateTime is None:
                logging.writeLogFileAndPrint('  No SunTracker group found')
                return None

            logging.writeLogFileAndPrint("Filtering file for Suntracker data outages")

            tThreshold = 30 # seconds gap between datasets
            badTimes = dating.findGaps_dateTime(esDateTime,sunTrackerDateTime,tThreshold)

            if badTimes is not False:
                logging.writeLogFileAndPrint(f'Percentage of data failed on Suntracker outage: {round(100*len(badTimes)/len(esDateTime))} %')

            if badTimes is False:
                # All records are bad
                logging.writeLogFileAndPrint('All records removed for Suntracker outage.')
                return None

            node = ProcessL1aqc.filterBadTimes(node,badTimes)
            if node is None:
                # All data removed
                return None

        #############################################################
        # Start over with badTimes and aggregate for remaining filters
        badTimes = []

        # Apply GPS Status Filter
        # NOTE: I believe this is for an old dataset with GPGGA GPS with spotty reception.
        #   Does not appear to apply to current instruments (i.e., no gp.id=="GPS")
        gps = False
        for gp in node.groups:
            if gp.id == "GPS": # Does not apply to DALEC_GPS
                gps = True
                timeStamp = gp.getDataset("DATETIME").data

        if gps:
            logging.writeLogFileAndPrint("Filtering file for GPS status")

            i = 0
            start = -1
            stop, startstop, index = None, None, None
            for index, status in enumerate(gpsStatus.data["NONE"]):
                # "V" for GPRMC, "0" for GPGGA
                if status == b'V' or status == 0:
                    i += 1
                    if start == -1:
                        start = index
                    stop = index
                else:
                    if start != -1:
                        startstop = [timeStamp[start],timeStamp[stop]]
                        logging.writeLogFileAndPrint(f'   Flag data from {startstop[0]} to {startstop[1]}',False)
                        badTimes.append(startstop)
                        start = -1

            if start != -1 and stop == index: # Records from a mid-point to the end are bad
                startstop = [timeStamp[start],timeStamp[stop]]
                badTimes.append(startstop)
                logging.writeLogFileAndPrint(f'   Flag additional data from {startstop[0]} to {startstop[1]}',False)
            logging.writeLogFileAndPrint(f'Percentage of data failed on GPS Status: {round(100*i/len(timeStamp))} %')

            if start==0 and stop==index: # All records are bad
                return None

        # Apply Pitch & Roll Filter
        # This has to record the time interval (in datetime) for the bad angles in order to remove these time intervals
        # rather than indexed values gleaned from SATNAV, since they have not yet been interpolated in time.
        # Interpolating them first would introduce error.

        # Notes for So-Rad
        # My understanding is that the attitide QC threshold should be placed in terms of a single max tilt value (i.e. angle to vertical),
        # rather than 2 separate roll and pitch filters. For the existing suntracker systems, I recommend caculating tilt via
        # the small angle approximation `tilt = sqrt(roll^2 + pitch^2)' and redesigining the config with a single max tilt value filter.
        # As a work-around, I have read so-rad tilt data and pretended it is pitch and roll (this still achieves the desired result of
        # filtering out tilt values > 5 deg)

        if node is not None and int(ConfigFile.settings["bL1aqcCleanPitchRoll"]) == 1:
            logging.writeLogFileAndPrint("Filtering file for high pitch and roll or pre/post-tilt")

            # Preferentially read PITCH and ROLL from SunTracker/pySAS THS sensor...
            pitch, roll, tilt = None, None, None
            tilt_pre, tilt_post = None, None
            tiltGroup, tiltDS = None, None
            for gp in node.groups:
                # NOTE: SOLARTRACKER (not pySAS) and DALEC use SunTracker group for PITCH/ROLL
                if gp.id.startswith("SunTracker"):
                    if "PITCH" in gp.datasets and "ROLL" in gp.datasets:
                        tiltGroup = node.getGroup(gp.id)
                        timeStamp = gp.getDataset("DATETIME").data
                        pitch = gp.getDataset("PITCH").data["SAS"]
                        roll = gp.getDataset("ROLL").data["SAS"]
                        break
                    elif "TILT" in gp.datasets: # this condition finds So-Rad tilt
                        # if tilt already in tiltGroup, no need to add it
                        timeStamp = gp.getDataset("DATETIME").data
                        tilt = np.array(gp.getDataset("TILT").data.tolist()).ravel()
                        # roll = tilt  # now I have pretended tilt and pitch = roll (see comments on line 515)
                        # pitch = tilt
                        break
                # For SATTHS without SunTracker (i.e. with pySAS)
                if gp.id.startswith('SATTHS') and "PITCH" in gp.datasets and "ROLL" in gp.datasets:
                    tiltGroup = node.getGroup(gp.id)
                    timeStamp = gp.getDataset("DATETIME").data
                    pitch = gp.getDataset("PITCH").data["NONE"]
                    roll = gp.getDataset("ROLL").data["NONE"]
                    break
                if (ConfigFile.settings["SensorType"].lower() == "trios es only" and
                        gp.id.startswith('ES') and "TILT_PRE" in gp.datasets and "TILT_POST" in gp.datasets):                    
                    # TriOS RAMSES G2 have an integrated tilt sensor and
                    # each frame has tilt pre- and post-radiometric measurement
                    tiltGroup = node.getGroup(gp.id)
                    timeStamp = gp.getDataset("DATETIME").data
                    tilt_pre = gp.getDataset("TILT_PRE").data["NONE"]
                    tilt_post = gp.getDataset("TILT_POST").data["NONE"]

            # ...and failing that, try to pull from ancillary data
            if (pitch is None or roll is None) and (tilt_pre is None or tilt_post is None) and (tilt is None):
                if "PITCH" in ancData.columns:
                    tiltGroup = None
                    tiltDS = ancData
                    logging.writeLogFileAndPrint("Pitch data from ancillary file used.")
                    pitch = ancData.columns["PITCH"][0]
                    if "ROLL" in ancData.columns:
                        logging.writeLogFileAndPrint("Roll data from ancillary file used.")
                        roll = ancData.columns["ROLL"][0]
                    timeStamp = ancData.columns["DATETIME"][0]
                else:
                    tiltGroup = None
                    msg = "Pitch and roll data not found for tilt sensor or in Ancillary Data.\n"
                    msg = msg + " Try adding to Ancillary Data or turning off tilt filter. Aborting."
                    logging.writeLogFileAndPrint(msg)
                    return None

            tiltMax = float(ConfigFile.settings["fL1aqcPitchRollPitch"]) # Same as PitchRollRoll...

            # Regardless of source of pitch/roll...
            if pitch is not None and roll is not None:
                i = 0
                start = -1
                stop, startstop = None, None
                tilt = roll.copy() # initialize only
                for index, pitchi in enumerate(pitch):
                    tilt[index] = np.arctan(np.sqrt( np.tan(roll[index]*np.pi/180)**2 + np.tan(pitchi*np.pi/180)**2 )) *180/np.pi
                    if tilt[index] > tiltMax:
                        i += 1
                        if start == -1:
                            # print('Pitch or roll angle outside bounds. Pitch: ' + str(round(pitch[index])) + ' Roll: ' +str(round(pitch[index])))
                            start = index
                        stop = index
                    else:
                        if start != -1:
                            # print('Pitch or roll angle passed. Pitch: ' + str(round(pitch[index])) + ' Roll: ' +str(round(pitch[index])))
                            startstop = [timeStamp[start],timeStamp[stop]]
                            logging.writeLogFileAndPrint(f'   Flag data from {startstop[0]} to {startstop[1]}',False)
                            badTimes.append(startstop)
                            start = -1
                if start != -1 and stop == index: # Records from a mid-point to the end are bad
                    startstop = [timeStamp[start],timeStamp[stop]]
                    badTimes.append(startstop)
                    logging.writeLogFileAndPrint(f'   Flag data from {startstop[0]} to {startstop[1]} ',False)
                logging.writeLogFileAndPrint(f'Percentage of data out of Pitch/Roll bounds: {round(100*i/len(timeStamp))} %')
                if start==0 and stop==index: # All records are bad
                    return None

                # Always restore tilt to the group (or ancData) that tilt/pitch/roll came from
                if tiltGroup is not None:
                    tiltGroup.addDataset('TILT').data = np.array(tilt, dtype=[('NONE', '<f8')])
                else:
                    tiltDS.columns['TILT'] = [tilt]
                    tiltDS.columnsToDataset()

            elif tilt is not None:
                i = 0
                start = -1 # start needs to be assigned here if only tilt is provided (no pitch/roll) as is the default for sorad
                for index, tilti in enumerate(tilt):
                    if tilti > tiltMax:
                        i += 1
                        if start == -1:
                            start = index
                        stop = index
                    else:
                        if start != -1:
                            startstop = [timeStamp[start],timeStamp[stop]]
                            logging.writeLogFileAndPrint(f'   Flag data from {startstop[0]} to {startstop[1]}',False)
                            badTimes.append(startstop)
                            start = -1
                if start != -1 and stop == index: # Records from a mid-point to the end are bad
                    startstop = [timeStamp[start],timeStamp[stop]]
                    badTimes.append(startstop)
                    logging.writeLogFileAndPrint(f'   Flag data from {startstop[0]} to {startstop[1]} ',False)
                logging.writeLogFileAndPrint(f'Percentage of data out of Pitch/Roll bounds: {round(100*i/len(timeStamp))} %')
                if start==0 and stop==index: # All records are bad
                    return None

            elif tilt_pre is not None and tilt_post is not None:
                bad_counter = 0
                tilt = tilt_pre.copy() # initialize
                for index, (t, pre, post) in enumerate(zip(timeStamp, tilt_pre, tilt_post)):
                    tilt[index] = max(pre,post)
                    if abs(pre) > tiltMax or abs(post) > tiltMax:
                        startstop = [t, t]  # use edge case of ProcessL1aqc.filterData to remove this record
                        badTimes.append(startstop)
                        bad_counter += 1
                logging.writeLogFileAndPrint(f'Percentage of data out of pre/post-tilt bounds: {round(100 * bad_counter / len(timeStamp))} %')
                tiltGroup.addDataset('TILT').data = np.array(tilt, dtype=[('NONE', '<f8')])
            else:
                raise AssertionError('Neither pitch and roll or tilt_pre and tilt_post found.')

        # Apply Rotator Delay Filter (delete records within so many seconds of a rotation)
        # This has to record the time interval (TT2) for the bad angles in order to remove these time intervals
        # rather than indexed values gleaned from SATNAV, since they have not yet been interpolated in time.
        # Interpolating them first would introduce error.
        if node is not None and ConfigFile.settings["bL1aqcRotatorDelay"] and ConfigFile.settings["bL1aqcSunTracker"]:
            gp = None
            for group in node.groups:
                # NOTE: SOLARTRACKER, pySAS, and DALEC using POINTING dataset to get rotator movements
                #   NOTE: SoRad has no POINTING and is slower acquisition; maybe exclude rotator delay for SoRad.
                if group.id.startswith("SunTracker"):
                    gp = group
                    break

            if gp is not None:
                if gp.getDataset("POINTING"):
                    timeStamp = gp.getDataset("DATETIME").data
                    rotator = gp.getDataset("POINTING").data["ROTATOR"]
                    # Rotator Home Angle Offset is generally set in the .sat file when setting up the SunTracker
                    # It may also be set for when no SunTracker is present and it's not included in the
                    # ancillary data, but that's not relevant here...
                    delay = float(ConfigFile.settings["fL1aqcRotatorDelay"])

                    # if node is not None and int(ConfigFile.settings["bL1aqcRotatorDelay"]) == 1:
                    logging.writeLogFileAndPrint("Filtering file for Rotator Delay")

                    kickout = 0
                    start, startstop, time = None, None, None
                    i = 0
                    for index, rotatori in enumerate(rotator):
                        if index == 0:
                            lastAngle = rotatori
                        else:
                            # if rotatori > (lastAngle + 0.05) or rotatori < (lastAngle - 0.05):
                            if rotatori > (lastAngle + 1.0) or rotatori < (lastAngle - 1.0):
                                i += 1
                                # Detect angle changed
                                start = timeStamp[index] # Should restart with every rotator change
                                # print('Rotator delay kick-out. ' + str(timeInt) )
                                if kickout == 0:
                                    startIndex = index # Should only change for new delay interval
                                lastAngle = rotatori
                                kickout = 1
                            else:
                                # Test if this is fL1aqcRotatorDelay seconds past a kick-out start
                                time = timeStamp[index]
                                if kickout==1 and time > (start + datetime.timedelta(0,delay)):
                                    # startstop = [timeStampTuple[startIndex],timeStampTuple[index-1]]
                                    startstop = [timeStamp[startIndex],timeStamp[index-1]]
                                    logging.writeLogFileAndPrint(f'   Flag data from {startstop[0]} to {startstop[1]}',False)
                                    badTimes.append(startstop)
                                    kickout = 0
                                    startIndex = None
                                elif kickout ==1:
                                    i += 1
                    logging.writeLogFileAndPrint(f'Percentage of Tracker data out of Rotator Delay bounds: {round(100*i/len(timeStamp))} %')

                else:
                    logging.writeLogFileAndPrint('No POINTING data found. Filtering on rotator delay failed.')
                    return None
            else:
                logging.writeLogFileAndPrint('No solar tracker data found. Filtering on rotator delay failed.')
                return None


        # Apply Absolute Rotator Angle Filter
        # This has to record the time interval (TT2) for the bad angles in order to remove these time intervals
        # rather than indexed values gleaned from SATNAV, since they have not yet been interpolated in time.
        # Interpolating them first would introduce error.
        if node is not None and ConfigFile.settings["bL1aqcSunTracker"] and ConfigFile.settings["bL1aqcRotatorAngle"]:
            logging.writeLogFileAndPrint("Filtering file for bad Absolute Rotator Angle")

            gp = None
            for group in node.groups:
                # NOTE: SOLARTRACKER, pySAS, DALEC using POINTING dataset to get rotator movements
                #   NOTE: SoRad has no POINTING but should still have option to filter here, or?
                if group.id.startswith("SunTracker"):
                    gp = group
                    break

            if gp is not None:
                if gp.getDataset("POINTING"):
                    timeStamp = gp.getDataset("DATETIME").data
                    rotator = gp.getDataset("POINTING").data["ROTATOR"]
                    # Rotator Home Angle Offset is generally set in the .sat file when setting up the SunTracker
                    # It may also be set for when no SunTracker is present and it's not included in the
                    # ancillary data, but that's not relevant here
                    home = float(ConfigFile.settings["fL1aqcRotatorHomeAngle"])

                    absRotatorMin = float(ConfigFile.settings["fL1aqcRotatorAngleMin"])
                    absRotatorMax = float(ConfigFile.settings["fL1aqcRotatorAngleMax"])

                    i = 0
                    start = -1
                    stop, startstop = None, None
                    for index, rotatori in enumerate(rotator):
                        if rotatori + home > absRotatorMax or rotatori + home < absRotatorMin or math.isnan(rotatori):
                            i += 1
                            if start == -1:
                                # print('Absolute rotator angle outside bounds. ' + str(round(rotatori + home)))
                                start = index
                            stop = index
                        else:
                            if start != -1:
                                # print('Absolute rotator angle passed: ' + str(round(rotatori + home)))
                                startstop = [timeStamp[start],timeStamp[stop]]
                                logging.writeLogFileAndPrint(f'   Flag data from {str(startstop[0])} to {str(startstop[1])}',False)

                                badTimes.append(startstop)
                                start = -1

                    if start != -1 and stop == index: # Records from a mid-point to the end are bad
                        startstop = [timeStamp[start],timeStamp[stop]]
                        logging.writeLogFileAndPrint(f'   Flag data from {startstop[0]} to {startstop[1]}',False)
                        badTimes.append(startstop)

                    logging.writeLogFileAndPrint(f'Percentage of Tracker data out of Absolute Rotator bounds: {round(100*i/len(timeStamp))} %')

                    if start==0 and stop==index: # All records are bad
                        return None
                else:
                    logging.writeLogFileAndPrint('No rotator data found. Filtering on absolute rotator angle failed.')
                    return None

        # General setup for ancillary or SunTracker data prior to Relative Solar Azimuth option
        if ConfigFile.settings["bL1aqcSunTracker"]:
            # Solar geometry is preferentially acquired from SunTracker or pySAS
            # Otherwise resorts to ancillary data. Otherwise processing fails.
            gp = None
            for group in node.groups:
                # NOTE: SOLARTRACKER and pySAS carry azimuth information in the SUNTRACKER group, but not RelAz
                #   NOTE: DALEC has RelAz in the SunTracker* group
                #       NOTE: SoRad has RelAz in the sorad group
                if group.id.startswith("SunTracker"):
                    gp = group
                    break

            if gp is not None:
                # TODO: Update datasets for SoRAD to capture relAz
                if gp.getDataset("AZIMUTH") and gp.getDataset("HEADING") and gp.getDataset("POINTING"):
                    timeStamp = gp.getDataset("DATETIME").data
                    # Rotator Home Angle Offset is generally set in the .sat file when setting up the SunTracker
                    # It may also be set here for when no SunTracker is present and it's not included in the
                    # ancillary data. See below.
                    home = float(ConfigFile.settings["fL1aqcRotatorHomeAngle"])
                    sunAzimuth = gp.getDataset("AZIMUTH").data["SUN"]# strips off dtype name
                    gp.addDataset("SOLAR_AZ")
                    gp.datasets["SOLAR_AZ"].data = np.array(sunAzimuth, dtype=[('NONE', '<f8')])
                    # gp.datasets["SOLAR_AZ"].data = sunAzimuth
                    # sunAzimuth = sunAzimuth["SUN"]
                    del gp.datasets["AZIMUTH"]
                    sunZenith = 90 - gp.getDataset("ELEVATION").data["SUN"]
                    # sunZenith["None"] = 90 - sunZenith["SUN"]
                    gp.addDataset("SZA")
                    gp.datasets["SZA"].data = np.array(sunZenith, dtype=[('NONE', '<f8')])
                    # gp.datasets["SZA"].data = sunZenith
                    # sunZenith = sunZenith["SUN"] # strips off dtype name
                    del gp.datasets["ELEVATION"]
                    if gp.id == "SunTracker_SOLARTRACKER":
                        sasAzimuth = gp.getDataset("HEADING").data["SAS_TRUE"]
                    elif gp.id == "SunTracker_pySAS":
                        sasAzimuth = gp.getDataset("HEADING").data["SAS"]
                    else:
                        sasAzimuth = None

                    newRelAzData = gp.addDataset("REL_AZ")

                    relAz = sasAzimuth - sunAzimuth
                    # Correct relAzAnc to reflect an angle from the sun to the sensor, positive (+) clockwise
                    relAz[relAz>180] = relAz[relAz>180] - 360
                    relAz[relAz<-180] = relAz[relAz<-180] + 360

                    relAzSource = 'SunTracker'
                elif gp.id == 'SunTracker_sorad':

                    # I have added solar azimuth and solar zenith angle to 'SunTracker_sorad' group
                    # We can re use gps Lat and Lon fields as they are on same time grid
                    sunAzimuth = []
                    sunZenith = []
                    for i, dt_utc in enumerate(gpsDateTime):
                        sunAzimuth.append(get_azimuth(gpsLat.data[i],gpsLon.data[i],dt_utc,0))
                        sunZenith.append(90 - get_altitude(gpsLat.data[i],gpsLon.data[i],dt_utc,0))

                    gp.addDataset("SOLAR_AZ")
                    gp.datasets["SOLAR_AZ"].data = np.array(sunAzimuth, dtype=[('NONE', '<f8')])
                    gp.addDataset("SZA")
                    gp.datasets["SZA"].data = np.array(sunZenith, dtype=[('NONE', '<f8')])

                    # So-Rad relative azimuth has been pre-computed
                    newRelAzData = gp.getDataset('REL_AZ')
                    relAz = np.array(gp.getDataset('REL_AZ').data.tolist()).ravel()


                    # Correct relAzAnc to reflect an angle from the sun to the sensor, positive (+) clockwise
                    relAz[relAz>180] = relAz[relAz>180] - 360
                    relAz[relAz<-180] = relAz[relAz<-180] + 360
                    relAzSource = 'SunTracker'
                elif gp.getDataset('REL_AZ'):
                    relAz=gp.getDataset('REL_AZ').data['REL_AZ']
                    relAzSource = 'SunTracker'
                else:
                    logging.writeLogFileAndPrint("No rotator, solar azimuth, and/or ship'''s heading data found. Filtering on relative azimuth not added.")
        else:
            relAz = relAzAnc
            relAzSource = 'Ancillary'

        # In case there is no SunTracker to provide sun/sensor geometries, Pysolar was used
        # to estimate sun zenith and azimuth using GPS position and time, and sensor azimuth will
        # come from ancillary data input or THS compass. For SunTracker and pySAS, SZA and solar azimuth go in the
        # SunTracker  group, otherwise in the ANCILLARY group.
        # REL_AZ will be pulled from SunTracker if available, otherwise from ANCILLARY
        # in ProcessL1bqc.

        # Initialize a new group to host the ancillary data
        ancGroup = node.addGroup("ANCILLARY_METADATA")
        # If using a non-DALEC SunTracker, add RelAz to the SunTracker group...
        #NOTE: for Dalec relAz is already read directly from Raw data file,so do nothing
        if ConfigFile.settings["bL1aqcSunTracker"]:
            if ConfigFile.settings['SensorType'].lower() != 'dalec':
                newRelAzData.columns["REL_AZ"] = relAz
                newRelAzData.columnsToDataset()
        else:
        #... otherwise populate the ancGroup
            if ConfigFile.settings['SensorType'].lower() != 'trios es only':
                ancGroup.addDataset("REL_AZ")
                ancGroup.datasets["REL_AZ"].data = np.array(relAzAnc, dtype=[('NONE', '<f8')])
                ancGroup.attributes["REL_AZ_UNITS"]='degrees'
            ancGroup.addDataset("SOLAR_AZ")
            ancGroup.attributes["SOLAR_AZ_UNITS"]='degrees'
            ancGroup.datasets["SOLAR_AZ"].data = np.array(sunAzimuthAnc, dtype=[('NONE', '<f8')])
            ancGroup.addDataset("SZA")
            ancGroup.datasets["SZA"].data = np.array(sunZenithAnc, dtype=[('NONE', '<f8')])
            ancGroup.attributes["SZA_UNITS"]='degrees'

        # Now include the remaining ancillary data in ancGroup with or w/out SunTracker
        ancGroup.addDataset("LATITUDE")
        ancGroup.datasets["LATITUDE"].data = np.array(ancLat, dtype=[('NONE', '<f8')])
        ancGroup.addDataset("LONGITUDE")
        ancGroup.datasets["LONGITUDE"].data = np.array(ancLon, dtype=[('NONE', '<f8')])
        ancGroup.addDataset("TIMETAG2")
        ancGroup.datasets["TIMETAG2"].data = np.array(ancTimeTag2, dtype=[('NONE', '<f8')])
        ancGroup.addDataset("DATETAG")
        ancGroup.datasets["DATETAG"].data = np.array(ancDateTag, dtype=[('NONE', '<f8')])

        # Add datetime to Anc group
        dateTime = ancGroup.addDataset("DATETIME")
        timeData = ancGroup.getDataset("TIMETAG2").data["NONE"].tolist()
        dateTag = ancGroup.getDataset("DATETAG").data["NONE"].tolist()
        timeStampAnc = []
        for i, time in enumerate(timeData):
            # Converts from TT2 (hhmmssmss. UTC) and Datetag (YYYYDOY UTC) to datetime
            # Filter for aberrant Datetags
            if str(dateTag[i]).startswith("19") or str(dateTag[i]).startswith("20"):
                dt = dating.dateTagToDateTime(dateTag[i])
                timeStampAnc.append(dating.timeTag2ToDateTime(dt, time))
            else:
                ancGroup.datasetDeleteRow(i)
                logging.writeLogFileAndPrint("Bad Datetag found in ancillary. Eliminating record")
        dateTime.data = timeStampAnc

        # For non-SunTracker datasets, define the timeStamp around the ancillary data
        # Otherwise, it was already defined above
        if not ConfigFile.settings['bL1aqcSunTracker']:
            timeStamp = timeStampAnc

        # Look for additional datasets in provided ancillaryData and populate the new ancillary group
        # if ancillaryData is not None:
        if ancData is not None:
            ancGroup.attributes = ancData.attributes.copy()

            for col in ancData.columns:
                if col in passThruData:
                    ancGroup.addDataset(col)
                    ancGroup.datasets[col].data = np.array(ancData.columns[col][0], dtype=[('NONE', '<f8')])
        ancGroup.attributes["FrameType"] = "Not Required"
        ######################################################################################################

        # Apply Relative Azimuth filter
        # This has to record the time interval (TT2) for the bad angles in order to remove these time intervals
        # rather than indexed values gleaned from SATNAV, since they have not yet been interpolated in time.
        # Interpolating them first would introduce error.
        if node is not None and int(ConfigFile.settings["bL1aqcFilterRelAz"]) == 1:
            if relAz is None:
                logging.writeLogFileAndPrint("No relative solar azimuth data found. Filtering on relative solar azimuth failed.")
                return None
            logging.writeLogFileAndPrint("Filtering file for bad Relative Solar Azimuth")
            logging.writeLogFileAndPrint(f"    Source of Relative Solar Azimuth data: {relAzSource}")

            relAzimuthMin = float(ConfigFile.settings["fL1aqcRelAzMin"])
            relAzimuthMax = float(ConfigFile.settings["fL1aqcRelAzMax"])

            i = 0
            start = -1
            stop, startstop = None, None
            # The length of relAz (and therefore the value of i) depends on whether ancillary
            #  data are used or SunTracker data
            # relAz and timeStamp are 1:1, but could be TRACKER or ANCILLARY
            for index, relAzi in enumerate(relAz):
                relAzimuthAngle = relAzi
                #print(index)
                #print(relAzi)
                if abs(relAzimuthAngle) > relAzimuthMax or abs(relAzimuthAngle) < relAzimuthMin or math.isnan(relAzimuthAngle):
                    i += 1
                    if start == -1:
                        print('Relative solar azimuth angle outside bounds. ' + str(round(relAzimuthAngle,2)))
                        start = index
                    stop = index # start is fixed and stop progresses until good data found.
                else:
                    # good data found
                    if start != -1:
                        # good data follows bad data
                        # print('Relative solar azimuth angle passed: ' + str(round(relAzimuthAngle,2)))
                        startstop = [timeStamp[start],timeStamp[stop]]
                        logging.writeLogFileAndPrint(f'   Flag data from: {startstop[0]}  to {startstop[1]}',False)
                        badTimes.append(startstop)
                        start = -1

            if start != -1 and stop == index: # Records from a mid-point to the end are bad
                startstop = [timeStamp[start],timeStamp[stop]]
                logging.writeLogFileAndPrint(f'   Flag data from {startstop[0]} to {startstop[1]} ',False)
                badTimes.append(startstop)

            logging.writeLogFileAndPrint(f'Percentage of data out of Relative Solar Azimuth bounds: {round(100*i/len(relAz))} %')

            if start==0 and stop==index: # All records are bad
                logging.writeLogFileAndPrint("All records out of bounds. Aborting.")
                return None

        node = ProcessL1aqc.filterBadTimes(node,badTimes)
        if node is None:
            return None

        # Confirm that radiometry still overlaps in time
        if ConfigFile.settings["SensorType"].lower() != "trios es only":
            groupDict = {}
            for iGp, gp in enumerate(node.groups):
                groupDict[gp.id] = iGp

            esDateTime = None
            if ConfigFile.settings["SensorType"].lower() == "seabird":
                esDateTime = node.groups[groupDict["ES_LIGHT"]].datasets['DATETIME'].data
                liDateTime = node.groups[groupDict["LI_LIGHT"]].datasets['DATETIME'].data
                ltDateTime = node.groups[groupDict["LT_LIGHT"]].datasets['DATETIME'].data
            else:
                # Confirm for trios, sorad, dalec
                esDateTime = node.groups[groupDict["ES"]].datasets['DATETIME'].data
                liDateTime = node.groups[groupDict["LI"]].datasets['DATETIME'].data
                ltDateTime = node.groups[groupDict["LT"]].datasets['DATETIME'].data

            if (min(esDateTime) > max(liDateTime) or min(esDateTime) > max(ltDateTime) or
                max(esDateTime) < min(liDateTime) or max(esDateTime) < min(ltDateTime) or
                min(liDateTime) > max(ltDateTime) or min(liDateTime) > max(ltDateTime) or
                min(ltDateTime) > max(liDateTime) or min(ltDateTime) > max(liDateTime)):

                logging.writeLogFileAndPrint('Radiometry groups no longer overlap in time. Abort.')
                return None


        ###########################################################################
        # Now deglitch
        if ConfigFile.settings["SensorType"].lower() == "seabird":
            # Deglitching is handled seperately for lights and darks, so no need to filter on _ADJUSTED timestamps
            node = ProcessL1aqc_deglitch.processL1aqc_deglitch(node)
        else:
            node.attributes['L1AQC_DEGLITCH'] = 'OFF'

        # DATETIME is not supported in HDF5; remove
        if node is not None:
            for gp in node.groups:
                if 'DATETIME' in gp.datasets:
                    del gp.datasets["DATETIME"]
                if 'DATETIME_ADJUSTED' in gp.datasets:
                    del gp.datasets["DATETIME_ADJUSTED"]

        return node
