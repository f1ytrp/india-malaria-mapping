/**
 * S04A round 2: small Bihar-only test for the layers that round 1 did not
 * reproduce (Rain, NDVI, NDMI, WaterDist, SeasonalWater).
 * Run in the Earth Engine Code Editor. Two tasks. Results: docs/methods/gee_export.md.
 *
 * Round 1 evidence (scripts/gee/compare_bihar.py):
 *   - LST matched the CALENDAR-year 2023 mean exactly. The report says June-September.
 *     So the old Bihar script probably used calendar 2023 for the image layers too.
 *   - Stored Rain = CHIRPS June-September sum / 1500, but 0-78 mm too low: one day
 *     is missing. Test: filterDate('2023-06-01', '2023-09-30') (end is exclusive).
 *   - Old WaterDist water pixels are a subset of our JJAS MNDWI > 0 water.
 *   - Old SeasonalWater mask is not any of our 1 km JRC masks. The 30 m JRC bands
 *     let us test the rule locally.
 */
var S1K = 0.008983152841195215, S30 = 0.00026949458523585647;
var BOX = [9274, 2703, 9829, 3064];   // same box as round 1 (stored Bihar extent)
function grid(s) { return [s, 0, 0, 0, -s, 0]; }
var e = 0.01 * S1K;
var REGION = ee.Geometry.Rectangle(
  [BOX[0] * S1K + e, BOX[1] * S1K + e, BOX[2] * S1K - e, BOX[3] * S1K - e], 'EPSG:4326', false);

function s2(collection, d0, d1) {   // same QA60 mask and median as round 1
  return ee.ImageCollection(collection).filterDate(d0, d1).filterBounds(REGION)
    .map(function (img) {
      // Some 2023 images have no QA60 band (run 1 error). Those images are not
      // cloud-masked (qa = 0). Clouds can stay in the median: this is a
      // reproduction test, not a clean composite.
      var qa = ee.Image(ee.Algorithms.If(img.bandNames().contains('QA60'),
                                         img.select('QA60'), ee.Image(0)));
      var mask = qa.bitwiseAnd(1 << 10).eq(0).and(qa.bitwiseAnd(1 << 11).eq(0));
      return img.select(['B3', 'B4', 'B8', 'B11']).updateMask(mask).divide(10000);
    }).median();
}
var cal = s2('COPERNICUS/S2_SR_HARMONIZED', '2023-01-01', '2024-01-01');
var jjas = s2('COPERNICUS/S2_SR_HARMONIZED', '2023-06-01', '2023-10-01');
var calOld = s2('COPERNICUS/S2_SR', '2023-01-01', '2024-01-01');  // not harmonized (offset +1000 after Jan 2022)

var img1k = ee.Image.cat([
  ee.ImageCollection('UCSB-CHG/CHIRPS/DAILY').filterDate('2023-06-01', '2023-09-30')
    .select('precipitation').sum().rename('rain_jjas_end0930_mm'),
  cal.normalizedDifference(['B8', 'B4']).rename('ndvi_s2_cal'),
  cal.normalizedDifference(['B8', 'B11']).rename('ndmi_s2_cal'),
  calOld.normalizedDifference(['B8', 'B4']).rename('ndvi_s2sr_cal'),
  calOld.normalizedDifference(['B8', 'B11']).rename('ndmi_s2sr_cal'),
  cal.normalizedDifference(['B3', 'B11']).rename('mndwi_s2_cal'),     // raw value: threshold is fitted locally
  jjas.normalizedDifference(['B3', 'B11']).rename('mndwi_s2_jjas')
]).toFloat();

// 30 m JRC bands, masked = 0. Local test of the SeasonalWater and WaterDist masks.
var gsw = ee.Image('JRC/GSW1_4/GlobalSurfaceWater');
var img30 = gsw.select(['occurrence', 'seasonality', 'transition']).unmask(0).toUint8();

function exp(img, name, step) {
  Export.image.toDrive({image: img, description: name, fileNamePrefix: name, folder: 'sop_gee_exports',
    region: REGION, crs: 'EPSG:4326', crsTransform: grid(step), maxPixels: 1e10, fileDimensions: 8192});
}
exp(img1k, 'Bihar_r2_2023', S1K);
exp(img30, 'Bihar_r2_gsw30', S30);
print('Queued 2 tasks: Bihar_r2_2023, Bihar_r2_gsw30.');
