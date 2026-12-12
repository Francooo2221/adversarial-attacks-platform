import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { apiFetchJson, ApiError } from "../lib/api";

interface UsePolledResourceOptions {
    intervalMs?: number;
    errorMessage?: string;
}

export function usePolledResource<T>(path: string, options: UsePolledResourceOptions = {}) {
    const { intervalMs, errorMessage = "Nie udało się pobrać danych." } = options;
    const [data, setData] = useState<T | null>(null);
    const [isLoading, setIsLoading] = useState(true);
    const isFirstLoad = useRef(true);

    const load = useCallback(async () => {
        try {
            const result = await apiFetchJson<T>(path);
            setData(result);
        } catch (error) {
            if (isFirstLoad.current) {
                toast.error(error instanceof ApiError && error.detail ? error.detail : errorMessage);
            }
        } finally {
            setIsLoading(false);
            isFirstLoad.current = false;
        }
    }, [path, errorMessage]);

    useEffect(() => {
        load();
        if (!intervalMs) return;
        const id = setInterval(load, intervalMs);
        return () => clearInterval(id);
    }, [load, intervalMs]);

    return { data, setData, isLoading, reload: load };
}
