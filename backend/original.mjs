// Preview hosts may not be in the existing image bucket's CORS allowlist.
export async function original(url, assets) {
  const id = url.pathname.slice('/api/original/'.length)
  if (!/^[a-z0-9-]{1,64}$/.test(id)) return new Response(null, { status: 404 })
  const catalog = await assets.fetch(new URL('/maker/catalog.json', url))
  const item = (await catalog.json()).items.find((row) => row.id === id)
  if (!item?.full.startsWith('https://img.unfoldpaper.com/wallpapers/'))
    return new Response(null, { status: 404 })
  const response = await fetch(item.full, { redirect: 'manual' })
  if (!response.ok || response.headers.get('Content-Type') !== 'image/webp')
    return new Response(null, { status: 502 })
  return new Response(response.body, {
    headers: {
      'Content-Type': 'image/webp',
      'Cache-Control': 'public, max-age=600',
      'X-Content-Type-Options': 'nosniff'
    }
  })
}
