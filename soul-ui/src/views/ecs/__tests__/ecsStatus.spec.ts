import { describe, expect, it } from 'vitest'
import { getEcsStatusTagType, inferEcsStatusFromStats } from '../ecsStatus'

describe('ecsStatus helpers', () => {
  it('infers running when stats are collected without error', () => {
    expect(inferEcsStatusFromStats({ error: undefined })).toBe('running')
  })

  it('infers stopped when stats include an error', () => {
    expect(inferEcsStatusFromStats({ error: 'SSH command failed' })).toBe('stopped')
  })

  it('maps known statuses to expected tag types', () => {
    expect(getEcsStatusTagType('running')).toBe('success')
    expect(getEcsStatusTagType('stopped')).toBe('error')
    expect(getEcsStatusTagType('unknown')).toBe('warning')
    expect(getEcsStatusTagType('custom')).toBe('default')
  })
})
