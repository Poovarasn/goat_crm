import http from 'http'
import path from 'path'
import fs from 'fs'
import { fileURLToPath } from 'url'
import QRCode from 'qrcode'
import pino from 'pino'
import makeWASocket, {
  DisconnectReason,
  fetchLatestBaileysVersion,
  useMultiFileAuthState,
} from '@whiskeysockets/baileys'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)

process.on('unhandledRejection', (err) => {
  console.error('WhatsApp Bridge unhandledRejection:', err?.message || err)
})
process.on('uncaughtException', (err) => {
  console.error('WhatsApp Bridge uncaughtException:', err?.message || err)
})

const PORT = Number(process.env.WA_BRIDGE_PORT || 8002)
const AUTH_DIR = path.resolve(__dirname, '..', 'data', 'wa-session')

let sock = null
let state = {
  status: 'disconnected', // disconnected | connecting | qr | connected
  qr_data_url: null,
  phone: null,
  name: null,
  error: null,
}

function ensureAuthDir() {
  fs.mkdirSync(AUTH_DIR, { recursive: true })
}

async function startSocket() {
  if (sock && (state.status === 'connecting' || state.status === 'qr' || state.status === 'connected')) {
    return
  }
  ensureAuthDir()
  state = { status: 'connecting', qr_data_url: null, phone: null, name: null, error: null }

  try {
    const { state: authState, saveCreds } = await useMultiFileAuthState(AUTH_DIR)
    const { version } = await fetchLatestBaileysVersion()

    sock = makeWASocket({
      version,
      auth: authState,
      logger: pino({ level: 'silent' }),
      printQRInTerminal: false,
      browser: ['Goat Farm CRM', 'Chrome', '1.0.0'],
    })

    sock.ev.on('creds.update', saveCreds)

    sock.ev.on('connection.update', async (update) => {
      const { connection, lastDisconnect, qr } = update

      if (qr) {
        try {
          const dataUrl = await QRCode.toDataURL(qr, { width: 280, margin: 2 })
          state = { ...state, status: 'qr', qr_data_url: dataUrl, error: null }
        } catch (err) {
          state = { ...state, error: String(err?.message || err) }
        }
      }

      if (connection === 'open') {
        const jid = sock?.user?.id || ''
        const phone = jid.split(':')[0].split('@')[0]
        state = {
          status: 'connected',
          qr_data_url: null,
          phone: phone || null,
          name: sock?.user?.name || 'WhatsApp Linked Device',
          error: null,
        }
      }

      if (connection === 'close') {
        const statusCode = lastDisconnect?.error?.output?.statusCode
        const loggedOut = statusCode === DisconnectReason.loggedOut
        sock = null
        if (loggedOut) {
          fs.rmSync(AUTH_DIR, { recursive: true, force: true })
          state = { status: 'disconnected', qr_data_url: null, phone: null, name: null, error: 'Logged out' }
        } else {
          // Reconnect automatically if not explicitly logged out
          state = { ...state, status: 'connecting', qr_data_url: null }
          setTimeout(() => {
            startSocket().catch(() => {})
          }, 2000)
        }
      }
    })
  } catch (err) {
    sock = null
    state = {
      status: 'disconnected',
      qr_data_url: null,
      phone: null,
      name: null,
      error: String(err?.message || err),
    }
  }
}

async function disconnectSocket() {
  try {
    if (sock) {
      await sock.logout().catch(() => {})
      sock.end?.()
    }
  } finally {
    sock = null
    fs.rmSync(AUTH_DIR, { recursive: true, force: true })
    state = { status: 'disconnected', qr_data_url: null, phone: null, name: null, error: null }
  }
}

function readJson(req) {
  return new Promise((resolve, reject) => {
    let body = ''
    req.on('data', (chunk) => {
      body += chunk
      if (body.length > 1e6) req.destroy()
    })
    req.on('end', () => {
      try {
        resolve(body ? JSON.parse(body) : {})
      } catch (e) {
        reject(e)
      }
    })
  })
}

function sendJson(res, code, data) {
  res.writeHead(code, { 'Content-Type': 'application/json' })
  res.end(JSON.stringify(data))
}

const server = http.createServer(async (req, res) => {
  if (req.method === 'GET' && req.url === '/status') {
    return sendJson(res, 200, state)
  }

  if (req.method === 'POST' && req.url === '/connect') {
    startSocket().catch(() => {})
    // Wait briefly so initial QR or connecting state is populated
    await new Promise((r) => setTimeout(r, 1200))
    return sendJson(res, 200, state)
  }

  if (req.method === 'POST' && req.url === '/disconnect') {
    await disconnectSocket()
    return sendJson(res, 200, state)
  }

  if (req.method === 'POST' && req.url === '/send') {
    if (!sock || state.status !== 'connected') {
      return sendJson(res, 400, { detail: 'WhatsApp QR session is not connected.' })
    }
    try {
      const { phone, message } = await readJson(req)
      const digits = String(phone || '').replace(/\D/g, '')
      if (!digits || !message) {
        return sendJson(res, 400, { detail: 'phone and message are required.' })
      }
      const jid = `${digits}@s.whatsapp.net`
      const sent = await sock.sendMessage(jid, { text: String(message) })
      return sendJson(res, 200, { sent: true, message_id: sent?.key?.id || null })
    } catch (err) {
      return sendJson(res, 500, { detail: String(err?.message || err) })
    }
  }

  sendJson(res, 404, { detail: 'Not found' })
})

server.listen(PORT, '127.0.0.1', () => {
  console.log(`WhatsApp QR Bridge listening on http://127.0.0.1:${PORT}`)
  // Auto-resume if previous session exists
  if (fs.existsSync(path.join(AUTH_DIR, 'creds.json'))) {
    startSocket().catch(() => {})
  }
})
