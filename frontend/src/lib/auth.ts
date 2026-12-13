// Cognito auth via the aws-amplify v6 library only (no Amplify backend).
import { Amplify } from 'aws-amplify'
import {
  confirmSignIn,
  fetchAuthSession,
  signIn,
  signOut,
} from 'aws-amplify/auth'
import { config } from './config'

let configured = false

export function configureAuth(): void {
  if (configured) return
  Amplify.configure({
    Auth: {
      Cognito: {
        userPoolId: config.userPoolId,
        userPoolClientId: config.userPoolClientId,
        loginWith: { email: true },
      },
    },
  })
  configured = true
}

export type LoginOutcome = 'DONE' | 'NEW_PASSWORD'

function friendlyAuthError(err: unknown): Error {
  const name = (err as { name?: string })?.name ?? ''
  const message = (err as { message?: string })?.message ?? ''
  if (name === 'NotAuthorizedException' || name === 'UserNotFoundException') {
    return new Error('Incorrect email or password.')
  }
  if (name === 'InvalidPasswordException') return new Error(message || 'That password is too weak.')
  if (name === 'LimitExceededException' || name === 'TooManyRequestsException') {
    return new Error('Too many attempts. Wait a minute and try again.')
  }
  if (name === 'NetworkError') return new Error("Couldn't reach Cognito. Check your connection.")
  return new Error(message || 'Sign-in failed. Try again.')
}

export async function login(email: string, password: string): Promise<LoginOutcome> {
  try {
    const res = await signIn({ username: email.trim(), password })
    if (res.isSignedIn) return 'DONE'
    if (res.nextStep.signInStep === 'CONFIRM_SIGN_IN_WITH_NEW_PASSWORD_REQUIRED') return 'NEW_PASSWORD'
    throw new Error(`This sign-in step isn't supported here: ${res.nextStep.signInStep}`)
  } catch (err) {
    if ((err as { name?: string })?.name === 'UserAlreadyAuthenticatedException') return 'DONE'
    throw friendlyAuthError(err)
  }
}

export async function setNewPassword(newPassword: string): Promise<void> {
  try {
    const res = await confirmSignIn({ challengeResponse: newPassword })
    if (!res.isSignedIn) throw new Error(`Another step is needed: ${res.nextStep.signInStep}`)
  } catch (err) {
    throw friendlyAuthError(err)
  }
}

export async function getIdToken(): Promise<string | null> {
  try {
    const session = await fetchAuthSession()
    return session.tokens?.idToken?.toString() ?? null
  } catch {
    return null
  }
}

export interface Me {
  email: string
  isIssuer: boolean
}

export async function getMe(): Promise<Me | null> {
  try {
    const session = await fetchAuthSession()
    const token = session.tokens?.idToken
    if (!token) return null
    const groups = token.payload['cognito:groups']
    const list = Array.isArray(groups) ? groups.map(String) : []
    return { email: String(token.payload.email ?? ''), isIssuer: list.includes('issuers') }
  } catch {
    return null
  }
}

export async function logout(): Promise<void> {
  try {
    await signOut()
  } catch {
    // already signed out
  }
}
