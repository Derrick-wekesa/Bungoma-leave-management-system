const token = localStorage.getItem("token");

async function fetchPendingLeaves() {
  try {
    const res = await fetch("/api/leave/pending", {
      headers: { Authorization: `Bearer ${token}` },
    });

    if (!res.ok) {
      if (res.status === 401) window.location.href = "/";
      throw new Error("Failed to fetch pending leaves");
    }

    const data = await res.json();
    const tbody = document.querySelector("#pending-leaves tbody");
    tbody.innerHTML = "";

    if (data.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" class="empty">No pending requests found.</td></tr>`;
      return;
    }

    data.forEach((leave) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${leave.applicant_name || "N/A"}</td>
        <td>${leave.leave_type}</td>
        <td>${leave.start_date}</td>
        <td>${leave.end_date}</td>
        <td>${leave.reason}</td>
        <td>${leave.status}</td>
        <td class="actions">
          <button class="btn small recommend" data-id="${leave.id}">Recommend</button>
          <button class="btn small reject danger" data-id="${leave.id}">Reject</button>
        </td>
      `;
      tbody.appendChild(tr);
    });
  } catch (err) {
    console.error(err);
  }
}

// Recommend a leave
document.addEventListener("click", async (e) => {
  if (e.target.classList.contains("recommend")) {
    const id = e.target.dataset.id;
    const res = await fetch(`/api/leave/recommend/${id}`, {
      method: "PUT",
      headers: { Authorization: `Bearer ${token}` },
    });
    if (res.ok) {
      alert("Leave recommended successfully");
      fetchPendingLeaves();
    } else {
      alert("Error recommending leave");
    }
  }

  // Reject a leave
  if (e.target.classList.contains("reject")) {
    const id = e.target.dataset.id;
    const comments = prompt("Enter reason for rejection:");
    if (!comments) return;
    const res = await fetch(`/api/leave/reject/${id}`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ comments }),
    });
    if (res.ok) {
      alert("Leave rejected successfully");
      fetchPendingLeaves();
    } else {
      alert("Error rejecting leave");
    }
  }
});

// Logout
document.getElementById("logout-btn").addEventListener("click", () => {
  try { localStorage.removeItem("auth"); } catch {}
  try { sessionStorage.removeItem("auth"); } catch {}
  try { localStorage.removeItem("token"); } catch {}
  window.location.href = "/";
});

// Load data on page load
fetchPendingLeaves();
