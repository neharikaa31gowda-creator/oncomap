/* OncoMap frontend — vanilla JS, every view calls the real API. */
(function () {
  'use strict';

  var cohorts = [];
  var genes = [];
  var selectedCohort = 'LUAD';
  var selectedGene = 'EGFR';
  var demoCohort = 'LUAD';
  var subtypeCohort = 'BRCA';
  var trained = false;
  var markerGenes = {};
  var sliderValues = {};

  function $(id) { return document.getElementById(id); }
  function toast(msg, isError) {
    var t = $('toast');
    t.textContent = msg;
    t.className = 'toast show' + (isError ? ' error' : '');
    setTimeout(function () { t.className = 'toast'; }, 4200);
  }
  async function api(path, opts) {
    var res = await fetch(path, opts);
    var data = null;
    try { data = await res.json(); } catch (e) { /* non-JSON */ }
    if (!res.ok) {
      var detail = (data && data.detail) || ('Request failed: ' + res.status);
      throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
    }
    return data;
  }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); }
  function pct(v) { return (v * 100).toFixed(1) + '%'; }

  /* ---------- tabs ---------- */
  document.querySelectorAll('#tabs button').forEach(function (btn) {
    btn.addEventListener('click', function () { showTab(btn.dataset.tab); });
  });
  document.querySelectorAll('[data-goto]').forEach(function (btn) {
    btn.addEventListener('click', function () { showTab(btn.dataset.goto); });
  });
  function showTab(name) {
    document.querySelectorAll('#tabs button').forEach(function (b) {
      b.classList.toggle('active', b.dataset.tab === name);
    });
    document.querySelectorAll('.tab').forEach(function (s) {
      s.classList.toggle('active', s.id === 'tab-' + name);
    });
    if (name === 'subtypes') loadPca();
    if (name === 'predict') loadHistory();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  /* ---------- health + dataset summary ---------- */
  async function boot() {
    try {
      var h = await api('/api/health');
      $('healthDot').className = 'dot ok';
      $('healthText').textContent = h.trained ? 'API online · model trained' : 'API online · model not trained';
      trained = !!h.trained;
    } catch (e) {
      $('healthDot').className = 'dot bad';
      $('healthText').textContent = 'API offline';
      toast('Could not reach the API: ' + e.message, true);
    }
    try {
      var s = await api('/api/dataset/summary');
      $('datasetStats').innerHTML =
        '<div class="stat"><strong>' + s.samples + '</strong><span>samples</span></div>' +
        '<div class="stat"><strong>' + s.genes + '</strong><span>genes</span></div>' +
        '<div class="stat"><strong>' + s.cohorts.length + '</strong><span>cohorts</span></div>' +
        '<div class="stat"><strong>100%</strong><span>synthetic</span></div>';
      $('datasetCards').innerHTML =
        '<div class="stat"><strong>' + s.samples + '</strong><span>total samples</span></div>' +
        '<div class="stat"><strong>' + s.genes + '</strong><span>genes in panel</span></div>' +
        '<div class="stat"><strong>120</strong><span>per cohort</span></div>' +
        '<div class="stat"><strong>seed 42</strong><span>reproducible</span></div>';
      $('cohortBars').innerHTML = s.cohorts.map(function (c) {
        var n = s.samples_per_cohort[c];
        return '<div class="bar-row"><span class="bar-label">' + c + '</span>' +
          '<div class="bar-track"><div class="bar-fill" style="width:' + (n / 120 * 100) + '%"></div></div>' +
          '<span class="bar-val">' + n + '</span></div>';
      }).join('');
    } catch (e) { /* dataset summary is non-critical */ }
    try {
      cohorts = (await api('/api/cohorts')).cohorts;
      renderCohorts();
      selectCohort(selectedCohort);
    } catch (e) { toast('Could not load cohorts: ' + e.message, true); }
    try {
      genes = (await api('/api/genes')).genes;
      $('geneCount').textContent = genes.length;
      renderGeneChips('');
    } catch (e) { /* mapper degrades gracefully */ }
    if (trained) { await loadMetrics(); syncTrainUI(); }
  }

  /* ---------- overview: cohorts + anatomy map ---------- */
  function cohortById(id) { return cohorts.find(function (c) { return c.id === id; }); }
  function renderCohorts() {
    $('siteList').innerHTML = cohorts.map(function (c) {
      return '<button class="site-row" data-cohort="' + c.id + '">' +
        '<span class="site-badge" style="color:' + c.color + ';background:' + c.color + '22">' + c.id + '</span>' +
        '<span class="site-copy"><b>' + esc(c.name) + '</b><small>' + esc(c.organ) + '</small></span><span>›</span></button>';
    }).join('');
    document.querySelectorAll('.site-row').forEach(function (btn) {
      btn.addEventListener('click', function () { selectCohort(btn.dataset.cohort); });
    });
    $('siteLegend').innerHTML = cohorts.map(function (c) {
      return '<button data-cohort="' + c.id + '"><i style="background:' + c.color + '"></i>' + c.id + '</button>';
    }).join('');
    document.querySelectorAll('#siteLegend button').forEach(function (btn) {
      btn.addEventListener('click', function () { selectCohort(btn.dataset.cohort); });
    });
    $('demoPick').innerHTML = cohorts.map(function (c) {
      return '<button data-cohort="' + c.id + '" class="' + (c.id === demoCohort ? 'active' : '') + '">' + c.id + '</button>';
    }).join('');
    document.querySelectorAll('#demoPick button').forEach(function (btn) {
      btn.addEventListener('click', function () {
        demoCohort = btn.dataset.cohort;
        document.querySelectorAll('#demoPick button').forEach(function (b) { b.classList.toggle('active', b === btn); });
        buildSliders();
      });
    });
    $('subtypePick').innerHTML = cohorts.map(function (c) {
      return '<button data-cohort="' + c.id + '" class="' + (c.id === subtypeCohort ? 'active' : '') + '">' + c.id + '</button>';
    }).join('');
    document.querySelectorAll('#subtypePick button').forEach(function (btn) {
      btn.addEventListener('click', function () {
        subtypeCohort = btn.dataset.cohort;
        document.querySelectorAll('#subtypePick button').forEach(function (b) { b.classList.toggle('active', b === btn); });
      });
    });
  }
  function selectCohort(id) {
    var c = cohortById(id);
    if (!c) return;
    selectedCohort = id;
    document.querySelectorAll('.site-row').forEach(function (b) { b.classList.toggle('active', b.dataset.cohort === id); });
    document.querySelectorAll('#siteLegend button').forEach(function (b) { b.classList.toggle('active', b.dataset.cohort === id); });
    var svg = $('anatomySvg');
    svg.style.setProperty('--highlight', c.color);
    document.querySelectorAll('.organ').forEach(function (el) {
      el.classList.toggle('highlighted', el.dataset.organ === c.organ);
    });
    $('mapOrganLabel').textContent = c.organ;
    $('mapOverlayText').textContent = c.organ;
    $('mapDot').style.background = c.color;
    $('selectedSite').innerHTML =
      '<span>SELECTED SITE</span><b>' + esc(c.organ) + '</b><small>' + esc(c.tcga_name) + '</small>' +
      '<p class="muted">' + esc(c.description) + '</p>' +
      '<div class="input-label">ASSOCIATED GENES</div><div class="gene-tags">' +
      c.markers.map(function (g) { return '<button data-gene="' + g + '">' + g + '</button>'; }).join('') + '</div>';
    document.querySelectorAll('#selectedSite .gene-tags button').forEach(function (btn) {
      btn.addEventListener('click', function () { pickGene(btn.dataset.gene); showTab('mapper'); });
    });
  }

  /* ---------- gene mapper ---------- */
  function renderGeneChips(filter) {
    var list = genes.filter(function (g) { return !filter || g.indexOf(filter) !== -1; });
    $('geneChips').innerHTML = list.slice(0, 120).map(function (g) {
      return '<button data-gene="' + g + '" class="' + (g === selectedGene ? 'active' : '') + '">' + g + '</button>';
    }).join('') || '<p class="muted">No genes match.</p>';
    document.querySelectorAll('#geneChips button').forEach(function (btn) {
      btn.addEventListener('click', function () { pickGene(btn.dataset.gene); });
    });
  }
  $('geneSearch').addEventListener('input', function (e) {
    renderGeneChips(e.target.value.trim().toUpperCase());
  });
  $('geneSearch').addEventListener('keydown', function (e) {
    if (e.key === 'Enter') {
      var q = e.target.value.trim().toUpperCase();
      var match = genes.find(function (g) { return g === q; }) || genes.find(function (g) { return g.indexOf(q) === 0; });
      if (match) pickGene(match);
    }
  });
  $('mapGeneBtn').addEventListener('click', function () { pickGene(selectedGene); });
  async function pickGene(symbol) {
    selectedGene = symbol.toUpperCase();
    $('geneSearch').value = selectedGene;
    renderGeneChips('');
    $('mapperGenePill').textContent = selectedGene;
    try {
      var info = await api('/api/genes/' + encodeURIComponent(selectedGene));
      $('mapperResultSub').textContent = info.cohorts.length
        ? 'Matching cohort' + (info.cohorts.length > 1 ? 's' : '') + ' and anatomical site' + (info.cohorts.length > 1 ? 's' : '')
        : 'In the panel, but not in the curated cohort map';
      if (info.cohorts.length) {
        $('mapperResult').innerHTML = info.cohorts.map(function (a) {
          return '<button class="association" data-cohort="' + a.cohort_id + '"><span class="assoc-dot" style="background:' + a.color + '"></span>' +
            '<span><b>' + selectedGene + ' ↔ ' + a.cohort_id + '</b><small>' + esc(a.cohort_name) + ' · ' + esc(a.organ) + '</small></span><span>›</span></button>';
        }).join('');
        document.querySelectorAll('#mapperResult .association').forEach(function (btn) {
          btn.addEventListener('click', function () { selectCohort(btn.dataset.cohort); showTab('overview'); });
        });
        selectCohort(info.cohorts[0].cohort_id);
      } else {
        $('mapperResult').innerHTML = '<div class="empty-state">This gene is in the expression panel but has no curated cohort link in the starter map.</div>';
      }
      var detail = $('geneDetail');
      detail.hidden = false;
      detail.innerHTML = '<h3>' + selectedGene + (info.curated ? ' <span class="pill">CURATED</span>' : ' <span class="pill">PANEL GENE</span>') + '</h3>' +
        '<p>' + esc(info.note) + '</p>' +
        (info.cohorts.length
          ? info.cohorts.map(function (a) { return '<p class="muted"><strong style="color:' + a.color + '">' + a.cohort_id + '</strong> — ' + esc(a.role) + '</p>'; }).join('')
          : '<p class="muted">No curated role notes for this gene.</p>');
    } catch (e) {
      $('mapperResult').innerHTML = '<div class="empty-state">' + esc(e.message) + '</div>';
    }
  }

  /* ---------- classifier ---------- */
  function syncTrainUI() {
    $('trainStatusPill').textContent = trained ? 'TRAINED' : 'NOT TRAINED';
    $('predictNeedsTrain').hidden = trained;
    $('predictForm').hidden = !trained;
    $('subtypeNeedsTrain').hidden = trained;
    $('subtypeForm').hidden = !trained;
    $('pcaNeedsTrain').hidden = trained;
    $('pcaCanvas').hidden = !trained;
    if (trained) { buildSliders(); loadPca(); }
  }
  $('trainBtn').addEventListener('click', async function () {
    var btn = $('trainBtn');
    btn.disabled = true; btn.textContent = 'Training…';
    try {
      var res = await api('/api/train', { method: 'POST' });
      trained = true;
      markerGenes = res.marker_genes || {};
      renderClassifier(res);
      syncTrainUI();
      $('healthText').textContent = 'API online · model trained';
      toast('Models trained — Logistic Regression and Random Forest, 5-fold CV.');
    } catch (e) { toast('Training failed: ' + e.message, true); }
    btn.disabled = false; btn.textContent = '▶ Train both models';
  });
  async function loadMetrics() {
    try {
      var m = await api('/api/model/metrics');
      markerGenes = m.marker_genes || {};
      renderClassifier({
        models: m.models,
        marker_genes: m.marker_genes,
        random_forest_top_genes: m.random_forest_top_genes,
        selected_genes: m.selected_genes,
      });
    } catch (e) { /* not trained yet */ }
  }
  function renderClassifier(res) {
    $('classifierEmpty').hidden = true;
    $('classifierResults').hidden = false;
    var lr = res.models.logistic, rf = res.models.random_forest;
    $('metricCards').innerHTML =
      metricCard('LogReg accuracy', pct(lr.accuracy)) +
      metricCard('LogReg balanced acc.', pct(lr.balanced_accuracy)) +
      metricCard('LogReg macro F1', pct(lr.macro_f1)) +
      metricCard('Random Forest F1', pct(rf.macro_f1)) +
      metricCard('Selected genes', (res.selected_genes || []).length) +
      metricCard('CV folds', '5');
    $('modelTable').querySelector('tbody').innerHTML =
      modelRow('Logistic Regression', lr) + modelRow('Random Forest (200 trees)', rf);
    $('perClassTable').querySelector('tbody').innerHTML = Object.keys(lr.per_class).map(function (c) {
      var p = lr.per_class[c];
      return '<tr><td><strong>' + c + '</strong></td><td class="num">' + p.precision.toFixed(3) + '</td><td class="num">' + p.recall.toFixed(3) + '</td><td class="num">' + p.f1.toFixed(3) + '</td></tr>';
    }).join('');
    renderConfusion(lr);
    $('markerBars').innerHTML = Object.keys(res.marker_genes || {}).map(function (c) {
      var top = res.marker_genes[c].slice(0, 5);
      var max = Math.max.apply(null, top.map(function (g) { return Math.abs(g.weight); }).concat([1]));
      return '<div class="marker-group"><h4>' + c + ' <span>top marker genes</span></h4>' +
        top.map(function (g) {
          return '<div class="bar-row"><span class="bar-label">' + g.gene + '</span>' +
            '<div class="bar-track"><div class="bar-fill" style="width:' + (Math.abs(g.weight) / max * 100).toFixed(0) + '%"></div></div>' +
            '<span class="bar-val">' + g.weight.toFixed(2) + '</span></div>';
        }).join('') + '</div>';
    }).join('');
    var rfTop = res.random_forest_top_genes || [];
    var rfMax = Math.max.apply(null, rfTop.map(function (g) { return g.importance; }).concat([1]));
    $('rfBars').innerHTML = rfTop.map(function (g) {
      return '<div class="bar-row"><span class="bar-label">' + g.gene + '</span>' +
        '<div class="bar-track"><div class="bar-fill pink" style="width:' + (g.importance / rfMax * 100).toFixed(0) + '%"></div></div>' +
        '<span class="bar-val">' + g.importance.toFixed(3) + '</span></div>';
    }).join('');
  }
  function metricCard(label, value) {
    return '<div class="stat"><strong>' + value + '</strong><span>' + label + '</span></div>';
  }
  function modelRow(name, m) {
    return '<tr><td><strong>' + name + '</strong></td><td class="num">' + m.accuracy.toFixed(3) + '</td><td class="num">' + m.balanced_accuracy.toFixed(3) + '</td><td class="num">' + m.macro_f1.toFixed(3) + '</td></tr>';
  }
  function renderConfusion(m) {
    var labels = m.confusion_labels, cm = m.confusion_matrix;
    var max = 0; cm.forEach(function (r) { r.forEach(function (v) { if (v > max) max = v; }); });
    var html = '<div class="cm-grid" style="grid-template-columns:44px repeat(' + labels.length + ',1fr)">';
    html += '<div class="cm-label"></div>' + labels.map(function (l) { return '<div class="cm-label"><strong>' + l + '</strong></div>'; }).join('');
    labels.forEach(function (rowLabel, i) {
      html += '<div class="cm-label"><strong>' + rowLabel + '</strong></div>';
      cm[i].forEach(function (v, j) {
        var a = max ? v / max : 0;
        var bg = i === j
          ? 'rgba(45,212,191,' + (0.25 + 0.75 * a).toFixed(2) + ')'
          : 'rgba(139,92,246,' + (0.08 + 0.6 * a).toFixed(2) + ')';
        html += '<div class="cm-cell" style="background:' + bg + '">' + v + '</div>';
      });
    });
    $('confusionMatrix').innerHTML = html + '</div>';
  }
  $('reportBtn').addEventListener('click', async function () {
    try {
      var rep = await api('/api/reports', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ format: 'markdown' }) });
      var out = $('reportOut');
      out.hidden = false;
      out.textContent = rep.content;
      out.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    } catch (e) { toast('Report failed: ' + e.message, true); }
  });

  /* ---------- predict ---------- */
  function buildSliders() {
    var c = cohortById(demoCohort);
    var top = (markerGenes[demoCohort] || []).slice(0, 5).map(function (g) { return g.gene; });
    var list = top.length ? top : (c ? c.markers : []);
    sliderValues = {};
    $('geneSliders').innerHTML = list.map(function (g) {
      sliderValues[g] = 6.0;
      return '<div class="slider-row"><label for="sl-' + g + '">' + g + '</label>' +
        '<input type="range" id="sl-' + g + '" min="0" max="12" step="0.1" value="6" data-gene="' + g + '">' +
        '<output id="out-' + g + '">6.0</output></div>';
    }).join('');
    document.querySelectorAll('#geneSliders input').forEach(function (inp) {
      inp.addEventListener('input', function () {
        sliderValues[inp.dataset.gene] = parseFloat(inp.value);
        $('out-' + inp.dataset.gene).textContent = parseFloat(inp.value).toFixed(1);
      });
    });
  }
  $('demoPredictBtn').addEventListener('click', async function () {
    try {
      var res = await api('/api/predict/demo', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ cohort: demoCohort }) });
      renderPrediction(res, 'Demo sample drawn from ' + demoCohort + (res.correct ? ' — predicted correctly ✓' : ' — predicted as ' + res.predicted_cohort + ' (demo sample, not an error)'));
      loadHistory();
    } catch (e) { toast('Demo prediction failed: ' + e.message, true); }
  });
  $('sliderPredictBtn').addEventListener('click', async function () {
    try {
      var res = await api('/api/predict', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ sample_id: 'slider-sample', values: sliderValues }) });
      renderPrediction(res, 'Prediction from your slider values (other genes median-filled).');
      loadHistory();
    } catch (e) { toast('Prediction failed: ' + e.message, true); }
  });
  $('csvPredictBtn').addEventListener('click', async function () {
    var file = $('csvFile').files[0];
    if (!file) { toast('Choose a CSV file first.', true); return; }
    var fd = new FormData();
    fd.append('file', file);
    try {
      var res = await api('/api/predict/upload', { method: 'POST', body: fd });
      $('uploadResults').innerHTML = '<h3>Upload results — ' + res.count + ' sample' + (res.count > 1 ? 's' : '') + '</h3>' +
        '<table class="table"><thead><tr><th>Sample</th><th>Predicted</th><th>Confidence</th></tr></thead><tbody>' +
        res.results.map(function (r) {
          return '<tr><td>' + esc(r.sample) + '</td><td><strong>' + r.predicted_cohort + '</strong></td><td class="num">' + pct(r.confidence) + '</td></tr>';
        }).join('') + '</tbody></table>';
      if (res.results[0]) renderPrediction(res.results[0], 'First row of your upload.');
      loadHistory();
    } catch (e) { toast('Upload failed: ' + e.message, true); }
  });
  function renderPrediction(res, note) {
    $('predictEmpty').hidden = true;
    $('predictResult').hidden = false;
    var c = cohortById(res.predicted_cohort);
    $('predictPill').textContent = res.predicted_cohort;
    $('predictSub').textContent = note || '';
    $('predCohort').textContent = res.predicted_cohort;
    $('predCohortName').textContent = c ? c.name + ' · ' + c.organ : '';
    $('predConf').textContent = pct(res.confidence);
    var probs = res.probabilities || {};
    var maxP = Math.max.apply(null, Object.values(probs).concat([0.01]));
    $('probBars').innerHTML = Object.keys(probs).map(function (k) {
      var col = (cohortById(k) || {}).color || '#8b5cf6';
      return '<div class="bar-row"><span class="bar-label">' + k + '</span>' +
        '<div class="bar-track"><div class="bar-fill" style="width:' + (probs[k] / maxP * 100).toFixed(0) + '%;background:' + col + '"></div></div>' +
        '<span class="bar-val">' + pct(probs[k]) + '</span></div>';
    }).join('');
    var contribs = res.top_genes || [];
    var maxC = Math.max.apply(null, contribs.map(function (g) { return Math.abs(g.contribution); }).concat([0.01]));
    $('contribBars').innerHTML = contribs.length ? contribs.map(function (g) {
      return '<div class="bar-row"><span class="bar-label">' + g.gene + '</span>' +
        '<div class="bar-track"><div class="bar-fill ' + (g.contribution < 0 ? 'pink' : '') + '" style="width:' + (Math.abs(g.contribution) / maxC * 100).toFixed(0) + '%"></div></div>' +
        '<span class="bar-val">' + (g.contribution >= 0 ? '+' : '') + g.contribution.toFixed(2) + '</span></div>';
    }).join('') : '<p class="muted">No contribution data for this prediction.</p>';
    var extra = [];
    if (res.true_cohort) extra.push('True (synthetic) cohort: ' + res.true_cohort);
    if (res.filled_genes && res.filled_genes.length) extra.push(res.filled_genes.length + ' genes median-filled');
    if (res.nearest_subtype_cluster !== null && res.nearest_subtype_cluster !== undefined) extra.push('Nearest subtype cluster: ' + res.nearest_subtype_cluster);
    $('predExtra').textContent = extra.join(' · ');
  }
  $('refreshHistory').addEventListener('click', loadHistory);
  async function loadHistory() {
    try {
      var h = await api('/api/history');
      if (!h.predictions.length) { $('historyTable').innerHTML = '<p class="muted">No predictions yet.</p>'; return; }
      $('historyTable').innerHTML = '<table class="table"><thead><tr><th>Sample</th><th>Source</th><th>Predicted</th><th>Confidence</th><th>When</th></tr></thead><tbody>' +
        h.predictions.map(function (p) {
          return '<tr><td>' + esc(p.sample_id || '—') + '</td><td>' + esc(p.source) + '</td><td><strong>' + esc(p.predicted_cohort) + '</strong></td><td class="num">' + pct(parseFloat(p.confidence) || 0) + '</td><td class="muted">' + (p.created_at || '').slice(0, 19).replace('T', ' ') + '</td></tr>';
        }).join('') + '</tbody></table>';
    } catch (e) { /* history is non-critical */ }
  }

  /* ---------- subtypes + PCA ---------- */
  $('discoverBtn').addEventListener('click', async function () {
    var btn = $('discoverBtn');
    btn.disabled = true; btn.textContent = 'Discovering…';
    try {
      var body = { cohort: subtypeCohort };
      var k = $('subtypeK').value;
      if (k) body.k = parseInt(k, 10);
      var res = await api('/api/subtypes/discover', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      $('subtypeResult').innerHTML =
        '<p><strong>Silhouette score: ' + res.silhouette.toFixed(3) + '</strong> · k = ' + res.k + ' · ' + res.n_samples + ' samples</p>' +
        res.clusters.map(function (cl) {
          return '<div class="cluster-card"><h4>Cluster ' + cl.cluster + ' <span>· ' + cl.size + ' samples</span></h4>' +
            '<p class="muted">Centre (PCA): ' + cl.centre.join(', ') + '</p>' +
            '<p>Top marker genes: ' + cl.top_genes.map(function (g) { return '<code>' + g.gene + ' +' + g.mean_diff.toFixed(2) + '</code>'; }).join(' ') + '</p></div>';
        }).join('') +
        '<p class="muted">Clusters are exploratory groupings in synthetic data — they are not validated cancer subtypes.</p>';
    } catch (e) { toast('Subtype discovery failed: ' + e.message, true); }
    btn.disabled = false; btn.textContent = '🔍 Discover subtypes';
  });
  var pcaLoaded = false;
  async function loadPca() {
    if (!trained || pcaLoaded) return;
    try {
      var data = await api('/api/explore/pca?limit=300');
      pcaLoaded = true;
      $('pcaNote').textContent = '2-component PCA · explained variance: ' + data.explained_variance_ratio.join(' + ') + ' · ' + data.count + ' samples shown';
      var canvas = $('pcaCanvas');
      var ctx = canvas.getContext('2d');
      var W = canvas.width, H = canvas.height, pad = 36;
      var xs = data.points.map(function (p) { return p.x; });
      var ys = data.points.map(function (p) { return p.y; });
      var minX = Math.min.apply(null, xs), maxX = Math.max.apply(null, xs);
      var minY = Math.min.apply(null, ys), maxY = Math.max.apply(null, ys);
      ctx.clearRect(0, 0, W, H);
      ctx.strokeStyle = 'rgba(255,255,255,.12)';
      ctx.strokeRect(pad, pad, W - 2 * pad, H - 2 * pad);
      ctx.fillStyle = '#a89fc4'; ctx.font = '11px monospace';
      ctx.fillText('PC1', W - pad - 24, H - 12);
      ctx.fillText('PC2', 8, pad - 8);
      data.points.forEach(function (p) {
        var x = pad + (p.x - minX) / (maxX - minX || 1) * (W - 2 * pad);
        var y = H - pad - (p.y - minY) / (maxY - minY || 1) * (H - 2 * pad);
        var col = (cohortById(p.cohort) || {}).color || '#888';
        ctx.beginPath(); ctx.arc(x, y, 3.5, 0, Math.PI * 2);
        ctx.fillStyle = col; ctx.globalAlpha = 0.85; ctx.fill(); ctx.globalAlpha = 1;
      });
      $('pcaLegend').innerHTML = cohorts.map(function (c) {
        return '<span><i style="background:' + c.color + '"></i>' + c.id + '</span>';
      }).join('');
    } catch (e) { toast('PCA failed: ' + e.message, true); }
  }

  boot();
})();
