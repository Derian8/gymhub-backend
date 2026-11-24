import { expect, test } from '@playwright/test'

// Ejecutar sobre npm run build + npm run preview; el SW no se registra en modo dev.
test('publica manifiesto e iconos y ofrece una página sin conexión sin cachear datos', async ({ page, context }) => {
  await page.goto('/login')
  await expect(page.getByRole('region', { name: 'Instalar Pulso' })).toHaveCount(0)
  await expect(page).toHaveTitle('Pulso')
  const manifiesto = await page.evaluate(async () => {
    const enlace = document.querySelector<HTMLLinkElement>('link[rel="manifest"]')!
    return (await fetch(enlace.href)).json()
  })
  expect(manifiesto).toMatchObject({ name: 'Pulso', short_name: 'Pulso', display: 'standalone', start_url: '/', scope: '/' })
  for (const icono of manifiesto.icons) {
    const dimensiones = await page.evaluate(async (src: string) => {
      const imagen = new Image()
      imagen.src = src
      await imagen.decode()
      return `${imagen.naturalWidth}x${imagen.naturalHeight}`
    }, icono.src)
    expect(dimensiones).toBe(icono.sizes)
  }
  await page.evaluate(async () => { await navigator.serviceWorker.ready })
  await page.reload()
  await expect.poll(() => page.evaluate(() => Boolean(navigator.serviceWorker.controller))).toBe(true)
  await context.setOffline(true)
  await page.goto('/plans/my')
  await expect(page.getByRole('heading', { name: 'Necesitas conexión para continuar' })).toBeVisible()
  // No se sustituye un error de API por HTML, incluso en navegaciones directas.
  const paginaApi = await context.newPage()
  await expect(paginaApi.goto('/api/prueba-pwa/')).rejects.toThrow()
  await paginaApi.close()
  const rutasGuardadas = await page.evaluate(async () => {
    const claves = await caches.keys()
    return (await Promise.all(claves.filter((clave) => clave.startsWith('pulso-')).map(async (clave) => (
      await (await caches.open(clave)).keys()
    )))).flat().map((solicitud) => new URL(solicitud.url).pathname)
  })
  expect(rutasGuardadas).toEqual(['/sin-conexion.html'])
  await context.setOffline(false)
  await page.getByRole('link', { name: 'Volver a intentar' }).click()
  await expect(page).toHaveURL(/\/login$/)
})
