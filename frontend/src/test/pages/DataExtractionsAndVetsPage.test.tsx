import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { screen, waitFor } from '@testing-library/react'
import { renderWithProviders, setupAuthenticatedUser, clearAuthState } from '../utils'
import DataExtractionsPage from '../../pages/DataExtractionsPage'
import VetsPage from '../../pages/VetsPage'

describe('DataExtractionsPage', () => {
  beforeEach(() => {
    setupAuthenticatedUser(false, ['DS'])
    vi.spyOn(window, 'location', 'get').mockReturnValue({
      ...window.location,
      href: '',
    } as Location)
  })

  afterEach(() => {
    clearAuthState()
    vi.restoreAllMocks()
  })

  it('renders the animal days report form', async () => {
    renderWithProviders(<DataExtractionsPage />)
    await waitFor(() => {
      expect(screen.getByText('Report giorni animale')).toBeInTheDocument()
    })
  })

  it('renders the animal entries report form', async () => {
    renderWithProviders(<DataExtractionsPage />)
    await waitFor(() => {
      expect(screen.getByText('Report ingressi')).toBeInTheDocument()
    })
    // entries report and overview report both pick the entry types
    expect(screen.getAllByText('Tipi di ingresso')).toHaveLength(2)
  })

  it('renders the animal exits report form', async () => {
    renderWithProviders(<DataExtractionsPage />)
    await waitFor(() => {
      expect(screen.getByText('Report uscite')).toBeInTheDocument()
    })
    // exits report and overview report both pick the exit types
    expect(screen.getAllByText('Tipi di uscita')).toHaveLength(2)
  })

  it('renders the overview report form', async () => {
    renderWithProviders(<DataExtractionsPage />)
    await waitFor(() => {
      expect(screen.getByText('Report riepilogativo')).toBeInTheDocument()
    })
    expect(screen.getByText('Comuni')).toBeInTheDocument()
    expect(screen.getByLabelText(/Dividi per comune/)).not.toBeChecked()
  })

  it('renders download buttons', async () => {
    renderWithProviders(<DataExtractionsPage />)
    await waitFor(() => {
      const downloadButtons = screen.getAllByText('Scarica Report')
      expect(downloadButtons.length).toBeGreaterThanOrEqual(1)
    })
  })

  it('shows the Provincia selector in animal days report when operator has empty city_codes array', async () => {
    localStorage.setItem(
      'userData',
      JSON.stringify({
        username: 'operator@hermadata.it',
        is_superuser: false,
        role: 'operator',
        permissions: ['DS'],
        city_codes: [],
      })
    )
    renderWithProviders(<DataExtractionsPage />)
    await waitFor(() => {
      expect(screen.getAllByText('Provincia')).toHaveLength(3)
    })
  })
})

describe('VetsPage', () => {
  beforeEach(() => {
    setupAuthenticatedUser(false, ['BAV'])
    vi.spyOn(window, 'location', 'get').mockReturnValue({
      ...window.location,
      href: '',
    } as Location)
  })

  afterEach(() => {
    clearAuthState()
    vi.restoreAllMocks()
  })

  it('renders the page title "Veterinari"', async () => {
    renderWithProviders(<VetsPage />)
    await waitFor(() => {
      expect(screen.getByText('Veterinari')).toBeInTheDocument()
    })
  })

  it('renders the vet list table', async () => {
    renderWithProviders(<VetsPage />)
    await waitFor(() => {
      expect(screen.getByRole('table')).toBeInTheDocument()
    })
  })

  it('hides the "Nuovo veterinario" button without the edit permission', async () => {
    renderWithProviders(<VetsPage />)
    await waitFor(() => {
      expect(screen.getByRole('table')).toBeInTheDocument()
    })
    expect(screen.queryByText('Nuovo veterinario')).not.toBeInTheDocument()
  })

  it('renders the "Nuovo veterinario" button with the edit permission', async () => {
    setupAuthenticatedUser(false, ['BAV', 'EV'])
    renderWithProviders(<VetsPage />)
    await waitFor(() => {
      expect(screen.getByText('Nuovo veterinario')).toBeInTheDocument()
    })
  })
})
