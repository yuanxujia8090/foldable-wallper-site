import { original } from '../../backend/original.mjs'
import { api } from '../../backend/api.mjs'
import { production } from '../../backend/providers.mjs'

export function onRequest({ request, env }) {
  const url = new URL(request.url)
  if (request.method === 'GET' && url.pathname.startsWith('/api/original/')) return original(url, env.ASSETS)
  return api(request, production(env), env.SITE_ORIGIN)
}
