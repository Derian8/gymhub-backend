import { DemoPanel } from '@/modules/admin/components/DemoPanel'
import { InstalarAplicacion } from '@/shared/components/InstalarAplicacion'
import { PageHeader } from '@/shared/components/UI'
import { useAuthStore } from '@/shared/store/authStore'

export function AjustesPage() {
  const esAdministrador = useAuthStore((estado) => Boolean(estado.user?.is_staff))

  return (
    <div className="page-enter mx-auto max-w-4xl space-y-6" data-testid="ajustes-page">
      <PageHeader title="Ajustes" subtitle="Instala Pulso y administra las opciones de la aplicación." />
      <section aria-labelledby="ajustes-aplicacion" className="card p-4 sm:p-6">
        <h2 id="ajustes-aplicacion" className="text-lg font-semibold">Aplicación</h2>
        <InstalarAplicacion />
      </section>
      {esAdministrador && <DemoPanel />}
    </div>
  )
}
