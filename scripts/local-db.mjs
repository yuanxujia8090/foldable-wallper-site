// A disposable PostgreSQL cluster, reachable only via a private Unix socket.
import { execFileSync } from 'node:child_process'
import { mkdtempSync, readFileSync, rmSync } from 'node:fs'
import pg from 'pg'

export async function localDB() {
  const dir = mkdtempSync('/tmp/unfold-pg-')
  const run = (cmd, ...args) => execFileSync(cmd, ['-D', dir, ...args], { stdio: 'pipe' })
  run('initdb', '-A', 'trust', '-E', 'UTF8', '--no-locale')
  run('pg_ctl', '-w', '-l', dir + '/db.log', '-o', '-k ' + dir + " -h ''", 'start')
  const pool = new pg.Pool({ host: dir, database: 'postgres' })
  function stop() {
    run('pg_ctl', '-w', '-m', 'fast', 'stop')
    rmSync(dir, { recursive: true, force: true })
  }
  process.once('exit', stop)
  try {
    await pool.query(readFileSync(new URL('../backend/schema.sql', import.meta.url), 'utf8'))
  } catch (error) {
    process.off('exit', stop)
    stop()
    throw error
  }
  return {
    connect: () => pool.connect(),
    close: async () => {
      await pool.end()
      process.off('exit', stop)
      stop()
    }
  }
}
