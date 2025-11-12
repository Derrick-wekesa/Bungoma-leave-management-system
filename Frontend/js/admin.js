import { apiGet, apiPut } from '/js/utils.js';
import { requireAuth, getAuth } from '/js/auth_guard.js';

let allRequests = [];
let activeFilter = 'all';
let searchTerm = '';
let leaveStatus = { on_leave: [], not_on_leave: [] };
let leaveStatusSearch = '';
let currentRole = '';

function roleKey(){ return norm(currentRole); }
function isHR(){ const r = roleKey(); return r === 'hr' || r === 'hr_admin' || r === 'hr admin'; }
function isClerk(){ return roleKey() === 'clerk'; }

function norm(v){ return String(v||'').trim().toLowerCase(); }
function statusKey(s){ const x = norm(s); if(x.includes('approve')) return 'approved'; if(x.includes('reject')) return 'rejected'; return 'pending'; }

function computeCounts(list){ const c={ all:list.length, pending:0, approved:0, rejected:0 }; for(const r of list){ c[statusKey(r.status)]++; } return c; }
function updateCounts(){
  const c = computeCounts(allRequests);
  const a = document.getElementById('count-all');
  const p = document.getElementById('count-pending');
  const ap = document.getElementById('count-approved');
  const r = document.getElementById('count-rejected');
  if(a) a.textContent = c.all;
  if(p) p.textContent = c.pending;
  if(ap) ap.textContent = c.approved;
  if(r) r.textContent = c.rejected;
}

function renderRows(rows){
  const tbody = document.getElementById('requests-tbody');
  if(!tbody) return;
  if(!rows.length){ tbody.innerHTML = '<tr><td colspan="6" class="muted">No requests</td></tr>'; return; }
  const html = rows.map(r=>{
    const emp = r.applicant_name || r.applicant_id || '—';
    const type = r.leave_type || r.leave_type_id || '—';
    const start = r.start_date || '—';
    const end = r.end_date || '—';
    const status = r.status || '—';
    const sk = statusKey(status);
    const stLower = String(status).trim().toLowerCase();
    const showHrActions = isHR() && stLower === 'pending';
    const showClerkActions = isClerk() && (stLower === 'pending' || stLower === 'recommended');
    let actionsHtml = '';
    if(showHrActions){
      actionsHtml = `
        <button class="btn-approve" data-action="recommend-approve" data-id="${r.id}">Recommend</button>
        <button class="btn-reject" data-action="recommend-reject" data-id="${r.id}">Reject</button>
      `;
    } else if(showClerkActions){
      actionsHtml = `
        <button class="btn-approve" data-action="approve" data-id="${r.id}">Approve</button>
        <button class="btn-reject" data-action="reject" data-id="${r.id}">Reject</button>
      `;
    }
    return `<tr>
      <td data-label="Employee">${emp}</td>
      <td data-label="Leave Type">${type}</td>
      <td data-label="Start Date">${start}</td>
      <td data-label="End Date">${end}</td>
      <td data-label="Status"><span class="status ${String(status).toLowerCase()}">${status}</span></td>
      <td data-label="Actions" class="actions">
        ${actionsHtml}
      </td>
    </tr>`;
  }).join('');
  tbody.innerHTML = html;
}

function filteredRows(){
  let rows = allRequests;
  if(activeFilter !== 'all') rows = rows.filter(r => statusKey(r.status) === activeFilter);
  if(searchTerm){
    const t = norm(searchTerm);
    rows = rows.filter(r=>{
      const hay = [r.applicant_name, r.applicant_id, r.department, r.department_name, r.leave_type, r.leave_type_id, r.status].map(norm).join(' ');
      return hay.includes(t);
    });
  }
  return rows;
}

function applyFilters(){
  renderRows(filteredRows());
}

async function loadRequests(){
  const rows = await apiGet('/leave/all');
  allRequests = Array.isArray(rows) ? rows : [];
  updateCounts();
  applyFilters();
}

// ---------- Employees Leave Status ----------
function renderLeaveStatus(){
  const onT = document.getElementById('on-leave-tbody');
  const offT = document.getElementById('off-leave-tbody');
  const onC = document.getElementById('on-leave-count');
  const offC = document.getElementById('off-leave-count');
  if(!onT || !offT) return; // section not present

  const term = String(leaveStatusSearch||'').trim().toLowerCase();
  const on = !term ? leaveStatus.on_leave : leaveStatus.on_leave.filter(r=>{
    return [r.employee_name, r.department, r.leave_type].map(v=>String(v||'').toLowerCase()).join(' ').includes(term);
  });
  const off = !term ? leaveStatus.not_on_leave : leaveStatus.not_on_leave.filter(r=>{
    return [r.employee_name, r.department].map(v=>String(v||'').toLowerCase()).join(' ').includes(term);
  });

  if(onC) onC.textContent = on.length;
  if(offC) offC.textContent = off.length;

  onT.innerHTML = on.length ? on.map(r=>`
    <tr>
      <td>${r.employee_name || '—'}</td>
      <td>${r.department || '—'}</td>
      <td>${r.leave_type || '—'}</td>
      <td>${r.start_date || '—'}</td>
      <td>${r.end_date || '—'}</td>
    </tr>
  `).join('') : '<tr><td colspan="5" class="muted">No employees currently on leave.</td></tr>';

  offT.innerHTML = off.length ? off.map(r=>`
    <tr>
      <td>${r.employee_name || '—'}</td>
      <td>${r.department || '—'}</td>
    </tr>
  `).join('') : '<tr><td colspan="2" class="muted">Everyone is on leave today, or no employees found.</td></tr>';
}

async function loadLeaveStatus(){
  try{
    const data = await apiGet('/employees/leave-status');
    leaveStatus = {
      on_leave: Array.isArray(data?.on_leave) ? data.on_leave : [],
      not_on_leave: Array.isArray(data?.not_on_leave) ? data.not_on_leave : [],
    };
    renderLeaveStatus();
  }catch(ex){
    const onT = document.getElementById('on-leave-tbody');
    const offT = document.getElementById('off-leave-tbody');
    if(onT) onT.innerHTML = `<tr><td colspan="5" class="muted">${ex.message || 'Failed to load'}</td></tr>`;
    if(offT) offT.innerHTML = `<tr><td colspan="2" class="muted">${ex.message || 'Failed to load'}</td></tr>`;
  }
}

function bindGlobalSearch(){
  const input = document.getElementById('global-search');
  if(!input) return;
  input.addEventListener('input', (e)=>{
    const val = e.target.value || '';
    // apply to both sections
    searchTerm = val;
    leaveStatusSearch = val;
    applyFilters();
    renderLeaveStatus();
  });
}

async function handleAction(e){
  const btn = e.target.closest('button[data-action]');
  if(!btn) return;
  const id = btn.getAttribute('data-id');
  const action = btn.getAttribute('data-action');
  try{
    if(action === 'approve'){
      // Clerk final approval
      await apiPut(`/leave/clerk_approve/${id}`, { comments: 'Approved by Clerk' });
      alert(`Request #${id} approved by Clerk.`);
    } else if(action === 'reject'){
      if(window.openRejectModal){
        window.openRejectModal(id);
        return;
      }
      const comments = prompt('Rejection reason:');
      if(!comments) return;
      await apiPut(`/leave/reject/${id}`, { comments });
      alert(`Request #${id} rejected by Clerk.`);
    } else if(action === 'recommend-approve'){
      if(window.openHrActionModal){ window.openHrActionModal('approve', id); return; }
      const comments = prompt('Recommendation comments (optional):') || '';
      await apiPut(`/leave/hr_recommend/${id}`, { decision: 'approve', comments });
      alert(`Request #${id} recommended for approval by HR.`);
    } else if(action === 'recommend-reject'){
      if(window.openHrActionModal){ window.openHrActionModal('reject', id); return; }
      const comments = prompt('Recommendation comments (optional):') || '';
      await apiPut(`/leave/hr_recommend/${id}`, { decision: 'reject', comments });
      alert(`Request #${id} recommended for rejection by HR.`);
    }
    await loadRequests();
  }catch(ex){
    alert(ex.message || 'Action failed');
  }
}

function setupLogout(){
  const logout1 = document.getElementById('logout-btn');
  const logout2 = document.getElementById('logout-btn-bottom');
  const logoutTop = document.getElementById('logout-btn-top');
  const handler = ()=>{ localStorage.removeItem('auth'); location.href = '/'; };
  logout1?.addEventListener('click', handler);
  logout2?.addEventListener('click', handler);
  logoutTop?.addEventListener('click', handler);
}

function setSidebarUser(){
  try{
    const el = document.getElementById('sidebar-username');
    if(!el) return;
    const auth = getAuth();
    const name = auth?.user?.name || 'HR Admin';
    el.textContent = name;
  }catch{}
}

function bindFilters(){
  const cards = document.querySelectorAll('.summary-card');
  cards.forEach(card=>{
    card.addEventListener('click', ()=>{
      cards.forEach(c=> c.classList.remove('active'));
      card.classList.add('active');
      activeFilter = card.getAttribute('data-filter') || 'all';
      applyFilters();
    });
  });
  const search = document.getElementById('search-input');
  if(search){
    search.addEventListener('input', (e)=>{
      searchTerm = e.target.value || '';
      applyFilters();
    });
  }
}

// Init
document.addEventListener('DOMContentLoaded', async ()=>{
  if(!(await requireAuth({ roles: ['hr','hr_admin','hr admin','clerk','admin','administrator','system_admin'], redirectTo: '/' }))) return;
  // Expose refresh for external UI modules
  window.refreshRequests = loadRequests;
  window.addEventListener('requests:refresh', async ()=>{ try{ await loadRequests(); await loadLeaveStatus(); }catch{} });
  setupLogout();
  setSidebarUser();
  try{ currentRole = getAuth()?.user?.role || ''; }catch{}
  document.addEventListener('click', handleAction);
  bindFilters();
  bindGlobalSearch();
  try{ await loadRequests(); await loadLeaveStatus(); } catch(ex){ alert(ex.message || 'Failed to load'); }
});



