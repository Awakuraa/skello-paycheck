// Same cases as test_calculation.py and test_manual_shifts.py, for the APK's JavaScript engine.
// Run: node --test android/tests/calc.test.js
const test = require('node:test');
const assert = require('node:assert/strict');
const C = require('../app/src/main/assets/www/calc.js');

const TZ = 'Europe/Paris';
const range = (a, b) => [C.dayStart(a, TZ), C.dayStart(b, TZ)];
const ics = (...events) => 'BEGIN:VCALENDAR\r\nVERSION:2.0\r\n' + events.join('') + 'END:VCALENDAR\r\n';
const ev = (uid, start, end, extra = '') => `BEGIN:VEVENT\r\nUID:${uid}\r\nDTSTART:${start}\r\nDTEND:${end}\r\n${extra}END:VEVENT\r\n`;
const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} != ${b}`);

const split = ics(ev('a', '20261110T080000Z', '20261110T120000Z', 'SUMMARY:Travail\r\n'), ev('b', '20261110T130000Z', '20261110T170000Z', 'SUMMARY:Travail\r\n'));
const compute = (pause = 3) => C.calculate(split, ...range('2026-11-01', '2026-12-01'), 12.31, pause, '', TZ);

test('pause proportionnelle sur une journée coupée', () => {
  const r = compute();
  near(r.jours[0].pause_minutes, 24);
  near(r.heures_total, 7.6);
  assert.equal(r.brut_total_euros, 93.56);
});

test('pauses déjà exclues', () => near(compute(0).heures_total, 8));

test('pause invalide', () => assert.throws(() => compute(60)));

test('dates source conservées malgré une sélection vide', () => {
  const r = C.calculate(ics(ev('later', '20260814T120000Z', '20260814T160000Z')), ...range('2026-06-26', '2026-07-28'), 12.31, 3, '', TZ);
  assert.deepEqual(r.jours, []);
  assert.equal(r.premier_evenement_source, '2026-08-14');
});

test('dimanche et passage de minuit', () => {
  const data = ics(ev('night', '20261107T210000Z', '20261108T010000Z'));
  const r = C.calculate(data, ...range('2026-11-01', '2026-12-01'), 10, 3, '', TZ);
  assert.deepEqual(r.jours.map(d => d.majoration_pct), [0, 30]);
  assert.deepEqual(r.jours.map(d => d.brut_euros), [19, 24.7]);
  assert.equal(r.brut_total_euros, 43.7);
  assert.equal(r.majoration_total_euros, 5.7);
  const clipped = C.calculate(data, ...range('2026-11-08', '2026-11-09'), 10, 3, '', TZ);
  assert.equal(clipped.brut_total_euros, 24.7);
});

test('ajouts manuels : dimanche et chevauchements', () => {
  const row = C.create('2026-11-29', '09:00', '17:00', TZ);
  const args = [...range('2026-11-01', '2026-12-01'), 10, 3, '', TZ];
  const r = C.estimate(C.EMPTY, [row], ...args);
  assert.equal(r.brut_total_euros, 98.8);
  near(r.heures_total, 7.6);
  assert.ok(r.jours[0].manuel);
  assert.throws(() => C.estimate(C.EMPTY, [row, row], ...args));
  const data = ics(ev('skello', '20261129T080000Z', '20261129T160000Z'));
  assert.throws(() => C.estimate(data, [row], ...args));
  assert.equal(C.estimate(data, [], ...args).brut_total_euros, 98.8);
  assert.deepEqual(C.estimate(C.EMPTY, [], ...args).jours, []);
});

test('récurrence, TZID, annulation, filtre et journée entière', () => {
  const vtz = 'BEGIN:VTIMEZONE\r\nTZID:Europe/Paris\r\nBEGIN:STANDARD\r\nDTSTART:19701025T030000\r\nRRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU\r\nTZOFFSETFROM:+0200\r\nTZOFFSETTO:+0100\r\nEND:STANDARD\r\nBEGIN:DAYLIGHT\r\nDTSTART:19700329T020000\r\nRRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU\r\nTZOFFSETFROM:+0100\r\nTZOFFSETTO:+0200\r\nEND:DAYLIGHT\r\nEND:VTIMEZONE\r\n';
  const data = 'BEGIN:VCALENDAR\r\nVERSION:2.0\r\n' + vtz +
    'BEGIN:VEVENT\r\nUID:r\r\nSUMMARY:Caisse\r\nDTSTART;TZID=Europe/Paris:20261102T090000\r\nDTEND;TZID=Europe/Paris:20261102T130000\r\nRRULE:FREQ=WEEKLY;COUNT=3\r\nEXDATE;TZID=Europe/Paris:20261109T090000\r\nEND:VEVENT\r\n' +
    'BEGIN:VEVENT\r\nUID:x\r\nSUMMARY:Caisse\r\nSTATUS:CANCELLED\r\nDTSTART:20261103T080000Z\r\nDTEND:20261103T100000Z\r\nEND:VEVENT\r\n' +
    'BEGIN:VEVENT\r\nUID:y\r\nSUMMARY:Formation\r\nDTSTART:20261104T080000Z\r\nDTEND:20261104T100000Z\r\nEND:VEVENT\r\n' +
    'BEGIN:VEVENT\r\nUID:z\r\nSUMMARY:Congé\r\nDTSTART;VALUE=DATE:20261105\r\nDTEND;VALUE=DATE:20261106\r\nEND:VEVENT\r\n' +
    'BEGIN:VEVENT\r\nUID:n\r\nSUMMARY:Caisse\r\nDTSTART;TZID=Europe/Paris:20261106T100000\r\nDTEND;TZID=Europe/Paris:20261106T120000\r\nEND:VEVENT\r\n' +
    'END:VCALENDAR\r\n';
  const all = C.calculate(data, ...range('2026-11-01', '2026-12-01'), 10, 0, '', TZ);
  assert.deepEqual(all.jours.map(d => [d.date, d.heures_payees]), [['2026-11-02', 4], ['2026-11-04', 2], ['2026-11-06', 2], ['2026-11-16', 4]]);
  assert.equal(all.evenements_sans_horaires_ignores, 1);
  const filtered = C.calculate(data, ...range('2026-11-01', '2026-12-01'), 10, 0, 'caisse', TZ);
  assert.equal(filtered.jours.length, 3);
});

test('shift manuel de nuit sur changement d’heure', () => {
  const row = C.create('2026-10-24', '22:00', '06:00', TZ);
  const r = C.estimate(C.EMPTY, [row], ...range('2026-10-01', '2026-11-01'), 10, 0, '', TZ);
  near(r.heures_total, 9);
  assert.deepEqual(r.jours.map(d => d.heures_payees), [2, 7]);
});
