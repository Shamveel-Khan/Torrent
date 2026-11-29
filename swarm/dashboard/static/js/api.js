export async function apiGet(url) {
  return request(url);
}

export async function apiPost(url, body = {}) {
  return request(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

async function request(url, options) {
  try {
    const res = await fetch(url, options);
    const data = await res.json().catch(() => null);
    if (!res.ok) throw new Error(data?.message || data?.error || `Request failed (${res.status})`);
    return data || {};
  } catch (error) {
    if (error instanceof TypeError) throw new Error("The local dashboard is unavailable. Check that the experiment server is running.");
    throw error;
  }
}
