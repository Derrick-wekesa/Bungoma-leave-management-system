import { API_BASE_URL } from '/config.js';
import { apiPost, qs } from '/js/utils.js';

// Modal helpers
export function openModal(id){ const el = document.getElementById(id); if(el) el.classList.add('open'); }
export function closeModal(id){ const el = document.getElementById(id); if(el) el.classList.remove('open'); }

// Auth helpers
export function saveAuth(data){
  try { localStorage.setItem('auth', JSON.stringify(data)); } catch {}
  try { sessionStorage.setItem('auth', JSON.stringify(data)); } catch {}
}
export function loadAuth(){
  try { const l = localStorage.getItem('auth'); if(l) return JSON.parse(l); } catch {}
  try { const s = sessionStorage.getItem('auth'); if(s) return JSON.parse(s); } catch {}
  return null;
}
export function clearAuth(){
  try { localStorage.removeItem('auth'); } catch {}
  try { sessionStorage.removeItem('auth'); } catch {}
}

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
  if(r === 'system_admin' || r === 'system admin' || r === 'admin' || r === 'administrator'){
    location.href = '/pages/admin_users.html';
    return;
  }
  if(r === 'hr' || r === 'hr admin' || r === 'hr_admin'){
    location.href = '/pages/hr_admin.html';
    return;
  }
  if(r === 'department head' || r === 'department_head' || r === 'supervisor' || r === 'manager'){
    location.href = '/pages/department_head.html';
    return;
  }
  if(r === 'clerk'){
    location.href = '/pages/clerk_dashboard.html';
    return;
  }
  // default employee/dashboard
  location.href = '/pages/my_leaves.html';
}


