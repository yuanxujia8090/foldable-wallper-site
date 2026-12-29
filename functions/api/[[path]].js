import { original } from '../../backend/original.mjs'
import { api } from '../../backend/api.mjs'

export function onRequest({ request, env, data }) {
  const url = new URL(request.url)
  if (request.method === 'GET' && url.pathname.startsWith('/api/original/')) return original(url, env.ASSETS)
  // Existing Pages builds skip npm. Only the full build installs the provider middleware.
  if (!data.services && env.APP_MODE) return new Response(null, { status: 503 })
  return api(request, data.services ?? { enabled: false, test: false }, env.SITE_ORIGIN)
}
