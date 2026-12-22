const assert = require('node:assert/strict');
const { upcomingReminders } = require('../android-src/web/android-reminder.js');
const calendar = require('../android-src/web/android-calendar.json');

const now = new Date(2027, 1, 16, 12);
const upcoming = upcomingReminders(calendar, now);
assert.equal(upcoming.length, 90);
assert.equal(upcoming[0].title, 'Sete Santos Fundadores');
assert.match(upcoming[0].body, /Solenidade/);
assert.equal(upcoming[1].title, 'Hoje na Família Servita');
assert.equal(new Set(upcoming.map(({ id }) => id)).size, upcoming.length);
assert.ok(upcoming.every(({ schedule, isExactNotification }) => {
  const date = new Date(schedule.at);
  return date > now && date.getHours() === 7 && date.getMinutes() === 0 && !isExactNotification;
}));

const beforeSeven = upcomingReminders(calendar, new Date(2027, 1, 17, 6, 59));
assert.equal(beforeSeven[0].id, upcoming[0].id);
const afterSeven = upcomingReminders(calendar, new Date(2027, 1, 17, 7));
assert.equal(afterSeven[0].id, upcoming[1].id);

const leapYear = upcomingReminders(calendar, new Date(2028, 1, 28, 12));
assert.equal(new Date(leapYear[0].schedule.at).getDate(), 29);
assert.equal(new Date(leapYear[1].schedule.at).getDate(), 1);
console.log('PASS: títulos do santoral, horário local, renovação sem duplicatas e ano bissexto.');

async function testUpgrade() {
  const fs = require('node:fs');
  const vm = require('node:vm');
  const source = fs.readFileSync(require.resolve('../android-src/web/android-reminder.js'), 'utf8');
  const now = new Date(2027, 0, 11, 12);
  const oldStamp = [now.toDateString(), Intl.DateTimeFormat().resolvedOptions().timeZone].join('|');
  const pendingId = upcomingReminders(calendar, now)[0].id;
  const settings = new Map([
    ['daily-reminder-enabled', 'true'],
    ['daily-reminder-schedule', oldStamp],
  ]);
  const actions = [];
  const plugin = {
    checkPermissions: async () => ({ display: 'granted' }),
    getPending: async () => ({ notifications: [{ id: pendingId }, { id: 42 }] }),
    createChannel: async () => {},
    async cancel({ notifications }) {
      actions.push('cancel');
      assert.equal(notifications.map(({ id }) => id).join(), String(pendingId));
    },
    async schedule({ notifications }) {
      actions.push('schedule');
      assert.equal(notifications[0].id, pendingId);
      assert.match(notifications[0].body, /^Festa /);
    },
  };
  const button = { addEventListener() {} };
  const context = {
    window: { Capacitor: { Plugins: { LocalNotifications: plugin } }, addEventListener() {} },
    document: { getElementById: id => id === 'reminder' ? button : {} },
    localStorage: {
      getItem: key => settings.get(key),
      setItem: (key, value) => settings.set(key, value),
      removeItem: key => settings.delete(key),
    },
    Date: class extends Date {
      constructor(...args) { super(...(args.length ? args : [now.getTime()])); }
    },
    console,
    fetch: async url => {
      assert.match(url, /^\.\/android-calendar\.json\?v=/);
      return { ok: true, json: async () => calendar };
    },
  };

  vm.runInNewContext(source.replace("if (typeof window !== 'undefined') setUpReminder();", ''), context);
  await vm.runInNewContext('setUpReminder()', context);
  assert.deepEqual(actions, ['cancel', 'schedule']);
  assert.equal(settings.get('daily-reminder-enabled'), 'true');
  assert.notEqual(settings.get('daily-reminder-schedule'), oldStamp);
  await vm.runInNewContext('setUpReminder()', context);
  assert.deepEqual(actions, ['cancel', 'schedule']);
}

testUpgrade().then(() => {
  console.log('PASS: migração no mesmo dia substitui os avisos antigos e preserva a preferência.');
}).catch(error => {
  console.error(error);
  process.exitCode = 1;
});
