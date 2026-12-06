import { describe, it, expect, beforeEach } from 'vitest'
import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { server } from '../mocks/server'
import { renderWithProviders } from '../utils'
import NewAdopterForm from '../../components/adopter/NewAdopterForm'

const BASE_URL = 'http://localhost:8000'

describe('NewAdopterForm', () => {
  let posted: unknown[]

  beforeEach(() => {
    posted = []
    server.use(
      http.get(`${BASE_URL}/util/province`, () =>
        HttpResponse.json([{ id: 'PT', name: 'Pistoia' }]),
      ),
      http.get(`${BASE_URL}/util/comuni`, () =>
        HttpResponse.json([{ id: 'B251', name: 'Buggiano', provincia: 'PT' }]),
      ),
      http.post(`${BASE_URL}/adopter`, async ({ request }) => {
        posted.push(await request.json())
        return HttpResponse.json({})
      }),
    )
  })

  it('shows why it cannot be saved, including on the comune and document type', async () => {
    const user = userEvent.setup()
    renderWithProviders(<NewAdopterForm />)

    await user.click(
      screen.getByRole('button', { name: /salva nuovo adottante/i }),
    )

    expect(
      await screen.findByText('Seleziona il comune di residenza'),
    ).toBeInTheDocument()
    expect(
      screen.getByText('Seleziona il tipo di documento'),
    ).toBeInTheDocument()
    expect(screen.getByLabelText('Comune di residenza')).toHaveClass(
      'p-invalid',
    )
    expect(posted).toHaveLength(0)
  })

  it('shows each text field its own error, not the name one', async () => {
    const user = userEvent.setup()
    renderWithProviders(<NewAdopterForm />)

    await user.type(screen.getByLabelText('Nome'), 'Mario')
    await user.click(
      screen.getByRole('button', { name: /salva nuovo adottante/i }),
    )

    expect(await screen.findByText('Inserisci il cognome')).toBeInTheDocument()
    expect(screen.queryByText('Inserisci il nome')).not.toBeInTheDocument()
    expect(screen.getAllByText('Inserisci il cognome')).toHaveLength(1)
  })

  it('sends the adopter once the required fields are filled', async () => {
    const user = userEvent.setup()
    renderWithProviders(<NewAdopterForm />)

    await user.type(screen.getByLabelText('Nome'), 'Mario')
    await user.type(screen.getByLabelText('Cognome'), 'Rossi')
    await user.type(
      screen.getByLabelText('Codice fiscale'),
      'RSSMRA80E12G713T',
    )
    const comune = screen.getByLabelText('Comune di residenza')
    await waitFor(() => expect(comune).toBeEnabled())
    await user.type(comune, 'bugg')
    await user.click(await screen.findByText('Buggiano'))
    await user.click(screen.getByText('Tipo documento').nextElementSibling!)
    await user.click(await screen.findByText('Carta di identità'))
    await user.type(screen.getByLabelText('Numero documento'), 'CA12345AB')
    await user.type(screen.getByLabelText('Ente emissione'), 'Comune')
    await user.type(screen.getByLabelText('Telefono'), '3331234567')
    await user.click(
      screen.getByRole('button', { name: /salva nuovo adottante/i }),
    )

    await waitFor(() => expect(posted).toHaveLength(1))
    expect(posted[0]).toMatchObject({
      residence_city_code: 'B251',
      document_type: 'id',
      document_issuer: 'Comune',
    })
  })
})
