/**
 * S04A: export RAW environmental layers for the malaria suitability model.
 * Run in the Earth Engine Code Editor (https://code.earthengine.google.com).
 *
 * Why raw values and not fuzzy layers:
 *   The method reports do not fully define the old exports (period, sensor,
 *   water masks). This script exports each documented candidate in physical
 *   units. scripts/gee/compare_bihar.py applies the documented fuzzy formulas
 *   locally and finds the candidate that reproduces states/Bihar/*_final.tif.
 *   One GEE run is enough, and S04B can change formulas without GEE.
 *
 * Sources of the method: docs/reports/Malaria_UP_Full_Guide_v2.docx (code),
 * docs/reports/GEE_Methodology (1).docx, docs/reports/Malaria_MCE_Methodology_Report.docx.
 * Lines marked ASSUMPTION are not documented in those reports.
 *
 * Output (Google Drive folder FOLDER), per state:
 *   <State>_raw_<year>.tif     1 km, one band per yearly candidate (see yearly())
 *   <State>_raw_static.tif     1 km, JRC water distances and fractions
 *   <State>_raw_elevation.tif  30 m, SRTM elevation (m)
 *   <State>_raw_population.tif 100 m, persons per cell (old 2020 + R2025A years)
 * Version 2 raw inputs:
 *   <State>_v2_land.tif            1 km, share of each 1 km cell that is tree cover,
 *                                  cropland, built-up, water (ESA WorldCover 2021, 10 m)
 *   <State>_v2_monthly_<year>.tif  1 km, 36 bands: rain (mm), 2 m air temperature (deg C)
 *                                  and relative humidity (%) for each month
 *   <State>_v2_hydro.tif           ~83 m (1 km / 12), MERIT Hydro upstream drainage area (km2).
 *                                  Streams and their distance are made locally from this.
 *   <State>_v2_extra.tif           ~250 m (1 km / 4), for the Sarkar 2019 comparator: USDA soil
 *                                  great group (OpenLandMap class code), mean November NDVI
 *                                  2012-2014 (MODIS, good and marginal pixels only) and the
 *                                  number of valid November composites
 *   Slope needs no export: it comes from <State>_raw_elevation.tif.
 *   Not used: MadhyaPradesh_v2_soil.tif (soil texture, test of 15 Nov 2026). Sarkar 2019
 *   ranks the soil order, not the texture.
 */

// ---------------- configuration ----------------
var FOLDER = 'sop_gee_exports';
// Box = [xmin, ymin, xmax, ymax] in coarse pixel indices of the grid below.
var STATES = {
  // Bihar: reproduction test. Box = extent of states/Bihar/*_2023_final.tif (1 km grid).
  Bihar: {box: [9274, 2703, 9829, 3064], years: [2023], reproduce: true},
  // Jharkhand: output.shp bounds (83.3312, 21.9712, 87.9779, 25.3330) plus ~5 km.
  Jharkhand: {box: [9271, 2440, 9800, 2826], years: [2022, 2023, 2024, 2025], reproduce: false},
  // 15 Nov 2026: output.shp bounds plus ~5 km, same rule as Jharkhand (floor - 5, ceil + 6 pixels).
  // Madhya Pradesh bounds (74.0317, 21.0738, 82.8092, 26.8692).
  MadhyaPradesh: {box: [8236, 2340, 9225, 2998], years: [2022, 2023, 2024, 2025], reproduce: false},
  // Maharashtra bounds (72.6493, 15.6039, 80.8998, 22.0295).
  Maharashtra: {box: [8082, 1732, 9012, 2459], years: [2022, 2023, 2024, 2025], reproduce: false},
  // Karnataka bounds (74.0563, 11.5836, 78.5888, 18.4573).
  Karnataka: {box: [8238, 1284, 8755, 2061], years: [2022, 2023, 2024, 2025], reproduce: false},
  // Kerala bounds (74.8681, 8.2905, 77.4133, 12.7962).
  Kerala: {box: [8329, 917, 8624, 1431], years: [2022, 2023, 2024, 2025], reproduce: false},
  // 19 Nov 2026 (Lane B, docs/planning/TEAM_PLAN.md): same rule; boundary file names "Orissa"
  // and "Chhatisgarh". Check: docs/planning/checks/collaborator_2026-11-20/boxes.txt.
  // Odisha bounds (81.3917, 17.8112, 87.4868, 22.5673).
  Odisha: {box: [9055, 1977, 9745, 2519], years: [2022, 2023, 2024, 2025], reproduce: false},
  // Chhattisgarh bounds (80.2471, 17.7909, 84.3964, 24.1073).
  Chhattisgarh: {box: [8928, 1975, 9401, 2690], years: [2022, 2023, 2024, 2025], reproduce: false}
};
// Queue all remaining production exports in one run. The other five states have raw inputs.
var RAW_STATES = ['Odisha', 'Chhattisgarh'];
var V2_STATES = [
  'MadhyaPradesh', 'Jharkhand', 'Maharashtra', 'Karnataka', 'Kerala', 'Odisha', 'Chhattisgarh'
];
// Completed task names with local rasters. Remove a name here to queue it again.
var COMPLETED_EXPORTS = [
  'Jharkhand_v2_land', 'Jharkhand_v2_hydro',
  'Karnataka_v2_land', 'Karnataka_v2_hydro',
  'Kerala_v2_land', 'Kerala_v2_hydro',
  'MadhyaPradesh_v2_land', 'MadhyaPradesh_v2_hydro',
  'MadhyaPradesh_v2_extra', 'MadhyaPradesh_v2_monthly_2022',
  'Maharashtra_v2_land', 'Maharashtra_v2_hydro'
];

// Grids: the stored rasters use GEE's default EPSG:4326 grid, origin (0, 0).
var S1K = 0.008983152841195215;      // "1000 m" in degrees (stored 1 km layers)
var S100 = S1K / 10;                 // stored PopDensity grid
var S30 = 0.00026949458523585647;    // stored Elevation grid
function grid(s) { return [s, 0, 0, 0, -s, 0]; }
function region(box) {
  var e = 0.01 * S1K;  // shrink 1% of a pixel so that edge pixels are not added
  return ee.Geometry.Rectangle(
    [box[0] * S1K + e, box[1] * S1K + e, box[2] * S1K - e, box[3] * S1K - e],
    'EPSG:4326', false);
}

// ---------------- helpers ----------------
function jjas(y) { return [y + '-06-01', y + '-10-01']; }   // June-September (monsoon)
function cal(y) { return [y + '-01-01', (y + 1) + '-01-01']; }

// Rain: CHIRPS daily sum (mm).
function rain(d) {
  return ee.ImageCollection('UCSB-CHG/CHIRPS/DAILY').filterDate(d[0], d[1])
    .select('precipitation').sum();
}
// LST: MODIS MOD11A2 mean (deg C). Old method uses LST_Day_1km.
function lst(d, band) {
  return ee.ImageCollection('MODIS/061/MOD11A2').filterDate(d[0], d[1])
    .select(band).mean().multiply(0.02).subtract(273.15);
}
// NDVI from MODIS MOD13A2 (UP guide code).
function ndviModis(d) {
  return ee.ImageCollection('MODIS/061/MOD13A2').filterDate(d[0], d[1])
    .select('NDVI').mean().multiply(0.0001);
}
// MODIS MOD09A1 surface reflectance mean (UP guide code), for NDMI.
function modisSr(d) {
  return ee.ImageCollection('MODIS/061/MOD09A1').filterDate(d[0], d[1]).mean();
}
// Sentinel-2 monsoon median with the QA60 cloud mask (GEE_Methodology report).
// Note: 2022-2023 composites keep many clouds (see docs/methods/gee_export.md,
// "Known source issue"). Kept as documented.
function s2Median(d) {
  return ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterDate(d[0], d[1])
    .map(function (img) {
      var qa = img.select('QA60');
      var mask = qa.bitwiseAnd(1 << 10).eq(0).and(qa.bitwiseAnd(1 << 11).eq(0));
      return img.updateMask(mask).divide(10000);
    }).median();
}
// Distance (m) to the nearest non-zero pixel, as in the UP guide.
// ASSUMPTION: masked input = no water (unmask(0)); the guide does not say.
function distance(mask) {
  return mask.unmask(0).fastDistanceTransform().sqrt()
    .multiply(ee.Image.pixelArea().sqrt());
}
// ERA5-Land 2 m air temperature, monthly means (deg C). Corrected-method
// candidate only (S04B). Native grid ~11 km: the 1 km export adds no detail.
function t2m(d) {
  return ee.ImageCollection('ECMWF/ERA5_LAND/MONTHLY_AGGR').filterDate(d[0], d[1])
    .select('temperature_2m').mean().subtract(273.15);
}

// ---------------- layers ----------------
function yearly(y, reproduce) {
  var s2 = s2Median(jjas(y));
  var srJ = modisSr(jjas(y)), srC = modisSr(cal(y));
  var bands = [
    rain(cal(y)).rename('rain_cal_mm'),            // ASSUMPTION A: calendar year
    rain(jjas(y)).rename('rain_jjas_mm'),          // ASSUMPTION B: monsoon only
    lst(cal(y), 'LST_Day_1km').rename('lstday_cal_C'),
    lst(jjas(y), 'LST_Day_1km').rename('lstday_jjas_C'),
    ndviModis(cal(y)).rename('ndvi_modis_cal'),
    ndviModis(jjas(y)).rename('ndvi_modis_jjas'),
    s2.normalizedDifference(['B8', 'B4']).rename('ndvi_s2_jjas'),
    srC.normalizedDifference(['sur_refl_b02', 'sur_refl_b06']).rename('ndmi_modis_cal'),
    srJ.normalizedDifference(['sur_refl_b02', 'sur_refl_b06']).rename('ndmi_modis_jjas'),
    s2.normalizedDifference(['B8', 'B11']).rename('ndmi_s2_jjas'),
    // WaterDist candidate (GEE_Methodology report): S2 MNDWI water mask.
    // ASSUMPTION: water = MNDWI > 0 (threshold not documented).
    distance(s2.normalizedDifference(['B3', 'B11']).gt(0)).rename('dist_mndwi_jjas_m'),
    // Corrected-method candidates (not used by the old method):
    lst(cal(y), 'LST_Night_1km').rename('lstnight_cal_C'),
    lst(jjas(y), 'LST_Night_1km').rename('lstnight_jjas_C'),
    t2m(cal(y)).rename('t2m_cal_C'),
    t2m(jjas(y)).rename('t2m_jjas_C')
  ];
  if (reproduce) {  // UP guide: 2022-2024 window ("sum / 3", "mean")
    bands.push(rain(['2022-01-01', '2025-01-01']).divide(3).rename('rain_3yr_mm'));
    bands.push(lst(['2022-01-01', '2025-01-01'], 'LST_Day_1km').rename('lstday_3yr_C'));
    bands.push(ndviModis(['2022-01-01', '2025-01-01']).rename('ndvi_modis_3yr'));
    bands.push(modisSr(['2022-01-01', '2025-01-01'])
      .normalizedDifference(['sur_refl_b02', 'sur_refl_b06']).rename('ndmi_modis_3yr'));
  }
  return ee.Image.cat(bands).toFloat();
}

function staticWater() {
  var gsw = ee.Image('JRC/GSW1_4/GlobalSurfaceWater');
  var occ = gsw.select('occurrence').unmask(0);
  var seas = gsw.select('seasonality').unmask(0);
  var seasonal = seas.gte(1).and(seas.lte(6));  // MCE report: 1-6 months/yr
  var permanent = seas.gte(7);                  // MCE report: >= 7 months/yr
  function fraction(m) {  // share of 30 m cells inside each 1 km cell
    return m.reduceResolution({reducer: ee.Reducer.mean(), maxPixels: 2048})
      .reproject({crs: 'EPSG:4326', crsTransform: grid(S1K)});
  }
  return ee.Image.cat([
    distance(occ.gt(50)).rename('dist_occ50_m'),        // UP guide WaterDist / WaterProx
    distance(permanent).rename('dist_seas7_m'),          // WaterProx_JRC candidate
    distance(seasonal).rename('dist_seas1to6_m'),        // SeasonalWater candidate
    fraction(permanent).rename('frac_seas7'),
    fraction(seasonal).rename('frac_seas1to6')
  ]).toFloat();
}

function population(years) {
  // Old method: WorldPop 2020 (GP 100m, persons per cell), UP guide code.
  var bands = [ee.ImageCollection('WorldPop/GP/100m/pop')
    .filter(ee.Filter.eq('country', 'IND')).filterDate('2020-01-01', '2021-01-01')
    .mosaic().rename('pop2020_gp')];
  // Corrected method: WorldPop Global2 R2025A, year-matched (METHOD CHANGE).
  years.forEach(function (y) {
    bands.push(ee.ImageCollection('WorldPop/GP/100m/R2025A/v1/pop')
      .filter(ee.Filter.eq('country', 'IND')).filter(ee.Filter.eq('year', y))
      .mosaic().select('population').rename('pop_r2025a_' + y));
  });
  return ee.Image.cat(bands).toFloat();
}

// ---------------- version 2 candidate layers ----------------
// ESA WorldCover v200 (2021, 10 m). Share of 10 m cells of one class in each 1 km cell.
function land() {
  var map = ee.ImageCollection('ESA/WorldCover/v200').first().select('Map');
  function share(value, name) {
    return map.eq(value).reduceResolution({reducer: ee.Reducer.mean(), maxPixels: 16384})
      .reproject({crs: 'EPSG:4326', crsTransform: grid(S1K)}).rename(name);
  }
  return ee.Image.cat([share(10, 'frac_tree'), share(40, 'frac_cropland'),
                       share(50, 'frac_builtup'), share(80, 'frac_water')]).toFloat();
}
// Monthly rain (CHIRPS), air temperature and relative humidity (ERA5-Land, ~11 km).
// RH from dewpoint and temperature (Magnus formula over water).
function monthly(y) {
  var bands = [];
  for (var m = 1; m <= 12; m++) {
    var start = ee.Date.fromYMD(y, m, 1), end = start.advance(1, 'month');
    var mm = (m < 10 ? '0' : '') + m;
    var era = ee.ImageCollection('ECMWF/ERA5_LAND/MONTHLY_AGGR').filterDate(start, end).mean();
    var t = era.select('temperature_2m').subtract(273.15);
    var td = era.select('dewpoint_temperature_2m').subtract(273.15);
    var rh = td.multiply(17.62).divide(td.add(243.12)).exp()
      .divide(t.multiply(17.62).divide(t.add(243.12)).exp()).multiply(100);
    bands.push(ee.ImageCollection('UCSB-CHG/CHIRPS/DAILY').filterDate(start, end)
      .select('precipitation').sum().rename('rain_mm_' + mm));
    bands.push(t.rename('t2m_C_' + mm));
    bands.push(rh.rename('rh_pct_' + mm));
  }
  return ee.Image.cat(bands).toFloat();
}

// MERIT Hydro (3 arc-seconds, ~90 m): upstream drainage area in km2. Exported finer than
// the source (nearest value), so that no one-pixel stream line is lost.
function hydro() {
  return ee.Image('MERIT/Hydro/v1_0_1').select('upa').rename('upstream_area_km2').toFloat();
}
// Inputs of the Sarkar 2019 comparator that no other file has.
// Soil: OpenLandMap predicted USDA great group (250 m, class code; nearest value).
// NDVI: MODIS MOD13A2 November composites of 2012-2014, pixels with SummaryQA 0 (good)
// or 1 (marginal) only; the mean and the number of valid composites (0 to 6).
function extra() {
  var nov = ee.ImageCollection('MODIS/061/MOD13A2').filterDate('2012-01-01', '2015-01-01')
    .filter(ee.Filter.calendarRange(11, 11, 'month'))
    .map(function (img) {
      return img.select('NDVI').updateMask(img.select('SummaryQA').lte(1));
    });
  return ee.Image.cat([
    ee.Image('OpenLandMap/SOL/SOL_GRTGROUP_USDA-SOILTAX_C/v01').select('grtgroup')
      .rename('soil_grtgroup_usda'),
    nov.mean().multiply(0.0001).rename('ndvi_nov_2012_2014'),
    nov.count().unmask(0).rename('ndvi_nov_valid_n')
  ]).toFloat();
}

// ---------------- exports ----------------
function exportImage(img, name, box, step) {
  if (COMPLETED_EXPORTS.indexOf(name) !== -1) {
    return;
  }
  Export.image.toDrive({
    image: img, description: name, fileNamePrefix: name, folder: FOLDER,
    region: region(box), crs: 'EPSG:4326', crsTransform: grid(step),
    // GEE limits fileDimensions^2 x bytes per pixel to 17,179,869,184 bytes.
    // 8192 allows up to 256 bytes per pixel (64 float bands). Bigger images
    // are split into several files; compare_bihar.py joins them.
    maxPixels: 1e10, fileDimensions: 8192
  });
}

RAW_STATES.forEach(function (name) {
  var c = STATES[name];
  c.years.forEach(function (y) {
    exportImage(yearly(y, c.reproduce), name + '_raw_' + y, c.box, S1K);
  });
  exportImage(staticWater(), name + '_raw_static', c.box, S1K);
  exportImage(ee.Image('USGS/SRTMGL1_003').select('elevation').toInt16(),
              name + '_raw_elevation', c.box, S30);
  exportImage(population(c.reproduce ? [] : c.years), name + '_raw_population', c.box, S100);
});

V2_STATES.forEach(function (name) {
  var c = STATES[name];
  exportImage(land(), name + '_v2_land', c.box, S1K);
  exportImage(hydro(), name + '_v2_hydro', c.box, S1K / 12);
  exportImage(extra(), name + '_v2_extra', c.box, S1K / 4);
  c.years.forEach(function (y) {
    exportImage(monthly(y), name + '_v2_monthly_' + y, c.box, S1K);
  });
});

// Quick visual check (optional).
Map.setCenter(85.5, 24.5, 6);
Map.addLayer(yearly(2023, false).select('rain_cal_mm'), {min: 500, max: 2000}, 'rain 2023');
print('Prepared production exports. Open the Tasks tab and click Run next to each export.');
