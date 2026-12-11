(function () {
  'use strict';

  const YEARS = [2022, 2023, 2024, 2025];
  const V2H_YEARS = [2022, 2023, 2024, 2025, 'outlook'];
  const COLORS = ['#ffffcc', '#fed976', '#fd8d3c', '#e31a1c', '#800026'];
  const BREAKS = {
    api: [0.0027, 0.0071, 0.021, 0.088, 57],
    total_cases: [4, 12, 34, 140, 27209]
  };
  const MEASURE_LABELS = {
    api: 'API (total cases per 1,000)',
    total_cases: 'Total cases (indigenous + imported)'
  };

  let state = {
    layer: 'obs',
    year: 2025,
    measure: 'api',
    selectedOid: null
  };

  let geojsonLayer = null;
  let indiaBounds = null;
  let v2hManifest = null;
  const layerByNormOid = new Map();
  const featureByNormOid = new Map();

  const map = L.map('map', {
    attributionControl: false,
    zoomSnap: 0.25,
    minZoom: 3.5,
    maxZoom: 11,
    preferCanvas: false
  });

  const v2hPane = map.createPane('v2hPane');
  v2hPane.style.zIndex = '350';
  v2hPane.style.pointerEvents = 'none';
  const v2hOverlayGroup = L.layerGroup().addTo(map);

  function normOid(oid) {
    return String(oid || '').split(';').map(s => s.trim()).filter(Boolean).sort().join(';');
  }

  function esc(str) {
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function fmtInt(v) {
    if (v === null || v === undefined) return 'no data';
    return Number(v).toLocaleString('en-US');
  }

  function fmtNum(v, maxDec) {
    if (v === null || v === undefined) return 'no data';
    const n = Number(v);
    if (n === 0) return '0';
    if (Math.abs(n) >= 100) return n.toLocaleString('en-US', { maximumFractionDigits: 1 });
    if (Math.abs(n) >= 1) return n.toLocaleString('en-US', { maximumFractionDigits: maxDec !== undefined ? maxDec : 4 });
    return Number(n.toPrecision(4)).toString();
  }

  function fmtScore(v) {
    if (v === null || v === undefined) return 'not scored';
    return Number(v).toFixed(3);
  }

  function fmtBreak(v) {
    return Number(v).toLocaleString('en-US', { maximumFractionDigits: 6 });
  }

  function getValue(props, year, measure) {
    return props[measure + '_' + year];
  }

  function getFillColor(props, year, measure) {
    if (props.district === 'DATA NOT AVAILABLE') return '#e5e7eb';
    const v = getValue(props, year, measure);
    if (v === null || v === undefined) return '#bdbdbd';
    if (v === 0) return '#ffffff';
    const br = BREAKS[measure];
    for (let i = 0; i < br.length; i++) {
      if (v <= br[i]) return COLORS[i];
    }
    return COLORS[COLORS.length - 1];
  }

  function styleFeature(feature) {
    const props = feature.properties;
    const isSelected = state.selectedOid && normOid(props.boundary_objectid) === state.selectedOid;

    if (state.layer === 'v2h') {
      if (props.v2h_modeled) {
        return {
          color: isSelected ? '#0284c7' : '#475569',
          weight: isSelected ? 2.6 : 0.65,
          opacity: isSelected ? 1 : 0.78,
          fillColor: '#ffffff',
          fillOpacity: 0
        };
      }
      return {
        color: isSelected ? '#0284c7' : '#9aa3ad',
        weight: isSelected ? 2.6 : 0.55,
        opacity: isSelected ? 1 : 0.85,
        fillColor: '#d9dde2',
        fillOpacity: 1
      };
    }

    return {
      color: isSelected ? '#0284c7' : '#666666',
      weight: isSelected ? 2.6 : 0.6,
      opacity: isSelected ? 1 : 0.85,
      fillColor: getFillColor(props, state.year, state.measure),
      fillOpacity: 1
    };
  }

  function ensureHatchPattern() {
    const svg = map.getPanes().overlayPane.querySelector('svg');
    if (!svg || svg.querySelector('#dna-hatch')) return;
    const ns = 'http://www.w3.org/2000/svg';
    let defs = svg.querySelector('defs');
    if (!defs) {
      defs = document.createElementNS(ns, 'defs');
      svg.insertBefore(defs, svg.firstChild);
    }
    const pat = document.createElementNS(ns, 'pattern');
    pat.setAttribute('id', 'dna-hatch');
    pat.setAttribute('width', '6');
    pat.setAttribute('height', '6');
    pat.setAttribute('patternTransform', 'rotate(45 0 0)');
    pat.setAttribute('patternUnits', 'userSpaceOnUse');

    const bg = document.createElementNS(ns, 'rect');
    bg.setAttribute('width', '6');
    bg.setAttribute('height', '6');
    bg.setAttribute('fill', '#ffffff');
    pat.appendChild(bg);

    const line = document.createElementNS(ns, 'line');
    line.setAttribute('x1', '0');
    line.setAttribute('y1', '0');
    line.setAttribute('x2', '0');
    line.setAttribute('y2', '6');
    line.setAttribute('stroke', '#8f969e');
    line.setAttribute('stroke-width', '1.4');
    pat.appendChild(line);

    defs.appendChild(pat);
  }

  function applyHatchToDna() {
    if (state.layer !== 'obs') return;
    ensureHatchPattern();
    const dnaLayer = layerByNormOid.get('26');
    if (dnaLayer && dnaLayer._path) {
      dnaLayer._path.setAttribute('fill', 'url(#dna-hatch)');
    }
  }

  function renderV2hOverlays() {
    v2hOverlayGroup.clearLayers();
    if (state.layer !== 'v2h' || !v2hManifest) return;
    const key = String(state.year);
    for (const info of Object.values(v2hManifest.states)) {
      const file = info.layers[key];
      if (!file) continue;
      L.imageOverlay('data/v2h/' + file, info.bounds, {
        pane: 'v2hPane',
        interactive: false,
        opacity: 1
      }).addTo(v2hOverlayGroup);
    }
  }

  function renderLegend() {
    const legendEl = document.getElementById('legend');
    if (state.layer === 'v2h') {
      const vmax = v2hManifest ? v2hManifest.ramp_max : 0.4839;
      const vmid = (vmax / 2).toFixed(2);
      const subText = state.year === 'outlook'
        ? 'Mean 2022\u20132025 (outlook), 1 km score'
        : state.year + ' V2-H, 1 km score (0 to 99th pct.)';
      legendEl.innerHTML =
        '<p class="legend-title">Habitat suitability (V2-H)</p>' +
        '<p class="legend-sub">' + esc(subText) + '</p>' +
        '<div class="ramp-bar" aria-hidden="true"></div>' +
        '<div class="ramp-ticks"><span>0</span><span>' + esc(vmid) + '</span><span>&ge; ' + esc(vmax.toFixed(4)) + '</span></div>' +
        '<div class="legend-row"><span class="swatch" style="background:#d9dde2"></span><span>No suitability model for this state</span></div>';
      return;
    }

    const br = BREAKS[state.measure];
    const unitNote = state.measure === 'api'
      ? 'API (total cases per 1,000)'
      : 'Total cases (indigenous + imported)';
    const rows = [];
    for (let i = br.length - 1; i >= 0; i--) {
      const low = i === 0 ? '0' : fmtBreak(br[i - 1]);
      const high = fmtBreak(br[i]);
      rows.push(
        '<div class="legend-row">' +
          '<span class="swatch" style="background:' + COLORS[i] + '"></span>' +
          '<span>above ' + low + ' to ' + high + '</span>' +
        '</div>'
      );
    }
    rows.push(
      '<div class="legend-row"><span class="swatch" style="background:#ffffff"></span><span>0 (reported zero)</span></div>',
      '<div class="legend-row"><span class="swatch" style="background:#bdbdbd"></span><span>No data (missing or not validated)</span></div>',
      '<div class="legend-row"><span class="swatch swatch-hatch"></span><span>No NCVBDC reporting unit (J&amp;K)</span></div>'
    );
    legendEl.innerHTML =
      '<p class="legend-title">' + esc(unitNote) + '</p>' +
      '<p class="legend-sub">National scale (pooled 2022&ndash;2025)</p>' +
      rows.join('');
  }

  function updateControlsUI() {
    document.querySelectorAll('#layer-buttons button').forEach(btn => {
      btn.setAttribute('aria-pressed', String(btn.dataset.layer === state.layer));
    });

    const outlookBtn = document.querySelector('#year-buttons button[data-year="outlook"]');
    if (outlookBtn) outlookBtn.hidden = state.layer !== 'v2h';

    document.querySelectorAll('#year-buttons button').forEach(btn => {
      btn.setAttribute('aria-pressed', String(btn.dataset.year === String(state.year)));
    });

    document.getElementById('measure-group').hidden = state.layer !== 'obs';
    document.querySelectorAll('#measure-buttons button').forEach(btn => {
      btn.setAttribute('aria-pressed', String(btn.dataset.measure === state.measure));
    });

    document.getElementById('v2h-caution').hidden = state.layer !== 'v2h';

    const status = document.getElementById('layer-status');
    if (state.layer === 'v2h') {
      const yrLabel = state.year === 'outlook' ? 'Mean 2022\u20132025' : String(state.year);
      status.textContent = yrLabel + ' \u00b7 V2-H suitability \u00b7 7 modeled states (209 units)';
    } else {
      status.textContent = state.year + ' \u00b7 ' + MEASURE_LABELS[state.measure] + ' \u00b7 ' + featureByNormOid.size + ' map units';
    }
  }

  function updateHash() {
    const params = new URLSearchParams();
    if (state.layer !== 'obs') params.set('layer', state.layer);
    if (state.selectedOid) {
      const feat = featureByNormOid.get(state.selectedOid);
      params.set('unit', feat ? feat.properties.boundary_objectid : state.selectedOid);
    }
    params.set('year', String(state.year));
    if (state.layer === 'obs' && state.measure !== 'api') params.set('measure', state.measure);
    history.replaceState(null, '', '#' + params.toString());
  }

  function readHash() {
    const raw = window.location.hash.replace(/^#/, '');
    if (!raw) return;
    const params = new URLSearchParams(raw);
    const lyr = params.get('layer');
    if (lyr === 'obs' || lyr === 'v2h') state.layer = lyr;

    const yrRaw = params.get('year');
    if (state.layer === 'v2h' && yrRaw === 'outlook') {
      state.year = 'outlook';
    } else {
      const yr = Number(yrRaw);
      if (YEARS.includes(yr)) state.year = yr;
    }

    const m = params.get('measure');
    if (m === 'api' || m === 'total_cases') state.measure = m;

    const unit = params.get('unit');
    if (unit) {
      const key = normOid(unit);
      if (featureByNormOid.has(key)) {
        state.selectedOid = key;
      }
    }
  }

  function refreshMapStyles() {
    if (!geojsonLayer) return;
    geojsonLayer.setStyle(styleFeature);
    applyHatchToDna();
    if (state.selectedOid && layerByNormOid.has(state.selectedOid)) {
      layerByNormOid.get(state.selectedOid).bringToFront();
    }
  }

  function buildSparklineSvg(props) {
    const useV2h = state.layer === 'v2h' && props.v2h_modeled;
    const prefix = useV2h ? 'v2h_' : 'api_';
    const W = 350;
    const H = 104;
    const padL = 48;
    const padR = 16;
    const padT = 12;
    const padB = 22;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;

    const vals = YEARS.map(y => props[prefix + y]);
    const valid = vals.filter(v => v !== null && v !== undefined);
    if (valid.length === 0) {
      return '<p class="chart-caption">' + (useV2h
        ? 'Not scored (valid area coverage below 90%).'
        : 'No validated API values available for 2022&ndash;2025.') + '</p>';
    }

    const outlookVal = useV2h ? props.v2h_outlook : null;
    const maxVal = Math.max(...valid, outlookVal || 0, 0);
    const yMax = maxVal === 0 ? 1 : maxVal * 1.15;

    const xOf = idx => padL + 10 + (idx / (YEARS.length - 1)) * (plotW - 14);
    const yOf = val => padT + plotH - (val / yMax) * plotH;

    const strokeColor = useV2h ? '#166534' : '#1e293b';
    const activeDotColor = useV2h ? '#15803d' : '#1d4ed8';

    const parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" width="100%" height="104" role="img" aria-label="By-year trend line chart">');
    parts.push('<line x1="' + padL + '" y1="' + (padT + plotH) + '" x2="' + (W - padR) + '" y2="' + (padT + plotH) + '" stroke="#cbd5e1" stroke-width="1"/>');
    parts.push('<line x1="' + padL + '" y1="' + padT + '" x2="' + (W - padR) + '" y2="' + padT + '" stroke="#eef2f6" stroke-width="1"/>');
    parts.push('<text x="' + (padL - 5) + '" y="' + (padT + plotH + 3) + '" text-anchor="end" font-size="10" fill="#64748b">0</text>');
    parts.push('<text x="' + (padL - 5) + '" y="' + (padT + 4) + '" text-anchor="end" font-size="10" fill="#64748b">' + esc(useV2h ? yMax.toFixed(2) : fmtNum(yMax, 2)) + '</text>');

    if (useV2h && outlookVal !== null && outlookVal !== undefined) {
      const oy = yOf(outlookVal).toFixed(1);
      parts.push('<line x1="' + padL + '" y1="' + oy + '" x2="' + (W - padR) + '" y2="' + oy + '" stroke="#65a30d" stroke-width="1" stroke-dasharray="3 3"/>');
    }

    let seg = [];
    for (let i = 0; i < YEARS.length; i++) {
      if (vals[i] !== null && vals[i] !== undefined) {
        seg.push(xOf(i).toFixed(1) + ',' + yOf(vals[i]).toFixed(1));
      } else {
        if (seg.length >= 2) {
          parts.push('<polyline fill="none" stroke="' + strokeColor + '" stroke-width="1.8" points="' + seg.join(' ') + '"/>');
        }
        seg = [];
      }
    }
    if (seg.length >= 2) {
      parts.push('<polyline fill="none" stroke="' + strokeColor + '" stroke-width="1.8" points="' + seg.join(' ') + '"/>');
    }

    for (let i = 0; i < YEARS.length; i++) {
      const x = xOf(i);
      const yr = YEARS[i];
      const active = yr === state.year;
      parts.push('<text x="' + x.toFixed(1) + '" y="' + (H - 6) + '" text-anchor="middle" font-size="10.5" font-weight="' + (active ? '700' : '400') + '" fill="' + (active ? '#0f3c68' : '#475569') + '">' + yr + '</text>');
      if (vals[i] !== null && vals[i] !== undefined) {
        const y = yOf(vals[i]);
        parts.push('<circle cx="' + x.toFixed(1) + '" cy="' + y.toFixed(1) + '" r="' + (active ? '4.2' : '3.2') + '" fill="' + (active ? activeDotColor : strokeColor) + '" stroke="#ffffff" stroke-width="1"/>');
      } else {
        parts.push('<circle cx="' + x.toFixed(1) + '" cy="' + (padT + plotH) + '" r="3" fill="#ffffff" stroke="#94a3b8" stroke-width="1.2"/>');
      }
    }
    parts.push('</svg>');
    return parts.join('');
  }

  function groupFlags(props) {
    const flagMap = new Map();
    const basisSet = new Set();
    const sourceUnitsDiff = new Map();

    for (const y of YEARS) {
      const fl = (props['flags_' + y] || '').trim();
      if (fl) {
        for (const piece of fl.split('|')) {
          const t = piece.trim();
          if (!t) continue;
          if (!flagMap.has(t)) flagMap.set(t, []);
          flagMap.get(t).push(y);
        }
      }
      const basis = props['api_basis_' + y];
      if (basis && basis !== 'NCVBDC') {
        basisSet.add(y + ': ' + basis);
      }
      const su = props['source_units_' + y];
      if (su && su !== props.district) {
        if (!sourceUnitsDiff.has(su)) sourceUnitsDiff.set(su, []);
        sourceUnitsDiff.get(su).push(y);
      }
    }
    return { flagMap, basisSet, sourceUnitsDiff };
  }

  function formatYearSpan(yrs) {
    if (yrs.length === 4) return '2022\u20132025';
    return yrs.join(', ');
  }

  function renderSidePanel() {
    const emptyEl = document.getElementById('panel-empty');
    const contentEl = document.getElementById('panel-content');
    if (!state.selectedOid || !featureByNormOid.has(state.selectedOid)) {
      emptyEl.hidden = false;
      contentEl.hidden = true;
      contentEl.innerHTML = '';
      return;
    }

    const props = featureByNormOid.get(state.selectedOid).properties;
    emptyEl.hidden = true;
    contentEl.hidden = false;

    const showV2hCol = Boolean(props.v2h_modeled);
    const v2hHeader = showV2hCol ? '<th>V2-H</th>' : '';

    const rowsHtml = YEARS.map(y => {
      const tc = props['total_cases_' + y];
      const ic = props['indigenous_cases_' + y];
      const api = props['api_' + y];
      const basis = props['api_basis_' + y];
      let basisTag = '';
      if (basis === 'Census 2011') {
        basisTag = '<span class="basis-tag" title="Census 2011 fallback denominator">C11</span>';
      } else if (basis === 'NCVBDC (group check)') {
        basisTag = '<span class="basis-tag" title="NCVBDC group population check">Grp</span>';
      }
      let v2hCell = '';
      if (showV2hCol) {
        const sv = props['v2h_' + y];
        v2hCell = sv === null || sv === undefined
          ? '<td class="not-scored">not scored</td>'
          : '<td>' + esc(fmtScore(sv)) + '</td>';
      }
      const activeCls = y === state.year ? ' active-year' : '';
      return (
        '<tr class="year-row' + activeCls + '" data-row-year="' + y + '">' +
          '<td>' + y + '</td>' +
          '<td>' + esc(fmtInt(tc)) + '</td>' +
          '<td>' + esc(fmtInt(ic)) + '</td>' +
          '<td>' + esc(fmtNum(api, 4)) + basisTag + '</td>' +
          v2hCell +
        '</tr>'
      );
    }).join('');

    let outlookRowHtml = '';
    if (showV2hCol) {
      const activeCls = state.year === 'outlook' ? ' active-year' : '';
      const ov = props.v2h_outlook;
      const oCell = ov === null || ov === undefined
        ? '<td class="not-scored">not scored</td>'
        : '<td>' + esc(fmtScore(ov)) + '</td>';
      outlookRowHtml =
        '<tr class="year-row' + activeCls + '" data-row-year="outlook">' +
          '<td>Mean 22\u201325</td>' +
          '<td>&mdash;</td>' +
          '<td>&mdash;</td>' +
          '<td>&mdash;</td>' +
          oCell +
        '</tr>';
    }

    let suitabilityBoxHtml = '';
    if (!showV2hCol && state.layer === 'v2h') {
      suitabilityBoxHtml =
        '<div class="forecast-box">' +
          '<p class="section-title" style="margin-bottom:3px;">Habitat suitability (V2-H)</p>' +
          '<p class="forecast-sub" style="margin-top:0;">No suitability model for this state. V2-H covers Madhya Pradesh, Jharkhand, Maharashtra, Karnataka, Kerala, Odisha, and Chhattisgarh.</p>' +
        '</div>';
    }

    let forecastHtml = '';
    if (props.has_forecast) {
      const stateRangeHtml = (props.fc_state_lower !== null && props.fc_state_upper !== null)
        ? 'State 80% API range: ' + esc(fmtNum(props.fc_state_lower, 4)) + ' to ' + esc(fmtNum(props.fc_state_upper, 4)) + ' per 1,000. '
        : '';
      forecastHtml =
        '<div class="forecast-box">' +
          '<p class="section-title" style="margin-bottom:4px;">2026 forecast (persistence, indigenous API)</p>' +
          '<div class="forecast-grid">' +
            '<div class="forecast-metric"><span class="k">Point forecast API</span><span class="v">' + esc(fmtNum(props.fc_api, 4)) + ' / 1,000</span></div>' +
            '<div class="forecast-metric"><span class="k">80% API range (pooled)</span><span class="v">' + esc(fmtNum(props.fc_lower, 4)) + ' to ' + esc(fmtNum(props.fc_upper, 4)) + '</span></div>' +
            '<div class="forecast-metric"><span class="k">Expected indigenous cases</span><span class="v">' + esc(fmtNum(props.fc_cases, 1)) + '</span></div>' +
            '<div class="forecast-metric"><span class="k">80% case range</span><span class="v">' + esc(fmtNum(props.fc_cases_lower, 1)) + ' to ' + esc(fmtNum(props.fc_cases_upper, 1)) + '</span></div>' +
          '</div>' +
          '<p class="forecast-sub">' +
            'Base 2025 indigenous API: ' + esc(fmtNum(props.fc_api_2025, 4)) + ' per 1,000; population: ' + esc(fmtNum(props.fc_pop_000, 1)) + 'k (' + esc(props.fc_pop_basis) + '). ' +
            stateRangeHtml +
          '</p>' +
        '</div>';
    } else {
      forecastHtml =
        '<div class="forecast-box">' +
          '<p class="section-title" style="margin-bottom:4px;">2026 forecast</p>' +
          '<p class="forecast-sub" style="margin-top:0;">No 2026 persistence forecast for this unit (covers 408 units in 16 states with validated 2025 indigenous rates).</p>' +
        '</div>';
    }

    const { flagMap, basisSet, sourceUnitsDiff } = groupFlags(props);
    const noteItems = [];
    if (showV2hCol && props.v2h_flag) {
      noteItems.push('<li><strong>V2-H suitability:</strong> ' + esc(props.v2h_flag) + '</li>');
    }
    if (showV2hCol && props.v2h_note) {
      noteItems.push('<li><strong>V2-H union unit:</strong> ' + esc(props.v2h_note) + '</li>');
    }
    for (const [su, yrs] of sourceUnitsDiff.entries()) {
      noteItems.push('<li><strong>Source reporting units (' + esc(formatYearSpan(yrs)) + '):</strong> ' + esc(su) + '</li>');
    }
    if (basisSet.size > 0) {
      noteItems.push('<li><strong>API denominator basis:</strong> ' + esc(Array.from(basisSet).join('; ')) + '</li>');
    }
    for (const [text, yrs] of flagMap.entries()) {
      noteItems.push('<li><strong>' + esc(formatYearSpan(yrs)) + ':</strong> ' + esc(text) + '</li>');
    }
    if (props.has_forecast && props.fc_union_note) {
      noteItems.push('<li><strong>Forecast union:</strong> ' + esc(props.fc_union_note) + '</li>');
    }
    if (props.has_forecast && props.fc_flags) {
      noteItems.push('<li><strong>Forecast flag:</strong> ' + esc(props.fc_flags) + '</li>');
    }
    if (props.has_forecast && props.fc_model_note) {
      noteItems.push('<li><strong>Forecast method (' + esc(props.fc_method) + '):</strong> ' + esc(props.fc_model_note) + '</li>');
    }

    const notesSectionHtml = noteItems.length > 0
      ? '<div><p class="section-title">Flags and notes</p><ul class="notes-list">' + noteItems.join('') + '</ul></div>'
      : '<div><p class="section-title">Flags and notes</p><p class="forecast-sub" style="margin-top:0;">No data quality or denominator flags recorded for 2022&ndash;2025.</p></div>';

    const chartLabel = (state.layer === 'v2h' && showV2hCol)
      ? 'District V2-H suitability score, 2022&ndash;2025 (dashed = Mean 2022&ndash;2025)'
      : 'Total API per 1,000 population, 2022&ndash;2025';

    contentEl.innerHTML =
      '<div class="panel-head">' +
        '<div>' +
          '<h2>' + esc(props.district) + '</h2>' +
          '<p class="unit-state">' + esc(props.state) + ' &middot; Unit ID ' + esc(props.boundary_objectid) + '</p>' +
        '</div>' +
        '<div class="unit-actions">' +
          '<button type="button" class="btn-quiet" id="zoom-unit" title="Zoom map to this district">Zoom</button>' +
          '<button type="button" class="btn-quiet" id="clear-unit" title="Close district panel">Clear</button>' +
        '</div>' +
      '</div>' +
      '<div>' +
        '<p class="section-title">' + (showV2hCol ? 'Observations &amp; V2-H suitability (2022&ndash;2025)' : 'Reported observations (NCVBDC 2022&ndash;2025)') + '</p>' +
        '<table class="obs-table">' +
          '<thead><tr><th>Year</th><th>Total</th><th>Indig.</th><th>API (/1k)</th>' + v2hHeader + '</tr></thead>' +
          '<tbody>' + rowsHtml + outlookRowHtml + '</tbody>' +
        '</table>' +
      '</div>' +
      suitabilityBoxHtml +
      '<div class="chart-wrap">' +
        '<p class="chart-caption">' + chartLabel + '</p>' +
        buildSparklineSvg(props) +
      '</div>' +
      forecastHtml +
      notesSectionHtml;

    contentEl.querySelectorAll('tr.year-row').forEach(tr => {
      tr.addEventListener('click', () => {
        const raw = tr.dataset.rowYear;
        if (raw === 'outlook') {
          if (state.layer === 'v2h') setYear('outlook');
        } else {
          setYear(Number(raw));
        }
      });
    });

    document.getElementById('zoom-unit').addEventListener('click', () => {
      const layer = layerByNormOid.get(state.selectedOid);
      if (layer) map.fitBounds(layer.getBounds(), { padding: [45, 45], maxZoom: 8 });
    });

    document.getElementById('clear-unit').addEventListener('click', () => {
      state.selectedOid = null;
      refreshMapStyles();
      renderSidePanel();
      updateHash();
    });
  }

  function selectUnit(normId) {
    state.selectedOid = normId;
    refreshMapStyles();
    renderSidePanel();
    updateHash();
  }

  function setLayer(layerName) {
    if (layerName !== 'obs' && layerName !== 'v2h') return;
    state.layer = layerName;
    if (state.layer === 'obs' && state.year === 'outlook') {
      state.year = 2025;
    }
    updateControlsUI();
    renderLegend();
    renderV2hOverlays();
    refreshMapStyles();
    renderSidePanel();
    updateHash();
  }

  function setYear(year) {
    if (year === 'outlook') {
      if (state.layer !== 'v2h') return;
      state.year = 'outlook';
    } else if (YEARS.includes(year)) {
      state.year = year;
    } else {
      return;
    }
    updateControlsUI();
    renderLegend();
    renderV2hOverlays();
    refreshMapStyles();
    renderSidePanel();
    updateHash();
  }

  function setMeasure(measure) {
    if (measure !== 'api' && measure !== 'total_cases') return;
    state.measure = measure;
    updateControlsUI();
    renderLegend();
    refreshMapStyles();
    updateHash();
  }

  function tooltipHtml(props) {
    if (state.layer === 'v2h') {
      if (!props.v2h_modeled) {
        return '<strong>' + esc(props.district) + '</strong> &middot; ' + esc(props.state) + '<br>No suitability model for this state';
      }
      const key = state.year === 'outlook' ? 'v2h_outlook' : 'v2h_' + state.year;
      const yrLabel = state.year === 'outlook' ? 'Mean 2022\u20132025' : String(state.year);
      const val = props[key];
      const txt = val === null || val === undefined ? 'not scored' : fmtScore(val);
      return '<strong>' + esc(props.district) + '</strong> &middot; ' + esc(props.state) + '<br>V2-H (' + yrLabel + '): ' + esc(txt);
    }

    if (props.district === 'DATA NOT AVAILABLE') {
      return '<strong>DATA NOT AVAILABLE</strong><br>' + esc(props.state) + '<br>No NCVBDC reporting unit';
    }
    const val = getValue(props, state.year, state.measure);
    const label = state.measure === 'api' ? 'API (' + state.year + ')' : 'Total cases (' + state.year + ')';
    const formatted = state.measure === 'api' ? fmtNum(val, 4) : fmtInt(val);
    return '<strong>' + esc(props.district) + '</strong> &middot; ' + esc(props.state) + '<br>' + label + ': ' + esc(formatted);
  }

  document.querySelectorAll('#layer-buttons button').forEach(btn => {
    btn.addEventListener('click', () => setLayer(btn.dataset.layer));
  });

  document.querySelectorAll('#year-buttons button').forEach(btn => {
    btn.addEventListener('click', () => {
      const raw = btn.dataset.year;
      setYear(raw === 'outlook' ? 'outlook' : Number(raw));
    });
  });

  document.querySelectorAll('#measure-buttons button').forEach(btn => {
    btn.addEventListener('click', () => setMeasure(btn.dataset.measure));
  });

  document.getElementById('reset-view').addEventListener('click', () => {
    if (indiaBounds) map.fitBounds(indiaBounds, { padding: [14, 14] });
  });

  window.addEventListener('hashchange', () => {
    readHash();
    updateControlsUI();
    renderLegend();
    renderV2hOverlays();
    refreshMapStyles();
    renderSidePanel();
  });

  Promise.all([
    fetch('data/districts.geojson').then(r => {
      if (!r.ok) throw new Error('HTTP ' + r.status + ' loading districts.geojson');
      return r.json();
    }),
    fetch('data/v2h/manifest.json').then(r => {
      if (!r.ok) throw new Error('HTTP ' + r.status + ' loading v2h/manifest.json');
      return r.json();
    })
  ])
    .then(([data, manifest]) => {
      v2hManifest = manifest;
      for (const feat of data.features) {
        featureByNormOid.set(normOid(feat.properties.boundary_objectid), feat);
      }

      readHash();
      updateControlsUI();
      renderLegend();
      renderV2hOverlays();

      geojsonLayer = L.geoJSON(data, {
        style: styleFeature,
        onEachFeature: function (feature, layer) {
          const nid = normOid(feature.properties.boundary_objectid);
          layerByNormOid.set(nid, layer);

          layer.bindTooltip(() => tooltipHtml(feature.properties), {
            sticky: true,
            className: 'district-tip',
            direction: 'top',
            offset: [0, -6]
          });

          layer.on('mouseover', function () {
            if (nid !== state.selectedOid) {
              layer.setStyle({ color: '#111111', weight: 1.5 });
              layer.bringToFront();
            }
          });

          layer.on('mouseout', function () {
            geojsonLayer.resetStyle(layer);
            applyHatchToDna();
            if (state.selectedOid && layerByNormOid.has(state.selectedOid)) {
              layerByNormOid.get(state.selectedOid).bringToFront();
            }
          });

          layer.on('click', function () {
            selectUnit(nid);
          });
        }
      }).addTo(map);

      indiaBounds = geojsonLayer.getBounds();
      map.fitBounds(indiaBounds, { padding: [14, 14] });

      map.on('zoomend moveend', applyHatchToDna);
      applyHatchToDna();
      refreshMapStyles();
      renderSidePanel();
    })
    .catch(err => {
      document.getElementById('layer-status').textContent = 'Error loading site data: ' + err.message;
    });
})();
