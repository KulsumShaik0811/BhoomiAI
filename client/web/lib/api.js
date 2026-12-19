const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const ACCESS_KEY = "access_token";
const REFRESH_KEY = "refresh_token";

export const tokenStore = {
  get access() {
    return typeof window === "undefined" ? null : localStorage.getItem(ACCESS_KEY);
  },
  get refresh() {
    return typeof window === "undefined" ? null : localStorage.getItem(REFRESH_KEY);
  },
  set({ access_token, refresh_token }) {
    localStorage.setItem(ACCESS_KEY, access_token);
    localStorage.setItem(REFRESH_KEY, refresh_token);
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
  },
};

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

async function parseError(res) {
  try {
    const data = await res.json();
    if (typeof data.detail === "string") return data.detail;
    if (Array.isArray(data.detail)) return data.detail.map((d) => d.msg).join(", ");
  } catch {}
  return `Request failed (${res.status})`;
}

// Refresh once at a time even if several requests hit 401 together.
let refreshPromise = null;

async function refreshTokens() {
  if (!refreshPromise) {
    refreshPromise = (async () => {
      const refresh = tokenStore.refresh;
      if (!refresh) throw new ApiError("Not signed in", 401);
      const res = await fetch(`${API_URL}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refresh }),
      });
      if (!res.ok) {
        tokenStore.clear();
        throw new ApiError("Session expired", 401);
      }
      const data = await res.json();
      tokenStore.set(data);
      return data;
    })().finally(() => {
      refreshPromise = null;
    });
  }
  return refreshPromise;
}

/**
 * fetch wrapper: sends the access token, and on a 401 refreshes once and retries.
 * Pass a FormData body for image uploads (Content-Type is then set by the browser).
 * Use { as: "blob" } to download a file such as a soil photo.
 */
export async function apiFetch(path, options = {}, { auth = true, as = "json" } = {}) {
  const build = () => {
    const headers = new Headers(options.headers || {});
    const isForm = options.body instanceof FormData;
    if (options.body && !isForm && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    if (auth && tokenStore.access) {
      headers.set("Authorization", `Bearer ${tokenStore.access}`);
    }
    return fetch(`${API_URL}${path}`, { ...options, headers });
  };

  let res = await build();
  if (res.status === 401 && auth && tokenStore.refresh) {
    await refreshTokens();
    res = await build();
  }
  if (!res.ok) throw new ApiError(await parseError(res), res.status);
  if (res.status === 204) return null;
  return as === "blob" ? res.blob() : res.json();
}

export const authApi = {
  register: (body) =>
    apiFetch("/auth/register", { method: "POST", body: JSON.stringify(body) }, { auth: false }),
  login: (body) =>
    apiFetch("/auth/login", { method: "POST", body: JSON.stringify(body) }, { auth: false }),
  me: () => apiFetch("/auth/me"),
};

function previewForm(file, lab, fieldName, crop, explain, weather) {
  const form = new FormData();
  form.append("file", file);
  for (const [k, v] of Object.entries(lab)) form.append(k, String(v));
  if (fieldName) form.append("field_name", fieldName);
  if (crop) form.append("crop", crop);
  if (explain) form.append("explain", "true");
  if (weather) for (const k of ["temperature", "humidity", "rainfall"]) if (weather[k] != null) form.append(k, String(weather[k]));
  return form;
}

// Save a Blob (such as a PDF report) to the user's device.
export function downloadBlob(blob, fileName) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = fileName;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const soilApi = {
  // Kg, bags and cost of urea, DAP and MOP for a crop. Body: the six lab values, crop, area_acres, optional *_price.
  fertilizerPlan: (body) => apiFetch("/soil/fertilizer-plan", { method: "POST", body: JSON.stringify(body) }),
  createTest: (body) => apiFetch("/soil/tests", { method: "POST", body: JSON.stringify(body) }),
  listTests: (limit = 20) => apiFetch(`/soil/tests?limit=${limit}`),
  getAnalysis: (testId) => apiFetch(`/soil/tests/${testId}/analysis`),
  predict: (testId, crop) =>
    apiFetch(`/soil/tests/${testId}/predict${crop ? `?crop=${encodeURIComponent(crop)}` : ""}`),

  // Analysis without saving: photo + six lab values in, analysis + recommendations out.
  // explain: true adds the Grad-CAM heat map (not used by the app screens or the PDF).
  analyze: (file, lab, { fieldName, crop, explain = false, weather } = {}) =>
    apiFetch("/soil/analyze", { method: "POST", body: previewForm(file, lab, fieldName, crop, explain, weather) }),
  // Recent local weather for the crop model: { temperature, humidity, rainfall }. Coordinates are not stored.
  weather: (lat, lon) => apiFetch(`/soil/weather?lat=${lat}&lon=${lon}`),
  // PDF reports, returned as a Blob. One for an unsaved analysis, one for a saved test.
  reportPdf: (file, lab, { fieldName, crop, weather } = {}) =>
    apiFetch("/soil/report", { method: "POST", body: previewForm(file, lab, fieldName, crop, false, weather) }, { as: "blob" }),
  savedReportPdf: (testId, crop) =>
    apiFetch(`/soil/tests/${testId}/report${crop ? `?crop=${encodeURIComponent(crop)}` : ""}`, {}, { as: "blob" }),

  uploadImage: (file, { fieldName, soilTestId } = {}) => {
    const form = new FormData();
    form.append("file", file);
    if (fieldName) form.append("field_name", fieldName);
    if (soilTestId != null) form.append("soil_test_id", String(soilTestId));
    return apiFetch("/soil/images", { method: "POST", body: form });
  },
  listImages: (limit = 20) => apiFetch(`/soil/images?limit=${limit}`),

  // Images need the login token, so they are fetched as blobs, not used as plain <img src>.
  imageBlob: (id, variant = "processed") =>
    apiFetch(`/soil/images/${id}/file?variant=${variant}`, {}, { as: "blob" }),
};
