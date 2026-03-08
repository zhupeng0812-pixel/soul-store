import { spawn } from 'node:child_process'
import path from 'node:path'
import readline from 'node:readline'
import { fileURLToPath } from 'node:url'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const repoRoot = path.resolve(__dirname, '../../..')
const desktopRuntimeRoot = path.join(repoRoot, 'soul-desktop/runtime-python')

let daemonProcess = null
let restarting = false
const pendingCalls = new Map()

function send(message) {
  if (process.send) {
    process.send(message)
  }
}

function failPendingCalls(errorMessage) {
  for (const [id] of pendingCalls) {
    send({
      type: 'reply',
      id,
      ok: false,
      error: errorMessage,
    })
    pendingCalls.delete(id)
  }
}

function runtimeCommand() {
  if (process.env.SOUL_DESKTOP_RUNTIME_CMD) {
    const parts = process.env.SOUL_DESKTOP_RUNTIME_CMD.trim().split(/\s+/)
    return {
      command: parts[0],
      args: parts.slice(1),
      cwd: repoRoot,
    }
  }

  return {
    command: 'uv',
    args: ['run', '--project', desktopRuntimeRoot, 'python', '-m', 'soul_desktop_runtime'],
    cwd: repoRoot,
  }
}

function handleDaemonLine(line) {
  if (!line) return
  try {
    const message = JSON.parse(line)
    if (message?.type === 'reply' && message.id) {
      pendingCalls.delete(message.id)
    }
    send(message)
  } catch (error) {
    console.error('[desktop-runtime] failed to parse daemon line', error, line)
  }
}

function startDaemon() {
  if (daemonProcess?.connected !== false && daemonProcess?.exitCode == null && daemonProcess?.stdin) {
    return daemonProcess
  }

  const runtime = runtimeCommand()
  const child = spawn(runtime.command, runtime.args, {
    cwd: runtime.cwd,
    env: {
      ...process.env,
      PYTHONUNBUFFERED: '1',
      PYTHONPATH: `${desktopRuntimeRoot}${path.delimiter}${process.env.PYTHONPATH || ''}`,
    },
    stdio: ['pipe', 'pipe', 'pipe'],
  })

  child.stdout.setEncoding('utf-8')
  child.stderr.setEncoding('utf-8')

  const output = readline.createInterface({ input: child.stdout })
  output.on('line', handleDaemonLine)
  child.stderr.on('data', (chunk) => {
    const text = String(chunk || '').trim()
    if (text) {
      console.error('[desktop-runtime]', text)
    }
  })
  child.on('error', (error) => {
    console.error('[desktop-runtime] daemon spawn failed', error)
    failPendingCalls(error.message || 'Local runtime daemon failed to start')
  })
  child.on('exit', (code, signal) => {
    daemonProcess = null
    if (restarting) return
    const message = `Local runtime daemon exited (${signal || code || 'unknown'})`
    console.error('[desktop-runtime]', message)
    failPendingCalls(message)
  })

  daemonProcess = child
  return child
}

function callDaemon(message) {
  const child = startDaemon()
  pendingCalls.set(message.id, true)
  child.stdin.write(`${JSON.stringify(message)}\n`)
}

process.on('message', (message) => {
  if (!message?.id || !message?.method) return
  try {
    callDaemon(message)
  } catch (error) {
    send({
      type: 'reply',
      id: message.id,
      ok: false,
      error: error instanceof Error ? error.message : 'Runtime bridge error',
    })
  }
})

process.on('disconnect', () => {
  restarting = true
  if (daemonProcess && daemonProcess.exitCode == null) {
    daemonProcess.kill('SIGTERM')
  }
})
