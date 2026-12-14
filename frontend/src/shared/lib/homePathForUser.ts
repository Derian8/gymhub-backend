import type { PerfilUsuario, User } from '@/shared/types'

export function homePathForUser(user: User, context?: PerfilUsuario | null) {
  const selected = context || user.contexto_predeterminado
  if (selected === 'cliente') return '/today'
  if (selected === 'administrador') return '/dashboard/admin'
  if (selected === 'entrenador' || user.role === 'trainer') return '/dashboard/trainer'
  if (user.is_staff) return '/dashboard/admin'
  return '/today'
}
