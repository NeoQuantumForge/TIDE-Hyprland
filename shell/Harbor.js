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
