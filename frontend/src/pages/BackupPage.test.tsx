// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import api from '@/services/api/client'
import { BackupPage } from './BackupPage'

vi.mock('@/services/api/client', () => ({ default: { get: vi.fn(), post: vi.fn() } }))

afterEach(cleanup)

describe('Factory reset', () => {
  it('stays locked until RESET is typed, then reports the backup', async () => {
    vi.mocked(api.get).mockResolvedValue({ data: [] })
    vi.mocked(api.post).mockResolvedValue({ data: { message: 'Backup saved as test.db' } })
    render(
      <QueryClientProvider client={new QueryClient()}>
        <BackupPage />
      </QueryClientProvider>
    )

    fireEvent.click(screen.getByRole('button', { name: 'Factory Reset' }))
    const confirm = screen.getByRole('button', { name: 'Back Up and Delete All Data' }) as HTMLButtonElement
    const input = screen.getByLabelText('Type RESET to confirm')
    fireEvent.change(input, { target: { value: 'reset' } })
    expect(confirm.disabled).toBe(true)
    expect(api.post).not.toHaveBeenCalled()

    fireEvent.change(input, { target: { value: 'RESET' } })
    fireEvent.click(confirm)
    await waitFor(() => expect(screen.getByText('Backup saved as test.db')).toBeTruthy())
    expect(vi.mocked(api.post).mock.calls).toEqual([['/backup/factory-reset', { confirmation: 'RESET' }]])
    expect(screen.queryByLabelText('Type RESET to confirm')).toBeNull()
  })
})
