"""scripts/area: name resolution, pixel box, Earth Engine script, scoring helpers, forecast join, exit codes."""
import contextlib
import csv
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from osgeo import gdal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.area import __main__ as cli  # noqa: E402
from scripts.area import forecast, gee_script, pack, report, resolve, score  # noqa: E402
from scripts.v2 import inputs, outlook  # noqa: E402

NODE = shutil.which('node')
# Jharkhand: the box in the Earth Engine script has ymax 2826; the rule gives 2827 (one pixel more).
KNOWN_BOX_DIFFERENCE = {'Jharkhand': (9271, 2440, 9800, 2827)}


class ResolveTests(unittest.TestCase):
    def test_display_name_uses_current_official_name(self):
        self.assertEqual(resolve.display_name('Orissa'), 'Odisha')
        self.assertEqual(resolve.display_name('Chhatisgarh'), 'Chhattisgarh')
        self.assertEqual(resolve.display_name('Kerala'), 'Kerala')

    def test_titles_show_current_name_and_limits_keep_boundary_name(self):
        self.assertEqual(resolve.area_title('Orissa', 'Puri'), 'Puri district, Odisha')
        self.assertEqual(resolve.area_title('Orissa', 'Puri', note_boundary=True),
                         'Puri district, Odisha (boundary file: Orissa)')
        self.assertEqual(resolve.area_title('Kerala', note_boundary=True), 'Kerala')
        self.assertIn('This state was a hold-out state', ' '.join(report.limits((2022, 2023), 'Orissa')))

    def test_state_names_and_aliases(self):
        for query, name in (('Madhya Pradesh', 'Madhya Pradesh'), ('madhya-pradesh', 'Madhya Pradesh'),
                            ('MadhyaPradesh', 'Madhya Pradesh'), ('Odisha', 'Orissa'), ('chhattisgarh', 'Chhatisgarh'),
                            ('Jammu and Kashmir', 'Jammu & Kashmir'), ('delhi', 'NCT of Delhi')):
            self.assertEqual(resolve.resolve_state(query), name)

    def test_state_key(self):
        self.assertEqual(resolve.state_key('Orissa'), 'Odisha')
        self.assertEqual(resolve.state_key('Chhatisgarh'), 'Chhattisgarh')
        self.assertEqual(resolve.state_key('Jammu & Kashmir'), 'JammuKashmir')
        self.assertEqual(resolve.state_key('Bihar'), 'Bihar')

    def test_unknown_state_lists_close_names(self):
        with self.assertRaises(resolve.ResolveError) as raised:
            resolve.resolve_state('Biharr')
        self.assertIn('Bihar', str(raised.exception))

    def test_district_and_counts(self):
        self.assertEqual(resolve.resolve_district('Madhya Pradesh', 'BETUL')['district'], 'Betul')
        self.assertEqual(len(resolve.state_rows('Madhya Pradesh')), 50)
        self.assertEqual(len(resolve.districts()), 693)
        with self.assertRaises(resolve.ResolveError):
            resolve.resolve_district('Kerala', 'Betul')

    def test_district_of_the_wrong_state_is_not_found(self):
        with self.assertRaisesRegex(resolve.ResolveError, 'Kerala'):
            resolve.resolve_district('Kerala', 'Indore')


class BoxTests(unittest.TestCase):
    def test_example_in_the_script_comment(self):
        self.assertEqual(resolve.box_from_bounds(83.3312, 21.9712, 87.9779, 25.3330), (9271, 2440, 9800, 2827))

    def test_rule_reproduces_the_known_boxes(self):
        for key, (name, box, count) in inputs.STATES.items():
            with self.subTest(key=key):
                self.assertEqual(resolve.state_box(name), KNOWN_BOX_DIFFERENCE.get(key, box))
                self.assertEqual(len(resolve.state_rows(name)), count)

    def test_known_keys_resolve_to_their_registered_box(self):
        area = pack.resolve_area('Jharkhand')
        self.assertEqual(area['box'], inputs.STATES['Jharkhand'][1])        # the existing exports keep their box
        self.assertEqual(pack.resolve_area('Odisha')['key'], 'Odisha')


class ExportScriptTests(unittest.TestCase):
    def test_marker_missing_stops(self):
        text = gee_script.SOURCE.read_text().replace('// ---------------- exports ----------------', '// gone')
        with self.assertRaisesRegex(ValueError, 'marker'):
            gee_script.build_js('Kerala', (1, 2, 3, 4), ['Kerala_v2_land'], source=text)

    def test_only_missing_calls(self):
        js = gee_script.build_js('Goa', (1, 2, 3, 4), ['Goa_v2_monthly_2024'])
        self.assertIn('[2024].forEach', js)
        self.assertNotIn("exportImage(land(), KEY", js)
        self.assertNotIn("exportImage(hydro(), KEY", js)
        self.assertIn('var COMPLETED_EXPORTS = [];', js)

    @unittest.skipUnless(NODE, 'node not on PATH')
    def test_generated_script_passes_node_check_and_matches_the_original_for_kerala(self):
        names = ['Kerala_v2_land', 'Kerala_v2_hydro'] + [f'Kerala_v2_monthly_{y}' for y in range(2022, 2026)]
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            new = temp / 'new.js'
            new.write_text(gee_script.build_js('Kerala', inputs.STATES['Kerala'][1], names))
            subprocess.run([NODE, '--check', str(new)], check=True)
            original = gee_script.SOURCE.read_text()
            import re
            patched = re.sub(r'var COMPLETED_EXPORTS = \[.*?\];', 'var COMPLETED_EXPORTS = [];', original, flags=re.S)
            patched = re.sub(r'var RAW_STATES = \[.*?\];', 'var RAW_STATES = [];', patched)
            patched = re.sub(r'var V2_STATES = \[.*?\];', "var V2_STATES = ['Kerala'];", patched, flags=re.S)
            self.assertIn("V2_STATES = ['Kerala']", patched)
            (temp / 'old.js').write_text(patched)
            harness = temp / 'harness.js'
            harness.write_text("""
const fs = require('fs'), vm = require('vm');
function chain() { return new Proxy(function () {}, {get: (t, p) => p === Symbol.toPrimitive ? () => 0 : chain(),
                                                      apply: () => chain()}); }
const tasks = [];
const context = {
  ee: new Proxy({}, {get: (t, p) => p === 'Geometry' ? {Rectangle: (c) => c} : chain()}),
  Export: {image: {toDrive: (o) => tasks.push(JSON.stringify([o.description, o.fileNamePrefix, o.folder, o.region,
                                                               o.crs, o.crsTransform, o.maxPixels, o.fileDimensions]))}},
  Map: chain(), print: () => {}, console};
vm.createContext(context);
vm.runInContext(fs.readFileSync(process.argv[2], 'utf8'), context);
console.log(JSON.stringify(tasks.sort()));
""")
            result = {}
            for name in ('old', 'new'):
                out = subprocess.run([NODE, str(harness), str(temp / f'{name}.js')], check=True,
                                     capture_output=True, text=True).stdout
                result[name] = json.loads(out)
            extra = [t for t in result['old'] if '_v2_extra' in t]
            self.assertEqual(len(extra), 1)                  # the original also queues Kerala_v2_extra; V2-H does not need it
            result['old'] = [t for t in result['old'] if t not in extra]
            self.assertEqual(len(result['new']), 6)
            self.assertEqual(result['new'], result['old'])

    def test_needed_and_missing_exports(self):
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(inputs, 'ROOT', Path(temp)):
            self.assertEqual(len(gee_script.missing_exports('Goa', (2022, 2023))), 4)
            folder = Path(temp) / 'exports' / 'gee-exports' / 'Goa'
            folder.mkdir(parents=True)
            (folder / 'Goa_v2_land.tif').touch()
            (folder / 'Goa_v2_hydro-0000000000-0000000000.tif').touch()      # a tile counts
            self.assertEqual(gee_script.missing_exports('Goa', (2022, 2023)),
                             ['Goa_v2_monthly_2022', 'Goa_v2_monthly_2023'])


class RegisterTests(unittest.TestCase):
    def test_new_key_is_removed_and_known_key_is_restored(self):
        before = dict(inputs.STATES)
        with score.registered('Goa', 'Goa', (1, 2, 3, 4), 2):
            self.assertEqual(inputs.STATES['Goa'], ('Goa', (1, 2, 3, 4), 2))
        self.assertEqual(inputs.STATES, before)
        with self.assertRaises(KeyError), score.registered('Kerala', 'Kerala', (9, 9, 9, 9), 1):
            raise KeyError('stop')
        self.assertEqual(inputs.STATES, before)


def write_tif(path, arrays, nodata=-9999.0, gt=(10.0, 0.5, 0, 20.0, 0, -0.5), names=None):
    ds = gdal.GetDriverByName('GTiff').Create(str(path), arrays[0].shape[1], arrays[0].shape[0], len(arrays),
                                              gdal.GDT_Float32)
    ds.SetGeoTransform(gt)
    ds.SetProjection('EPSG:4326')
    ds.SetMetadata({'STATE': 'X'})
    for i, a in enumerate(arrays, 1):
        band = ds.GetRasterBand(i)
        band.SetNoDataValue(nodata)
        band.SetDescription(names[i - 1] if names else f'b{i}')
        band.WriteArray(a)
    ds.Close()


class CropTests(unittest.TestCase):
    def test_crop_to_cells_sets_other_cells_to_nodata(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'a.tif'
            data = np.arange(30, dtype='float32').reshape(5, 6)
            write_tif(path, [data, data + 100])
            keep = np.zeros((5, 6), bool)
            keep[1:3, 2:5] = True
            keep[2, 4] = False
            score.crop_raster(path, keep)
            ds = gdal.Open(str(path))
            self.assertEqual((ds.RasterXSize, ds.RasterYSize), (3, 2))
            self.assertEqual(ds.GetGeoTransform(), (11.0, 0.5, 0, 19.5, 0, -0.5))
            self.assertEqual(ds.GetMetadata()['STATE'], 'X')
            first = ds.GetRasterBand(1).ReadAsArray()
            self.assertEqual(first.tolist(), [[8, 9, 10], [14, 15, -9999]])
            self.assertEqual(ds.GetRasterBand(2).GetDescription(), 'b2')
            self.assertEqual(ds.GetRasterBand(2).GetNoDataValue(), -9999.0)


class OutlookTests(unittest.TestCase):
    def table(self):
        n = float('nan')
        return {'1': {'district': 'A', 'years': {2022: (0.1, False), 2023: (0.2, False), 2024: (0.3, False), 2025: (0.4, False)}},
                '2': {'district': 'B', 'years': {2022: (0.5, False), 2023: (0.5, True), 2024: (0.5, False), 2025: (0.5, False)}},
                '3': {'district': 'C', 'years': {2022: (0.05, False), 2023: (0.1, False), 2024: (n, False), 2025: (0.1, False)}},
                '4': {'district': 'D', 'years': {2022: (0.3, False), 2023: (0.3, False), 2024: (0.3, False), 2025: (0.3, False)}}}

    def test_district_rows_equal_outlook_district_outlook_for_four_years(self):
        table = self.table()
        mine = score.district_outlook_rows('X', table, list(outlook.YEARS))
        theirs = [{k: v for k, v in r.items() if k not in ('method', 'note')}
                  for r in outlook.district_outlook('X', table)]
        self.assertEqual(repr(mine), repr(theirs))          # repr: NaN is not equal to NaN
        self.assertEqual([r['rank_in_state'] for r in mine], [2, '', '', 1])        # flagged and NaN are not ranked

    def test_fewer_years(self):
        table = self.table()
        rows = score.district_outlook_rows('X', table, [2024, 2025])
        self.assertEqual(rows[0]['expected_score'], 0.35)
        self.assertEqual(rows[0]['lowest_year'], 0.3)
        self.assertFalse(rows[1]['below_90_percent_any_year'])        # 2023 is not chosen, so its flag is not used

    def test_rasters_use_climatology(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            for year, value in ((2022, 0.2), (2023, 0.4)):
                (temp / 'scores' / str(year)).mkdir(parents=True)
                a = np.full((4, 4), value, 'float32')
                a[0, 0] = -9999.0 if year == 2023 else value
                write_tif(temp / 'scores' / str(year) / 'v2h.tif', [a])
                ds = gdal.Open(str(temp / 'scores' / str(year) / 'v2h.tif'))
                ds.GetRasterBand(1).SetDescription('combined')
                ds = None
            info = score.outlook_rasters(temp / 'scores', [2022, 2023], temp / 'outlook')
            self.assertEqual(info, {'cells_with_expected_score': 15, 'cells_valid_in_some_years_only': 1})
            mean = gdal.Open(str(temp / 'outlook' / 'expected-score.tif')).ReadAsArray()
            self.assertAlmostEqual(float(mean[1, 1]), 0.3, places=6)
            self.assertEqual(float(mean[0, 0]), outlook.NODATA)
            spread = gdal.Open(str(temp / 'outlook' / 'score-spread.tif')).ReadAsArray()
            self.assertAlmostEqual(float(spread[1, 1]), 0.1, places=6)


class ForecastJoinTests(unittest.TestCase):
    def tables(self):
        with tempfile.TemporaryDirectory() as temp:
            return write_forecast_tables(Path(temp), [('1', 'One'), ('2;3', 'Two and Three')], [('4', 'Four', 'bad ratio')])

    def test_join(self):
        tables = self.tables()
        state = [1, 2, 3, 4, 5]
        one = forecast.join(1, state, tables)
        self.assertEqual((one['forecast_status'], one['forecast_api'], one['forecast_unit']), ('forecast', '0.5', 'One'))
        union = forecast.join(3, state, tables)
        self.assertEqual(union['forecast_unit'], 'Two and Three')
        self.assertIn('union unit', union['forecast_note'])
        self.assertIn('do not add', union['forecast_note'])
        excluded = forecast.join(4, state, tables)
        self.assertEqual((excluded['forecast_status'], excluded['forecast_note'], excluded['forecast_api']),
                         ('excluded', 'bad ratio', ''))
        gap = forecast.join(5, state, tables)
        self.assertEqual(gap['forecast_status'], 'none')
        self.assertIn('although other districts', gap['forecast_note'])
        other = forecast.join(99, [99, 100], tables)
        self.assertEqual((other['forecast_status'], other['forecast_note'], other['forecast_api']),
                         ('none', forecast.NO_STATE, ''))

    def test_real_tables_load_and_do_not_overlap(self):
        fc, ex = forecast.load()
        self.assertFalse(set(fc) & set(ex))
        # forecast_counts.txt in docs/planning/checks/area_tool_2026-12-07: 408 forecast rows, 16 states
        with open(forecast.FORECAST, newline='', encoding='utf-8') as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 408)
        self.assertEqual(len({r['state'] for r in rows}), 16)


class OutputFolderTests(unittest.TestCase):
    def test_rules(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            self.assertIsNone(pack.output_problem(temp / 'new'))
            self.assertIsNone(pack.output_problem(temp))
            (temp / 'earth_engine').mkdir()
            self.assertIsNone(pack.output_problem(temp))
            (temp / 'x.txt').touch()
            self.assertIn('not empty', pack.output_problem(temp))


class CommandTests(unittest.TestCase):
    def run_cli(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(list(argv))
        return code, out.getvalue()

    def test_bad_state_exits_2_with_suggestion(self):
        code, text = self.run_cli('--state', 'Biharr', '--dry-run')
        self.assertEqual(code, 2)
        self.assertIn('Bihar', text)

    def test_list(self):
        code, text = self.run_cli('--list')
        self.assertEqual(code, 0)
        self.assertIn('Orissa', text)
        code, text = self.run_cli('--list', '--state', 'Kerala')
        self.assertIn('14 districts', text)

    def test_dry_run_writes_nothing_and_missing_exports_exit_3(self):
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(inputs, 'ROOT', Path(temp)):
            out = Path(temp) / 'out'
            code, text = self.run_cli('--state', 'Bihar', '--out', str(out), '--dry-run')
            self.assertEqual(code, 3)
            self.assertIn('MISSING', text)
            self.assertIn('[9270, 2698, 9836, 3070]', text)
            self.assertFalse(out.exists())

    def test_missing_exports_write_the_script_and_steps_and_exit_3(self):
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(inputs, 'ROOT', Path(temp)):
            out = Path(temp) / 'out'
            code, text = self.run_cli('--state', 'Bihar', '--years', '2024', '2025', '--out', str(out))
            self.assertEqual(code, 3)
            self.assertEqual(sorted(p.name for p in (out / 'earth_engine').iterdir()),
                             ['Bihar_v2_exports.js', 'HOW_TO_EXPORT.md'])
            how = (out / 'earth_engine' / 'HOW_TO_EXPORT.md').read_text()
            self.assertIn('4 export tasks', how)
            self.assertIn('sop_gee_exports', how)
            self.assertIn('--state Bihar --years 2024 2025', how)
            if NODE:
                subprocess.run([NODE, '--check', str(out / 'earth_engine' / 'Bihar_v2_exports.js')], check=True)
            # the same folder is accepted again; a folder with other files is not
            self.assertEqual(self.run_cli('--state', 'Bihar', '--out', str(out))[0], 3)
            (out / 'other.txt').touch()
            self.assertEqual(self.run_cli('--state', 'Bihar', '--out', str(out))[0], 2)

    def test_one_year_is_refused(self):
        with self.assertRaises(SystemExit) as raised, contextlib.redirect_stderr(io.StringIO()):
            cli.parse(['--state', 'Kerala', '--out', 'x', '--years', '2025'])
        self.assertEqual(raised.exception.code, 2)


class ReportTests(unittest.TestCase):
    def test_limits_name_the_years_and_the_limits(self):
        text = ' '.join(report.limits([2022, 2023, 2024, 2025], 'Sikkim'))
        for part in ('not a number of cases', '6 states', 'Madhya Pradesh and Jharkhand',
                     "last year's case rate ranked districts better", 'no clear signal', 'RUN_NOTES.md',
                     'chosen after the version 1 hold-out', '2022-2025 climatology', 'not a weather forecast',
                     '80% range', '16 states'):
            self.assertIn(part, text)

    def test_limit_depends_on_the_state(self):
        years = [2022, 2025]
        self.assertIn('selection set', ' '.join(report.limits(years, 'Jharkhand')))
        for name in ('Orissa', 'Maharashtra', 'Karnataka', 'Chhatisgarh'):
            self.assertIn('hold-out state', ' '.join(report.limits(years, name)))
        self.assertIn('has not been tested', ' '.join(report.limits(years, 'Kerala')))

    def test_run_notes_exist_and_say_what_the_limit_says(self):
        for name in report.NOTES:
            self.assertTrue((ROOT / name).is_file())
        text = (ROOT / report.NOTES[0]).read_text()
        self.assertIn("Last year's rate beats", text)
        self.assertIn('adds no clear signal', text)

    def test_colour_scale_is_the_atlas_scale(self):
        from scripts.area import render
        atlas = (ROOT / 'scripts' / 'build_qgis_atlas.py').read_text()
        import re
        found = re.search(r'^V2H_LIMITS = \(([\d.]+), ([\d.]+)\)', atlas, re.MULTILINE)
        self.assertEqual((float(found.group(1)), float(found.group(2))), render.V2H_LIMITS)


def write_forecast_tables(temp, forecast_units, excluded_units):
    """Load synthetic forecast tables: forecast_units = [(boundary_objectid text, unit)], excluded = [(id, unit, reason)]."""
    head = ['state', 'boundary_objectid', 'unit', 'outcome_type', 'api_2025', 'forecast_api', 'lower_api', 'upper_api',
            'expected_cases_point', 'expected_cases_lower', 'expected_cases_upper', 'population_000',
            'population_basis', 'flags', 'state_lower_api', 'state_upper_api', 'method', 'model_note']
    rows = [{**dict.fromkeys(head, ''), 'state': 'S', 'boundary_objectid': i, 'unit': u, 'api_2025': '0.5',
             'forecast_api': '0.5', 'lower_api': '0.1', 'upper_api': '0.9', 'expected_cases_point': '5',
             'expected_cases_lower': '1', 'expected_cases_upper': '9', 'flags': 'f', 'method': 'B0 persistence'}
            for i, u in forecast_units]
    with open(temp / 'f.csv', 'w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=head)
        writer.writeheader()
        writer.writerows(rows)
    with open(temp / 'e.csv', 'w', newline='') as handle:
        handle.write('state,boundary_objectid,unit,kind,reason,model_note\n'
                     + ''.join(f'S,{i},{u},unvalidated,"{r}",x\n' for i, u, r in excluded_units))
    return forecast.load(temp / 'f.csv', temp / 'e.csv')


STATE = 'Sikkim'
GT = (87.9, 0.02, 0, 28.2, 0, -0.02)


def fake_score_year(key, year, scores_dir, fail=False):
    """Stand-in for score.score_year: small synthetic outputs on a grid over Sikkim."""
    if fail:
        target = scores_dir / str(year)
        target.mkdir(parents=True)
        (target / 'checks.json').write_text(json.dumps({'status': 'fail', 'failure': 'synthetic'}))
        raise score.BuildFailed(f'V2-H {key} {year} stopped. synthetic\n{target / "checks.json"}')
    target = scores_dir / str(year)
    target.mkdir(parents=True)
    combined = np.tile(np.linspace(0.1, 0.5, 60, dtype='float32'), (60, 1)) + 0.01 * (year - 2022)
    combined[:3, :3] = -9999.0
    write_tif(target / 'v2h.tif', [combined, combined * 0.9, combined * 0.8], gt=GT, names=('combined', 'rural', 'urban'))
    write_tif(target / 'climate_filled_mask.tif', [np.zeros((60, 60), 'float32')], gt=GT, nodata=255.0)
    (target / 'preview.png').write_bytes(b'png')
    (target / 'checks.json').write_text(json.dumps({'status': 'pass', 'year': year}, indent=2) + '\n')
    with open(target / 'districts.csv', 'w', newline='') as handle:
        writer = csv.writer(handle)
        writer.writerow(['objectid', 'district', 'area_coverage', 'below_90_percent', 'combined_area_mean'])
        for k, row in enumerate(resolve.state_rows(STATE)):
            writer.writerow([row['objectid'], row['district'], '0.5' if (k, year) == (1, 2023) else '1.0',
                             str((k, year) == (1, 2023)), repr(0.1 * (k + 1) + 0.001 * (year - 2022))])
    return target


class PackRunTests(unittest.TestCase):
    """pack.run end to end with synthetic yearly scores (score_year replaced; the rest is real)."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.dir = Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)
        ids = [r['objectid'] for r in resolve.state_rows(STATE)]
        self.ids = ids
        tables = write_forecast_tables(self.dir, [(f'{ids[0]};{ids[1]}', 'Two units')], [(ids[2], 'Third', 'bad ratio')])
        export = self.dir / 'export.tif'
        export.write_bytes(b'x')
        status = {'Sikkim_v2_land': [export]}
        for patch in (mock.patch.object(score, 'score_year', fake_score_year),
                      mock.patch.object(forecast, 'load', lambda: tables),
                      mock.patch.object(pack, 'export_status', lambda key, years: status)):
            patch.start()
            self.addCleanup(patch.stop)
        self.years = (2022, 2023, 2024, 2025)

    def run_pack(self, out, district=None, command='cmd'):
        with contextlib.redirect_stdout(io.StringIO()):
            return pack.run(pack.resolve_area(STATE, district), self.years, out, command)

    def test_state_pack_files_columns_and_values(self):
        out = self.dir / 'pack'
        self.assertEqual(self.run_pack(out, command='the command'), 0)
        self.assertEqual([p.name for p in self.dir.iterdir() if p.name.startswith('.')], [])      # staging was renamed
        for name in ('area_districts.csv', 'map.png', 'map.pdf', 'README.md', 'manifest.json',
                     'outlook/expected-score.tif', 'outlook/score-spread.tif', 'scores/2025/v2h.tif'):
            self.assertTrue((out / name).is_file(), name)
        with open(out / 'area_districts.csv', newline='') as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 4)
        for column in ('state', 'state_key', 'boundary_objectid', 'district', 'v2h_combined_mean_2022',
                       'valid_area_coverage_2023', 'below_90_percent_2023', 'outlook_expected_score',
                       'outlook_lowest_year_mean', 'outlook_highest_year_mean', 'rank_in_state',
                       'below_90_percent_any_year', 'forecast_status', 'forecast_unit', 'forecast_api', 'forecast_note',
                       'notes'):
            self.assertIn(column, rows[0])
        first, second, third, fourth = rows
        self.assertEqual(first['v2h_combined_mean_2022'], repr(0.1))
        self.assertEqual(first['outlook_expected_score'], str(round(0.1 + 0.0015, 6)))
        self.assertEqual((first['outlook_lowest_year_mean'], first['outlook_highest_year_mean']), ('0.1', '0.103'))
        self.assertEqual(second['below_90_percent_2023'], 'True')                    # flagged: not ranked
        self.assertEqual((second['rank_in_state'], first['rank_in_state'], fourth['rank_in_state']), ('', '3', '1'))
        self.assertIn('2023', second['notes'])
        self.assertEqual((first['forecast_status'], second['forecast_status']), ('forecast', 'forecast'))
        self.assertEqual(first['forecast_unit'], 'Two units')
        self.assertIn('union unit', second['forecast_note'])
        self.assertEqual((third['forecast_status'], third['forecast_note'], third['forecast_api']), ('excluded', 'bad ratio', ''))
        self.assertEqual(fourth['forecast_status'], 'none')
        self.assertIn('although other districts', fourth['forecast_note'])
        readme = (out / 'README.md').read_text()
        self.assertIn('the command', readme)
        self.assertIn('has not been tested against reported cases', readme)
        self.assertIn('mhka_2026-11-29/RUN_NOTES.md', readme)

    def test_manifest(self):
        out = self.dir / 'pack'
        self.run_pack(out, command='the command')
        manifest = json.loads((out / 'manifest.json').read_text())
        for key in ('written_utc', 'command', 'git_commit', 'git_tree_dirty', 'area', 'method_references',
                    'code_sha256', 'inputs_sha256', 'outputs_sha256'):
            self.assertIn(key, manifest)
        self.assertEqual(manifest['command'], 'the command')
        self.assertEqual(manifest['area']['key'], 'Sikkim')
        self.assertEqual(len(manifest['git_commit']), 40)
        self.assertIn('data/boundaries/india-districts/output.shp', manifest['inputs_sha256'])
        self.assertIn('data/predictor/forecast_2026/forecast_2026.csv', manifest['inputs_sha256'])
        self.assertIn('scripts/area/pack.py', manifest['code_sha256'])
        self.assertIn('scripts/gee/export_raw_layers.js', manifest['code_sha256'])
        self.assertIn('docs/predictor/OUTLOOK.md', manifest['method_references'])
        names = sorted(str(p.relative_to(out)) for p in out.rglob('*') if p.is_file() and p.name != 'manifest.json')
        self.assertEqual(sorted(manifest['outputs_sha256']), names)
        for name, digest in manifest['outputs_sha256'].items():
            self.assertEqual(digest, outlook.sha256(out / name), name)

    def test_failure_keeps_the_staging_folder_and_frees_out(self):
        out = self.dir / 'pack'

        def failing(key, year, scores_dir):
            return fake_score_year(key, year, scores_dir, fail=year == 2024)

        with mock.patch.object(score, 'score_year', failing):
            self.assertEqual(self.run_pack(out), 1)
        self.assertFalse(out.exists())
        staging = [p for p in self.dir.iterdir() if p.name.startswith('.pack-staging-')]
        self.assertEqual(len(staging), 1)
        self.assertTrue((staging[0] / 'scores' / '2024' / 'checks.json').is_file())
        self.assertEqual(self.run_pack(out), 0)                  # the same command can run again
        self.assertTrue((out / 'manifest.json').is_file())
        self.assertTrue(staging[0].is_dir())                     # nothing the failed run left is deleted

    def test_unexpected_error_is_reported_as_a_failure(self):
        out = self.dir / 'pack'
        with mock.patch.object(score, 'outlook_rasters', side_effect=RuntimeError('boom')):
            self.assertEqual(self.run_pack(out), 1)
        self.assertFalse(out.exists())

    def test_folder_with_only_the_earth_engine_files_is_used_and_cleaned(self):
        out = self.dir / 'pack'
        (out / 'earth_engine').mkdir(parents=True)
        (out / 'earth_engine' / 'Sikkim_v2_exports.js').write_text('x')
        (out / 'earth_engine' / 'HOW_TO_EXPORT.md').write_text('x')
        self.assertEqual(self.run_pack(out), 0)
        self.assertFalse((out / 'earth_engine').exists())
        # a file the user put in earth_engine is not ours: refuse and delete nothing
        other = self.dir / 'other'
        (other / 'earth_engine').mkdir(parents=True)
        (other / 'earth_engine' / 'mine.txt').write_text('x')
        self.assertEqual(self.run_pack(other), 2)
        self.assertTrue((other / 'earth_engine' / 'mine.txt').is_file())

    def test_district_pack_is_cropped_and_says_so(self):
        out = self.dir / 'pack'
        name = resolve.state_rows(STATE)[0]['district']
        self.assertEqual(self.run_pack(out, district=name), 0)
        with open(out / 'area_districts.csv', newline='') as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual([r['district'] for r in rows], [name])
        self.assertEqual(rows[0]['rank_in_state'], '3')               # still the rank among the districts of the state
        for year in self.years:
            checks = json.loads((out / 'scores' / str(year) / 'checks.json').read_text())
            self.assertEqual(checks['scope'], f'whole state {STATE}; district pack cropped afterwards')
            self.assertFalse((out / 'scores' / str(year) / 'preview.png').exists())
            with open(out / 'scores' / str(year) / 'districts.csv', newline='') as handle:
                self.assertEqual(len(list(csv.DictReader(handle))), 1)
        ds = gdal.Open(str(out / 'scores' / '2025' / 'v2h.tif'))
        self.assertLess(ds.RasterXSize * ds.RasterYSize, 60 * 60)
        values = ds.GetRasterBand(1).ReadAsArray()
        self.assertTrue((values == -9999.0).any() and (values != -9999.0).any())
        self.assertIn('whole-state build', (out / 'README.md').read_text())


KERALA = ROOT / 'exports' / 'gee-exports' / 'Kerala'
CHECKED = ROOT / 'runs' / 'v2h-2026-11-29'


@unittest.skipUnless(all(any(KERALA.glob(f'Kerala_v2_{n}*.tif')) for n in ('land', 'hydro', 'monthly_2024', 'monthly_2025'))
                     and (CHECKED / 'Kerala-2025' / 'districts.csv').is_file(), 'Kerala exports or checked runs missing')
class KeralaPackTests(unittest.TestCase):
    def test_two_year_pack_equals_the_checked_runs(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / 'kerala'
            with contextlib.redirect_stdout(io.StringIO()):
                code = cli.main(['--state', 'Kerala', '--years', '2024', '2025', '--out', str(out)])
            self.assertEqual(code, 0)
            for year in (2024, 2025):
                self.assertEqual((out / 'scores' / str(year) / 'districts.csv').read_bytes(),
                                 (CHECKED / f'Kerala-{year}' / 'districts.csv').read_bytes())
                a = gdal.Open(str(out / 'scores' / str(year) / 'v2h.tif')).ReadAsArray()
                b = gdal.Open(str(CHECKED / f'Kerala-{year}' / 'v2h.tif')).ReadAsArray()
                self.assertTrue(np.array_equal(a, b))
            with open(out / 'area_districts.csv', newline='') as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 14)
            self.assertTrue(all(r['forecast_status'] in ('forecast', 'excluded', 'none') for r in rows))
            manifest = json.loads((out / 'manifest.json').read_text())
            self.assertEqual(manifest['area']['years'], [2024, 2025])


if __name__ == '__main__':
    unittest.main()
