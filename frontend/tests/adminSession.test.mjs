import { test } from 'node:test'
import assert from 'node:assert/strict'
import { ADMIN_ACCESS_DENIED, TOKEN_KEY, hasAdminAccess, signInAdministrator } from '../src/auth/adminSession.js'

function memoryStorage() {
  const values = new Map()
  return {
    values,
    getItem: key => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
    removeItem: key => values.delete(key),
  }
}

const profile = (roles, status = 'active') => ({ id: 'u1', email: 'a@example.com', full_name: 'A', status, roles })

test('console access requires an active identity holding the admin role', () => {
  assert.equal(hasAdminAccess(profile(['admin'])), true)
  assert.equal(hasAdminAccess(profile(['member', 'admin'])), true)
  for (const denied of [profile([]), profile(['member']), profile(['staff', 'mentor']), profile(['admin'], 'disabled'),
    { email: 'legacy@example.com', full_name: 'No roles field' }, null, undefined]) {
    assert.equal(hasAdminAccess(denied), false)
  }
})

test('an administrator signs in and keeps the session token', async () => {
  const storage = memoryStorage()
  const result = await signInAdministrator('a@example.com', 'pw', {
    login: async () => ({ access_token: 'admin-token' }),
    fetchProfile: async () => {
      assert.equal(storage.getItem(TOKEN_KEY), 'admin-token')
      return profile(['admin'])
    },
    storage,
  })
  assert.deepEqual(result.roles, ['admin'])
  assert.equal(storage.getItem(TOKEN_KEY), 'admin-token')
})

test('an authenticated non-administrator is refused and the token is discarded', async () => {
  const storage = memoryStorage()
  await assert.rejects(signInAdministrator('m@example.com', 'pw', {
    login: async () => ({ access_token: 'member-token' }),
    fetchProfile: async () => profile(['member']),
    storage,
  }), { message: ADMIN_ACCESS_DENIED })
  assert.equal(storage.getItem(TOKEN_KEY), null)
})

test('failed credentials leave any existing session untouched; profile failures discard the new token', async () => {
  const storage = memoryStorage()
  storage.setItem(TOKEN_KEY, 'existing')
  const rejected = Object.assign(new Error('Incorrect email or password'), { status: 401 })
  await assert.rejects(signInAdministrator('a@example.com', 'bad', {
    login: async () => { throw rejected },
    fetchProfile: async () => assert.fail('profile must not be fetched'),
    storage,
  }), rejected)
  assert.equal(storage.getItem(TOKEN_KEY), 'existing')

  await assert.rejects(signInAdministrator('a@example.com', 'pw', {
    login: async () => ({ access_token: 'new-token' }),
    fetchProfile: async () => { throw new Error('Unable to reach Academy.') },
    storage,
  }))
  assert.equal(storage.getItem(TOKEN_KEY), null)
})
