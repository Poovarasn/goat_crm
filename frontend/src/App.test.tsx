import { describe, it, expect } from 'vitest'
import { formatINR } from '@/lib/utils'

describe('Utility formatting', () => {
  it('formats Indian Rupees accurately', () => {
    const formatted = formatINR(100000)
    expect(formatted).toContain('1,00,000')
    expect(formatted).toContain('₹')
  })
})
