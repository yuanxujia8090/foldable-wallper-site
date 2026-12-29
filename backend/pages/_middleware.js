import { production } from '../../backend/providers.mjs'

export function onRequest({ env, data, next }) {
  data.services = production(env)
  return next()
}
