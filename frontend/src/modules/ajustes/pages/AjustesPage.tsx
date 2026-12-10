import { InstalarAplicacion } from '@/shared/components/InstalarAplicacion'
import { PageHeader } from '@/shared/components/UI'
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { apiClient } from '@/shared/api/client'
import { useAuthStore } from '@/shared/store/authStore'
import { extractApiError } from '@/shared/lib/utils'

export function AjustesPage() {
  const isAdmin = useAuthStore((state) => Boolean(state.user?.is_staff))
  return (
    <div className="page-enter mx-auto max-w-4xl space-y-6" data-testid="ajustes-page">
      <PageHeader title="Ajustes" subtitle="Instala Pulso y administra las opciones de la aplicación." />
      <section aria-labelledby="ajustes-aplicacion" className="card p-4 sm:p-6">
        <h2 id="ajustes-aplicacion" className="text-lg font-semibold">Aplicación</h2>
        <InstalarAplicacion />
      </section>
      {isAdmin && <AltaEntrenador />}
    </div>
  )
}

function AltaEntrenador() {
  const [nombre, setNombre] = useState('')
  const [apellido, setApellido] = useState('')
  const [correo, setCorreo] = useState('')
  const [contrasena, setContrasena] = useState('')
  const consultas = useQueryClient()
  const alta = useMutation({
    mutationFn: async () => (await apiClient.post<{ contrasena_temporal: string }>('/api/admin/entrenadores-asignacion/', { first_name: nombre, last_name: apellido, email: correo })).data,
    onSuccess: (data) => {
      setContrasena(data.contrasena_temporal)
      setNombre(''); setApellido(''); setCorreo('')
      consultas.invalidateQueries({ queryKey: ['entrenadores-asignacion'] })
    },
  })
  return <section className="card space-y-4 p-4 sm:p-6">
    <h2 className="text-lg font-semibold">Crear cuenta de entrenador</h2>
    <p className="text-sm">La cuenta tendrá una contraseña temporal y deberá cambiarla al iniciar sesión.</p>
    <form className="space-y-3" onSubmit={(event) => { event.preventDefault(); setContrasena(''); alta.mutate() }}>
      <label className="block">Nombre<input className="input" required value={nombre} onChange={(event) => setNombre(event.target.value)} /></label>
      <label className="block">Apellido<input className="input" required value={apellido} onChange={(event) => setApellido(event.target.value)} /></label>
      <label className="block">Correo electrónico<input className="input" type="email" required value={correo} onChange={(event) => setCorreo(event.target.value)} /></label>
      <button className="btn-primary" disabled={alta.isPending}>Crear entrenador</button>
    </form>
    {alta.isError && <p role="alert">{extractApiError(alta.error)}</p>}
    {contrasena && <div className="rounded border border-amber-300 p-3"><p>Contraseña temporal: se muestra una sola vez. Entrégala de forma privada.</p><code>{contrasena}</code></div>}
  </section>
}
