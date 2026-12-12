export const API_BASE_URL: string =
  (window as Window & { __API_BASE_URL__?: string }).__API_BASE_URL__ ??
  import.meta.env.VITE_API_URL ??
  "http://localhost:3000";
