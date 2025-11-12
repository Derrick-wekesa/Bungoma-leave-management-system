import { API_BASE_URL } from '/config.js';
import { refreshAccessToken } from '/js/auth_guard.js';

export function qs(sel, root=document){ return root.querySelector(sel); }

async function readJsonSafe(res){ 
  try { 
    return await res.clone().json(); // Clone response to allow multiple reads
  } catch (e) { 
    console.warn('Failed to parse JSON response:', e);
    return null; 
  } 
}

async function readError(res){ 
  try {
    const j = await readJsonSafe(res);
    if(j && (j.error || j.message)) return j.error || j.message;
    const text = await res.clone().text();
    return text || res.statusText;
  } catch (e) {
    console.error('Error reading error response:', e);
    return res.statusText;
  }
}

function handleUnauthorized(){
  console.warn('Unauthorized after refresh, logging out...');
  try { localStorage.removeItem('auth'); } catch (e) { console.error('Error removing auth from localStorage:', e); }
  try { sessionStorage.removeItem('auth'); } catch (e) { console.error('Error removing auth from sessionStorage:', e); }
  try {
    if (window.location.pathname !== '/') {
      window.location.replace('/');
    }
  } catch (e) { console.error('Error redirecting to login:', e); }
}

function buildUrl(endpoint) {
  // Remove any leading slash to prevent double slashes
  const cleanEndpoint = endpoint.startsWith('/') ? endpoint.slice(1) : endpoint;
  // Ensure there's exactly one slash between base URL and endpoint
  return `${API_BASE_URL}${API_BASE_URL.endsWith('/') ? '' : '/'}${cleanEndpoint}`;
}

async function handleResponse(res) {
  if (!res.ok) {
    const error = await readError(res);
    const errorInfo = {
      status: res.status,
      statusText: res.statusText,
      url: res.url,
      error: error
    };
    console.error('API Error:', errorInfo);
    throw new Error(typeof error === 'string' ? error : JSON.stringify(error));
  }
  
  const data = await readJsonSafe(res);
  return data || {};
}

async function requestWithRefresh(url, options){
  let res = await fetch(url, options);
  if(res.status === 401){
    const ok = await refreshAccessToken();
    if(ok){
      const newOptions = { ...options, headers: { ...(options?.headers||{}), ...authHeader() } };
      res = await fetch(url, newOptions);
    }
    if(res.status === 401){
      handleUnauthorized();
    }
  }
  return res;
}

export async function apiGet(path) {
  const url = buildUrl(path);
  console.log('API GET:', url);
  
  const res = await requestWithRefresh(url, { 
    headers: { 
      'Content-Type': 'application/json',
      ...authHeader() 
    } 
  });
  
  return handleResponse(res);
}

export async function apiPost(path, body) {
  const url = buildUrl(path);
  console.log('API POST:', url, body);
  
  const res = await requestWithRefresh(url, { 
    method: 'POST', 
    headers: { 
      'Content-Type': 'application/json', 
      ...authHeader() 
    }, 
    body: JSON.stringify(body || {}) 
  });
  
  return handleResponse(res);
}

export async function apiPut(path, body) {
  const url = buildUrl(path);
  console.log('API PUT:', url, body);
  
  const res = await requestWithRefresh(url, { 
    method: 'PUT', 
    headers: { 
      'Content-Type': 'application/json', 
      ...authHeader() 
    }, 
    body: JSON.stringify(body || {}) 
  });
  
  return handleResponse(res);
}

export async function apiDelete(path) {
  const url = buildUrl(path);
  console.log('API DELETE:', url);
  
  const res = await requestWithRefresh(url, { 
    method: 'DELETE', 
    headers: { 
      'Content-Type': 'application/json',
      ...authHeader() 
    } 
  });
  
  return handleResponse(res);
}

export function authHeader(){
  try {
    const ls = localStorage.getItem('auth');
    if(ls){ const a = JSON.parse(ls); return a?.access_token ? { 'Authorization': `Bearer ${a.access_token}` } : {}; }
  } catch {}
  try {
    const ss = sessionStorage.getItem('auth');
    if(ss){ const a = JSON.parse(ss); return a?.access_token ? { 'Authorization': `Bearer ${a.access_token}` } : {}; }
  } catch {}
  return {};
}

// Optional helper to enforce auth on any page
export function ensureAuthenticated(){
  const headers = authHeader();
  if(!('Authorization' in headers)){
    try { location.href = '/'; } catch {}
    return false;
  }
  return true;
}
