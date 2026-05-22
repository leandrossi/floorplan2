export const ADMIN_TOKEN_COOKIE = "floorplan_admin_token";

export function getAdminToken(): string | null {
  if (typeof document === "undefined") return null;
  const cookieToken = document.cookie
    .split(";")
    .map((part) => part.trim())
    .find((part) => part.startsWith(`${ADMIN_TOKEN_COOKIE}=`))
    ?.split("=")[1];
  return cookieToken ? decodeURIComponent(cookieToken) : localStorage.getItem(ADMIN_TOKEN_COOKIE);
}

export function setAdminToken(token: string): void {
  const encoded = encodeURIComponent(token);
  document.cookie = `${ADMIN_TOKEN_COOKIE}=${encoded}; path=/admin; max-age=28800; samesite=lax`;
  localStorage.setItem(ADMIN_TOKEN_COOKIE, token);
}

export function clearAdminToken(): void {
  document.cookie = `${ADMIN_TOKEN_COOKIE}=; path=/admin; max-age=0; samesite=lax`;
  localStorage.removeItem(ADMIN_TOKEN_COOKIE);
}
