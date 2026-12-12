import { API_BASE_URL } from "../api/config";

export function getApiBaseUrl(): string {
    return API_BASE_URL;
}

export class ApiError extends Error {
    status: number;
    detail?: string;

    constructor(message: string, status: number, detail?: string) {
        super(message);
        this.name = "ApiError";
        this.status = status;
        this.detail = detail;
    }
}

export async function apiFetch(path: string, init?: RequestInit): Promise<Response> {
    const response = await fetch(`${getApiBaseUrl()}${path}`, init);
    if (!response.ok) {
        const detail = await response
            .clone()
            .json()
            .then((data) => (typeof data?.detail === "string" ? data.detail : undefined))
            .catch(() => undefined);
        throw new ApiError(detail || `Żądanie zakończone błędem (status ${response.status}).`, response.status, detail);
    }
    return response;
}

export async function apiFetchJson<T>(path: string, init?: RequestInit): Promise<T> {
    const response = await apiFetch(path, init);
    return response.json() as Promise<T>;
}
