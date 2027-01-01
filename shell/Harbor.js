.pragma library
function parse(line) {
    try { return JSON.parse(line) || {} } catch (_) { return {} }
}
function duration(ms) {
    let t = Math.max(0, Math.floor((ms || 0) / 1000))
    return Math.floor(t/60) + ":" + ("0" + t%60).slice(-2)
}
function rate(n) {
    return n === undefined ? "—" : n > 1024 ? (n/1024).toFixed(1)+" MiB/s" : Math.round(n)+" KiB/s"
}
function titles(data, n) {
    return (data.windows || []).filter(w => w.ws === n)
}
function go(action, value) {
    return value === undefined ? [action] : ["harbor",action,String(value)]
}
function flag(d, key) {
    return !!(d.flags && d.flags[key])
}

// Keep the user's connector preference while a dock is unplugged.
function mainScreen(screens, name) {
    for (let i = 0; name && i < screens.length; i++)
        if (screens[i].name === name) return screens[i]
    return screens.length ? screens[0] : null
}
function panels(screens, main, multi) {
    return multi ? Array.from(screens) : main ? [main] : []
}
function forScreen(state, name) {
    const output = state.outputs?.[name]
    const panel = state.panels?.[name] || state.panels?.["*"] || {}
    const bottom = !panel.edge || panel.edge === "Follow panel" ? state.bottom : panel.edge === "Bottom"
    const order = panel.order?.length ? panel.order : state.order
    state = Object.assign({},state,{panel, bottom, order})
    if (!output) return state
    const active = output.active
    const local = !!state.opts?.local_apps
    const windows = (state.windows || []).filter(w => !local || w.monitor === output.id)
    const occupied = new Set(windows.map(w => w.ws))
    const spaces = (state.spaces || []).filter(n =>
        !local || occupied.has(n) || (n <= 5 && flag(state,"Keep 1–5")))
    if (active >= 1 && active <= 10 && !spaces.includes(active)) spaces.push(active)
    const fullscreen = windows.some(w=>w.ws===active && w.fullscreen)
    return Object.assign({},state,{active, fullscreen, windows, spaces: spaces.sort((a,b) => a-b)})
}
