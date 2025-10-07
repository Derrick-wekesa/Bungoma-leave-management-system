import { API_BASE_URL } from '/config.js';
import { apiPost, qs } from '/js/utils.js';

// Modal helpers
export function openModal(id){ const el = document.getElementById(id); if(el) el.classList.add('open'); }
export function closeModal(id){ const el = document.getElementById(id); if(el) el.classList.remove('open'); }

// Auth helpers
export function saveAuth(data){ localStorage.setItem('auth', JSON.stringify(data)); }
export function loadAuth(){ try { return JSON.parse(localStorage.getItem('auth')||'null'); } catch { return null; } }
export function clearAuth(){ localStorage.removeItem('auth'); }

export function bindAuthModals(){
  const loginBtn = qs('#btn-login');
  const registerBtn = qs('#btn-register');
  loginBtn?.addEventListener('click', ()=> openModal('login-modal'));
  registerBtn?.addEventListener('click', ()=> openModal('register-modal'));
  document.querySelectorAll('[data-close]')?.forEach(el=> el.addEventListener('click', ()=> el.closest('.modal')?.classList.remove('open')));

  const loginForm = qs('#login-form');
  loginForm?.addEventListener('submit', async (e)=>{
    e.preventDefault();
    const email = qs('#login-email').value.trim();
    const password = qs('#login-password').value;
    const res = await apiPost('/auth/login', { email, password });
    saveAuth(res);
    // Prefer role-based redirect if backend returns user role
    if(res?.user?.role){
      redirectByRole(res.user.role);
    } else {
      location.href = '/pages/dashboard.html';
    }
  });

  const regForm = qs('#register-form');
  regForm?.addEventListener('submit', async (e)=>{
    e.preventDefault();
    const name = qs('#reg-name').value.trim();
    const email = qs('#reg-email').value.trim();
    const password = qs('#reg-password').value;
    const role = qs('#reg-role').value;
    await apiPost('/auth/register', { name, email, password, role });
    closeModal('register-modal');
    openModal('login-modal');
  });
}

// Programmatic login for production login page
export async function loginUser(email, password){
  const res = await apiPost('/auth/login', { email, password });
  saveAuth(res);
  return res;
}

export function redirectByRole(role){
  const r = String(role || '').toLowerCase();
  if(r === 'hr' || r === 'admin' || r === 'administrator' || r === 'hr admin' || r === 'hr_admin'){
    location.href = '/pages/manage_leaves.html';
    return;
  }
  if(r === 'department head' || r === 'department_head' || r === 'supervisor' || r === 'manager'){
    location.href = '/pages/department_head.html';
    return;
  }
  if(r === 'clerk'){
    location.href = '/pages/dashboard.html';
    return;
  }
  // default employee/dashboard
  location.href = '/pages/dashboard.html';
}


