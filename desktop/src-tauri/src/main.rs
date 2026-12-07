#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use serde::Serialize;
use sha2::{Digest, Sha256};
use std::fs::{self, File};
use std::io::Read;
use std::net::{TcpListener, TcpStream};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::Duration;
use tauri::{Manager, RunEvent, WebviewUrl, WebviewWindowBuilder};
use walkdir::WalkDir;

static SERVER: Mutex<Option<Child>> = Mutex::new(None);
static INFO: Mutex<Option<serde_json::Value>> = Mutex::new(None);

const IMAGE_EXT: &[&str] = &["jpg", "jpeg", "png", "webp", "bmp", "tif", "tiff"];

#[derive(Serialize)]
struct FileHash {
    path: String,
    sha256: String,
}

#[tauri::command]
fn scan_folder(path: String) -> Vec<String> {
    let root = PathBuf::from(path);
    if !root.is_dir() {
        return Vec::new();
    }
    let mut files: Vec<String> = WalkDir::new(&root)
        .max_depth(6)
        .into_iter()
        .filter_map(Result::ok)
        .filter(|entry| entry.file_type().is_file())
        .filter(|entry| {
            entry
                .path()
                .extension()
                .and_then(|value| value.to_str())
                .map(|value| IMAGE_EXT.contains(&value.to_lowercase().as_str()))
                .unwrap_or(false)
        })
        .take(5000)
        .map(|entry| entry.path().to_string_lossy().to_string())
        .collect();
    files.sort();
    files
}

#[tauri::command]
fn hash_files(paths: Vec<String>) -> Vec<FileHash> {
    paths
        .into_iter()
        .filter_map(|path| {
            let mut file = File::open(&path).ok()?;
            let mut hasher = Sha256::new();
            let mut buffer = [0u8; 1024 * 1024];
            loop {
                let read = file.read(&mut buffer).ok()?;
                if read == 0 {
                    break;
                }
                hasher.update(&buffer[..read]);
            }
            Some(FileHash {
                path,
                sha256: format!("{:x}", hasher.finalize()),
            })
        })
        .collect()
}

#[tauri::command]
fn pick_folder() -> Option<String> {
    rfd::FileDialog::new()
        .set_title("Папка или SD-карта для импорта")
        .pick_folder()
        .map(|path| path.to_string_lossy().to_string())
}

#[tauri::command]
fn reveal_path(path: String) {
    let _ = Command::new("explorer").arg(path).spawn();
}

#[tauri::command]
fn desktop_info() -> serde_json::Value {
    INFO.lock().ok().and_then(|value| value.clone()).unwrap_or(serde_json::json!({
        "desktop": true,
        "portable": false
    }))
}

fn repo_root() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .ancestors()
        .nth(2)
        .unwrap_or_else(|| Path::new("."))
        .to_path_buf()
}

fn free_port() -> u16 {
    TcpListener::bind("127.0.0.1:0")
        .and_then(|listener| listener.local_addr())
        .map(|address| address.port())
        .unwrap_or(8765)
}

fn wait_health(port: u16) -> bool {
    for _ in 0..120 {
        if TcpStream::connect(("127.0.0.1", port)).is_ok() {
            return true;
        }
        std::thread::sleep(Duration::from_millis(250));
    }
    false
}

fn start_server(app: &tauri::App, port: u16, data_dir: &Path, models_dir: &Path, native_dir: &Path) -> Result<(), String> {
    let repo = repo_root();
    let exe_dir = std::env::current_exe()
        .ok()
        .and_then(|path| path.parent().map(Path::to_path_buf))
        .unwrap_or_else(|| repo.clone());
    let resource_dir = app.path().resource_dir().unwrap_or_else(|_| repo.clone());
    let server_exe = if resource_dir.join("kardon-server").join("kardon-server.exe").exists() {
        resource_dir.join("kardon-server").join("kardon-server.exe")
    } else {
        resource_dir.join("resources").join("kardon-server").join("kardon-server.exe")
    };
    let bundled_python = resource_dir.join("python").join("python.exe");
    let dev_python = repo.join(".venv").join("Scripts").join("python.exe");

    let mut command = if server_exe.exists() {
        Command::new(server_exe)
    } else if bundled_python.exists() {
        let mut command = Command::new(bundled_python);
        command.args(["-m", "uvicorn", "web.server:app"]);
        command
    } else if dev_python.exists() {
        let mut command = Command::new(dev_python);
        command.args(["-m", "uvicorn", "web.server:app"]);
        command
    } else {
        return Err("Python sidecar не найден: ожидается .venv или resources/python/python.exe".into());
    };
    command.args(["--host", "127.0.0.1", "--port", &port.to_string(), "--log-level", "warning"]);
    command.current_dir(&repo);
    command.env("KARDON_PORT", port.to_string());
    command.env("KARDON_DATA_DIR", data_dir);
    command.env("KARDON_RESULTS_DB", data_dir.join("results.db"));
    command.env("KARDON_MODELS_DIR", models_dir);
    command.env("KARDON_NATIVE_DIR", native_dir);
    command.env("KARDON_PORTABLE", if data_dir.starts_with(&exe_dir) { "1" } else { "0" });
    command.env("PYTHONIOENCODING", "utf-8");
    command.stdin(Stdio::null());
    fs::create_dir_all(data_dir).ok();
    if let Ok(file) = File::create(data_dir.join("desktop-server.log")) {
        command.stdout(Stdio::from(file.try_clone().map_err(|error| error.to_string())?));
        command.stderr(Stdio::from(file));
    }
    let child = command.spawn().map_err(|error| error.to_string())?;
    if let Ok(mut guard) = SERVER.lock() {
        *guard = Some(child);
    }
    Ok(())
}

fn main() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![
            scan_folder,
            hash_files,
            pick_folder,
            reveal_path,
            desktop_info
        ])
        .setup(|app| {
            let repo = repo_root();
            let exe_dir = std::env::current_exe()
                .ok()
                .and_then(|path| path.parent().map(Path::to_path_buf))
                .unwrap_or_else(|| repo.clone());
            let portable = std::env::var("KARDON_PORTABLE").map(|value| value == "1").unwrap_or(false)
                || exe_dir.join("portable.flag").exists();
            let data_dir = if portable {
                exe_dir.join("data")
            } else if cfg!(debug_assertions) {
                repo.join("data")
            } else {
                app.path().app_data_dir().unwrap_or_else(|_| exe_dir.join("data"))
            };
            let resource_dir = app.path().resource_dir().unwrap_or_else(|_| repo.clone());
            let models_dir = if portable {
                exe_dir.join("models")
            } else if exe_dir.join("models").exists() {
                exe_dir.join("models")
            } else if resource_dir.join("models").exists() {
                resource_dir.join("models")
            } else if repo.join("models").exists() {
                repo.join("models")
            } else {
                data_dir.join("models")
            };
            let native_dir = if exe_dir.join("native").join("bin").exists() {
                exe_dir.join("native")
            } else if resource_dir.join("native").exists() {
                resource_dir.join("native")
            } else {
                repo.join("native")
            };
            let port = free_port();
            start_server(app, port, &data_dir, &models_dir, &native_dir)
                .map_err(|error| Box::<dyn std::error::Error>::from(error))?;
            let ready = wait_health(port);
            if let Ok(mut guard) = INFO.lock() {
                *guard = Some(serde_json::json!({
                    "desktop": true,
                    "portable": portable,
                    "port": port,
                    "ready": ready,
                    "data_dir": data_dir.to_string_lossy(),
                    "models_dir": models_dir.to_string_lossy(),
                    "native_dir": native_dir.to_string_lossy(),
                    "repo": repo.to_string_lossy(),
                }));
            }
            let url = if std::env::var("KARDON_DEMO").map(|value| value == "1").unwrap_or(false) {
                format!("http://127.0.0.1:{port}/workspace?demo=1").parse()?
            } else {
                format!("http://127.0.0.1:{port}").parse()?
            };
            let window = WebviewWindowBuilder::new(app, "main", WebviewUrl::External(url))
                .title("KARDON — материя кадра")
                .inner_size(1440.0, 920.0)
                .min_inner_size(980.0, 680.0)
                .build()?;
            if !ready {
                let _ = window.eval(
                    "document.body.innerHTML='<main style=\"font:16px system-ui;padding:40px;color:#eee;background:#151020;min-height:100vh\"><h1>KARDON</h1><p>Python sidecar не ответил. Откройте data/desktop-server.log.</p></main>'",
                );
            }
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building KARDON")
        .run(|_app, event| {
            if matches!(event, RunEvent::Exit | RunEvent::ExitRequested { .. }) {
                if let Ok(mut guard) = SERVER.lock() {
                    if let Some(mut child) = guard.take() {
                        let _ = child.kill();
                    }
                }
            }
        });
}
