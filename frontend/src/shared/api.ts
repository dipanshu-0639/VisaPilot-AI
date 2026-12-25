export type Trip = {
  id: string;
  destination: string;
  arrival: string | null;
  departure: string | null;
  status: string;
};

export async function api(
  path: string,
  token = "",
  body?: object,
  method = body ? "POST" : "GET",
  pdf = false,
) {
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = "Bearer " + token;
  if (body && !(body instanceof FormData))
    headers["Content-Type"] = "application/json";
  const r = await fetch("/api/v1/" + path, {
    method,
    headers,
    body: body instanceof FormData ? body : JSON.stringify(body),
  });
  if (!r.ok) {
    if (r.status === 401 && token) window.dispatchEvent(new Event("expired"));
    const detail = (await r.json().catch(() => ({}))).detail;
    throw Error(
      typeof detail === "string"
        ? detail
        : "Request failed (" + r.status + "). Check FastAPI on port 8000.",
    );
  }
  return pdf ? r.blob() : r.json();
}

export type Api = typeof api;
