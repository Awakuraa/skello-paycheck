/* Interface Skello Money (Android) : équivalent mobile de interface.py. */
(function () {
  'use strict';
  var C = window.SkelloCalc;
  var TZ = 'Europe/Paris';
  var SESSION_KEY = 'skello.session';
  var MANUAL_KEY = 'skello.manual';
  var FIELDS = ['start', 'end', 'rate', 'pause', 'net_percent', 'filter', 'url'];
  var MAX_BYTES = 10000000;
  var $ = function (id) { return document.getElementById(id); };
  var euros = new Intl.NumberFormat('fr-FR', { style: 'currency', currency: 'EUR' });
  var decimal = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 2 });
  var weekday = new Intl.DateTimeFormat('fr-FR', { weekday: 'short', timeZone: 'UTC' });

  var state = { busy: false, data: C.EMPTY, restoring: false };
  var pending = {};
  var requestId = 0;

  function storageGet(key) {
    try { return localStorage.getItem(key); } catch (e) { return null; }
  }
  function storageSet(key, value) {
    try { localStorage.setItem(key, value); return true; } catch (e) { return false; }
  }

  function setStatus(text, error) {
    $('status').textContent = text;
    $('status').className = error ? 'error' : '';
  }

  function field(name) { return $(name).value.trim(); }

  function today() {
    return C.localDate(Date.now(), TZ);
  }

  function defaultFields() {
    var t = C.parseDate(today());
    var last = new Date(Date.UTC(t.y, t.m, 0)).getUTCDate();
    var pad = function (n) { return String(n).padStart(2, '0'); };
    return { start: t.y + '-' + pad(t.m) + '-01', end: t.y + '-' + pad(t.m) + '-' + pad(last), rate: '12.31', pause: '3', net_percent: '78', filter: '', url: '' };
  }

  function loadManual() {
    var raw = storageGet(MANUAL_KEY);
    if (!raw) return [];
    var rows = JSON.parse(raw);
    if (!Array.isArray(rows)) throw new Error('Fichier des ajouts invalide.');
    return rows;
  }
  function saveManual(rows) {
    if (!storageSet(MANUAL_KEY, JSON.stringify(rows))) throw new Error('Enregistrement des ajouts impossible.');
  }

  function persistSession() {
    var fields = {};
    FIELDS.forEach(function (k) { fields[k] = $(k).value; });
    var payload = { version: 1, saved_at: new Date().toISOString(), fields: fields, zone: TZ, calendar: state.data };
    return storageSet(SESSION_KEY, JSON.stringify(payload));
  }

  function restoreSession() {
    var raw = storageGet(SESSION_KEY);
    var fields = defaultFields();
    FIELDS.forEach(function (k) { $(k).value = fields[k]; });
    if (!raw) {
      $('settings').open = true;
      return;
    }
    try {
      var saved = JSON.parse(raw);
      if (saved.version !== 1) throw new Error();
      FIELDS.forEach(function (k) { if (typeof saved.fields[k] === 'string') $(k).value = saved.fields[k]; });
      if (typeof saved.calendar === 'string' && saved.calendar.length <= MAX_BYTES) state.data = saved.calendar;
      if (!field('url')) $('settings').open = true;
      state.restoring = true;
      run({ local: true });
    } catch (e) {
      setStatus('Session illisible : valeurs par défaut chargées. « Sauvegarder la session » la remplacera.', true);
    }
  }

  function readParams() {
    var start = C.dayStart(field('start'), TZ);
    var end = C.dayStart(field('end'), TZ, 1);
    if (end <= start) throw new Error();
    var rate = C.number(field('rate'));
    var pause = C.number(field('pause'));
    var net = C.number(field('net_percent'));
    if (!(net > 0 && net <= 100) || pause >= 60) throw new Error();
    return { start: start, end: end, rate: rate, pause: pause, net: net, filter: field('filter') };
  }

  function normalizeUrl(url) {
    if (/^webcal:\/\//i.test(url)) return 'https://' + url.slice(9);
    return url;
  }

  function fetchCalendar(url) {
    return new Promise(function (resolve, reject) {
      if (window.SkelloAndroid && window.SkelloAndroid.fetchCalendar) {
        var id = String(++requestId);
        pending[id] = { resolve: resolve, reject: reject };
        window.SkelloAndroid.fetchCalendar(url, id);
      } else {
        fetch(url).then(function (r) {
          if (!r.ok) throw new Error();
          return r.text();
        }).then(resolve, reject);
      }
    });
  }

  window.SkelloNative = {
    onFetch: function (id, ok, payload) {
      var p = pending[id];
      delete pending[id];
      if (!p) return;
      if (ok) p.resolve(payload); else p.reject(new Error(payload));
    },
    onIncomingUrl: function (url) {
      $('url').value = url;
      $('settings').open = true;
      setStatus('Lien reçu. Vérifie tes réglages puis touche « Actualiser ».');
      persistSession();
    },
    onIncomingCalendar: function (text) {
      run({ text: text });
    }
  };

  function setBusy(busy) {
    state.busy = busy;
    $('syncBtn').disabled = busy;
    $('importBtn').disabled = busy;
  }

  function resetResults(net) {
    $('net').textContent = '—';
    $('gross').textContent = 'Brut : —';
    $('hours').textContent = '—';
    $('pauses').textContent = '—';
    if (net != null) $('netHint').textContent = 'Hypothèse : net = ' + decimal.format(net) + ' % du brut';
  }

  function run(options) {
    options = options || {};
    if (state.busy) return;
    var params;
    try {
      params = readParams();
    } catch (e) {
      setStatus('Vérifie les paramètres : dates valides, fin après début, taux positif, pause entre 0 et moins de 60 min/h et net entre plus de 0 et 100 %.', true);
      return;
    }
    var url = field('url');
    if (!options.local && options.text == null && !/^(https|webcal):\/\//i.test(url)) {
      $('settings').open = true;
      setStatus('Ajoute ton lien de calendrier Skello (https:// ou webcal://) ou importe un fichier .ics.', true);
      return;
    }
    setBusy(true);
    resetResults(params.net);
    setStatus('Lecture du calendrier et calcul en cours…');
    var source;
    if (options.local) source = Promise.resolve(state.data);
    else if (options.text != null) source = Promise.resolve(options.text);
    else source = fetchCalendar(normalizeUrl(url));
    source.then(function (text) {
      if (text.length > MAX_BYTES) throw Object.assign(new Error('Calendrier trop volumineux.'), { userFacing: true });
      var report = C.estimate(text, loadManual(), params.start, params.end, params.rate, params.pause, params.filter, TZ);
      state.data = text;
      render(report, params.net);
      if (!persistSession()) setStatus($('status').textContent + ' Attention : sauvegarde de session impossible.', true);
    }).catch(function (error) {
      var message = error && error.userFacing ? error.message : 'Lecture impossible. Vérifie le lien, la connexion ou le format du fichier ICS.';
      setStatus(message, true);
    }).then(function () {
      setBusy(false);
      if (state.restoring) {
        state.restoring = false;
        setStatus('Session restaurée depuis la copie locale. Actualise pour récupérer les changements Skello. ' + $('status').textContent, $('status').className === 'error');
      }
    });
  }

  function hoursText(h) { return decimal.format(h).replace(/\s/g, ' ') + ' h'; }

  function render(result, netPercent) {
    var list = $('days');
    list.textContent = '';
    var first = result.premier_evenement_source, last = result.dernier_evenement_source;
    var source = first && last ? 'Événements du fichier : du ' + C.frDate(first) + ' au ' + C.frDate(last) + '. ' : 'Le fichier ne contient aucun événement daté. ';
    if (!result.jours.length) {
      var empty = document.createElement('div');
      empty.className = 'empty';
      empty.textContent = 'Aucun shift sur cette période.';
      list.appendChild(empty);
      setStatus(source + 'Aucune donnée exploitable pour ta sélection : cela ne signifie pas que tu n’as pas travaillé. Importe un historique .ics ou vérifie les dates et le filtre.');
      return;
    }
    var net = C.round2(result.brut_total_euros * netPercent / 100);
    $('net').textContent = euros.format(net);
    $('gross').textContent = 'Brut : ' + euros.format(result.brut_total_euros);
    $('hours').textContent = hoursText(result.heures_total);
    var pauses = result.jours.reduce(function (s, d) { return s + d.pause_minutes; }, 0);
    $('pauses').textContent = decimal.format(pauses) + ' min';
    result.jours.forEach(function (row) {
      var d = C.parseDate(row.date);
      var card = document.createElement('div');
      card.className = 'day';
      var when = document.createElement('div');
      when.className = 'when';
      when.textContent = weekday.format(new Date(Date.UTC(d.y, d.m - 1, d.d))) + ' ' + C.frDate(row.date);
      if (row.majoration_pct) when.appendChild(badge('+30 % dim.', ''));
      if (row.manuel) when.appendChild(badge('ajout *', 'manual'));
      var amount = document.createElement('div');
      amount.className = 'amount';
      amount.textContent = euros.format(row.brut_euros);
      var detail = document.createElement('div');
      detail.className = 'detail';
      detail.textContent = 'Planning ' + hoursText(row.heures_planifiees) + ' · pause ' + decimal.format(row.pause_minutes) + ' min · payées ' + hoursText(row.heures_payees);
      var brut = document.createElement('div');
      brut.className = 'detail';
      brut.style.textAlign = 'right';
      brut.textContent = 'brut';
      card.append(when, amount, detail, brut);
      list.appendChild(card);
    });
    setStatus(source + result.jours.length + ' journées trouvées · ' + result.evenements_sans_horaires_ignores + ' événements sans horaires ignorés. ' + (result.manual_count || 0) + ' créneaux manuels inclus (*). Le flux ne garantit pas un historique complet.');
  }

  function badge(text, cls) {
    var b = document.createElement('span');
    b.className = 'badge ' + cls;
    b.textContent = text;
    return b;
  }

  /* --- Ajouts manuels --- */
  function refreshManual() {
    var box = $('mList');
    box.textContent = '';
    var rows;
    try {
      rows = loadManual();
    } catch (e) {
      $('mError').textContent = 'Ajouts illisibles : ils ont été conservés.';
      return;
    }
    rows.slice().sort(function (a, b) { return (a.date + a.start).localeCompare(b.date + b.start); }).forEach(function (row) {
      var line = document.createElement('div');
      line.className = 'shift';
      var text = document.createElement('span');
      text.textContent = C.frDate(row.date) + ' · ' + row.start + ' → ' + row.end;
      var del = document.createElement('button');
      del.type = 'button';
      del.textContent = 'Supprimer';
      del.addEventListener('click', function () {
        if (state.busy) return;
        try {
          saveManual(loadManual().filter(function (r) { return r.id !== row.id; }));
          refreshManual();
          run({ local: true });
        } catch (e) {
          $('mError').textContent = 'Suppression impossible : ' + e.message;
        }
      });
      line.append(text, del);
      box.appendChild(line);
    });
    if (!rows.length) {
      var empty = document.createElement('p');
      empty.className = 'muted small';
      empty.style.marginTop = '10px';
      empty.textContent = 'Aucun ajout pour l’instant.';
      box.appendChild(empty);
    }
  }

  function addManual() {
    if (state.busy) return;
    $('mError').textContent = '';
    try {
      var row = C.create($('mDay').value, $('mStart').value, $('mEnd').value, TZ);
      var rows = loadManual().concat([row]);
      var range = C.interval(row, TZ);
      C.estimate(state.data, rows, range[0], range[1], C.number(field('rate')), C.number(field('pause')), field('filter'), TZ);
      saveManual(rows);
      refreshManual();
      if (row.date < field('start')) $('start').value = row.date;
      var lastDay = C.localDate(range[1] - 1, TZ);
      if (lastDay > field('end')) $('end').value = lastDay;
      run({ local: true });
    } catch (e) {
      $('mError').textContent = e.userFacing ? e.message : 'Ajout impossible : vérifie le jour, les heures, le taux et la pause.';
    }
  }

  /* --- Événements --- */
  $('syncBtn').addEventListener('click', function () { run(); });
  $('importBtn').addEventListener('click', function () { $('fileInput').click(); });
  $('fileInput').addEventListener('change', function () {
    var file = this.files && this.files[0];
    this.value = '';
    if (!file) return;
    if (file.size > MAX_BYTES) { setStatus('Calendrier trop volumineux.', true); return; }
    var reader = new FileReader();
    reader.onload = function () { run({ text: String(reader.result) }); };
    reader.onerror = function () { setStatus('Lecture du fichier impossible.', true); };
    reader.readAsText(file);
  });
  $('toggleUrl').addEventListener('click', function () {
    var input = $('url');
    input.type = input.type === 'password' ? 'text' : 'password';
  });
  $('saveBtn').addEventListener('click', function () {
    try {
      readParams();
      var url = field('url');
      if (url && !/^(https|webcal):\/\//i.test(url)) throw new Error();
      if (!persistSession()) throw new Error();
      setStatus('Session sauvegardée : dates, réglages et calendrier. Les ajouts manuels sont également conservés sur ce téléphone.');
    } catch (e) {
      setStatus('Vérifie le taux, la pause (0 à moins de 60), le net (plus de 0 à 100 %) et le lien https:// ou webcal://.', true);
    }
  });
  ['start', 'end'].forEach(function (id) {
    $(id).addEventListener('change', function () { if (!state.busy) run({ local: true }); });
  });
  ['rate', 'pause', 'net_percent', 'filter'].forEach(function (id) {
    $(id).addEventListener('change', function () { if (!state.busy) run({ local: true }); });
  });
  $('url').addEventListener('change', persistSession);
  $('manualBtn').addEventListener('click', function () {
    $('mDay').value = field('end') || today();
    $('mError').textContent = '';
    refreshManual();
    $('manualDialog').showModal();
  });
  $('mAdd').addEventListener('click', addManual);

  restoreSession();
})();
