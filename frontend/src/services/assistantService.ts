import type { AssistantQuery, AssistantResponse } from "@/types/api";
import { api } from "./api";

export async function queryAssistant(query: AssistantQuery): Promise<AssistantResponse> {
  const { data } = await api.post<AssistantResponse>("/api/v1/assistant/query", query);
  return data;
}
