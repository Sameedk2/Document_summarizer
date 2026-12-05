import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api/documents";
import { ApiError } from "@/lib/api/errors";
import type { SummarizationOptions, SummaryResponse } from "@/lib/api/types";

export const keys = {
  document: (id: string) => ["document", id] as const,
  summary: (id: string) => ["summary", id] as const,
  health: ["health"] as const,
};

const POLL_INTERVAL_MS = 2_000;
const HEALTH_INTERVAL_MS = 30_000;

export function useDocument(id: string | undefined, options: { enabled?: boolean } = {}) {
  return useQuery({
    queryKey: keys.document(id ?? ""),
    queryFn: ({ signal }) => api.getDocument(id as string, signal),
    enabled: Boolean(id) && (options.enabled ?? true),
    // Another tab or an earlier request may be summarizing: follow it until it settles.
    refetchInterval: (query) => (query.state.data?.status === "processing" ? POLL_INTERVAL_MS : false),
  });
}

/** Resolves to null (not an error) when the document has no summary yet. */
export function useSummary(id: string | undefined, enabled: boolean) {
  return useQuery({
    queryKey: keys.summary(id ?? ""),
    enabled: Boolean(id) && enabled,
    queryFn: async ({ signal }): Promise<SummaryResponse | null> => {
      try {
        return await api.getSummary(id as string, signal);
      } catch (error) {
        if (error instanceof ApiError && error.code === "SUMMARY_NOT_FOUND") return null;
        throw error;
      }
    },
  });
}

export function useSummarize(id: string) {
  const queryClient = useQueryClient();
  return useMutation<SummaryResponse, ApiError, SummarizationOptions>({
    mutationFn: (options) => api.summarize(id, options),
    onSuccess: (data) => queryClient.setQueryData(keys.summary(id), data),
    // Success or failure, the server has updated the document's status.
    onSettled: () => queryClient.invalidateQueries({ queryKey: keys.document(id) }),
    retry: false,
  });
}

export function useHealth() {
  return useQuery({
    queryKey: keys.health,
    queryFn: ({ signal }) => api.health(signal),
    refetchInterval: HEALTH_INTERVAL_MS,
    retry: false,
  });
}
