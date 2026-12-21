// Linux-only resident supervisor. Sync transactions share the CLI's lock and backups.
use std::{
    env,
    ffi::CString,
    fs::File,
    io::{self, Read},
    os::fd::{AsRawFd, FromRawFd},
    os::unix::ffi::OsStrExt,
    path::PathBuf,
    process::Command,
    time::{Duration, Instant},
};

#[repr(C)]
struct Poll {
    fd: i32,
    events: i16,
    revents: i16,
}
extern "C" {
    fn inotify_init1(flags: i32) -> i32;
    fn inotify_add_watch(fd: i32, name: *const i8, mask: u32) -> i32;
    fn poll(p: *mut Poll, n: usize, timeout: i32) -> i32;
}
fn relevant(mut bytes: &[u8]) -> io::Result<bool> {
    let mut changed = false;
    while bytes.len() >= 16 {
        let mask = u32::from_ne_bytes(bytes[4..8].try_into().unwrap());
        let len = u32::from_ne_bytes(bytes[12..16].try_into().unwrap()) as usize;
        if mask & 0x8c00 != 0 || len > bytes.len() - 16 {
            return Err(io::Error::other("watch invalidated"));
        }
        let name = bytes[16..16 + len].split(|b| *b == 0).next().unwrap();
        changed |= mask & 0x4000 != 0
            || matches!(
                name,
                b"plasma-org.kde.plasma.desktop-appletsrc"
                    | b"plasmashellrc"
                    | b"kwinoutputconfig.json"
                    | b"plasma-localerc"
            );
        bytes = &bytes[16 + len..];
    }
    Ok(changed)
}
pub fn run() -> io::Result<()> {
    let folder = env::var_os("XDG_CONFIG_HOME")
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
        .unwrap_or_else(|| PathBuf::from(env::var_os("HOME").unwrap()).join(".config"));
    let name = CString::new(folder.as_os_str().as_bytes())?;
    let worker = env::current_exe()?.with_file_name("panel-sync");
    // SAFETY: Linux returns an owned descriptor. The path is nul terminated and
    // remains live through add_watch. No descriptor is inherited by the worker.
    let fd = unsafe { inotify_init1(0x80000) };
    if fd < 0 {
        return Err(io::Error::last_os_error());
    }
    let mut events = unsafe { File::from_raw_fd(fd) };
    if unsafe { inotify_add_watch(fd, name.as_ptr(), 0xfce) } < 0 {
        return Err(io::Error::last_os_error());
    }
    let mut buf = [0u8; 16384];
    let mut due = Instant::now();
    let mut retry = 2;
    let mut limit = due;
    loop {
        if Instant::now() >= due {
            let result = Command::new(&worker).arg("once").status()?;
            let delay = if result.success() {
                retry = 2;
                300
            } else {
                let d = retry;
                retry = (retry * 2).min(300);
                d
            };
            due = Instant::now() + Duration::from_secs(delay);
            limit = due;
        }
        let mut p = Poll {
            fd: events.as_raw_fd(),
            events: 1,
            revents: 0,
        };
        let timeout = due.saturating_duration_since(Instant::now()).as_millis() as i32;
        // SAFETY: p is exactly one writable Linux pollfd for the live watch.
        let ready = unsafe { poll(&mut p, 1, timeout + 1) };
        if ready < 0 {
            return Err(io::Error::last_os_error());
        }
        if ready == 0 {
            continue;
        }
        if p.revents & 1 == 0 {
            return Err(io::Error::other("inotify error"));
        }
        let n = events.read(&mut buf)?;
        if relevant(&buf[..n])? {
            let now = Instant::now();
            limit = limit.min(now + Duration::from_secs(3));
            due = limit.min(now + Duration::from_millis(500));
        }
    }
}
#[test]
fn filters() {
    for (name, wanted) in [
        ("plasma-org.kde.plasma.desktop-appletsrc", true),
        ("unrelated", false),
        ("kwinoutputconfig.json", true),
    ] {
        let mut ev = vec![0; 12];
        ev.extend((name.len() as u32).to_ne_bytes());
        ev.extend(name.as_bytes());
        assert_eq!(relevant(&ev).unwrap(), wanted);
    }
}
