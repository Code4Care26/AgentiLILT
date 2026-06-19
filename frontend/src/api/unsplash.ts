export type LocationPhoto = {
  url: string
  authorName: string
  authorUrl: string
}

const ACCESS_KEY = import.meta.env.VITE_UNSPLASH_ACCESS_KEY
const UTM = 'utm_source=lilt_volontari&utm_medium=referral'

// In-memory cache so we don't re-hit the API for the same location.
const cache = new Map<string, LocationPhoto | null>()
const inflight = new Map<string, Promise<LocationPhoto | null>>()

export const isUnsplashEnabled = () => Boolean(ACCESS_KEY)

/**
 * Fetch a single landscape photo for a location query via the official
 * Unsplash API. Returns null when no key is configured or nothing is found.
 */
export const fetchLocationPhoto = async (location: string): Promise<LocationPhoto | null> => {
  const query = location.trim()
  if (!ACCESS_KEY || !query) return null

  const key = query.toLowerCase()
  if (cache.has(key)) return cache.get(key) ?? null
  const pending = inflight.get(key)
  if (pending) return pending

  const request = (async (): Promise<LocationPhoto | null> => {
    try {
      const params = new URLSearchParams({
        query,
        orientation: 'landscape',
        per_page: '1',
        content_filter: 'high',
      })
      const res = await fetch(`https://api.unsplash.com/search/photos?${params.toString()}`, {
        headers: {
          Authorization: `Client-ID ${ACCESS_KEY}`,
          'Accept-Version': 'v1',
        },
      })
      if (!res.ok) return null
      const data = await res.json()
      const first = data?.results?.[0]
      if (!first) return null
      const photo: LocationPhoto = {
        url: first.urls?.regular ?? first.urls?.full ?? '',
        authorName: first.user?.name ?? 'Unsplash',
        authorUrl: `${first.user?.links?.html ?? 'https://unsplash.com'}?${UTM}`,
      }
      if (!photo.url) return null
      cache.set(key, photo)
      return photo
    } catch {
      return null
    } finally {
      inflight.delete(key)
    }
  })()

  inflight.set(key, request)
  return request
}
