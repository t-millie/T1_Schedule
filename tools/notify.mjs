// Sends 티밀리 alerts: runs every 10 minutes in GitHub Actions.
// Reads schedule.json and device subscriptions (Firestore "subs"), sends due alerts via FCM,
// and records each send in "sent" so nobody gets the same alert twice.
import { readFileSync } from 'node:fs';
import { initializeApp, cert } from 'firebase-admin/app';
import { getFirestore } from 'firebase-admin/firestore';
import { getMessaging } from 'firebase-admin/messaging';

const sa = JSON.parse(process.env.FIREBASE_SERVICE_ACCOUNT || '{}');
if (!sa.project_id) { console.log('FIREBASE_SERVICE_ACCOUNT secret not set; skipping.'); process.exit(0); }
initializeApp({ credential: cert(sa) });
const db = getFirestore(), fcm = getMessaging();

if (process.env.TEST === '1') {
  const subs = (await db.collection('subs').where('on', '==', true).get()).docs;
  let ok = 0;
  for (const s of subs) {
    try { await fcm.send({ token: s.data().token, data: { title: '티밀리 테스트 알림', body: '앱을 닫아도 알림이 잘 와요!', id: 'test', tag: 'test' } }); ok++; }
    catch (err) { console.log('test failed', s.id.slice(0, 8), err?.errorInfo?.code || err?.code); }
  }
  console.log(`test sent to ${ok}/${subs.length} devices`);
  process.exit(0);
}

const D = JSON.parse(readFileSync(new URL('../schedule.json', import.meta.url), 'utf8'));
const now = Date.now();
const EARLY = 5 * 60e3; // cron runs every ~10 min, so allow sending up to 5 min early
const type = e => ['ticket', 'goods', 'fan', 'match'].includes(e.kind) ? e.kind : 'event';
// All-day items (tournament openings) alert at 09:00 KST on their first day.
const at = e => e.allDay ? new Date(e.start.slice(0, 10) + 'T09:00:00+09:00').getTime() : new Date(e.start).getTime();
const title = (e, mins) => {
  if (e.allDay) return `오늘 개막: ${e.title || e.tour}`;
  const when = mins >= 60 ? `${Math.round(mins / 60)}시간 뒤` : `${mins}분 뒤`;
  if (e.kind === 'match') return `${when} 경기: T1 vs ${e.opp || '미정'}`;
  if (e.kind === 'ticket') return `🎫 ${when} 티켓팅: ${e.title || e.tour}`;
  return `${when}: ${e.title || e.tour}`;
};

const upcoming = D.events.filter(e => e.start && at(e) > now && at(e) - now <= 60 * 60e3 + EARLY);
if (!upcoming.length) { console.log('nothing due'); process.exit(0); }

const subs = (await db.collection('subs').where('on', '==', true).get()).docs;
let sent = 0;
for (const s of subs) {
  const { token, lead = 30, types = {} } = s.data();
  for (const e of upcoming) {
    if (!types[type(e)]) continue;
    const t = at(e), leadMs = (e.allDay ? 0 : lead) * 60e3;
    if (now < t - leadMs - EARLY) continue;
    const mark = db.collection('sent').doc(`${s.id}_${e.id}`);
    if ((await mark.get()).exists) continue;
    const mins = Math.max(1, Math.round((t - now) / 60e3));
    const body = [e.tour, e.bo, e.phase, e.venue || e.place].filter(Boolean).join(' · ');
    try {
      await fcm.send({ token, data: { title: title(e, mins), body, id: e.id, tag: e.id }, webpush: { headers: { Urgency: 'high', TTL: '1800' } } });
      await mark.set({ at: new Date() });
      sent++;
    } catch (err) {
      const code = err?.errorInfo?.code || err?.code || '';
      console.log('send failed', s.id.slice(0, 8), code);
      if (/registration-token-not-registered|invalid-registration-token|invalid-argument/.test(code)) await s.ref.delete();
    }
  }
}
console.log(`subs=${subs.length} due_events=${upcoming.length} sent=${sent}`);
