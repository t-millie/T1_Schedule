// Source of push.js (bundled with esbuild: see README).
// 티밀리 push registration: stores this device's FCM token + alarm settings in Firestore.
// The notifier (tools/notify.mjs, run by GitHub Actions) reads them and sends alerts.
import { initializeApp } from 'firebase/app';
import { getMessaging, getToken, deleteToken, isSupported } from 'firebase/messaging';
import { getFirestore, doc, setDoc, deleteDoc, serverTimestamp } from 'firebase/firestore';

const firebaseConfig = {
  apiKey: 'AIzaSyB9Fr24EFfohLFEPN3q6OBjqDYkRSIoRCA',
  authDomain: 't-millie.firebaseapp.com',
  projectId: 't-millie',
  storageBucket: 't-millie.firebasestorage.app',
  messagingSenderId: '878482073750',
  appId: '1:878482073750:web:606985ef16f35bd88afab7'
};
// Public "Web Push certificate" key from Firebase > Project settings > Cloud Messaging.
export const VAPID_KEY = 'BC0tuBgo5iR758zp2u2gFPpH2JB_DAdXwjCy8BtMS2vt77atMhw-CWxiJfvjyPn5ZvxGFvJE77KYyg1sHaSd3MY';

const app = initializeApp(firebaseConfig);
const db = getFirestore(app);

const sha = async s => [...new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)))].map(b => b.toString(16).padStart(2, '0')).join('');

// Each step has a time limit so a stuck step shows up as an error instead of hanging.
const step = (name, p, ms = 20000) => Promise.race([p, new Promise((_, no) => setTimeout(() => no(new Error(`${name} 시간 초과`)), ms))])
  .catch(e => { throw new Error(`${name}: ${e?.code || e?.message || e}`); });

// Register (or refresh) this device with its current settings.
export async function savePush(S, report = () => {}) {
  if (!VAPID_KEY) throw new Error('웹 푸시 키 없음');
  if (!(await isSupported())) throw new Error('이 브라우저는 푸시를 지원하지 않아요');
  report('1/3 알림 서비스 연결 중');
  const reg = await step('서비스 워커', navigator.serviceWorker.ready);
  report('2/3 이 기기 등록 중');
  const token = await step('기기 토큰', getToken(getMessaging(app), { vapidKey: VAPID_KEY, serviceWorkerRegistration: reg }), 30000);
  if (!token) throw new Error('기기 토큰을 받지 못했어요');
  report('3/3 설정 저장 중');
  const id = await sha(token);
  await step('설정 저장', setDoc(doc(db, 'subs', id), {
    token, on: !!S.on, lead: Number(S.lead) || 30,
    types: { ticket: !!S.types.ticket, match: !!S.types.match, goods: !!S.types.goods, fan: !!S.types.fan, event: !!S.types.event },
    updatedAt: serverTimestamp()
  }));
  localStorage.setItem('t1push', id);
  return true;
}

export async function removePush() {
  const id = localStorage.getItem('t1push');
  try { if (id) await deleteDoc(doc(db, 'subs', id)); } catch (e) {}
  try { await deleteToken(getMessaging(app)); } catch (e) {}
  localStorage.removeItem('t1push');
}
