// Simple auth/session guard for all pages
// Place this file at: Frontend/js/auth_guard.js
import { API_BASE_URL } from '/config.js';

export function getAuth(){
  try { const ls = localStorage.getItem('auth'); if(ls) return JSON.parse(ls); } catch {}
  try { const ss = sessionStorage.getItem('auth'); if(ss) return JSON.parse(ss); } catch {}
  return null;
}

function base64UrlDecode(input){
  try{
    const pad = (s)=> s + '==='.slice((s.length + 3) % 4);
    const b64 = pad(input.replace(/-/g, '+').replace(/_/g, '/'));
    const str = atob(b64);
    return decodeURIComponent(str.split('').map(c => '%' + ('00' + c.charCodeAt(0).toString(16)).slice(-2)).join(''));
  }catch{ return null; }
}

export function parseJwt(token){
  try{
    const parts = String(token||'').split('.');
    if(parts.length !== 3) return null;
    const payload = base64UrlDecode(parts[1]);
    return payload ? JSON.parse(payload) : null;
  }catch{ return null; }
}

export function isTokenExpired(token){
  const payload = parseJwt(token);
  if(!payload || typeof payload.exp !== 'number') return true; // invalid tokens are treated as expired
  const now = Math.floor(Date.now() / 1000);
  return payload.exp <= now;
}

export function normalizeRole(role){
  return String(role || '').trim().toLowerCase().replace(/\s+/g, '_');
}

export function hasValidToken(){
  const auth = getAuth();
  const token = auth?.access_token;
  if(!token) return false;
  return !isTokenExpired(token);
}

function saveAuth(a){ try { localStorage.setItem('auth', JSON.stringify(a)); sessionStorage.setItem('auth', JSON.stringify(a)); } catch {} }

export async function refreshAccessToken(){
  try{
    const a = getAuth();
    const rt = a?.refresh_token;
    if(!rt) return false;
    const res = await fetch(`${API_BASE_URL}/auth/refresh`, { method:'POST', headers:{ 'Authorization': `Bearer ${rt}` } });
    if(!res.ok) return false;
    const j = await res.json().catch(()=>null);
    if(j?.access_token){ const next = { ...(a||{}), access_token: j.access_token }; saveAuth(next); return true; }
    return false;
  }catch{ return false; }
}

// Usage: await requireAuth({ roles: ['system_admin','admin','administrator'], redirectTo: '/' })
export async function requireAuth({ roles = null, redirectTo = '/' } = {}){
  const auth = getAuth();
  const token = auth?.access_token;
  const hasToken = !!token && !isTokenExpired(token);
  let ok = hasToken;
  if(!ok){
    ok = await refreshAccessToken();
  }
  if(!ok){
    try { location.href = redirectTo; } catch {}
    return false;
  }
  const fresh = getAuth();
  if(Array.isArray(roles) && roles.length){
    const userRole = normalizeRole(fresh?.user?.role);
    const allowed = roles.map(normalizeRole);
    if(!allowed.includes(userRole)){
      try { location.href = redirectTo; } catch {}
      return false;
    }
  }
  return true;
}

function secondsToExpiry(token){
  const payload = parseJwt(token);
  if(!payload || typeof payload.exp !== 'number') return 999999;
  const now = Math.floor(Date.now()/1000);
  return payload.exp - now;
}

export async function ensureSession({ minTtlSec = 60 } = {}){
  const a = getAuth();
  const at = a?.access_token;
  const rt = a?.refresh_token;
  if(!rt) return true;
  if(!at) return !!(await refreshAccessToken());
  const ttl = secondsToExpiry(at);
  if(ttl <= 0 || ttl < minTtlSec){
    const ok = await refreshAccessToken();
    return !!ok;
  }
  return true;
}

let __sessionInit = false;
async function __initSession(){
  if(__sessionInit) return;
  __sessionInit = true;
  try{ await ensureSession({ minTtlSec: 60 }); }catch{}
  const onFocus = async ()=>{ try{ await ensureSession({ minTtlSec: 120 }); }catch{} };
  try{ window.addEventListener('focus', onFocus); }catch{}
  try{ document.addEventListener('visibilitychange', ()=>{ if(document.visibilityState==='visible'){ onFocus(); } }); }catch{}
}

try{ __initSession(); }catch{}
