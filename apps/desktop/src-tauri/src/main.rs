#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
//! Aplicativo desktop do KALYPS: janela principal, bandeja, Island e notificações.
//! Nenhuma regra de negócio vive aqui; tudo vem do serviço local em 127.0.0.1.

use serde::Serialize;
use std::{fs, path::PathBuf, process::Command, sync::Mutex, time::Duration};
use tauri::{
    menu::{Menu, MenuItem, PredefinedMenuItem},
    tray::TrayIconBuilder,
    AppHandle, Manager, PhysicalPosition, WebviewUrl, WebviewWindowBuilder, WindowEvent,
};
use tauri_plugin_autostart::ManagerExt;
use tauri_plugin_notification::NotificationExt;

#[derive(Serialize, Clone)]
struct Connection {
    base: String,
    token: String,
}

struct TrayReady(Mutex<bool>);

fn data_dir() -> PathBuf {
    if let Some(dir) = std::env::var_os("KALYPS_DATA") {
        return dir.into();
    }
    std::env::var_os("XDG_DATA_HOME")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from(std::env::var_os("HOME").unwrap_or_default()).join(".local/share"))
        .join("kalyps")
}

fn read_connection() -> Option<Connection> {
    let token = fs::read_to_string(data_dir().join("token")).ok()?.trim().to_string();
    let port = fs::read_to_string(data_dir().join("port"))
        .ok()
        .and_then(|p| p.trim().parse::<u16>().ok())
        .unwrap_or(47615);
    Some(Connection { base: format!("http://127.0.0.1:{port}"), token })
}

fn port_open(conn: &Connection) -> bool {
    conn.base
        .trim_start_matches("http://")
        .parse()
        .map(|addr| std::net::TcpStream::connect_timeout(&addr, Duration::from_millis(300)).is_ok())
        .unwrap_or(false)
}

/// Garante o serviço local no ar e devolve endereço e token de acesso.
#[tauri::command(async)]
fn connection() -> Result<Connection, String> {
    if let Some(c) = read_connection().filter(port_open) {
        return Ok(c);
    }
    let status = Command::new("kalyps").arg("start").status();
    for _ in 0..40 {
        if let Some(c) = read_connection().filter(port_open) {
            return Ok(c);
        }
        std::thread::sleep(Duration::from_millis(200));
    }
    Err(match status {
        Err(e) => format!("Não foi possível executar 'kalyps start': {e}"),
        Ok(_) => "O serviço local não respondeu. Execute 'kalyps doctor' no terminal.".into(),
    })
}

#[tauri::command]
fn notify(app: AppHandle, title: String, body: String) -> Result<(), String> {
    app.notification().builder().title(title).body(body).show().map_err(|e| e.to_string())
}

#[tauri::command]
fn autostart(app: AppHandle, enable: Option<bool>) -> Result<bool, String> {
    let m = app.autolaunch();
    if let Some(on) = enable {
        if on { m.enable() } else { m.disable() }.map_err(|e| e.to_string())?;
    }
    m.is_enabled().map_err(|e| e.to_string())
}

fn show_main(app: &AppHandle) {
    if let Some(w) = app.get_webview_window("main") {
        let _ = w.show();
        let _ = w.unminimize();
        let _ = w.set_focus();
    }
}

#[tauri::command]
fn open_main(app: AppHandle) {
    show_main(&app);
}

/// Mostra ou oculta a Island. A posição é um pedido ao compositor: no Wayland nativo
/// ele pode ser ignorado, e a bandeja continua como alternativa.
#[tauri::command(async)]
fn island(app: AppHandle, show: bool, position: String) -> Result<(), String> {
    if !show {
        if let Some(w) = app.get_webview_window("island") {
            w.close().map_err(|e| e.to_string())?;
        }
        return Ok(());
    }
    let win = match app.get_webview_window("island") {
        Some(w) => w,
        None => WebviewWindowBuilder::new(&app, "island", WebviewUrl::App("index.html".into()))
            .title("KALYPS Island")
            .inner_size(340.0, 52.0)
            .decorations(false)
            .transparent(true)
            .always_on_top(true)
            .skip_taskbar(true)
            // com resizable(false) o GTK impõe altura mínima de 200 px
            .min_inner_size(340.0, 52.0)
            .max_inner_size(340.0, 230.0)
            .focused(false)
            .build()
            .map_err(|e| e.to_string())?,
    };
    if let Ok(Some(m)) = win.primary_monitor() {
        // o tamanho real só é conhecido depois que o compositor mapeia a janela
        let (mw, mh) = (m.size().width as i32, m.size().height as i32);
        let (w, h) = ((340.0 * m.scale_factor()) as i32, (52.0 * m.scale_factor()) as i32);
        let (x, y) = match position.as_str() {
            "superior-direita" => (mw - w - 16, 16),
            "lateral-direita" => (mw - w - 16, (mh - h) / 2),
            "lateral-esquerda" => (16, (mh - h) / 2),
            _ => ((mw - w) / 2, 12),
        };
        let _ = win.set_position(PhysicalPosition::new(m.position().x + x, m.position().y + y));
    }
    Ok(())
}

fn run_cli(arg: &'static str) {
    std::thread::spawn(move || {
        if let Err(e) = Command::new("kalyps").arg(arg).status() {
            eprintln!("kalyps {arg}: {e}");
        }
    });
}

fn build_tray(app: &AppHandle) -> tauri::Result<()> {
    let item = |id: &str, label: &str| MenuItem::with_id(app, id, label, true, None::<&str>);
    let menu = Menu::with_items(
        app,
        &[
            &item("open", "Abrir KALYPS")?,
            &PredefinedMenuItem::separator(app)?,
            &item("resume", "Retomar monitoramento")?,
            &item("pause", "Pausar monitoramento")?,
            &PredefinedMenuItem::separator(app)?,
            &item("quit", "Fechar aplicativo")?,
        ],
    )?;
    let mut tray = TrayIconBuilder::with_id("kalyps").tooltip("KALYPS").menu(&menu).on_menu_event(|app, e| {
        match e.id.as_ref() {
            "open" => show_main(app),
            "resume" => run_cli("resume"),
            "pause" => run_cli("pause"),
            "quit" => app.exit(0),
            _ => {}
        }
    });
    if let Some(icon) = app.default_window_icon() {
        tray = tray.icon(icon.clone());
    }
    tray.build(app)?;
    Ok(())
}

fn main() {
    let hidden = std::env::args().any(|a| a == "--hidden");
    tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _, _| show_main(app)))
        .plugin(tauri_plugin_notification::init())
        .plugin(tauri_plugin_autostart::init(
            tauri_plugin_autostart::MacosLauncher::LaunchAgent,
            Some(vec!["--hidden"]),
        ))
        .manage(TrayReady(Mutex::new(false)))
        .setup(move |app| {
            match build_tray(app.handle()) {
                Ok(()) => *app.state::<TrayReady>().0.lock().unwrap() = true,
                Err(e) => eprintln!("Bandeja indisponível: {e}"),
            }
            if !hidden {
                show_main(app.handle());
            }
            Ok(())
        })
        .on_window_event(|window, event| {
            // Com bandeja, fechar a janela mantém o aplicativo disponível nela.
            if let WindowEvent::CloseRequested { api, .. } = event {
                if window.label() == "main" && *window.state::<TrayReady>().0.lock().unwrap() {
                    api.prevent_close();
                    let _ = window.hide();
                }
            }
        })
        .invoke_handler(tauri::generate_handler![connection, notify, autostart, open_main, island])
        .run(tauri::generate_context!())
        .expect("falha ao iniciar o KALYPS");
}
