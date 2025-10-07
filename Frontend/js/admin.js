import { API_BASE_URL } from '/config.js';

function getAuth(){ try { return JSON.parse(localStorage.getItem('auth')||'null'); } catch { return null; } }
function authHeader(){ const a = getAuth(); return a?.access_token ? { 'Authorization': `Bearer ${a.access_token}` } : {}; }
function requireClerk(){
  const a = getAuth();
  const role = String(a?.user?.role || '').toLowerCase();
  if(!a?.access_token || role !== 'clerk'){
    location.href = '/';
    return false;
  }
  return true;
}

async function readJsonSafe(res){ try { return await res.json(); } catch { return null; } }
async function apiGet(path){ const res = await fetch(`${API_BASE_URL}${path}`, { headers: { ...authHeader() } }); const j = await readJsonSafe(res); if(!res.ok) throw new Error((j&& (j.error||j.message)) || res.statusText); return j || {}; }
async function apiPut(path, body){ const res = await fetch(`${API_BASE_URL}${path}`, { method:'PUT', headers: { 'Content-Type':'application/json', ...authHeader() }, body: JSON.stringify(body||{}) }); const j = await readJsonSafe(res); if(!res.ok) throw new Error((j&& (j.error||j.message)) || res.statusText); return j || {}; }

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
    return `<tr>
      <td data-label="Employee">${emp}</td>
      <td data-label="Leave Type">${type}</td>
      <td data-label="Start Date">${start}</td>
      <td data-label="End Date">${end}</td>
      <td data-label="Status"><span class="status ${String(status).toLowerCase()}">${status}</span></td>
      <td data-label="Actions" class="actions">
        ${status === 'Pending' ? `
          <button class="btn inline approve" data-action="approve" data-id="${r.id}">Approve</button>
          <button class="btn inline reject" data-action="reject" data-id="${r.id}">Reject</button>
        ` : ''}
      </td>
    </tr>`;
  }).join('');
  tbody.innerHTML = html;
}

async function loadRequests(){
  const rows = await apiGet('/leave/all');
  renderRows(rows);
}

async function handleAction(e){
  const btn = e.target.closest('button[data-action]');
  if(!btn) return;
  const id = btn.getAttribute('data-id');
  const action = btn.getAttribute('data-action');
  try{
    if(action === 'approve'){
      await apiPut(`/leave/hr_approve/${id}`, { comments: 'Approved by HR/Admin' });
      alert(`Request #${id} approved.`);
    } else if(action === 'reject'){
      const comments = prompt('Rejection reason:');
      if(!comments) return;
      await apiPut(`/leave/reject/${id}`, { comments });
      alert(`Request #${id} rejected.`);
    }
    await loadRequests();
  }catch(ex){
    alert(ex.message || 'Action failed');
  }
}

function setupLogout(){
  const logout = document.getElementById('logout-btn');
  logout?.addEventListener('click', ()=>{ localStorage.removeItem('auth'); location.href = '/'; });
}

// Init
document.addEventListener('DOMContentLoaded', async ()=>{
  if(!requireClerk()) return;
  setupLogout();
  document.addEventListener('click', handleAction);
  try{ await loadRequests(); } catch(ex){ alert(ex.message || 'Failed to load'); }
});


