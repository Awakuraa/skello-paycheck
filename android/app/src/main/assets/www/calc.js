/* Moteur de calcul Skello Money : portage JavaScript de skello_money.py et manual_shifts.py. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory(require('./ical.min.js'));
  } else {
    root.SkelloCalc = factory(root.ICAL);
  }
})(this, function (ICAL) {
  'use strict';

  var DAY_MS = 86400000;
  var EMPTY = 'BEGIN:VCALENDAR\r\nVERSION:2.0\r\nEND:VCALENDAR\r\n';
  var formatters = {};

  function fail(message) {
    var error = new Error(message);
    error.userFacing = true;
    throw error;
  }

  function number(value) {
    var text = String(value).trim().replace(',', '.');
    if (!/^\d+(\.\d+)?$|^\.\d+$/.test(text)) fail('Nombre positif ou nul attendu.');
    return Number(text);
  }

  function round2(value) {
    return Math.round((value + (value >= 0 ? 1e-9 : -1e-9)) * 100) / 100;
  }

  function validZone(tz) {
    try {
      new Intl.DateTimeFormat('en-US', { timeZone: tz });
      return true;
    } catch (e) {
      return false;
    }
  }

  function parts(epoch, tz) {
    var f = formatters[tz];
    if (!f) {
      f = formatters[tz] = new Intl.DateTimeFormat('en-US', {
        timeZone: tz, hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit',
        hour: '2-digit', minute: '2-digit', second: '2-digit'
      });
    }
    var out = {};
    f.formatToParts(new Date(epoch)).forEach(function (p) {
      if (p.type !== 'literal') out[p.type] = Number(p.value);
    });
    if (out.hour === 24) out.hour = 0;
    return out;
  }

  function offset(epoch, tz) {
    var p = parts(epoch, tz);
    var asUtc = Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second);
    return asUtc - Math.floor(epoch / 1000) * 1000;
  }

  /* Heure murale locale -> instant (même règle que zoneinfo, fold=0). */
  function localToEpoch(y, m, d, h, mi, s, tz) {
    var wall = Date.UTC(y, m - 1, d, h || 0, mi || 0, s || 0);
    var before = offset(wall - DAY_MS / 2, tz);
    var after = offset(wall + DAY_MS / 2, tz);
    var first = wall - before;
    if (before === after) return first;
    if (offset(first, tz) === before) return first;
    var second = wall - after;
    if (offset(second, tz) === after) return second;
    return first;
  }

  function isoDate(y, m, d) {
    return String(y).padStart(4, '0') + '-' + String(m).padStart(2, '0') + '-' + String(d).padStart(2, '0');
  }

  function parseDate(text) {
    var match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(text).trim());
    if (!match) fail('Date attendue au format AAAA-MM-JJ.');
    var y = Number(match[1]), m = Number(match[2]), d = Number(match[3]);
    var check = new Date(Date.UTC(y, m - 1, d));
    if (check.getUTCFullYear() !== y || check.getUTCMonth() !== m - 1 || check.getUTCDate() !== d) fail('Date invalide : ' + text);
    return { y: y, m: m, d: d };
  }

  function addDays(day, n) {
    var t = new Date(Date.UTC(day.y, day.m - 1, day.d + n));
    return { y: t.getUTCFullYear(), m: t.getUTCMonth() + 1, d: t.getUTCDate() };
  }

  function dayStart(text, tz, plusDays) {
    var day = addDays(parseDate(text), plusDays || 0);
    return localToEpoch(day.y, day.m, day.d, 0, 0, 0, tz);
  }

  function localDate(epoch, tz) {
    var p = parts(epoch, tz);
    return isoDate(p.year, p.month, p.day);
  }

  function nextMidnight(epoch, tz) {
    var p = parts(epoch, tz);
    var day = addDays({ y: p.year, m: p.month, d: p.day }, 1);
    return localToEpoch(day.y, day.m, day.d, 0, 0, 0, tz);
  }

  function isSunday(iso) {
    var d = parseDate(iso);
    return new Date(Date.UTC(d.y, d.m - 1, d.d)).getUTCDay() === 0;
  }

  function timeToEpoch(time, fallbackTz) {
    if (time.zone === ICAL.Timezone.utcTimezone) {
      return Date.UTC(time.year, time.month - 1, time.day, time.hour, time.minute, time.second);
    }
    if (time.zone && time.zone !== ICAL.Timezone.localTimezone) {
      return time.toUnixTime() * 1000;
    }
    return localToEpoch(time.year, time.month, time.day, time.hour, time.minute, time.second, fallbackTz);
  }

  function eventZone(component, tz) {
    var prop = component.getFirstProperty('dtstart');
    var tzid = prop && prop.getParameter('tzid');
    return tzid && validZone(tzid) ? tzid : tz;
  }

  function parseCalendar(text) {
    var comp;
    try {
      comp = new ICAL.Component(ICAL.parse(String(text)));
    } catch (e) {
      fail('Calendrier illisible : format ICS attendu.');
    }
    if (comp.name !== 'vcalendar') fail('Calendrier illisible : format ICS attendu.');
    if (ICAL.TimezoneService.reset) ICAL.TimezoneService.reset();
    comp.getAllSubcomponents('vtimezone').forEach(function (vtz) {
      try {
        ICAL.TimezoneService.register(vtz);
      } catch (e) { /* fuseau inutilisable : repli sur le TZID ou le fuseau choisi */ }
    });
    return comp;
  }

  /* Occurrences (récurrences développées) dont l'heure d'origine précède la fin de la période. */
  function occurrences(comp, rangeStart, rangeEnd, tz) {
    var masters = {};
    var list = [];
    var orphans = [];
    comp.getAllSubcomponents('vevent').forEach(function (v) {
      if (v.hasProperty('recurrence-id')) {
        orphans.push(v);
      } else {
        var event = new ICAL.Event(v);
        list.push(event);
        var uid = v.getFirstPropertyValue('uid') || '';
        (masters[uid] = masters[uid] || []).push(event);
      }
    });
    var standalone = [];
    orphans.forEach(function (v) {
      var uid = v.getFirstPropertyValue('uid') || '';
      var master = (masters[uid] || []).filter(function (e) { return e.isRecurring(); })[0];
      if (master) master.relateException(v);
      else standalone.push(new ICAL.Event(v));
    });
    var out = [];
    list.concat(standalone).forEach(function (event) {
      var component = event.component;
      var zone = eventZone(component, tz);
      if (!component.hasProperty('dtstart')) return;
      if (!event.isRecurring() || event.isRecurrenceException()) {
        out.push({ item: event, start: event.startDate, end: endOf(event, event.startDate), zone: zone });
        return;
      }
      var iterator = event.iterator();
      var guard = 0;
      var next;
      var limit = rangeEnd + 62 * DAY_MS;
      while ((next = iterator.next()) && guard++ < 20000) {
        if (next.isDate ? false : timeToEpoch(next, zone) >= limit) break;
        if (next.isDate && Date.UTC(next.year, next.month - 1, next.day) >= limit) break;
        var details = event.getOccurrenceDetails(next);
        var item = details.item;
        out.push({ item: item, start: details.startDate, end: item.component.hasProperty('dtend') || item.component.hasProperty('duration') ? details.endDate : null, zone: eventZone(item.component, tz) });
      }
    });
    return out;
  }

  function endOf(event, start) {
    var c = event.component;
    if (c.hasProperty('dtend')) return c.getFirstPropertyValue('dtend');
    if (c.hasProperty('duration')) {
      var end = start.clone();
      end.addDuration(c.getFirstPropertyValue('duration'));
      return end;
    }
    return null;
  }

  function calculate(text, rangeStart, rangeEnd, rate, pause, contains, tz) {
    if (!(pause >= 0 && pause < 60)) fail('La pause par heure doit être comprise entre 0 et 60 minutes (exclu).');
    var comp = parseCalendar(text);
    var sourceDates = [];
    comp.getAllSubcomponents('vevent').forEach(function (v) {
      var value = v.getFirstPropertyValue('dtstart');
      if (!value) return;
      if (value.isDate) sourceDates.push(isoDate(value.year, value.month, value.day));
      else sourceDates.push(localDate(timeToEpoch(value, eventZone(v, tz)), tz));
    });
    sourceDates.sort();
    var rows = [];
    var seen = {};
    var skipped = 0;
    var needle = (contains || '').toLowerCase();
    occurrences(comp, rangeStart, rangeEnd, tz).forEach(function (occ) {
      var c = occ.item.component;
      if (String(c.getFirstPropertyValue('status') || '').toUpperCase() === 'CANCELLED') return;
      var summary = c.getFirstPropertyValue('summary');
      var title = summary == null ? 'Sans titre' : String(summary);
      if (needle && title.toLowerCase().indexOf(needle) === -1) return;
      var a = occ.start, b = occ.end;
      var aDate = a && a.isDate, bDate = b && b.isDate;
      if (aDate || !b || bDate) {
        var s = aDate ? localToEpoch(a.year, a.month, a.day, 0, 0, 0, tz) : timeToEpoch(a, occ.zone);
        var e = s;
        if (b && bDate) e = localToEpoch(b.year, b.month, b.day, 0, 0, 0, tz);
        else if (b) e = timeToEpoch(b, occ.zone);
        else if (aDate) e = nextMidnight(s, tz);
        var inside = e > s ? (e > rangeStart && s < rangeEnd) : (s >= rangeStart && s < rangeEnd);
        if (inside) skipped += 1;
        return;
      }
      var aMs = timeToEpoch(a, occ.zone), bMs = timeToEpoch(b, occ.zone);
      if (bMs <= rangeStart || aMs >= rangeEnd) return;
      var key = (c.getFirstPropertyValue('uid') || title) + '|' + aMs + '|' + bMs;
      if (seen[key]) return;
      seen[key] = true;
      if (bMs - aMs <= 0) fail('Un événement a une durée nulle ou négative.');
      rows.push({ date: localDate(aMs, tz), debut: aMs, fin: bMs, titre: title });
    });
    rows.sort(function (x, y) { return x.debut - y.debut; });
    var days = {};
    rows.forEach(function (row) {
      var cursor = Math.max(row.debut, rangeStart);
      var finish = Math.min(row.fin, rangeEnd);
      while (cursor < finish) {
        var segmentEnd = Math.min(nextMidnight(cursor, tz), finish);
        var day = localDate(cursor, tz);
        days[day] = (days[day] || 0) + (segmentEnd - cursor) / 1000;
        cursor = segmentEnd;
      }
    });
    var result = [];
    var total = 0, totalAmount = 0, totalBonus = 0;
    Object.keys(days).sort().forEach(function (day) {
      var planned = days[day] / 3600;
      var breakMinutes = planned * pause;
      var hours = planned - breakMinutes / 60;
      if (hours < 0) fail('La pause dépasse les heures du ' + day);
      total += hours;
      var sunday = isSunday(day);
      var bonus = hours * rate * (sunday ? 0.30 : 0);
      var amount = hours * rate + bonus;
      totalAmount += amount;
      totalBonus += bonus;
      result.push({ date: day, heures_planifiees: planned, pause_minutes: breakMinutes, heures_payees: hours, majoration_pct: sunday ? 30 : 0, majoration_euros: round2(bonus), brut_euros: round2(amount) });
    });
    return {
      premier_evenement_source: sourceDates.length ? sourceDates[0] : null,
      dernier_evenement_source: sourceDates.length ? sourceDates[sourceDates.length - 1] : null,
      jours: result,
      shifts: rows,
      heures_total: total,
      majoration_total_euros: round2(totalBonus),
      brut_total_euros: round2(totalAmount),
      evenements_sans_horaires_ignores: skipped
    };
  }

  function parseClock(text) {
    var match = /^(\d{1,2}):(\d{2})$/.exec(String(text).trim());
    if (!match || Number(match[1]) > 23 || Number(match[2]) > 59) fail('Heure attendue au format HH:MM.');
    return { h: Number(match[1]), mi: Number(match[2]) };
  }

  function interval(item, tz) {
    var day = parseDate(item.date);
    var s = parseClock(item.start), e = parseClock(item.end);
    var start = localToEpoch(day.y, day.m, day.d, s.h, s.mi, 0, tz);
    var end = localToEpoch(day.y, day.m, day.d, e.h, e.mi, 0, tz);
    if (end === start) fail('Les heures de début et fin doivent être différentes.');
    if (end < start) {
      var next = addDays(day, 1);
      end = localToEpoch(next.y, next.m, next.d, e.h, e.mi, 0, tz);
    }
    return [start, end];
  }

  function uuid() {
    if (typeof crypto !== 'undefined' && crypto.randomUUID) return crypto.randomUUID();
    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function (c) {
      var r = Math.random() * 16 | 0;
      return (c === 'x' ? r : (r & 0x3 | 0x8)).toString(16);
    });
  }

  function create(day, start, end, tz) {
    var item = { id: uuid(), date: String(day).trim(), start: String(start).trim(), end: String(end).trim() };
    interval(item, tz);
    return item;
  }

  function stamp(epoch) {
    return new Date(epoch).toISOString().replace(/[-:]/g, '').replace(/\.\d{3}/, '');
  }

  function frDate(iso) {
    var d = parseDate(iso);
    return String(d.d).padStart(2, '0') + '/' + String(d.m).padStart(2, '0') + '/' + d.y;
  }

  function estimate(text, manual, rangeStart, rangeEnd, rate, pause, contains, tz) {
    var source = calculate(text, rangeStart, rangeEnd, rate, pause, contains, tz);
    var lines = ['BEGIN:VCALENDAR', 'VERSION:2.0'];
    var occupied = [];
    source.shifts.forEach(function (shift, i) {
      occupied.push([shift.debut, shift.fin]);
      lines.push('BEGIN:VEVENT', 'UID:source-' + i, 'DTSTART:' + stamp(shift.debut), 'DTEND:' + stamp(shift.fin), 'END:VEVENT');
    });
    var manualDays = {};
    var count = 0;
    (manual || []).forEach(function (item) {
      var range = interval(item, tz);
      var a = range[0], b = range[1];
      if (b <= rangeStart || a >= rangeEnd) return;
      if (occupied.some(function (o) { return a < o[1] && b > o[0]; })) {
        fail('Le créneau manuel du ' + frDate(item.date) + ' (' + item.start + '–' + item.end + ') chevauche un autre créneau. Supprime le doublon dans « Mes ajouts ».');
      }
      occupied.push([a, b]);
      lines.push('BEGIN:VEVENT', 'UID:manual-' + item.id, 'DTSTART:' + stamp(a), 'DTEND:' + stamp(b), 'END:VEVENT');
      var cursor = Math.max(a, rangeStart);
      while (cursor < Math.min(b, rangeEnd)) {
        manualDays[localDate(cursor, tz)] = true;
        cursor = nextMidnight(cursor, tz);
      }
      count += 1;
    });
    lines.push('END:VCALENDAR');
    var result = calculate(lines.join('\r\n') + '\r\n', rangeStart, rangeEnd, rate, pause, '', tz);
    result.premier_evenement_source = source.premier_evenement_source;
    result.dernier_evenement_source = source.dernier_evenement_source;
    result.evenements_sans_horaires_ignores = source.evenements_sans_horaires_ignores;
    result.jours.forEach(function (row) { row.manuel = !!manualDays[row.date]; });
    result.manual_count = count;
    return result;
  }

  return {
    EMPTY: EMPTY, number: number, round2: round2, calculate: calculate, estimate: estimate, create: create,
    interval: interval, dayStart: dayStart, localDate: localDate, parseDate: parseDate, frDate: frDate, isSunday: isSunday,
    validZone: validZone
  };
});
