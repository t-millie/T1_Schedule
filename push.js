// 티밀리 push registration: stores this device's FCM token + alarm settings in Firestore.
// The notifier (tools/notify.mjs, run by GitHub Actions) reads them and sends alerts.
import { initializeApp } from 'https://www.gstatic.com/firebasejs/13.4.0/firebase-app.js';
import { getMessaging, getToken, deleteToken, isSupported } from 'https://www.gstatic.com/firebasejs/13.4.0/firebase-messaging.js';
import { getFirestore, doc, setDoc, deleteDoc, serverTimestamp } from 'https://www.gstatic.com/firebasejs/13.4.0/firebase-firestore.js';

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

export async function ready() { return !!VAPID_KEY && await isSupported(); }

// Register (or refresh) this device with its current settings.
export async function savePush(S) {
  if (!(await ready())) return false;
  const reg = await navigator.serviceWorker.ready;
  const token = await getToken(getMessaging(app), { vapidKey: VAPID_KEY, serviceWorkerRegistration: reg });
  if (!token) return false;
  const id = await sha(token);
  await setDoc(doc(db, 'subs', id), {
    token, on: !!S.on, lead: Number(S.lead) || 30,
    types: { ticket: !!S.types.ticket, match: !!S.types.match, goods: !!S.types.goods, fan: !!S.types.fan, event: !!S.types.event },
    updatedAt: serverTimestamp()
  });
  localStorage.setItem('t1push', id);
  return true;
}

export async function removePush() {
  const id = localStorage.getItem('t1push');
  try { if (id) await deleteDoc(doc(db, 'subs', id)); } catch (e) {}
  try { await deleteToken(getMessaging(app)); } catch (e) {}
  localStorage.removeItem('t1push');
}
