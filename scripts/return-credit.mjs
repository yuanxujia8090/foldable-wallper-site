// Operator only, after reconciling a failed job against the provider and private bucket.
import pg from 'pg'
import { store } from '../backend/store.mjs'

const [, , id, charge] = process.argv
if (!process.env.DATABASE_URL || !/^[0-9a-f-]{36}$/.test(id) || !['billed', 'unbilled'].includes(charge)) {
  throw new Error('Expected DATABASE_URL and arguments: JOB_UUID billed|unbilled')
}
const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL })
try {
  const db = store(() => pool.connect())
  await db.finish(id, 'returned', charge === 'billed')
  console.log('Return recorded. No generation request sent.')
} finally {
  await pool.end()
}
