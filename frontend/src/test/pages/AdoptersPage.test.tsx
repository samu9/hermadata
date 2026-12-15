import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { screen, waitFor } from '@testing-library/react'
import { renderWithProviders, setupAuthenticatedUser, clearAuthState } from '../utils'
import AdoptersPage from '../../pages/AdoptersPage'
import { Permission } from '../../constants'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { server } from '../mocks/server'
import { mockAdopters } from '../mocks/data'

const BASE_URL = 'http://localhost:8000'

describe('AdoptersPage', () => {
  beforeEach(() => {
    setupAuthenticatedUser(false, [Permission.BROWSE_ADOPTERS])
    vi.spyOn(window, 'location', 'get').mockReturnValue({
      ...window.location,
      href: '',
    } as Location)
  })

  afterEach(() => {
    clearAuthState()
    vi.restoreAllMocks()
  })

  it('renders the page title "Adottanti"', async () => {
    renderWithProviders(<AdoptersPage />)
    await waitFor(() => {
      expect(screen.getByText('Adottanti')).toBeInTheDocument()
    })
  })

  it('renders the adopter list table', async () => {
    renderWithProviders(<AdoptersPage />)
    await waitFor(() => {
      expect(screen.getByRole('table')).toBeInTheDocument()
    })
  })

  it('searches adopters by free text and active adoptions', async () => {
    // the mocked location (href '') breaks URL resolution of real requests
    vi.restoreAllMocks()
    const requests: URLSearchParams[] = []
    server.use(
      http.get(`${BASE_URL}/adopter/search`, ({ request }) => {
        requests.push(new URL(request.url).searchParams)
        return HttpResponse.json({
          total: 1,
          items: [
            {
              ...mockAdopters[0],
              city: 'Roma',
              province: 'RM',
              adoptions_count: 3,
              active_adoptions_count: 2,
              created_at: '2024-01-01T10:00:00',
            },
          ],
        })
      }),
    )
    renderWithProviders(<AdoptersPage />)

    expect(await screen.findByText('Rossi Mario')).toBeInTheDocument()
    expect(screen.getByText('2 attive')).toBeInTheDocument()
    expect(screen.getByText('1 adottante')).toBeInTheDocument()

    await userEvent.type(screen.getByLabelText('Cerca adottanti'), 'rossi')
    await userEvent.click(screen.getByText('Solo con adozioni attive'))

    await waitFor(() => {
      const last = requests[requests.length - 1]
      expect(last.get('q')).toBe('rossi')
      expect(last.get('with_active_adoptions')).toBe('true')
    })
  })
})
