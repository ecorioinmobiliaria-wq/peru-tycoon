#!/usr/bin/env python3
"""
Panel de Control OpenTTD (Dinámicas Tingo)
==========================================

Se conecta al puerto de administración de OpenTTD (15.x / 16.x) y ofrece:
  * un panel web en http://127.0.0.1:8765 con fecha, empresas, jugadores,
    pueblos, chat y consola del servidor;
  * botones para guardar, pausar, enviar mensajes y comandos de consola;
  * control del Game Script "Dinámicas Tingo" (auge de pueblos, nuevas
    industrias, subsidios, premios o multas a empresas, anuncios).

Solo usa la biblioteca estándar de Python 3.9+.

Uso:
    python panel_openttd.py                     (abre el panel web)
    python panel_openttd.py --rcon "companies"  (un comando y sale)
    python panel_openttd.py --gs '{"accion":"estado"}'

Requisitos en openttd.cfg (los deja listos el instalador):
    [network]
    admin_password = <tu clave>
    allow_insecure_admin_login = true
y la partida debe estar abierta como servidor (Multijugador > Crear partida,
o el acceso directo "OpenTTD Servidor").
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import socket
import struct
import sys
import threading
import time
import webbrowser
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = "1.0"

# ---------- Protocolo del puerto de administración ----------
(ADMIN_JOIN, ADMIN_QUIT, ADMIN_UPDATE_FREQUENCY, ADMIN_POLL, ADMIN_CHAT, ADMIN_RCON, ADMIN_GAMESCRIPT, ADMIN_PING,
 ADMIN_EXTERNAL_CHAT) = range(9)
(S_FULL, S_BANNED, S_ERROR, S_PROTOCOL, S_WELCOME, S_NEWGAME, S_SHUTDOWN, S_DATE, S_CLIENT_JOIN, S_CLIENT_INFO,
 S_CLIENT_UPDATE, S_CLIENT_QUIT, S_CLIENT_ERROR, S_COMPANY_NEW, S_COMPANY_INFO, S_COMPANY_UPDATE, S_COMPANY_REMOVE,
 S_COMPANY_ECONOMY, S_COMPANY_STATS, S_CHAT, S_RCON, S_CONSOLE, S_CMD_NAMES, S_CMD_LOGGING_OLD, S_GAMESCRIPT,
 S_RCON_END, S_PONG, S_CMD_LOGGING, S_AUTH_REQUEST, S_ENABLE_ENCRYPTION) = range(100, 130)

UPD_DATE, UPD_CLIENT_INFO, UPD_COMPANY_INFO, UPD_COMPANY_ECONOMY, UPD_COMPANY_STATS, UPD_CHAT, UPD_CONSOLE, UPD_CMD_NAMES, UPD_CMD_LOGGING, UPD_GAMESCRIPT = range(10)
F_POLL, F_DAILY, F_WEEKLY, F_MONTHLY, F_QUARTERLY, F_ANNUALLY, F_AUTOMATIC = (1 << i for i in range(7))

ERRORES = {
    6: "No autorizado: el servidor no acepta el inicio de sesión inseguro. Activa allow_insecure_admin_login = true en openttd.cfg.",
    10: "Clave de administración incorrecta (admin_password).",
}
CLIMAS = ["templado", "ártico", "tropical", "juguetes"]
VEHICULOS = ["trenes", "camiones", "buses", "aviones", "barcos"]


def ottd_date(days: int) -> str:
    """Convierte la fecha interna de OpenTTD (días desde el año 0) a texto."""
    try:
        d = dt.date(1, 1, 1) + dt.timedelta(days=days - 366)
        return d.strftime("%d/%m/%Y")
    except (OverflowError, ValueError):
        return str(days)


class Reader:
    def __init__(self, data: bytes):
        self.d, self.p = data, 0

    def u8(self):
        v = self.d[self.p]; self.p += 1; return v

    def boolean(self):
        return self.u8() != 0

    def u16(self):
        v = struct.unpack_from("<H", self.d, self.p)[0]; self.p += 2; return v

    def u32(self):
        v = struct.unpack_from("<I", self.d, self.p)[0]; self.p += 4; return v

    def i64(self):
        v = struct.unpack_from("<q", self.d, self.p)[0]; self.p += 8; return v

    def string(self):
        end = self.d.index(b"\0", self.p)
        v = self.d[self.p:end].decode("utf-8", "replace"); self.p = end + 1; return v

    def left(self):
        return len(self.d) - self.p


def packet(ptype: int, payload: bytes = b"") -> bytes:
    return struct.pack("<HB", len(payload) + 3, ptype) + payload


def s(text: str) -> bytes:
    return text.encode("utf-8") + b"\0"


# ---------- Cliente ----------
class AdminClient:
    def __init__(self, host: str, port: int, password: str, name: str = "Panel Tingo"):
        self.host, self.port, self.password, self.name = host, port, password, name
        self.sock: socket.socket | None = None
        self.lock = threading.RLock()
        self.send_lock = threading.Lock()
        self.connected = False
        self.error = ""
        self.server: dict = {}
        self.date = ""
        self.companies: dict[int, dict] = {}
        self.clients: dict[int, dict] = {}
        self.chat = deque(maxlen=200)
        self.console = deque(maxlen=400)
        self.gamescript = deque(maxlen=100)
        self.gs_status: dict = {}
        self._gs_building: dict | None = None
        self._rcon_buf: list[str] = []
        self._rcon_done = threading.Event()
        self._rcon_lock = threading.Lock()
        self._stop = False

    # -- conexión --
    def connect(self, timeout: float = 5.0):
        sock = socket.create_connection((self.host, self.port), timeout=timeout)
        sock.settimeout(None)
        self.sock = sock
        self.send(packet(ADMIN_JOIN, s(self.password) + s(self.name) + s(VERSION)))
        # Esperar PROTOCOL/WELCOME o error
        deadline = time.time() + timeout
        while time.time() < deadline:
            ptype, data = self._recv_packet()
            self._handle(ptype, data)
            if ptype == S_WELCOME:
                break
            if ptype in (S_ERROR, S_FULL, S_BANNED):
                raise ConnectionError(self.error)
        else:
            raise TimeoutError("El servidor no respondió al inicio de sesión.")
        self.connected = True
        self.error = ""
        self._subscribe()

    def _subscribe(self):
        for upd, freq in [(UPD_DATE, F_DAILY), (UPD_CLIENT_INFO, F_AUTOMATIC), (UPD_COMPANY_INFO, F_AUTOMATIC),
                          (UPD_COMPANY_ECONOMY, F_WEEKLY), (UPD_COMPANY_STATS, F_WEEKLY), (UPD_CHAT, F_AUTOMATIC),
                          (UPD_CONSOLE, F_AUTOMATIC), (UPD_GAMESCRIPT, F_AUTOMATIC)]:
            self.send(packet(ADMIN_UPDATE_FREQUENCY, struct.pack("<HH", upd, freq)))
        self.poll_all()

    def poll_all(self):
        for upd in (UPD_DATE, UPD_CLIENT_INFO, UPD_COMPANY_INFO, UPD_COMPANY_ECONOMY, UPD_COMPANY_STATS):
            self.send(packet(ADMIN_POLL, struct.pack("<BI", upd, 0xFFFFFFFF)))

    def close(self):
        self._stop = True
        try:
            if self.sock:
                self.send(packet(ADMIN_QUIT))
                self.sock.close()
        except OSError:
            pass

    def send(self, data: bytes):
        with self.send_lock:
            if not self.sock:
                raise ConnectionError("Sin conexión")
            self.sock.sendall(data)

    def _recv_exact(self, n: int) -> bytes:
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("El servidor cerró la conexión")
            buf += chunk
        return buf

    def _recv_packet(self):
        size, ptype = struct.unpack("<HB", self._recv_exact(3))
        return ptype, self._recv_exact(size - 3)

    def loop(self):
        while not self._stop:
            ptype, data = self._recv_packet()
            try:
                self._handle(ptype, data)
            except Exception as exc:  # un paquete raro no debe tumbar el panel
                self.console.append(("panel", f"Error leyendo paquete {ptype}: {exc}"))

    # -- manejo de paquetes --
    def _handle(self, ptype: int, data: bytes):
        r = Reader(data)
        with self.lock:
            if ptype == S_ERROR:
                code = r.u8()
                self.error = ERRORES.get(code, f"Error del servidor (código {code})")
            elif ptype == S_FULL:
                self.error = "El servidor no acepta más administradores."
            elif ptype == S_BANNED:
                self.error = "Esta IP está bloqueada en el servidor."
            elif ptype == S_PROTOCOL:
                self.server["protocolo"] = r.u8()
            elif ptype == S_WELCOME:
                self.server.update(nombre=r.string(), version=r.string(), dedicado=r.boolean())
                r.string()
                self.server.update(semilla=r.u32(), clima=CLIMAS[r.u8()] if r.left() else "", inicio=ottd_date(r.u32()),
                                   mapa=f"{r.u16()}x{r.u16()}")
                self.companies.clear(); self.clients.clear()
            elif ptype == S_NEWGAME:
                self.console.append(("panel", "El servidor inició una partida nueva."))
                self.companies.clear(); self.gs_status = {}
            elif ptype == S_SHUTDOWN:
                self.error = "El servidor se está cerrando."
            elif ptype == S_DATE:
                self.date = ottd_date(r.u32())
            elif ptype == S_CLIENT_INFO:
                cid = r.u32()
                self.clients[cid] = dict(id=cid, ip=r.string(), nombre=r.string())
                r.u8()
                self.clients[cid].update(desde=ottd_date(r.u32()), empresa=r.u8())
            elif ptype == S_CLIENT_UPDATE:
                cid = r.u32(); c = self.clients.setdefault(cid, {"id": cid})
                c.update(nombre=r.string(), empresa=r.u8())
            elif ptype == S_CLIENT_QUIT or ptype == S_CLIENT_ERROR:
                self.clients.pop(r.u32(), None)
            elif ptype == S_COMPANY_INFO:
                cid = r.u8(); c = self.companies.setdefault(cid, {"id": cid})
                c.update(nombre=r.string(), presidente=r.string(), color=r.u8())
                r.boolean()
                c.update(fundada=r.u32(), ia=r.boolean(), quiebra=r.u8())
            elif ptype == S_COMPANY_UPDATE:
                cid = r.u8(); c = self.companies.setdefault(cid, {"id": cid})
                c.update(nombre=r.string(), presidente=r.string(), color=r.u8())
                r.boolean()
                c.update(quiebra=r.u8())
            elif ptype == S_COMPANY_REMOVE:
                self.companies.pop(r.u8(), None)
            elif ptype == S_COMPANY_ECONOMY:
                cid = r.u8(); c = self.companies.setdefault(cid, {"id": cid})
                c.update(dinero=r.i64(), prestamo=r.i64(), ingreso_anual=r.i64(), carga_trimestre=r.u16())
                c.update(valor=r.i64(), rendimiento=r.u16(), carga_ult_trim=r.u16())
            elif ptype == S_COMPANY_STATS:
                cid = r.u8(); c = self.companies.setdefault(cid, {"id": cid})
                c["vehiculos"] = {VEHICULOS[i]: r.u16() for i in range(5)}
                c["estaciones"] = {VEHICULOS[i]: r.u16() for i in range(5)}
            elif ptype == S_CHAT:
                action, _dest, cid, msg = r.u8(), r.u8(), r.u32(), r.string()
                who = self.clients.get(cid, {}).get("nombre", f"#{cid}")
                self.chat.append((time.strftime("%H:%M"), who, msg))
            elif ptype == S_RCON:
                r.u16(); self._rcon_buf.append(r.string())
            elif ptype == S_RCON_END:
                self._rcon_done.set()
            elif ptype == S_CONSOLE:
                origin, text = r.string(), r.string()
                self.console.append((origin, text))
            elif ptype == S_GAMESCRIPT:
                raw = r.string()
                try:
                    obj = json.loads(raw)
                except ValueError:
                    obj = {"tipo": "texto", "mensaje": raw}
                tipo = obj.get("tipo")
                # El Game Script manda el estado en partes pequeñas: cabecera + una por empresa + una por pueblo
                if tipo in ("estado", "reporte_mensual"):
                    obj.update(empresas=[], pueblos=[])
                    self._gs_building = obj
                    self._gs_check_complete()
                elif tipo in ("estado_empresa", "estado_pueblo"):
                    b = self._gs_building if self._gs_building is not None else self.gs_status
                    lista = b.setdefault("empresas" if tipo == "estado_empresa" else "pueblos", [])
                    lista[:] = [x for x in lista if x.get("id") != obj.get("id")] + [obj]
                    self._gs_check_complete()
                else:
                    self.gamescript.append((time.strftime("%H:%M"), obj))
            elif ptype == S_PONG:
                pass

    def _gs_check_complete(self):
        b = self._gs_building
        if b is None:
            return
        if len(b["empresas"]) >= b.get("n_empresas", 0) and len(b["pueblos"]) >= b.get("n_pueblos", 0):
            b["pueblos"].sort(key=lambda t: -t.get("poblacion", 0))
            self.gs_status = b
            self._gs_building = None

    # -- acciones --
    def rcon(self, command: str, timeout: float = 8.0) -> list[str]:
        with self._rcon_lock:
            self._rcon_buf = []
            self._rcon_done.clear()
            self.send(packet(ADMIN_RCON, s(command)))
            self._rcon_done.wait(timeout)
            return list(self._rcon_buf)

    def say(self, text: str, user: str = "Administrador"):
        # Chat externo: aparece en el juego como "[Panel] Administrador: texto" (color verde = 0x07)
        self.send(packet(ADMIN_EXTERNAL_CHAT, s("Panel") + struct.pack("<H", 0x07) + s(user) + s(text)))

    def gs(self, obj: dict):
        self.send(packet(ADMIN_GAMESCRIPT, s(json.dumps(obj, ensure_ascii=False))))

    def snapshot(self) -> dict:
        with self.lock:
            return dict(conectado=self.connected, error=self.error, servidor=self.server, fecha=self.date,
                        empresas=sorted(self.companies.values(), key=lambda c: c["id"]),
                        # el id 1 es el propio servidor dedicado: no es un jugador
                        clientes=sorted((c for c in self.clients.values()
                                         if not (c["id"] == 1 and self.server.get("dedicado"))), key=lambda c: c["id"]),
                        chat=list(self.chat)[-60:], consola=list(self.console)[-120:],
                        gamescript=list(self.gamescript)[-40:], gs=self.gs_status)


class Supervisor:
    """Mantiene la conexión viva y reconecta si la partida se cierra o reinicia."""

    def __init__(self, args):
        self.args = args
        self.client = AdminClient(args.host, args.port, args.password)
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        while True:
            c = AdminClient(self.args.host, self.args.port, self.args.password)
            c.chat, c.console, c.gamescript = self.client.chat, self.client.console, self.client.gamescript
            try:
                c.connect()
                self.client = c
                c.console.append(("panel", f"Conectado a {c.server.get('nombre', '')} ({c.server.get('version', '')})"))
                try:
                    c.gs({"accion": "estado"})
                except OSError:
                    pass
                c.loop()
            except (OSError, ConnectionError, TimeoutError, struct.error, ValueError) as exc:
                c.connected = False
                c.error = c.error or f"Sin conexión con OpenTTD en {self.args.host}:{self.args.port} ({exc}). ¿Está la partida abierta como servidor?"
                self.client = c
            time.sleep(4)


# ---------- Panel web ----------
PAGE = r"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Panel OpenTTD · Dinámicas Tingo</title>
<style>
:root{--bg:#0f1712;--card:#16211a;--line:#24352a;--txt:#e6efe8;--mut:#93a89a;--acc:#5fd08a;--acc2:#2f8f58;--warn:#f2b84b;--bad:#ef6a5a}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 "Segoe UI",system-ui,sans-serif;background:var(--bg);color:var(--txt)}
header{display:flex;align-items:center;gap:16px;padding:14px 22px;border-bottom:1px solid var(--line);background:linear-gradient(90deg,#132219,#0f1712)}
header h1{font-size:18px;margin:0;letter-spacing:.3px}header .tag{color:var(--mut);font-size:12px}
.pill{padding:3px 10px;border-radius:99px;font-size:12px;background:#22332a;color:var(--mut)}.pill.on{background:#1d4a2f;color:#b9f5cf}.pill.off{background:#4a2420;color:#ffc3bb}
main{display:grid;grid-template-columns:repeat(12,1fr);gap:14px;padding:16px 22px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;overflow:hidden}
.card h2{font-size:13px;text-transform:uppercase;letter-spacing:.8px;color:var(--mut);margin:0 0 10px}
.c3{grid-column:span 3}.c4{grid-column:span 4}.c5{grid-column:span 5}.c6{grid-column:span 6}.c7{grid-column:span 7}.c8{grid-column:span 8}.c12{grid-column:span 12}
@media(max-width:1000px){.c3,.c4,.c5,.c6,.c7,.c8{grid-column:span 12}}
.big{font-size:26px;font-weight:600}.mut{color:var(--mut)}
table{width:100%;border-collapse:collapse;font-size:13px}th,td{text-align:left;padding:6px 6px;border-bottom:1px solid var(--line)}th{color:var(--mut);font-weight:500}
td.n{text-align:right;font-variant-numeric:tabular-nums}
.bar{height:6px;background:#22332a;border-radius:4px;overflow:hidden;min-width:60px}.bar i{display:block;height:100%;background:linear-gradient(90deg,var(--acc2),var(--acc))}
.log{height:220px;overflow:auto;font:12px/1.5 Consolas,monospace;background:#0c130f;border-radius:8px;padding:8px;white-space:pre-wrap}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:8px}
input,select{background:#0c130f;border:1px solid var(--line);color:var(--txt);border-radius:8px;padding:7px 9px;font:inherit}
input{flex:1;min-width:120px}
button{background:var(--acc2);color:#fff;border:0;border-radius:8px;padding:8px 12px;font:inherit;cursor:pointer}button:hover{background:var(--acc);color:#0b2414}
button.sec{background:#22332a;color:var(--txt)}button.warn{background:#6b4b16}
.err{color:var(--bad);margin:0 22px}.ok{color:var(--acc)}
</style></head><body>
<header><h1>Panel OpenTTD</h1><span class="tag">Dinámicas Tingo</span><span id="st" class="pill">…</span>
<span class="mut" id="srv"></span><span style="flex:1"></span><span class="big" id="fecha">—</span></header>
<p class="err" id="err"></p>
<main>
<section class="card c8"><h2>Empresas</h2><table id="emp"></table></section>
<section class="card c4"><h2>Partida</h2>
 <div class="row"><button onclick="rc('save panel_'+Date.now())">Guardar partida</button><button class="sec" onclick="rc('pause')">Pausar</button><button class="sec" onclick="rc('unpause')">Reanudar</button></div>
 <div class="row"><input id="cmd" placeholder="Comando de consola (ej. companies, set ...)"><button onclick="rc(v('cmd'))">Ejecutar</button></div>
 <div class="row"><input id="msg" placeholder="Mensaje para todos"><button onclick="post('/api/chat',{msg:v('msg')})">Enviar</button></div>
 <h2 style="margin-top:14px">Jugadores conectados</h2><table id="cli"></table></section>
<section class="card c7"><h2>Pueblos (Game Script)</h2><table id="pue"></table></section>
<section class="card c5"><h2>Dinámicas del juego</h2>
 <div class="row"><button onclick="gs({accion:'evento',tipo:'auge'})">Auge en el mejor pueblo</button><button onclick="gs({accion:'evento',tipo:'industria'})">Nueva industria</button><button onclick="gs({accion:'evento',tipo:'subsidio'})">Subsidio especial</button></div>
 <div class="row"><select id="pueblo"></select><input id="casas" type="number" value="10" style="max-width:80px"><button onclick="gs({accion:'expandir',pueblo:+v('pueblo'),casas:+v('casas')})">Expandir pueblo</button></div>
 <div class="row"><select id="empsel"></select><input id="monto" type="number" value="100000" style="max-width:130px"><button onclick="gs({accion:'bono',empresa:+v('empsel'),monto:+v('monto')})">Premio</button><button class="warn" onclick="gs({accion:'bono',empresa:+v('empsel'),monto:-Math.abs(+v('monto'))})">Multa</button></div>
 <div class="row"><input id="anu" placeholder="Anuncio en el periódico del juego"><button onclick="gs({accion:'anuncio',texto:v('anu')})">Publicar</button></div>
 <div class="row"><button class="sec" onclick="gs({accion:'estado'})">Refrescar datos</button><button class="sec" onclick="gs({accion:'metas_nuevas'})">Regenerar metas</button></div>
 <h2 style="margin-top:14px">Eventos del script</h2><div class="log" id="gsl" style="height:140px"></div></section>
<section class="card c6"><h2>Chat</h2><div class="log" id="chat"></div></section>
<section class="card c6"><h2>Consola del servidor</h2><div class="log" id="con"></div></section>
</main>
<script>
const $=id=>document.getElementById(id),v=id=>$(id).value;
const money=n=>n==null?'—':'£'+Number(n).toLocaleString('es-PE');
const esc=t=>String(t??'').replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
async function post(u,b){const r=await fetch(u,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});const j=await r.json();if(j.salida)alertLog(j.salida.join('\n'));load();return j}
function rc(c){if(c)post('/api/rcon',{cmd:c})}function gs(o){post('/api/gs',o)}
function alertLog(t){const c=$('con');c.textContent+='\n» '+t;c.scrollTop=1e9}
let lastSel={};
function fill(sel,items){const cur=$(sel).value;$(sel).innerHTML=items.map(([k,t])=>`<option value="${k}">${esc(t)}</option>`).join('');if(cur)$(sel).value=cur}
async function load(){let d;try{d=await (await fetch('/api/estado')).json()}catch(e){return}
 $('st').className='pill '+(d.conectado?'on':'off');$('st').textContent=d.conectado?'Conectado':'Desconectado';
 $('err').textContent=d.error||'';$('fecha').textContent=d.fecha||'—';
 const s=d.servidor||{};$('srv').textContent=s.nombre?`${s.nombre} · ${s.version} · mapa ${s.mapa} · ${s.clima}`:'';
 const gsE={};((d.gs||{}).empresas||[]).forEach(e=>gsE[e.id]=e);
 $('emp').innerHTML='<tr><th>Empresa</th><th class=n>Dinero</th><th class=n>Préstamo</th><th class=n>Valor</th><th class=n>Rend.</th><th>Vehículos</th><th>Metas</th></tr>'+
  d.empresas.map(c=>{const g=gsE[c.id]||{};const veh=c.vehiculos?Object.entries(c.vehiculos).filter(x=>x[1]).map(x=>x[1]+' '+x[0]).join(', '):'';
  const m=(g.metas||[]).map(x=>x.cumplida?'✔':'·').join(' ');
  return `<tr><td>${esc(c.nombre)}${c.ia?' <span class=mut>(IA)</span>':''}</td><td class=n>${money(c.dinero)}</td><td class=n>${money(c.prestamo)}</td><td class=n>${money(c.valor)}</td><td class=n>${c.rendimiento??'—'}</td><td>${esc(veh)||'—'}</td><td>${m||'—'}</td></tr>`}).join('');
 $('cli').innerHTML=d.clientes.map(c=>`<tr><td>${esc(c.nombre)}</td><td class=mut>${c.empresa==255?'espectador':'empresa '+(c.empresa+1)}</td></tr>`).join('')||'<tr><td class=mut>Nadie conectado</td></tr>';
 const pu=(d.gs||{}).pueblos||[];
 $('pue').innerHTML='<tr><th>Pueblo</th><th class=n>Habitantes</th><th>Servicio</th><th class=n>Pas.</th><th class=n>Correo</th><th class=n>Crece cada</th></tr>'+
  (pu.length?pu.map(t=>`<tr><td>${esc(t.nombre)}${t.ciudad?' ★':''}</td><td class=n>${t.poblacion.toLocaleString('es-PE')}</td><td><div class=bar><i style="width:${t.servicio}%"></i></div></td><td class=n>${t.pasajeros}%</td><td class=n>${t.correo}%</td><td class=n>${t.dias_crecimiento>=65535?'—':t.dias_crecimiento+' d'}</td></tr>`).join(''):'<tr><td class=mut colspan=6>Sin datos del Game Script todavía (actívalo en Configuración de IA / Game Script).</td></tr>');
 fill('pueblo',pu.map(t=>[t.id,t.nombre]));fill('empsel',d.empresas.map(c=>[c.id,c.nombre]));
 const box=(id,lines)=>{const el=$(id),atEnd=el.scrollTop+el.clientHeight>=el.scrollHeight-20;el.textContent=lines.join('\n');if(atEnd)el.scrollTop=1e9};
 box('chat',d.chat.map(c=>`[${c[0]}] ${c[1]}: ${c[2]}`));box('con',d.consola.map(c=>`[${c[0]}] ${c[1]}`));
 box('gsl',d.gamescript.map(g=>`[${g[0]}] ${JSON.stringify(g[1])}`));}
load();setInterval(load,2000);
</script></body></html>"""


def make_handler(sup: Supervisor):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _json(self, obj, code=200):
            body = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/api/estado":
                return self._json(sup.client.snapshot())
            body = PAGE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            # Solo aceptar peticiones del propio panel (evita que otra web las dispare).
            if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                return self._json({"ok": False, "error": "Tipo de contenido no válido"}, 415)
            try:
                n = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(n) or b"{}")
                c = sup.client
                if not c.connected:
                    return self._json({"ok": False, "error": "Sin conexión con OpenTTD"}, 503)
                if self.path == "/api/rcon":
                    return self._json({"ok": True, "salida": c.rcon(str(body.get("cmd", "")))})
                if self.path == "/api/chat":
                    c.say(str(body.get("msg", ""))[:800])
                    return self._json({"ok": True})
                if self.path == "/api/gs":
                    c.gs(body)
                    if body.get("accion") != "estado":
                        time.sleep(0.3); c.gs({"accion": "estado"})
                    return self._json({"ok": True})
                if self.path == "/api/poll":
                    c.poll_all()
                    return self._json({"ok": True})
                return self._json({"ok": False, "error": "Ruta desconocida"}, 404)
            except (OSError, ValueError) as exc:
                return self._json({"ok": False, "error": str(exc)}, 500)
    return H


def load_password_from_cfg() -> str:
    """Intenta leer admin_password de openttd.cfg / secrets.cfg en Documentos\\OpenTTD."""
    home = os.path.expanduser("~")
    bases = []
    if os.name == "nt":  # carpeta Documentos real (también si está en OneDrive o se llama "Documentos")
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(260)
            if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0:
                bases.append(os.path.join(buf.value, "OpenTTD"))
        except (OSError, AttributeError):
            pass
    for base in (*bases, os.path.join(home, "Documents", "OpenTTD"), os.path.join(home, "OneDrive", "Documents", "OpenTTD"),
                 os.path.join(home, "Documentos", "OpenTTD"), os.path.join(home, ".config", "openttd"),
                 os.path.join(home, ".openttd")):
        for name in ("secrets.cfg", "openttd.cfg"):
            p = os.path.join(base, name)
            if os.path.isfile(p):
                with open(p, encoding="utf-8", errors="replace") as fh:
                    for line in fh:
                        if line.strip().startswith("admin_password"):
                            val = line.split("=", 1)[1].strip()
                            if val:
                                return val
    return ""


def main():
    ap = argparse.ArgumentParser(description="Panel de control para OpenTTD (puerto de administración)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=3977, help="Puerto admin (por defecto 3977)")
    ap.add_argument("--password", default=None, help="admin_password (si no, se lee de openttd.cfg)")
    ap.add_argument("--web-port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--rcon", help="Ejecuta un comando de consola y sale")
    ap.add_argument("--gs", help="Envía un JSON al Game Script y muestra las respuestas")
    args = ap.parse_args()
    args.password = args.password or load_password_from_cfg()
    if not args.password:
        sys.exit("Falta la clave de administración: usa --password o define admin_password en openttd.cfg.")

    if args.rcon or args.gs:
        c = AdminClient(args.host, args.port, args.password)
        c.connect()
        threading.Thread(target=lambda: c.loop(), daemon=True).start()
        if args.rcon:
            print("\n".join(c.rcon(args.rcon)))
        if args.gs:
            c.gs(json.loads(args.gs))
            # El Game Script responde en su siguiente turno (1 a 5 s según el tamaño del mapa)
            deadline = time.time() + 10
            while time.time() < deadline and not c.gamescript and not c.gs_status:
                time.sleep(0.2)
            time.sleep(0.5)
            for _, obj in list(c.gamescript):
                print(json.dumps(obj, ensure_ascii=False, indent=2))
            if c.gs_status:
                print(json.dumps(c.gs_status, ensure_ascii=False, indent=2))
        c.close()
        return

    sup = Supervisor(args)
    httpd = ThreadingHTTPServer(("127.0.0.1", args.web_port), make_handler(sup))
    url = f"http://127.0.0.1:{args.web_port}"
    print(f"Panel listo en {url}  (Ctrl+C para cerrar)")
    if not args.no_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
