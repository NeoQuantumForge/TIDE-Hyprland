// Linux counters only. No process names, IP addresses, titles or file paths.
use std::{
    fs,
    io::{self, Write},
    thread::sleep,
    time::{Duration, Instant},
};

fn cpu(line: &str) -> Option<(u64, u64)> {
    let mut parts = line.split_whitespace();
    if parts.next()? != "cpu" {
        return None;
    }
    let v: Vec<u64> = parts
        .take(8)
        .map(str::parse)
        .collect::<Result<_, _>>()
        .ok()?;
    Some((v.iter().sum(), v.get(3)? + v.get(4).unwrap_or(&0)))
}
fn load(a: (u64, u64), b: (u64, u64)) -> Option<f64> {
    let ticks = b.0.checked_sub(a.0)?;
    let idle = b.1.checked_sub(a.1)?;
    if ticks == 0 {
        return None;
    }
    Some(100. * ticks.saturating_sub(idle) as f64 / ticks as f64)
}
fn memory(text: &str) -> Option<(u64, u64)> {
    let kb = |key: &str| {
        text.lines()
            .find_map(|l| l.strip_prefix(key))?
            .split_whitespace()
            .next()?
            .parse::<u64>()
            .ok()
    };
    let total = kb("MemTotal:")?;
    let available = kb("MemAvailable:")?;
    if total == 0 || available > total {
        return None;
    }
    Some((total / 1024, available / 1024))
}
fn network(text: &str) -> (u64, u64) {
    text.lines()
        .filter_map(|line| {
            let (dev, data) = line.split_once(':')?;
            if dev.trim() == "lo" {
                return None;
            }
            let mut parts = data.split_whitespace();
            Some((
                parts.next()?.parse::<u64>().ok()?,
                parts.nth(7)?.parse::<u64>().ok()?,
            ))
        })
        .fold((0, 0), |(r, t), (x, y)| (r + x, t + y))
}
fn sample() -> io::Result<((u64, u64), (u64, u64), Instant)> {
    let c = cpu(&fs::read_to_string("/proc/stat")?).ok_or(io::ErrorKind::InvalidData)?;
    Ok((
        c,
        network(&fs::read_to_string("/proc/net/dev")?),
        Instant::now(),
    ))
}
fn main() -> io::Result<()> {
    let mut last = sample()?;
    loop {
        sleep(Duration::from_secs(1));
        let now = sample()?;
        let dt = now.2.duration_since(last.2).as_secs_f64();
        if let (Some(p), Some((total, avail))) = (
            load(last.0, now.0),
            memory(&fs::read_to_string("/proc/meminfo")?),
        ) {
            let rate = |x: u64, y: u64| x.saturating_sub(y) as f64 / 1024. / dt;
            writeln!(
                io::stdout(),
                r#"{{"cpu":{p:.1},"total":{total},"free":{avail},"rx":{:.1},"tx":{:.1}}}"#,
                rate(now.1 .0, last.1 .0),
                rate(now.1 .1, last.1 .1)
            )?;
        }
        last = now;
        if std::env::args().any(|a| a == "--once") {
            return Ok(());
        }
    }
}
#[test]
fn ignores_guest() {
    assert_eq!(cpu("cpu 1 2 3 4 5 6 7 8 9 10"), Some((36, 9)));
}
#[test]
fn resets() {
    assert_eq!(load((100, 60), (90, 35)), None);
    assert_eq!(load((1, 1), (101, 26)), Some(75.));
}
#[test]
fn linux_available() {
    assert_eq!(
        memory("MemTotal: 4096 kB\nMemAvailable: 2048 kB"),
        Some((4, 2))
    );
    assert!(memory("MemTotal: 0").is_none());
}
#[test]
fn skip_loopback() {
    assert_eq!(
        network("lo: 55 0 0 0 0 0 0 0 6\neth0: 7 0 0 0 0 0 0 0 8"),
        (7, 8)
    );
}
