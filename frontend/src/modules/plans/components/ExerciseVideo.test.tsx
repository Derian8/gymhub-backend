import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { ExerciseVideo } from './ExerciseVideo'

const navegador = window as unknown as { happyDOM: { settings: { disableIframePageLoading: boolean } } }
navegador.happyDOM.settings.disableIframePageLoading = true

afterEach(cleanup)

describe('ExerciseVideo', () => {
  it('reproduce videos propios del catálogo con controles y atribución', () => {
    render(<ExerciseVideo url="https://www.pulsocr.me/ejercicios-gimnasio/leg-press.mp4" />)
    const video = screen.getByLabelText('Video del catálogo')
    expect(video.tagName).toBe('VIDEO')
    expect(video).toHaveAttribute('controls')
    expect(video).toHaveAttribute('preload', 'none')
    expect(screen.getByRole('link', { name: 'Fuentes y créditos' })).toHaveAttribute('href', '/ejercicios-gimnasio/creditos.html')
  })

  it('conserva YouTube y no duplica el mismo video en dos formatos de enlace', () => {
    const vista = render(<ExerciseVideo url="https://youtu.be/abcdefghijk" extraUrl="https://www.youtube.com/watch?v=abcdefghijk" />)
    expect(vista.container.querySelectorAll('iframe')).toHaveLength(1)
    expect(screen.getByTitle('Video del catálogo')).toHaveAttribute('src', 'https://www.youtube-nocookie.com/embed/abcdefghijk')
  })

  it('permite mostrar video propio y una demostración adicional de YouTube', () => {
    render(<ExerciseVideo url="https://www.pulsocr.me/ejercicios-gimnasio/leg-press.mp4" extraUrl="https://youtu.be/abcdefghijk" />)
    expect(screen.getByLabelText('Video del catálogo').tagName).toBe('VIDEO')
    expect(screen.getByTitle('Video agregado').tagName).toBe('IFRAME')
  })

  it.each([
    'https://otro.test/ejercicios-gimnasio/leg-press.mp4',
    'https://otro.test/?url=https://youtu.be/abcdefghijk',
    'javascript:alert(1)',
    'https://www.pulsocr.me/ejercicios-gimnasio/falso.html',
  ])('rechaza una fuente no admitida: %s', (url) => {
    const vista = render(<ExerciseVideo url={url} pending />)
    expect(vista.container.querySelector('iframe,video')).toBeNull()
    expect(screen.getByText(/Video pendiente/)).toBeInTheDocument()
  })
})
