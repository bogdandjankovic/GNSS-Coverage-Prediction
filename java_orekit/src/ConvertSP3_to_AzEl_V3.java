import org.hipparchus.geometry.euclidean.threed.*;
import org.hipparchus.util.*;
import org.orekit.bodies.*;
import org.orekit.data.*;
import org.orekit.files.sp3.*;
import org.orekit.frames.*;
import org.orekit.orbits.*;
import org.orekit.time.*;
import org.orekit.utils.*;

import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;



import java.io.*;
import java.util.*;
import java.text.*;
import java.time.format.DateTimeFormatter;
import java.time.temporal.ChronoUnit;
import java.time.*;

//javac -cp "./../libs/*" ConvertSP3_to_AzEl_V3.java
//java -cp ".;./../libs/*" ConvertSP3_to_AzEl_V3

public class ConvertSP3_to_AzEl_V3 {

    public static void main(String[] args) throws Exception {

        if (args.length < 2 || args.length > 3) {
            usage();
        }

        // Parse command line args
        String inputDate = args[0]; // YYYY-MM-DD
        String inputFileName = args[1]; // SP3 file name
        String observerLocation = "Chicago"; // default

        if (args.length == 3) {
            observerLocation = args[2];
        }

        System.out.println("Date: " + inputDate);
        System.out.println("Input SP3 file: " + inputFileName);
        System.out.println("Observer location: " + observerLocation);

        // Initialize Orekit data
        File orekitData = new File("./../orekit-data");
        DataProvidersManager manager = DataContext.getDefault().getDataProvidersManager();
        manager.addProvider(new DirectoryCrawler(orekitData));

        // Load SP3 file
        File sp3File = new File(inputFileName);

        if (!sp3File.exists()) {
            System.err.println("Input SP3 file does not exist: " + sp3File.getAbsolutePath());
            System.exit(1);
        }
        SP3 sp3 = new SP3Parser().parse(new DataSource(sp3File.getName(), () -> new FileInputStream(sp3File)));

        File outputDir = new File("./../../data/processed_coordinates");
        if (!outputDir.exists()) {
            outputDir.mkdirs();
        }

        String GPSDayString = getGPSDayString(inputDate);
        System.out.println("Day of year: " + GPSDayString);

        // Set GeodeticPoint based on observerLocation
        GeodeticPoint geo = getGeodeticPointForLocation(observerLocation);

        Frame itrf = FramesFactory.getITRF(IERSConventions.IERS_2010, true);
        OneAxisEllipsoid earth = new OneAxisEllipsoid(Constants.WGS84_EARTH_EQUATORIAL_RADIUS,
                                                      Constants.WGS84_EARTH_FLATTENING, itrf);
        TopocentricFrame observerFrame = new TopocentricFrame(earth, geo, observerLocation);

        // File outputCsv = new File(outputDir, "az_el_" + inputDate + "_" + observerLocation 
        //                             + ".csv");

        File outputCsv = new File(outputDir, "az_el_" + inputDate + "_" + observerLocation 
                                    + "_" + GPSDayString +".csv");

        try (PrintWriter writer = new PrintWriter(new FileWriter(outputCsv))) {
            writer.println("PRN,UTC Time,Azimuth (deg),Elevation (deg),Range (m)");

            for (Map.Entry<String, SP3Ephemeris> entry : sp3.getSatellites().entrySet()) {
                String prn = entry.getKey();
                SP3Ephemeris ephemeris = entry.getValue();

                List<SP3Segment> segments = ephemeris.getSegments();
                if (segments.isEmpty()) {
                    System.err.println("No segments for satellite " + prn);
                    continue;
                }

                SP3Segment segment = segments.get(0);
                List<SP3Coordinate> coordinates = segment.getCoordinates();

                for (SP3Coordinate coord : coordinates) {
                    AbsoluteDate date = coord.getDate();
                    Vector3D position = coord.getPosition();

                    double azimuth = observerFrame.getAzimuth(position, itrf, date);
                    double elevation = observerFrame.getElevation(position, itrf, date);
                    double range = observerFrame.getRange(position, itrf, date);

                    writer.printf("%s,%s,%.6f,%.6f,%.3f%n",
                            prn,
                            date.toString(),
                            FastMath.toDegrees(azimuth),
                            FastMath.toDegrees(elevation),
                            range);
                }
                System.out.println("Processed satellite " + prn);
            }
        }

        System.out.println("CSV export complete: " + outputCsv.getAbsolutePath());
    }

    public static GeodeticPoint getGeodeticPointForLocation(String location) {
    switch (location.toLowerCase().trim()) {
        case "chicago":
            return new GeodeticPoint(
                    FastMath.toRadians(41.8781),
                    FastMath.toRadians(-87.6298),
                    0.0);

        case "boston":
            return new GeodeticPoint(
                    FastMath.toRadians(42.3555),
                    FastMath.toRadians(-71.0565),
                    0.0);

        case "tokyo":
            return new GeodeticPoint(
                    FastMath.toRadians(35.652832),
                    FastMath.toRadians(139.839478),
                    0.0);

        case "rio":
            return new GeodeticPoint(
                    FastMath.toRadians(-22.908333),
                    FastMath.toRadians(-43.196388),
                    0.0);

        case "honolulu":
            return new GeodeticPoint(
                    FastMath.toRadians(21.315603),
                    FastMath.toRadians(-157.858093),
                    0.0);

        default:
            try {
                return parseCoordinates(location);
            } catch (Exception e) {
                System.err.println(
                    "Unknown observer location: " + location +
                    ". Defaulting to Chicago."
                );

                return new GeodeticPoint(
                        FastMath.toRadians(41.8781),
                        FastMath.toRadians(-87.6298),
                        0.0);
            }
        }
    }

    public static GeodeticPoint getGeodeticPointFromCoords(double latitude, double longitude) {

        if (latitude < -90 || latitude > 90 || longitude < -180 || longitude > 180) {

            System.err.println("Invalid coordinates. Defaulting to Chicago.");

            return new GeodeticPoint(
                FastMath.toRadians(41.8781),
                FastMath.toRadians(-87.6298),
                0.0
            );
        }

        return new GeodeticPoint(
            FastMath.toRadians(latitude),
            FastMath.toRadians(longitude),
            0.0
        );
    }

    public static GeodeticPoint parseCoordinates(String input) {
        String[] parts = input.trim().split("\\s+");

        if (parts.length != 2) {
            throw new IllegalArgumentException(
                "Expected format: <latitude> <longitude>"
            );
        }

        double latitude = Double.parseDouble(parts[0]);
        double longitude = Double.parseDouble(parts[1]);

        return getGeodeticPointFromCoords(latitude, longitude);
    }


    // public static String convertDateToGPSWeek(String inputDate) throws Exception {
    //     // Parse inputDate string YYYY-MM-DD into Orekit AbsoluteDate at midnight UTC
    //     String[] parts = inputDate.split("-");
    //     if (parts.length != 3) {
    //         throw new IllegalArgumentException("Date must be in format YYYY-MM-DD");
    //     }

    //     int year = Integer.parseInt(parts[0]);
    //     int month = Integer.parseInt(parts[1]);
    //     int day = Integer.parseInt(parts[2]);

    //     AbsoluteDate date = new AbsoluteDate(year, month, day, 0, 0, 0.0, TimeScalesFactory.getUTC());

    //     // Create GPSDate from AbsoluteDate (GPS week and seconds-of-week)
    //     GPSDate gpsDate = new GPSDate(date);

    //     int gpsWeek = gpsDate.getWeek();
    //     double gpsSeconds = gpsDate.getSecondsInWeek();

    //     return String.format("GPS Week: %d, Seconds of Week: %.3f", gpsWeek, gpsSeconds);
    // }

    public static int getGpsWeek(String dateStr) {
        DateTimeFormatter formatter = DateTimeFormatter.ofPattern("yyyy-MM-dd");
        LocalDate inputDate = LocalDate.parse(dateStr, formatter);

        LocalDate gpsEpoch = LocalDate.of(1980, 1, 6);
        long daysBetween = ChronoUnit.DAYS.between(gpsEpoch, inputDate);

        int gpsWeek = (int) (daysBetween / 7);

        System.out.println(gpsWeek);

        return gpsWeek;
    }

    public static int[] dateToYdoySeconds(String dateStr) {
        DateTimeFormatter formatter = DateTimeFormatter.ofPattern("yyyy-MM-dd");
        LocalDate date = LocalDate.parse(dateStr, formatter);

        int year = date.getYear();
        int doy = date.getDayOfYear();
        int seconds = 0;  // since time is not included

        System.out.println();

        return new int[] {year, doy, seconds};
    }

    public static String getGPSDayString(String inputDate) {
        DateTimeFormatter formatter = DateTimeFormatter.ofPattern("yyyy-MM-dd");
        LocalDate date = LocalDate.parse(inputDate, formatter);
        return Integer.toString(date.getYear()) + String.format("%03d", date.getDayOfYear()) + "0000";
    }


    public static void usage() {
        System.out.println("Usage:");
        System.out.println("java -cp [class path for orekit libs and data] ConvertSP3_to_AzEl_V3 [Date YYYY-MM-DD] [Input SP3 File Path] [Optional Observer Location]");
        System.out.println("Example:");
        System.out.println("java -cp \".;./../libs/*\" ConvertSP3_to_AzEl_V3 2025-01-01 ./../../data/raw/unzipped_raw/IGS0OPSULT_20250010000_02D_15M_ORB.SP3 Chicago");
        System.exit(1);
    }
}
