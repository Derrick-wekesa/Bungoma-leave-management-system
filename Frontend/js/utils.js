import { API_BASE_URL } from '/config.js';

export function qs(sel, root=document){ return root.querySelector(sel); }

async function readJsonSafe(res){ try { return await res.json(); } catch { return null; } }
async function readError(res){ const j = await readJsonSafe(res); if(j && (j.error||j.message)) return j.error||j.message; try { return await res.text(); } catch { return res.statusText; } }

export async function apiGet(path){
  const res = await fetch(`${API_BASE_URL}${path}`, { headers: { ...authHeader() } });
  const data = await readJsonSafe(res);
  if(!res.ok) throw new Error((data && (data.error||data.message)) || res.statusText);
  return data || {};
}
export async function apiPost(path, body){
  const res = await fetch(`${API_BASE_URL}${path}`, { method:'POST', headers: { 'Content-Type':'application/json', ...authHeader() }, body: JSON.stringify(body||{}) });
  const data = await readJsonSafe(res);
  if(!res.ok) throw new Error((data && (data.error||data.message)) || res.statusText);
  return data || {};
}
export async function apiPut(path, body){
  const res = await fetch(`${API_BASE_URL}${path}`, { method:'PUT', headers: { 'Content-Type':'application/json', ...authHeader() }, body: JSON.stringify(body||{}) });
  const data = await readJsonSafe(res);
  if(!res.ok) throw new Error((data && (data.error||data.message)) || res.statusText);
  return data || {};
}
export async function apiDelete(path){
  const res = await fetch(`${API_BASE_URL}${path}`, { method:'DELETE', headers: { ...authHeader() } });
  const data = await readJsonSafe(res);
  if(!res.ok) throw new Error((data && (data.error||data.message)) || res.statusText);
  return data || {};
}

export function authHeader(){
  try { const a = JSON.parse(localStorage.getItem('auth')||'null'); return a?.access_token ? { 'Authorization': `Bearer ${a.access_token}` } : {}; } catch { return {}; }
}


