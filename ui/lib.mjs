// SI Beads Manager - shared UI helpers.
//
// Imported by the UI bundle (index.mjs). All traffic goes to the Kiro Crew
// gateway's own in-process route registry at /api/apps/si-crewapp-beads-manager/*
// with the dashboard session cookie; the UI and the API are served by the same
// gateway, so a plain same-origin fetch is all that is needed - no host SDK.

const APP = "si-crewapp-beads-manager"

export const apiPath = (p) => `/api/apps/${APP}/${p}`

export async function http(method, path, body) {
  const res = await fetch(apiPath(path), {
    method,
    headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })
  let data = null
  try {
    data = await res.json()
  } catch {
    /* non-JSON response */
  }
  if (!res.ok) {
    const msg = (data && (data.error || data.detail)) || `request failed: HTTP ${res.status}`
    const err = new Error(msg)
    err.status = res.status
    err.data = data
    throw err
  }
  return data
}

// -- reads ---------------------------------------------------------------
export const getBeads = () => http("GET", "beads")
export const getIntake = (owner, repo) => {
  const q = owner && repo ? `?owner=${encodeURIComponent(owner)}&repo=${encodeURIComponent(repo)}` : ""
  return http("GET", `intake${q}`)
}
export const getLearnings = (q, product) => {
  const params = new URLSearchParams()
  if (q) params.set("q", q)
  if (product) params.set("product", product)
  const s = params.toString()
  return http("GET", `learnings${s ? `?${s}` : ""}`)
}
export const getHealth = () => http("GET", "health")
export const getConfig = () => http("GET", "config")

// -- actions -------------------------------------------------------------
export const createBead = (fields) => http("POST", "beads", fields)
export const syncStore = (direction = "push") => http("POST", "sync", { direction })
export const claimNext = (owner = "operator") => http("POST", "claim", { owner })
export const heartbeat = (beadId, owner = "operator") => http("POST", "heartbeat", { bead_id: beadId, owner })
export const completeBead = (fields) => http("POST", "complete", fields)
export const approveBead = (beadId, approved = true) => http("POST", "approve", { bead_id: beadId, approved })
export const saveConfig = (fields) => http("POST", "config", fields)
