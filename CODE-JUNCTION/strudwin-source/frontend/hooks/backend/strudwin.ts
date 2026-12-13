// Auto-generated from the files in `/backend`. Do not edit.
// Edits are discarded the next time these hooks are regenerated. Add or remove files under
// `/backend` instead.

/**
 * Hooks generated from this app's backend functions.
 *
 * Each hook returns `{ data, loading, error, dataAccessErrors, trigger }` and fetches
 * nothing on its own — `data` stays `null` until `trigger()` settles. To load on mount:
 *
 *   const { data, loading, error, trigger } = useGetTodos()
 *   useEffect(() => {
 *     trigger()
 *   }, [trigger])
 *
 * `data` is the backend function's return value verbatim. A function declaring
 * `Promise<{ data: Todo[] }>` gives you `data.data`, not an array. If `data` does not
 * match the type you expect, fix the access path rather than casting.
 *
 * See `useBackendFunction` for parameters, `cachePolicy` and streaming.
 */

import { useBackendFunction } from '../useBackendFunction'

/** Calls `/backend/strudwin/deleteDesign.ts`. `data` is `null` until `trigger()` runs, and holds that function's return value as-is. */
export function useDeleteDesign(options?: { cachePolicy?: 'stale-while-revalidate' }) {
  return useBackendFunction('/backend/strudwin/deleteDesign.ts', options)
}

/** Calls `/backend/strudwin/getDesign.ts`. `data` is `null` until `trigger()` runs, and holds that function's return value as-is. */
export function useGetDesign(options?: { cachePolicy?: 'stale-while-revalidate' }) {
  return useBackendFunction('/backend/strudwin/getDesign.ts', options)
}

/** Calls `/backend/strudwin/listDesigns.ts`. `data` is `null` until `trigger()` runs, and holds that function's return value as-is. */
export function useListDesigns(options?: { cachePolicy?: 'stale-while-revalidate' }) {
  return useBackendFunction('/backend/strudwin/listDesigns.ts', options)
}

/** Calls `/backend/strudwin/saveDesign.ts`. `data` is `null` until `trigger()` runs, and holds that function's return value as-is. */
export function useSaveDesign(options?: { cachePolicy?: 'stale-while-revalidate' }) {
  return useBackendFunction('/backend/strudwin/saveDesign.ts', options)
}
