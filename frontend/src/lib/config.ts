// Values come from .env.local locally and from Amplify Hosting env vars in the cloud.
export const config = {
  apiUrl: String(import.meta.env.VITE_API_URL ?? '').replace(/\/+$/, ''),
  userPoolId: String(import.meta.env.VITE_USER_POOL_ID ?? ''),
  userPoolClientId: String(import.meta.env.VITE_USER_POOL_CLIENT_ID ?? ''),
  region: String(import.meta.env.VITE_REGION ?? 'ap-south-1'),
  useMocks: String(import.meta.env.VITE_USE_MOCKS ?? 'false') === 'true',
}

export function verifyLink(certId: string): string {
  return `${window.location.origin}/verify/${certId}`
}
