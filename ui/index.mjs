// SI Beads Manager - dashboard page bundle.
//
// Hand-written ESM (no build step): the Kiro Crew host loads this module and
// renders the default-exported component. React and lucide-react are injected
// by the host on window.__kirocrew_modules before the import.
//
// This is the machine work ledger: watch the ready frontier, claim work with a
// lease, and close beads only when the hard gate passes (PR merged + CI green +
// human approval). Tabs: Beads (frontier + claim/complete), Intake (Issue Radar
// -> beads), Learnings (cross-product decisions/lessons), Settings (toolchain).
// The whole UI degrades gracefully when the toolchain (bd + Dolt) is off.

import {
  getBeads,
  createBead,
  syncStore,
  claimNext,
  heartbeat,
  completeBead,
  approveBead,
  getIntake,
  getLearnings,
  getHealth,
  getConfig,
  saveConfig,
} from "./lib.mjs"

const React = window.__kirocrew_modules.react
const { useState, useEffect, useCallback, useMemo } = React
const h = React.createElement
const {
  Layers,
  RefreshCw,
  CircleCheck,
  CircleAlert,
  LoaderCircle,
  GitBranch,
  Boxes,
  Zap,
  HeartPulse,
  ShieldCheck,
  ListChecks,
  Search,
  Settings,
  Server,
  Cpu,
  BookOpen,
  Link,
} = window.__kirocrew_modules["lucide-react"]

const MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

// status -> chip tone + icon
const STATUS = {
  open: { label: "OPEN", tone: "dim", icon: Boxes },
  claimed: { label: "CLAIMED", tone: "info", icon: HeartPulse },
  done: { label: "DONE", tone: "ok", icon: CircleCheck },
}

const TONE = {
  ok: { c: "rgba(77,255,166,.5)", bg: "rgba(77,255,166,.12)", t: "#7dffbe" },
  info: { c: "rgba(55,224,255,.5)", bg: "rgba(55,224,255,.12)", t: "#8ef3ff" },
  crew: { c: "rgba(255,92,225,.5)", bg: "rgba(255,92,225,.12)", t: "#ff9deb" },
  warn: { c: "rgba(255,191,63,.5)", bg: "rgba(255,191,63,.12)", t: "#ffd98a" },
  dim: { c: "rgba(143,160,176,.4)", bg: "rgba(143,160,176,.08)", t: "#9fb0c0" },
}

const BM_CSS = `
@keyframes bm-fade-up { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }
@keyframes bm-cursor { 0%,49% { opacity: 1; } 50%,100% { opacity: 0; } }
@keyframes bm-flicker { 0%,100% { opacity: 1; } 50% { opacity: .965; } }
@keyframes bm-beam { 0% { top: -22%; } 100% { top: 122%; } }
.bm-root { position: relative; min-height: 100vh; padding: 26px 30px 52px;
  background-color: #04060a;
  background-image:
    radial-gradient(1000px 520px at 18% -8%, rgba(77,255,166,.10), transparent 62%),
    radial-gradient(820px 460px at 92% 4%, rgba(55,224,255,.09), transparent 62%),
    linear-gradient(rgba(77,255,166,.05) 1px, transparent 1px),
    linear-gradient(90deg, rgba(77,255,166,.05) 1px, transparent 1px);
  background-size: auto, auto, 40px 40px, 40px 40px; color: #cfe9dd; font-family: ${MONO};
  letter-spacing: .02em; animation: bm-flicker 6s steps(1) infinite; }
.bm-crt-scanlines { position: fixed; inset: 0; z-index: 9998; pointer-events: none;
  background: repeating-linear-gradient(to bottom, rgba(0,0,0,0) 0, rgba(0,0,0,0) 2px, rgba(0,0,0,.22) 3px, rgba(0,0,0,.22) 4px);
  mix-blend-mode: multiply; }
.bm-crt-vignette { position: fixed; inset: 0; z-index: 9997; pointer-events: none; box-shadow: inset 0 0 130px 24px rgba(0,0,0,.88); }
.bm-crt-beam { position: fixed; left: 0; right: 0; top: -22%; height: 150px; z-index: 9996; pointer-events: none;
  background: linear-gradient(to bottom, transparent, rgba(77,255,166,.06), transparent); animation: bm-beam 8s linear infinite; }
.bm-term { border: 1px solid rgba(77,255,166,.25); border-radius: 4px; padding: 9px 14px; background: rgba(3,7,6,.6);
  font-size: 12px; color: #4dffa6; letter-spacing: .04em; text-shadow: 0 0 8px rgba(77,255,166,.4); }
.bm-cursor { display: inline-block; width: 8px; height: 14px; background: #4dffa6; margin-left: 4px; vertical-align: -2px;
  box-shadow: 0 0 8px rgba(77,255,166,.8); animation: bm-cursor 1.1s steps(1) infinite; }
.bm-card { position: relative; background: rgba(6,12,10,.74); border: 1px solid rgba(77,255,166,.22); border-radius: 4px;
  padding: 16px 18px; margin-top: 16px; backdrop-filter: blur(4px);
  box-shadow: 0 0 0 1px rgba(0,0,0,.4), inset 0 0 22px rgba(77,255,166,.06); }
.bm-card::before { content: ""; position: absolute; left: 0; right: 0; top: 0; height: 2px;
  background: linear-gradient(90deg, rgba(77,255,166,.6), transparent 60%); }
.bm-card-head { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; font-size: 12px; letter-spacing: .14em;
  text-transform: uppercase; color: #4dffa6; text-shadow: 0 0 8px rgba(77,255,166,.5); }
.bm-brk { color: rgba(77,255,166,.7); }
.bm-input { background: rgba(3,7,6,.85); border: 1px solid rgba(77,255,166,.3); border-radius: 3px; color: #cfe9dd;
  padding: 9px 11px; font-family: ${MONO}; font-size: 13px; outline: none; }
.bm-input:focus { border-color: rgba(77,255,166,.85); box-shadow: 0 0 0 3px rgba(77,255,166,.16); }
.bm-input::placeholder { color: #4d6a5c; }
.bm-btn { display: inline-flex; align-items: center; gap: 7px; cursor: pointer; background: rgba(77,255,166,.10);
  border: 1px solid rgba(77,255,166,.45); color: #eafff4; border-radius: 3px; padding: 8px 13px; font-family: ${MONO};
  font-size: 12px; font-weight: 600; letter-spacing: .04em; text-transform: uppercase; transition: box-shadow .2s, filter .2s, background .2s; }
.bm-btn:hover:not(:disabled) { box-shadow: 0 0 16px rgba(77,255,166,.5); filter: brightness(1.12); background: rgba(77,255,166,.18); }
.bm-btn:disabled { opacity: .4; cursor: not-allowed; }
.bm-btn-ghost { background: transparent; border-color: rgba(230,237,243,.2); color: #b8c9c0; }
.bm-btn-ghost:hover:not(:disabled) { box-shadow: 0 0 12px rgba(77,255,166,.25); border-color: rgba(77,255,166,.5); }
.bm-chip { display: inline-flex; align-items: center; gap: 5px; font-size: 11px; font-weight: 600; padding: 3px 9px;
  border-radius: 3px; border: 1px solid; letter-spacing: .03em; }
.bm-mono { font-family: ${MONO}; font-size: 12px; color: #a9c7b8; }
.bm-row { display: grid; grid-template-columns: 90px 1.6fr 1.1fr 90px 70px 1.3fr; gap: 12px; align-items: center;
  padding: 10px 8px; border-bottom: 1px dashed rgba(77,255,166,.12); }
.bm-row-head { font-size: 11px; text-transform: uppercase; letter-spacing: .12em; color: #4d6a5c;
  border-bottom: 1px solid rgba(77,255,166,.25); }
.bm-strip { display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px; margin-top: 16px; }
.bm-tile { position: relative; border: 1px solid; border-radius: 4px; padding: 11px 12px; background: rgba(6,12,10,.6); }
.bm-tile-num { font-size: 24px; font-weight: 700; line-height: 1; }
.bm-tile-lbl { font-size: 10px; text-transform: uppercase; letter-spacing: .12em; margin-top: 6px; opacity: .8; }
.bm-tabs { display: flex; gap: 8px; margin-top: 16px; flex-wrap: wrap; }
.bm-tab { display: inline-flex; align-items: center; gap: 7px; cursor: pointer; background: transparent;
  border: 1px solid rgba(230,237,243,.18); color: #b8c9c0; border-radius: 3px; padding: 8px 13px; font-family: ${MONO};
  font-size: 12px; text-transform: uppercase; letter-spacing: .06em; }
.bm-tab.on { border-color: rgba(77,255,166,.6); color: #eafff4; background: rgba(77,255,166,.10); box-shadow: 0 0 14px rgba(77,255,166,.25); }
.bm-banner { display: flex; align-items: center; gap: 10px; padding: 12px 16px; margin-top: 14px; border-radius: 4px;
  border: 1px solid rgba(255,191,63,.4); background: rgba(255,191,63,.10); color: #ffd98a; font-size: 13px; }
.bm-banner.ok { border-color: rgba(77,255,166,.4); background: rgba(77,255,166,.08); color: #7dffbe; }
.bm-fade-up { animation: bm-fade-up .5s cubic-bezier(.22,1,.36,1) both; }
.bm-grid2 { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; }
.bm-field-lbl { font-size: 10px; text-transform: uppercase; letter-spacing: .1em; color: #4d6a5c; margin: 0 0 4px; }
@media (prefers-reduced-motion: reduce) {
  .bm-root, .bm-crt-beam, .bm-cursor { animation: none !important; }
  .bm-crt-beam { display: none; }
  .bm-fade-up { animation: none !important; }
}
`

function BmStyles() {
  return h("style", null, BM_CSS)
}

function Chip({ tone, children }) {
  const s = TONE[tone] || TONE.dim
  return h("span", { className: "bm-chip", style: { color: s.t, borderColor: s.c, background: s.bg } }, children)
}

function StatusChip({ status, ready }) {
  if (ready) return h(Chip, { tone: "crew" }, h(Zap, { size: 11 }), "READY")
  const conf = STATUS[status] || { label: String(status).toUpperCase(), tone: "dim", icon: Boxes }
  const s = TONE[conf.tone]
  const Icon = conf.icon
  return h("span", { className: "bm-chip", style: { color: s.t, borderColor: s.c, background: s.bg } }, h(Icon, { size: 11 }), conf.label)
}

function CardHead({ icon: Icon, title, right }) {
  return h(
    "div",
    { className: "bm-card-head" },
    h(Icon, { size: 15 }),
    h("span", { className: "bm-brk" }, "["),
    h("span", null, title),
    h("span", { className: "bm-brk" }, "]"),
    h("span", { style: { flex: 1 } }),
    right
  )
}

function Field({ label, ...props }) {
  return h(
    "label",
    { style: { display: "block" } },
    h("div", { className: "bm-field-lbl" }, label),
    h("input", { className: "bm-input", style: { width: "100%" }, ...props })
  )
}

export default function BeadsManagerApp() {
  const [tab, setTab] = useState("beads")
  const [data, setData] = useState(null)
  const [flash, setFlash] = useState("")
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)

  // create form
  const [c, setC] = useState({ title: "", repo: "", product: "", issue_url: "", priority: "p2" })
  // complete form
  const [complete, setComplete] = useState({ bead_id: "", pr_url: "", test_evidence: "", approved: true })

  // intake
  const [iq, setIq] = useState({ owner: "", repo: "" })
  const [intake, setIntake] = useState(null)

  // learnings
  const [lq, setLq] = useState("")
  const [learnings, setLearnings] = useState(null)

  // settings
  const [cfg, setCfg] = useState(null)

  // health
  const [health, setHealth] = useState(null)

  const loadHealth = useCallback(async () => {
    try {
      setHealth(await getHealth())
    } catch {
      setHealth(null)
    }
  }, [])

  const loadBeads = useCallback(async () => {
    try {
      setData(await getBeads())
    } catch (e) {
      setError(e.message || String(e))
    }
  }, [])

  useEffect(() => {
    loadBeads()
    getConfig().then(setCfg).catch(() => {})
    loadHealth()
  }, [loadBeads, loadHealth])

  const tc = data && data.toolchain
  const beads = (data && data.beads) || []
  const readyIds = useMemo(() => new Set(((data && data.ready) || []).map((b) => String(b.id))), [data])
  const readyBeads = (data && data.ready) || []

  const counts = useMemo(() => {
    const c = { open: 0, claimed: 0, done: 0 }
    for (const b of beads) if (c[b.status] !== undefined) c[b.status] += 1
    return { ...c, ready: readyBeads.length, total: beads.length }
  }, [beads, readyBeads])

  const run = useCallback(
    async (fn, okMsg) => {
      setBusy(true)
      setError("")
      setFlash("")
      try {
        const r = await fn()
        setFlash(okMsg || (r && r.flash) || "done")
        await loadBeads()
        return r
      } catch (e) {
        setError(e.message || String(e))
      } finally {
        setBusy(false)
      }
    },
    [loadBeads]
  )

  const onCreate = () =>
    run(
      () => createBead({ ...c }),
      `created bead for "${c.title || "(untitled)"}"`
    ).then(() => {
      if (!(error)) setC({ title: "", repo: "", product: "", issue_url: "", priority: "p2" })
    })

  const onSync = (dir) => run(() => syncStore(dir), `sync ${dir} ok`)
  const onClaim = () =>
    run(
      () =>
        claimNext("operator").then((r) => {
          if (r.empty) throw new Error("ready frontier is empty - nothing to claim")
          setComplete((s) => ({ ...s, bead_id: r.bead.id }))
          return r
        }),
      (r) => (r.empty ? "" : `claimed ${r.bead.id} -> ${r.task && r.task.title}`)
    )

  const onHeartbeat = (bid) => run(() => heartbeat(bid), `heartbeat ${bid}`)
  const onApprove = (bid, on) => run(() => approveBead(bid, on), `approval ${on ? "granted" : "revoked"}`)

  const onComplete = () =>
    run(
      async () => {
        const r = await completeBead({
          bead_id: complete.bead_id,
          pr_url: complete.pr_url,
          test_evidence: complete.test_evidence,
        })
        if (complete.approved && !r.closed) {
          await approveBead(complete.bead_id, true)
          return completeBead({
            bead_id: complete.bead_id,
            pr_url: complete.pr_url,
            test_evidence: complete.test_evidence,
          })
        }
        return r
      },
      (r) => (r && r.closed ? `bead ${complete.bead_id} closed` : `gate not met: ${r && r.gate ? r.gate.blockers.join("; ") : "unknown"}`)
    )

  const onIntake = () =>
    run(async () => {
      const r = await getIntake(iq.owner, iq.repo)
      setIntake(r)
      return { flash: `radar ${r.radar_available ? "on" : "off"} · ${r.eligible.length} eligible` }
    })

  const onIntakeCreate = (it) =>
    run(
      () =>
        createBead({
          title: it.title,
          repo: `${iq.owner}/${iq.repo}`,
          issue_url: it.url,
          product: iq.repo,
        }),
      `bead for #${it.number}`
    )

  const onLearn = () =>
    run(async () => {
      const r = await getLearnings(lq)
      setLearnings(r)
      return { flash: `${r.count} learnings` }
    })

  const onSaveCfg = () =>
    run(async () => {
      const r = await saveConfig(cfg)
      setCfg(r)
      return { flash: "settings saved" }
    })

  const stripOrder = [
    { k: "open", label: "OPEN", tone: "dim" },
    { k: "ready", label: "READY", tone: "crew" },
    { k: "claimed", label: "CLAIMED", tone: "info" },
    { k: "done", label: "DONE", tone: "ok" },
    { k: "total", label: "TOTAL", tone: "dim" },
  ]

  return h(
    "div",
    { className: "bm-root" },
    h(BmStyles),
    h("div", { className: "bm-crt-scanlines", "aria-hidden": "true" }),
    h("div", { className: "bm-crt-vignette", "aria-hidden": "true" }),
    h("div", { className: "bm-crt-beam", "aria-hidden": "true" }),

    // header
    h(
      "div",
      { style: { display: "flex", alignItems: "center", gap: 14 } },
      h(Layers, { size: 30, color: "#4dffa6" }),
      h(
        "div",
        null,
        h("div", { style: { fontSize: 22, fontWeight: 700, color: "#eafff4", textShadow: "0 0 12px rgba(77,255,166,.7), 0 0 26px rgba(77,255,166,.35)" } }, "SI Beads Manager"),
        h("div", { style: { fontSize: 12, color: "#8b98ad", marginTop: 2 } },
          "The cross-repository machine work ledger: claim the ready frontier, close beads on the hard gate, sync through Dolt.")
      )
    ),

    // boot line
    h(
      "div",
      { className: "bm-term", style: { marginTop: 12 } },
      h(Cpu, { size: 13, style: { verticalAlign: "-2px" } }), " ",
      "si-beads :: machine work ledger",
      h("span", { className: "bm-cursor", "aria-hidden": "true" })
    ),

    // toolchain banner
    tc
      ? tc.ready
        ? h("div", { className: "bm-banner ok" },
            h(CircleCheck, { size: 18 }),
            h("div", null,
              h("div", { fontWeight: 600 }, tc.dry_run ? "Ledger live (dry-run stub)" : "Ledger live (bd" + (tc.dolt ? " + Dolt" : "") + ")"),
              h("div", { style: { opacity: .85, marginTop: 2 } },
                tc.dry_run ? "Running against a local stub - beads are not synced to Dolt." : "Synced through Dolt.")))
        : h("div", { className: "bm-banner" },
            h(CircleAlert, { size: 18, color: "#ffb000" }),
            h("div", null,
              h("div", { fontWeight: 600 }, "Toolchain not ready"),
              h("div", { style: { opacity: .85, marginTop: 2 } },
                tc.reason || "bd CLI missing. Install Beads + Dolt, or enable dry_run in Settings."),
              h("a", {
                href: "https://github.com/SilentImperium/si-crewapp-beads-manager#phase-0--toolchain-setup",
                target: "_blank", rel: "noopener",
                style: { display: "inline-block", marginTop: 6, fontSize: 12, color: "#7dffbe", textDecoration: "underline" }
              }, "Setup instructions →")))
      : null,

    // summary strip
    h("div", { className: "bm-strip" },
      stripOrder.map((t) => {
        const s = TONE[t.tone]
        return h("div", { key: t.k, className: "bm-tile", style: { borderColor: s.c, color: s.t } },
          h("div", { className: "bm-tile-num" }, String(counts[t.k] ?? 0)),
          h("div", { className: "bm-tile-lbl" }, t.label))
      })
    ),

    // tabs
    h("div", { className: "bm-tabs" },
      [
        ["beads", "Beads", ListChecks],
        ["intake", "Intake", GitBranch],
        ["learnings", "Learnings", BookOpen],
        ["health", "Health", HeartPulse],
        ["settings", "Settings", Settings],
      ].map(([id, label, Icon]) =>
        h("button", { key: id, className: `bm-tab ${tab === id ? "on" : ""}`, onClick: () => setTab(id) },
          h(Icon, { size: 14 }), label)
      )
    ),

    // flash / error
    flash ? h("div", { style: { marginTop: 12, fontSize: 13, color: "#7dffbe" } }, h(CircleCheck, { size: 14, style: { verticalAlign: "-2px" } }), " ", flash) : null,
    error ? h("div", { style: { marginTop: 12, fontSize: 13, color: "#ff8f8f" } }, h(CircleAlert, { size: 14, style: { verticalAlign: "-2px" } }), " ", error) : null,

    // ---- BEADS TAB ----
    tab === "beads"
      ? h("div", null,
          // create + sync
          h("div", { className: "bm-card" },
            h(CardHead, { icon: Boxes, title: "New bead", right:
              h("span", { style: { display: "flex", gap: 8 } },
                h("button", { className: "bm-btn bm-btn-ghost", disabled: busy, onClick: () => onSync("push") }, h(Zap, { size: 13 }), "Push"),
                h("button", { className: "bm-btn bm-btn-ghost", disabled: busy, onClick: () => onSync("pull") }, h(RefreshCw, { size: 13 }), "Pull")) }),
            h("div", { className: "bm-grid2" },
              h(Field, { label: "Title", value: c.title, onChange: (e) => setC((s) => ({ ...s, title: e.target.value })) }),
              h(Field, { label: "Repo (owner/repo)", value: c.repo, onChange: (e) => setC((s) => ({ ...s, repo: e.target.value })) }),
              h(Field, { label: "Product", value: c.product, onChange: (e) => setC((s) => ({ ...s, product: e.target.value })) }),
              h(Field, { label: "GitHub issue URL", value: c.issue_url, onChange: (e) => setC((s) => ({ ...s, issue_url: e.target.value })) }),
              h(Field, { label: "Priority (p0..p3)", value: c.priority, onChange: (e) => setC((s) => ({ ...s, priority: e.target.value })) })
            ),
            h("div", { style: { marginTop: 12 } },
              h("button", { className: "bm-btn", disabled: busy || !c.title.trim(), onClick: onCreate },
                busy ? h(LoaderCircle, { size: 14 }) : h(Zap, { size: 14 }), "Create bead"))
          ),

          // complete (hard gate)
          h("div", { className: "bm-card" },
            h(CardHead, { icon: ShieldCheck, title: "Close on hard gate (merged + CI green + approved)" }),
            h("div", { className: "bm-grid2" },
              h("label", { style: { display: "block" } },
                h("div", { className: "bm-field-lbl" }, "Bead id"),
                h("input", { className: "bm-input", style: { width: "100%" }, value: complete.bead_id,
                  onChange: (e) => setComplete((s) => ({ ...s, bead_id: e.target.value })) })),
              h(Field, { label: "PR URL", value: complete.pr_url, onChange: (e) => setComplete((s) => ({ ...s, pr_url: e.target.value })) }),
              h(Field, { label: "Test evidence", value: complete.test_evidence, onChange: (e) => setComplete((s) => ({ ...s, test_evidence: e.target.value })) }),
              h("label", { style: { display: "flex", alignItems: "center", gap: 8, marginTop: 18 } },
                h("input", { type: "checkbox", checked: complete.approved,
                  onChange: (e) => setComplete((s) => ({ ...s, approved: e.target.checked })) }),
                h("span", { className: "bm-mono" }, "count as human-approved"))
            ),
            h("div", { style: { marginTop: 12 } },
              h("button", { className: "bm-btn", disabled: busy || !complete.bead_id, onClick: onComplete },
                h(ShieldCheck, { size: 14 }), "Evaluate + close"))
          ),

          // frontier + table
          h("div", { className: "bm-card" },
            h(CardHead, { icon: ListChecks, title: `Beads · ${beads.length}`, right:
              h("button", { className: "bm-btn", disabled: busy, onClick: onClaim },
                busy ? h(LoaderCircle, { size: 14 }) : h(HeartPulse, { size: 14 }), "Claim next") }),
            h("div", { className: "bm-row bm-row-head" },
              h("span", null, "Id"), h("span", null, "Title"), h("span", null, "Repo / product"),
              h("span", null, "Status"), h("span", null, "Pri"), h("span", { style: { textAlign: "right" } }, "Actions")),
            beads.length === 0
              ? h("div", { style: { padding: "16px 8px", color: "#8b98ad", fontSize: 13 } },
                  tc && !tc.ready ? "No beads (toolchain offline)." : "No beads yet - create one above.")
              : beads.map((b, i) => {
                  const bid = String(b.id)
                  return h("div", { key: bid, className: "bm-row bm-fade-up", style: { animationDelay: `${Math.min(i, 10) * 30}ms` } },
                    h("span", { className: "bm-mono" }, bid),
                    h("span", { className: "bm-mono" }, b.title || "—"),
                    h("span", { className: "bm-mono" }, b.repo ? `${b.repo}` : b.product ? b.product : "—"),
                    h(StatusChip, { status: b.status, ready: readyIds.has(bid) }),
                    h("span", { className: "bm-mono" }, b.priority || "—"),
                    h("span", { style: { display: "flex", gap: 6, justifyContent: "flex-end", flexWrap: "wrap" } },
                      b.status === "claimed"
                        ? h("button", { className: "bm-btn bm-btn-ghost", style: { padding: "4px 9px" }, disabled: busy, onClick: () => onHeartbeat(bid) },
                            h(HeartPulse, { size: 12 }), "Beat")
                        : null,
                      h("button", { className: "bm-btn bm-btn-ghost", style: { padding: "4px 9px" }, disabled: busy,
                          onClick: () => setComplete((s) => ({ ...s, bead_id: bid })) },
                        h(Link, { size: 12 }), "Close"))
                  )
                })
          )
        )
      : null,

    // ---- INTAKE TAB ----
    tab === "intake"
      ? h("div", null,
          h("div", { className: "bm-card" },
            h(CardHead, { icon: GitBranch, title: "Issue Radar intake" }),
            h("div", { className: "bm-grid2" },
              h(Field, { label: "Owner", value: iq.owner, onChange: (e) => setIq((s) => ({ ...s, owner: e.target.value })) }),
              h(Field, { label: "Repo", value: iq.repo, onChange: (e) => setIq((s) => ({ ...s, repo: e.target.value })) })),
            h("div", { style: { marginTop: 12 } },
              h("button", { className: "bm-btn", disabled: busy || !iq.owner || !iq.repo, onClick: onIntake },
                busy ? h(LoaderCircle, { size: 14 }) : h(Search, { size: 14 }), "Fetch eligible issues")),
            intake && !intake.radar_available
              ? h("div", { className: "bm-banner", style: { marginTop: 12 } }, h(CircleAlert, { size: 16, color: "#ffb000" }),
                  "Issue Radar is off - use manual bead creation (Beads tab) with the issue URL.")
              : null),
          intake && intake.eligible.length > 0
            ? h("div", { className: "bm-card" },
                h(CardHead, { icon: ListChecks, title: `Eligible · ${intake.eligible.length}` }),
                intake.mapped.map((m, i) =>
                  h("div", { key: i, className: "bm-row bm-fade-up", style: { animationDelay: `${Math.min(i, 10) * 30}ms` } },
                    h("span", { className: "bm-mono" }, `#${m.issue.number}`),
                    h("span", { className: "bm-mono" }, m.issue.title),
                    h("span", { className: "bm-mono" }, (m.issue.labels || []).join(", ")),
                    h(Chip, { tone: m.mapped ? "ok" : "warn" }, m.mapped ? `bead ${m.bead_id}` : "unmapped"),
                    h("span", null),
                    m.mapped
                      ? h("span", { className: "bm-mono", style: { opacity: .5 } }, "already linked")
                      : h("button", { className: "bm-btn bm-btn-ghost", style: { padding: "4px 9px", marginLeft: "auto" }, disabled: busy,
                          onClick: () => onIntakeCreate(m.issue) }, h(Zap, { size: 12 }), "Create bead")))
              )
            : null
        )
      : null,

    // ---- LEARNINGS TAB ----
    tab === "learnings"
      ? h("div", null,
          h("div", { className: "bm-card" },
            h(CardHead, { icon: BookOpen, title: "Cross-product learnings" }),
            h("div", { style: { display: "flex", gap: 10, alignItems: "center" } },
              h("input", { className: "bm-input", style: { flex: 1 }, placeholder: "Filter by keyword…", value: lq,
                onChange: (e) => setLq(e.target.value), onKeyDown: (e) => e.key === "Enter" && onLearn() }),
              h("button", { className: "bm-btn", disabled: busy, onClick: onLearn }, h(Search, { size: 14 }), "Search"))),
            learnings && learnings.items.length > 0
              ? h("div", { style: { marginTop: 12 } },
                  learnings.items.map((it, i) =>
                    h("div", { key: i, className: "bm-card", style: { marginTop: 10 } },
                      h("div", { style: { display: "flex", gap: 8, alignItems: "center" } },
                        h(Chip, { tone: "info" }, it.product),
                        h("span", { className: "bm-mono" }, it.bead_id),
                        h("span", { style: { flex: 1 } }),
                        h(Chip, { tone: it.status === "done" ? "ok" : "dim" }, String(it.status).toUpperCase())),
                      it.lesson ? h("div", { style: { marginTop: 8, fontSize: 13, color: "#cfe9dd" } }, h(Layers, { size: 13, style: { verticalAlign: "-2px" } }), " ", it.lesson) : null,
                      it.decisions && it.decisions.length
                        ? h("ul", { style: { margin: "6px 0 0", paddingLeft: 18, fontSize: 12, color: "#a9c7b8" } },
                            it.decisions.map((d, j) => h("li", { key: j }, d)))
                        : null)
                  ))
              : h("div", { style: { marginTop: 12, color: "#8b98ad", fontSize: 13 } },
                  learnings ? "No learnings recorded yet - beads gain them via decisions/lesson fields." : "Search to load learnings."))
      : null,

    // ---- HEALTH TAB ----
    tab === "health"
      ? h("div", null,
          h("div", { className: "bm-card" },
            h(CardHead, { icon: HeartPulse, title: "Toolchain health", right:
              health
                ? h(Chip, { tone: health.ready ? "ok" : "warn" }, health.mode || "unknown")
                : h(LoaderCircle, { size: 14 }) }),
            health
              ? h("div", null,
                  health.checks.map((chk) => {
                    const tone = chk.status === "ok" ? "ok" : (chk.status === "warn" ? "warn" : "dim")
                    const Icon = chk.status === "ok" ? CircleCheck : CircleAlert
                    return h("div", { key: chk.id, className: "bm-card", style: { marginTop: 8, padding: "10px 14px" } },
                      h("div", { style: { display: "flex", alignItems: "center", gap: 8 } },
                        h(Icon, { size: 16, style: { color: tone === "ok" ? "#7dffbe" : tone === "warn" ? "#ffd98a" : "#9fb0c0" } }),
                        h("span", { style: { fontWeight: 600, fontSize: 13 } }, chk.label),
                        h(Chip, { tone }, chk.status)),
                      h("div", { style: { marginTop: 4, fontSize: 12, color: "#8b98ad" } }, chk.detail),
                      chk.remediate
                        ? h("div", { style: { marginTop: 6 } },
                            h("div", { className: "bm-term", style: { fontSize: 11 } },
                              chk.remediate,
                              h("button", {
                                className: "bm-btn bm-btn-ghost",
                                style: { marginLeft: 8, padding: "2px 8px", fontSize: 10 },
                                onClick: () => { navigator.clipboard.writeText(chk.remediate); setFlash("copied") }
                              }, "copy")))
                        : null)
                  })
                )
              : h("div", { className: "bm-mono" }, "loading health…"),
            h("div", { style: { marginTop: 12 } },
              h("button", { className: "bm-btn bm-btn-ghost", onClick: loadHealth },
                h(RefreshCw, { size: 13 }), "Re-check"))
          ),
          h("div", { className: "bm-card" },
            h(CardHead, { icon: Server, title: "Phase 0 setup guide" }),
            h("div", { className: "bm-mono", style: { lineHeight: 1.7, fontSize: 12 } },
              "1. Install the Beads CLI (bd) + Dolt.",
              " 2. Start a Dolt server (server mode = multi-writer).",
              " 3. Create the single cross-repo factory-ledger store (git + Dolt + bd init).",
              " 4. Confirm bd flags against your installed version."),
            h("a", {
              href: "https://github.com/SilentImperium/si-crewapp-beads-manager#phase-0--toolchain-setup",
              target: "_blank", rel: "noopener",
              style: { display: "inline-block", marginTop: 8, fontSize: 12, color: "#7dffbe", textDecoration: "underline" }
            }, "Full setup instructions →"))
        )
      : null,

    // ---- SETTINGS TAB ----
    tab === "settings"
      ? h("div", null,
          h("div", { className: "bm-card" },
            h(CardHead, { icon: Settings, title: "Toolchain + integration", right:
              h(Chip, { tone: tc && tc.ready ? "ok" : "warn" }, tc && tc.ready ? "ready" : "not ready") }),
            cfg
              ? h("div", { className: "bm-grid2" },
                  h(Field, { label: "Dolt server URL", value: cfg.dolt_url || "", onChange: (e) => setCfg((s) => ({ ...s, dolt_url: e.target.value })) }),
                  h(Field, { label: "Beads store path", value: cfg.store_path || "", onChange: (e) => setCfg((s) => ({ ...s, store_path: e.target.value })) }),
                  h(Field, { label: "GitHub token (masked)", value: cfg.github_token || "",
                    type: "password", placeholder: cfg.github_token_set ? "set" : "not set",
                    onChange: (e) => setCfg((s) => ({ ...s, github_token: e.target.value })) }),
                  h(Field, { label: "IR intake labels (comma-sep)", value: (cfg.ir_labels || []).join(", "),
                    onChange: (e) => setCfg((s) => ({ ...s, ir_labels: e.target.value.split(",").map((x) => x.trim()).filter(Boolean) })) }),
                  h(Field, { label: "Lease seconds", value: String(cfg.lease_seconds || 900),
                    onChange: (e) => setCfg((s) => ({ ...s, lease_seconds: parseInt(e.target.value, 10) || 0 })) }),
                  h("label", { style: { display: "flex", alignItems: "center", gap: 8, marginTop: 18 } },
                    h("input", { type: "checkbox", checked: !!cfg.dry_run,
                      onChange: (e) => setCfg((s) => ({ ...s, dry_run: e.target.checked })) }),
                    h("span", { className: "bm-mono" }, "dry-run (use local stub when bd is absent)")))
              : h("div", { className: "bm-mono" }, "loading settings…"),
            h("div", { style: { marginTop: 12 } },
              h("button", { className: "bm-btn", disabled: busy || !cfg, onClick: onSaveCfg },
                h(CircleCheck, { size: 14 }), "Save settings"))
          ),
          h("div", { className: "bm-card" },
            h(CardHead, { icon: Server, title: "Phase 0 prerequisites" }),
            h("div", { className: "bm-mono", style: { lineHeight: 1.7 } },
              "1. Install the Beads CLI (bd) + Dolt.  2. Start a Dolt server (server mode = multi-writer).",
              " 3. Create the single cross-repo factory-ledger store (git + Dolt).  4. Confirm bd flags against your version."))
        )
      : null,

    // footer
    h("div", { style: { marginTop: 20, fontSize: 12, color: "#5a6678", display: "flex", gap: 8, alignItems: "center" } },
      h(Server, { size: 13 }),
      "Beads = machine work state. Knowledge/preferences stay in Crew memory; this ledger owns explicit, dependency-aware work.")
  )
}
