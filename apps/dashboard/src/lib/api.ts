type Connection = { base: string; token: string };

export const isTauri = "__TAURI_INTERNALS__" in window;
let connection: Promise<Connection> | null = null;

export async function invoke<T>(cmd: string, args?: Record<string, unknown>): Promise<T> {
  const { invoke: call } = await import("@tauri-apps/api/core");
  return call<T>(cmd, args);
}

async function discover(): Promise<Connection> {
  if (isTauri) return invoke<Connection>("connection");
  const fromHash = /token=([\w-]+)/.exec(location.hash)?.[1];
  if (fromHash) {
    sessionStorage.setItem("kalyps", fromHash);
    history.replaceState(null, "", location.pathname + "#/dashboard");
  }
  const token = sessionStorage.getItem("kalyps");
  if (!token) throw new Error("Abra o painel com o comando 'kalyps dashboard'. Ele autoriza este navegador.");
  return { base: location.port === "5173" ? "http://127.0.0.1:47615" : location.origin, token };
}

export function connect(force = false): Promise<Connection> {
  if (!connection || force) {
    connection = discover();
    connection.catch(() => (connection = null));
  }
  return connection;
}

export async function api<T = any>(method: string, path: string, body?: unknown): Promise<T> {
  const { base, token } = await connect();
  let res: Response;
  try {
    res = await fetch(`${base}/api${path}`, { method, headers: { Authorization: `Bearer ${token}`, ...(body === undefined ? {} : { "Content-Type": "application/json" }) }, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch {
    throw new Error("O serviço local não respondeu. Rode 'kalyps start' e tente de novo.");
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(typeof data?.detail === "string" ? data.detail : `Erro ${res.status} no serviço local.`);
  return data as T;
}

/** Mantém o WebSocket aberto e reconecta com espera crescente. */
export function live(onMessage: (m: any) => void, onState: (up: boolean) => void): () => void {
  let sock: WebSocket | null = null, wait = 500, closed = false, timer = 0;
  const open = async () => {
    try {
      const c = await connect(wait > 500);
      if (closed) return;
      sock = new WebSocket(c.base.replace("http", "ws") + "/ws");
      sock.onopen = () => sock?.send(c.token);
      sock.onmessage = (e) => {
        const m = JSON.parse(e.data);
        if (m.type === "pronto") { wait = 500; onState(true); }
        onMessage(m);
      };
      sock.onclose = retry;
    } catch { retry(); }
  };
  const retry = () => {
    if (closed) return;
    onState(false);
    timer = window.setTimeout(open, wait);
    wait = Math.min(wait * 2, 8000);
  };
  void open();
  return () => { closed = true; clearTimeout(timer); sock?.close(); };
}
