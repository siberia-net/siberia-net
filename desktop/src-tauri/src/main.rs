#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use rayon::prelude::*;
use serde::Serialize;
use sha2::{Digest, Sha256};
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::Mutex;
use std::time::{Duration, Instant};
use tauri::{Manager, RunEvent, WebviewUrl, WebviewWindowBuilder};
use walkdir::WalkDir;

static SERVER: Mutex<Option<Child>> = Mutex::new(None);
static INFO: Mutex<Option<serde_json::Value>> = Mutex::new(None);
static LAUNCH: Mutex<Option<Launch>> = Mutex::new(None);
static SHUTDOWN: AtomicBool = AtomicBool::new(false);
static RESTARTS: AtomicUsize = AtomicUsize::new(0);
static BROWSER_MODE: AtomicBool = AtomicBool::new(false);
const MAX_RESTARTS: usize = 3;

fn launcher_log_path() -> PathBuf {
    if let Some(local) = std::env::var_os("LOCALAPPDATA") {
        return PathBuf::from(local).join("KARDON").join("launcher.log");
    }
    std::env::current_exe()
        .ok()
        .and_then(|path| path.parent().map(Path::to_path_buf))
        .unwrap_or_else(|| PathBuf::from("."))
        .join("launcher.log")
}

fn launcher_log(message: &str) {
    let path = launcher_log_path();
    if let Some(parent) = path.parent() {
        let _ = fs::create_dir_all(parent);
    }
    if let Ok(mut file) = OpenOptions::new().create(true).append(true).open(path) {
        let stamp = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map(|value| value.as_secs())
            .unwrap_or(0);
        let _ = writeln!(file, "[{stamp}] {message}");
    }
}

fn show_error(message: &str) {
    launcher_log(message);
    rfd::MessageDialog::new()
        .set_title("KARDON")
        .set_description(message)
        .set_level(rfd::MessageLevel::Error)
        .show();
}

fn open_in_browser(url: &str) {
    launcher_log(&format!("opening browser fallback: {url}"));
    #[cfg(windows)]
    {
        let _ = Command::new("cmd").args(["/C", "start", "", url]).spawn();
    }
    #[cfg(not(windows))]
    {
        let _ = Command::new("xdg-open").arg(url).spawn();
    }
    BROWSER_MODE.store(true, Ordering::SeqCst);
}

fn webview2_version() -> Option<String> {
    #[cfg(windows)]
    {
        let keys = [
            r"HKLM\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",
            r"HKLM\SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",
            r"HKCU\SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",
        ];
        for key in keys {
            let output = Command::new("reg").args(["query", key, "/v", "pv"]).output();
            if let Ok(output) = output {
                if output.status.success() {
                    let text = String::from_utf8_lossy(&output.stdout);
                    if let Some(line) = text.lines().find(|line| line.contains("pv")) {
                        let version = line.split_whitespace().last().unwrap_or("").trim();
                        if !version.is_empty() {
                            return Some(version.to_string());
                        }
                    }
                }
            }
        }
    }
    None
}

const IMAGE_EXT: &[&str] = &["jpg", "jpeg", "png", "webp", "bmp", "tif", "tiff"];

#[derive(Serialize)]
struct FileHash {
    path: String,
    sha256: String,
}

#[derive(Clone)]
struct Launch {
    program: PathBuf,
    module: bool,
    cwd: PathBuf,
    data_dir: PathBuf,
    models_dir: PathBuf,
    native_dir: PathBuf,
    port: u16,
    log: PathBuf,
    portable: bool,
}

fn sidecar_name() -> &'static str {
    if cfg!(windows) {
        "kardon-server.exe"
    } else {
        "kardon-server"
    }
}

fn python_name() -> &'static str {
    if cfg!(windows) {
        "python.exe"
    } else {
        "python3"
    }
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

fn hash_one(path: &str) -> Option<FileHash> {
    let mut file = File::open(path).ok()?;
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
        path: path.to_string(),
        sha256: format!("{:x}", hasher.finalize()),
    })
}

/// Хеширование идёт параллельно: на массовом импорте это убирает ожидание
/// последовательного чтения тысяч файлов. Результат детерминирован порядком входа.
#[tauri::command]
fn hash_files(paths: Vec<String>) -> Vec<FileHash> {
    let mut hashes: Vec<Option<FileHash>> = paths
        .into_par_iter()
        .map(|path| hash_one(&path))
        .collect();
    hashes.drain(..).flatten().collect()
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
    #[cfg(target_os = "windows")]
    {
        let _ = Command::new("explorer").arg(path).spawn();
    }
    #[cfg(target_os = "macos")]
    {
        let _ = Command::new("open").arg(path).spawn();
    }
    #[cfg(all(unix, not(target_os = "macos")))]
    {
        let _ = Command::new("xdg-open").arg(path).spawn();
    }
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

fn build_launch(
    app: &tauri::App,
    port: u16,
    data_dir: &Path,
    models_dir: &Path,
    native_dir: &Path,
    cwd: &Path,
) -> Result<Launch, String> {
    let repo = repo_root();
    let exe_dir = std::env::current_exe()
        .ok()
        .and_then(|path| path.parent().map(Path::to_path_buf))
        .unwrap_or_else(|| repo.clone());
    let resource_dir = app.path().resource_dir().unwrap_or_else(|_| repo.clone());
    let server_exe = resource_dir.join("kardon-server").join(sidecar_name());
    let nested_exe = resource_dir
        .join("resources")
        .join("kardon-server")
        .join(sidecar_name());
    let bundled_python = resource_dir.join("python").join(python_name());
    let venv_bin = if cfg!(windows) { "Scripts" } else { "bin" };
    let dev_python = repo.join(".venv").join(venv_bin).join(python_name());

    let (program, module) = if server_exe.exists() {
        (server_exe, false)
    } else if nested_exe.exists() {
        (nested_exe, false)
    } else if bundled_python.exists() {
        (bundled_python, true)
    } else if dev_python.exists() {
        (dev_python, true)
    } else {
        return Err("Python sidecar не найден: ожидается resources/kardon-server или .venv".into());
    };
    let portable = exe_dir.join("portable.flag").exists()
        || std::env::var("KARDON_PORTABLE").map(|value| value == "1").unwrap_or(false);
    Ok(Launch {
        program,
        module,
        cwd: cwd.to_path_buf(),
        data_dir: data_dir.to_path_buf(),
        models_dir: models_dir.to_path_buf(),
        native_dir: native_dir.to_path_buf(),
        port,
        log: data_dir.join("desktop-server.log"),
        portable,
    })
}

fn spawn_launch(launch: &Launch) -> Result<Child, String> {
    let mut command = Command::new(&launch.program);
    if launch.module {
        command.args(["-m", "uvicorn", "web.server:app"]);
    }
    command.args([
        "--host",
        "127.0.0.1",
        "--port",
        &launch.port.to_string(),
        "--log-level",
        "warning",
    ]);
    let _ = fs::create_dir_all(&launch.data_dir);
    let _ = fs::create_dir_all(&launch.cwd);
    if !launch.cwd.exists() {
        return Err(format!("Рабочий каталог запуска недоступен: {}", launch.cwd.display()));
    }
    command.current_dir(&launch.cwd);
    command.env("KARDON_PORT", launch.port.to_string());
    command.env("KARDON_DATA_DIR", &launch.data_dir);
    command.env("KARDON_RESULTS_DB", launch.data_dir.join("results.db"));
    if !launch.models_dir.as_os_str().is_empty() {
        command.env("KARDON_MODELS_DIR", &launch.models_dir);
    }
    command.env("KARDON_NATIVE_DIR", &launch.native_dir);
    command.env("KARDON_PORTABLE", if launch.portable { "1" } else { "0" });
    command.env("PYTHONIOENCODING", "utf-8");
    command.stdin(Stdio::null());
    let file = OpenOptions::new()
        .create(true)
        .append(true)
        .open(&launch.log)
        .map_err(|error| format!("Не удалось открыть {}: {error}", launch.log.display()))?;
    command.stdout(Stdio::from(
        file.try_clone().map_err(|error| error.to_string())?,
    ));
    command.stderr(Stdio::from(file));
    command.spawn().map_err(|error| error.to_string())
}

/// Ограниченный супервизор: перезапускает sidecar после аварии с backoff,
/// но не более MAX_RESTARTS раз и никогда после штатного выхода.
fn supervise() {
    loop {
        std::thread::sleep(Duration::from_secs(3));
        if SHUTDOWN.load(Ordering::SeqCst) {
            return;
        }
        let exited = {
            let mut guard = match SERVER.lock() {
                Ok(guard) => guard,
                Err(_) => return,
            };
            match guard.as_mut() {
                Some(child) => matches!(child.try_wait(), Ok(Some(_))),
                None => false,
            }
        };
        if !exited {
            continue;
        }
        let attempt = RESTARTS.fetch_add(1, Ordering::SeqCst);
        if attempt >= MAX_RESTARTS {
            continue;
        }
        std::thread::sleep(Duration::from_secs(1 << attempt));
        let launch = LAUNCH.lock().ok().and_then(|guard| guard.clone());
        if let Some(launch) = launch {
            if let Ok(child) = spawn_launch(&launch) {
                if let Ok(mut guard) = SERVER.lock() {
                    *guard = Some(child);
                }
                wait_health(launch.port);
            }
        }
    }
}

#[tauri::command]
fn prepare_update() -> Result<(), String> {
    SHUTDOWN.store(true, Ordering::SeqCst);
    if let Ok(mut guard) = SERVER.lock() {
        if let Some(mut child) = guard.take() {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
    Ok(())
}

fn run_setup(app: &mut tauri::App) -> Result<(), String> {
    launcher_log(&format!(
        "KARDON {} starting; exe={}; arch={}; webview2={}",
        env!("CARGO_PKG_VERSION"),
        std::env::current_exe()
            .map(|path| path.display().to_string())
            .unwrap_or_else(|_| "unknown".into()),
        std::env::consts::ARCH,
        webview2_version().unwrap_or_else(|| "not-found".into())
    ));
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
    let cwd = if cfg!(debug_assertions) && repo.exists() {
        repo.clone()
    } else {
        exe_dir.clone()
    };
    // Tauri stores resources either under <resource_dir>/resources or directly
    // under <resource_dir>/kardon-server. In portable mode use an explicit
    // exe_dir/models only when it exists; otherwise fall back to the models
    // bundled inside the sidecar (installed portable launch).
    let bundled_models = [
        resource_dir.join("resources").join("kardon-server").join("_internal").join("models"),
        resource_dir.join("kardon-server").join("_internal").join("models"),
    ]
    .into_iter()
    .find(|path| path.is_dir());
    let models_dir = if exe_dir.join("models").exists() {
        exe_dir.join("models")
    } else if resource_dir.join("models").exists() {
        resource_dir.join("models")
    } else if let Some(bundled) = bundled_models {
        bundled
    } else if cfg!(debug_assertions) && repo.join("models").exists() {
        repo.join("models")
    } else {
        PathBuf::new()
    };
    let native_dir = if exe_dir.join("native").join("bin").exists() {
        exe_dir.join("native")
    } else if resource_dir.join("native").exists() {
        resource_dir.join("native")
    } else {
        repo.join("native")
    };
    let port = free_port();
    let launch = build_launch(app, port, &data_dir, &models_dir, &native_dir, &cwd)?;
    launcher_log(&format!(
        "cwd={}; sidecar={}; data={}; models={}",
        cwd.display(),
        launch.program.display(),
        data_dir.display(),
        if models_dir.as_os_str().is_empty() {
            "(встроенные)".to_string()
        } else {
            models_dir.display().to_string()
        }
    ));
    if let Ok(mut guard) = LAUNCH.lock() {
        *guard = Some(launch.clone());
    }
    let child = spawn_launch(&launch)?;
    if let Ok(mut guard) = SERVER.lock() {
        *guard = Some(child);
    }
    std::thread::spawn(supervise);
    let ready = wait_health(port);
    launcher_log(&format!("sidecar health ready={ready} port={port}"));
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
    let url_text = if std::env::var("KARDON_DEMO").map(|value| value == "1").unwrap_or(false) {
        format!("http://127.0.0.1:{port}/workspace?demo=1")
    } else {
        format!("http://127.0.0.1:{port}")
    };
    let url: tauri::Url = url_text
        .parse()
        .map_err(|error| format!("Некорректный адрес локального сервера: {error}"))?;
    let force_browser = std::env::var("KARDON_BROWSER").map(|value| value == "1").unwrap_or(false);
    let browser_url = if url_text.ends_with("/workspace?demo=1") {
        url_text.clone()
    } else {
        format!("{url_text}/workspace")
    };
    if force_browser {
        open_in_browser(&browser_url);
        return Ok(());
    }
    let window = match WebviewWindowBuilder::new(app, "main", WebviewUrl::External(url))
        .title("KARDON — рабочее пространство")
        .inner_size(1440.0, 920.0)
        .min_inner_size(980.0, 680.0)
        .build()
    {
        Ok(window) => window,
        Err(error) => {
            launcher_log(&format!("webview window failed: {error}"));
            open_in_browser(&browser_url);
            return Ok(());
        }
    };
    if !ready {
        let message = format!(
            "Python sidecar не ответил.\\n\\nЖурнал: {}\\n\\nЕсли окно пустое, закройте KARDON и запустите снова.",
            data_dir.join("desktop-server.log").display()
        );
        launcher_log(&message);
        let escaped = message.replace('\\', "\\\\").replace('\'', "\\'");
        let _ = window.eval(format!(
            "document.body.innerHTML='<main style=\"font:16px system-ui;padding:40px;color:#eee;background:#151020;min-height:100vh\"><h1>KARDON</h1><p>{escaped}</p></main>'"
        ));
    }
    Ok(())
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.iter().any(|value| value == "--browser") {
        std::env::set_var("KARDON_BROWSER", "1");
    }
    launcher_log("launcher started");
    if let Some(index) = args.iter().position(|value| value == "--hash-bench") {
        let folder = args.get(index + 1).cloned().unwrap_or_else(|| ".".into());
        let files = scan_folder(folder);
        let started = Instant::now();
        let hashes = hash_files(files.clone());
        println!(
            "files={} hashed={} ms={}",
            files.len(),
            hashes.len(),
            started.elapsed().as_millis()
        );
        return;
    }
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_updater::Builder::new().build())
        .plugin(tauri_plugin_process::init())
        .invoke_handler(tauri::generate_handler![
            scan_folder,
            hash_files,
            pick_folder,
            reveal_path,
            desktop_info,
            prepare_update
        ])
        .setup(|app| {
            if let Err(error) = run_setup(app) {
                show_error(&format!(
                    "KARDON не смог запуститься.\n\n{error}\n\nЖурнал: {}",
                    launcher_log_path().display()
                ));
                return Err(error.into());
            }
            Ok(())
        })
        .build(tauri::generate_context!());
    let app = match app {
        Ok(app) => app,
        Err(error) => {
            show_error(&format!(
                "KARDON не смог создать приложение.\n\n{error}\n\nЖурнал: {}",
                launcher_log_path().display()
            ));
            return;
        }
    };
    app.run(|_app, event| match event {
        RunEvent::ExitRequested { api, .. } if BROWSER_MODE.load(Ordering::SeqCst) => {
            api.prevent_exit();
        }
        RunEvent::Exit | RunEvent::ExitRequested { .. } => {
            SHUTDOWN.store(true, Ordering::SeqCst);
            if let Ok(mut guard) = SERVER.lock() {
                if let Some(mut child) = guard.take() {
                    let _ = child.kill();
                }
            }
        }
        _ => {}
    });
}
