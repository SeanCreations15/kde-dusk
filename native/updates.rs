// Native releases use a separate tag series so the legacy zipapp stays available.
use dusk::*;
use serde_json::Value;
use std::{
    env, fs,
    os::unix::{
        fs::{symlink, PermissionsExt},
        io::AsRawFd,
    },
    path::{Path, PathBuf},
};
fn root() -> PathBuf {
    xdg("XDG_DATA_HOME", ".local/share").join("kde-dusk/native")
}
pub fn enabled() -> bool {
    root().join("automatic").exists()
}
fn version(tag: &str) -> Option<[u32; 3]> {
    let parts = tag
        .strip_prefix("native-v")?
        .split('.')
        .map(str::parse)
        .collect::<std::result::Result<Vec<_>, _>>()
        .ok()?;
    parts.try_into().ok()
}
fn point(root: &Path, key: &str, target: &Path) -> Result<()> {
    let tmp = root.join(format!("link-{}", stamp()));
    symlink(target, &tmp)?;
    fs::rename(tmp, root.join(key))?;
    Ok(())
}
pub fn run(op: &str, arg: &str) -> Result<String> {
    let dir = root();
    fs::create_dir_all(&dir)?;
    let lock = fs::OpenOptions::new()
        .create(true)
        .append(true)
        .open(dir.join("update.lock"))?;
    // SAFETY: the file remains open until the end of this transaction.
    if unsafe { libc::flock(lock.as_raw_fd(), libc::LOCK_EX | libc::LOCK_NB) } != 0 {
        return Err("An update is already running".into());
    }
    let auto = dir.join("automatic");
    let current = fs::read_link(dir.join("current"))?;
    if op == "rollback" {
        let prev = fs::read_link(dir.join("previous"))?;
        if !dir.join(&prev).join("dusk-native").is_file() {
            return Err("Previous build unavailable".into());
        }
        point(&dir, "current", &prev)?;
        let _ = fs::remove_file(auto);
        return Ok("Previous build selected. Restart Dusk. Automatic updates disabled.".into());
    }
    if arg == "on" {
        atomic(&auto, b"")?;
        return Ok("Daily launch checks enabled".into());
    }
    if arg == "off" {
        let _ = fs::remove_file(auto);
        return Ok("Automatic updates disabled".into());
    }
    if env::consts::ARCH != "x86_64" {
        return Err("Use a source build on this architecture".into());
    }
    if op == "auto" {
        let checked = dir.join("checked");
        if !enabled()
            || fs::metadata(&checked)
                .and_then(|m| m.modified())
                .ok()
                .and_then(|t| t.elapsed().ok())
                .is_some_and(|d| d.as_secs() < 86400)
        {
            return Ok(String::new());
        }
        atomic(&checked, b"")?;
    }
    let releases: Value = serde_json::from_str(&cmd(
        "curl",
        &[
            "-fsSL",
            "--proto",
            "=https",
            "--max-filesize",
            "4194304",
            "https://api.github.com/repos/SeanCreations15/kde-dusk/releases?per_page=50",
        ],
    )?)?;
    let (v, release) = releases
        .as_array()
        .ok_or("Invalid release list")?
        .iter()
        .filter(|r| r["draft"] == false && r["prerelease"] == false)
        .filter_map(|r| Some((version(r["tag_name"].as_str()?)?, r)))
        .max_by_key(|(v, _)| *v)
        .ok_or("No native releases available yet")?;
    let installed = version(concat!("native-v", env!("CARGO_PKG_VERSION"))).unwrap();
    if v <= installed {
        return Ok("Current native build is up to date".into());
    }
    let tag = release["tag_name"].as_str().unwrap();
    let tmp = dir.join(format!("build-{}", stamp()));
    fs::create_dir(&tmp)?;
    let result = (|| -> Result<()> {
        for binary in ["panel-sync", "dusk-native"] {
            let asset = release["assets"]
                .as_array()
                .ok_or("No assets")?
                .iter()
                .find(|a| a["name"] == binary)
                .ok_or("Native release incomplete")?;
            let path = tmp.join(binary);
            let file = path.to_str().ok_or("Invalid install path")?;
            cmd("curl",&["-fsSL","--proto","=https","--max-filesize","16777216","-o",file,&format!("https://github.com/SeanCreations15/kde-dusk/releases/download/{tag}/{binary}")])?;
            let digest = cmd("sha256sum", &[file])?;
            if asset["digest"] != format!("sha256:{}", &digest[..64]) {
                return Err("Checksum mismatch".into());
            }
            fs::set_permissions(path, fs::Permissions::from_mode(0o755))?;
        }
        cmd(tmp.join("panel-sync").to_str().unwrap(), &["--version"])?;
        cmd(
            "env",
            &[
                "QT_QPA_PLATFORM=offscreen",
                "QT_QUICK_BACKEND=software",
                tmp.join("dusk-native").to_str().unwrap(),
                "--smoke",
            ],
        )?;
        point(&dir, "previous", &current)?;
        point(&dir, "current", tmp.file_name().unwrap().as_ref())?;
        Ok(())
    })();
    if let Err(e) = result {
        let _ = fs::remove_dir_all(tmp);
        return Err(e);
    }
    Ok(format!(
        "{tag} verified. Reopen Dusk. Restart panel-sync or sign in again to reload the watcher."
    ))
}
#[test]
fn tags() {
    assert_eq!(version("native-v0.2.1"), Some([0, 2, 1]));
    assert!(version("v0.1.1").is_none());
    assert!(version("native-v1.0.0-rc").is_none());
}
